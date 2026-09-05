"""Tests for the Memory Engine — all three tiers."""

from __future__ import annotations

import pytest

from reva.memory.schemas import MemoryType
from reva.memory.short_term import ShortTermMemory


# ── Short-Term Memory Tests ──────────────────────


class TestShortTermMemory:
    def test_add_and_retrieve(self):
        stm = ShortTermMemory(max_messages=10)
        stm.add("user", "Hello Reva!")
        stm.add("assistant", "Hi there! How can I help?")

        history = stm.get_history()
        assert len(history) == 2
        assert history[0].role == "user"
        assert history[0].content == "Hello Reva!"
        assert history[1].role == "assistant"

    def test_max_messages_limit(self):
        stm = ShortTermMemory(max_messages=3)
        for i in range(5):
            stm.add("user", f"Message {i}")

        history = stm.get_history()
        assert len(history) == 3
        assert history[0].content == "Message 2"  # Oldest kept

    def test_get_history_last_n(self):
        stm = ShortTermMemory()
        for i in range(10):
            stm.add("user", f"Msg {i}")

        last_3 = stm.get_history(last_n=3)
        assert len(last_3) == 3
        assert last_3[0].content == "Msg 7"

    def test_get_history_as_tuples(self):
        stm = ShortTermMemory()
        stm.add("user", "Hello")
        stm.add("assistant", "Hi")

        tuples = stm.get_history_as_tuples()
        assert tuples == [("user", "Hello"), ("assistant", "Hi")]

    def test_context_string(self):
        stm = ShortTermMemory()
        stm.add("user", "What's 2+2?")
        stm.add("assistant", "4")

        context = stm.get_context_string()
        assert "User: What's 2+2?" in context
        assert "Reva: 4" in context

    def test_clear(self):
        stm = ShortTermMemory()
        stm.add("user", "Hello")
        old_session = stm.session_id

        stm.clear()
        assert len(stm) == 0
        assert stm.session_id != old_session

    def test_empty_context_string(self):
        stm = ShortTermMemory()
        assert stm.get_context_string() == "No recent conversation."


# ── Long-Term Memory Tests ───────────────────────


class TestLongTermMemory:
    @pytest.mark.asyncio
    async def test_store_and_retrieve_fact(self, memory_service):
        await memory_service.long_term.store_fact(
            content="User's name is Aaryan",
            category="personal",
            importance=0.9,
        )
        facts = await memory_service.long_term.get_facts()
        assert len(facts) >= 1
        assert any("Aaryan" in f.content for f in facts)

    @pytest.mark.asyncio
    async def test_store_and_retrieve_goal(self, memory_service):
        await memory_service.long_term.store_goal(
            content="Get a six-pack in 6 months",
            priority=0.8,
        )
        goals = await memory_service.long_term.get_goals()
        assert len(goals) >= 1
        assert any("six-pack" in g.content for g in goals)

    @pytest.mark.asyncio
    async def test_store_person(self, memory_service):
        await memory_service.long_term.store_person(
            name="Rahul",
            relationship="friend",
            details="College friend who likes cricket",
        )
        people = await memory_service.long_term.get_people()
        assert len(people) >= 1
        assert any("Rahul" in p.content for p in people)

    @pytest.mark.asyncio
    async def test_store_preference(self, memory_service):
        await memory_service.long_term.store_preference(
            key="coding_language",
            value="Python",
        )
        # Store again to test upsert
        await memory_service.long_term.store_preference(
            key="coding_language",
            value="Rust",
        )
        # Should not duplicate

    @pytest.mark.asyncio
    async def test_user_summary(self, memory_service):
        await memory_service.long_term.store_fact(content="Loves boxing")
        await memory_service.long_term.store_goal(content="Build Reva AI")

        summary = await memory_service.long_term.get_user_summary()
        assert "boxing" in summary.lower()
        assert "Reva" in summary


# ── Semantic Memory Tests ────────────────────────


class TestSemanticMemory:
    def test_store_and_search(self, memory_service):
        memory_service.semantic.store(
            content="I started boxing in July 2025",
            memory_type=MemoryType.FACT,
        )
        memory_service.semantic.store(
            content="I want to build an AI assistant called Reva",
            memory_type=MemoryType.GOAL,
        )

        results = memory_service.semantic.search("boxing training", k=2)
        assert len(results) >= 1
        assert any("boxing" in r.content.lower() for r in results)

    def test_search_empty_store(self, tmp_path):
        from reva.memory.semantic import SemanticMemory

        sm = SemanticMemory(persist_path=str(tmp_path / "empty_chroma"))
        sm.initialize()

        results = sm.search("anything", k=5)
        assert results == []

    def test_context_building(self, memory_service):
        memory_service.semantic.store(
            content="User prefers dark mode",
            memory_type=MemoryType.PREFERENCE,
        )

        context = memory_service.semantic.get_context("dark theme")
        assert "dark mode" in context.lower()

    def test_delete(self, memory_service):
        doc_id = memory_service.semantic.store(content="Temporary memory")
        assert memory_service.semantic.count >= 1

        deleted = memory_service.semantic.delete(doc_id)
        assert deleted is True


# ── Unified MemoryService Tests ──────────────────


class TestMemoryService:
    @pytest.mark.asyncio
    async def test_add_message(self, memory_service):
        await memory_service.add_message("user", "Hello Reva!")
        await memory_service.add_message("assistant", "Hi there!")

        # Check short-term
        assert len(memory_service.short_term) == 2

        # Check it's also in semantic
        assert memory_service.semantic.count >= 2

    @pytest.mark.asyncio
    async def test_store_with_routing(self, memory_service):
        # Store a goal — should go to both SQLite and ChromaDB
        await memory_service.store(
            content="Learn Rust programming",
            memory_type=MemoryType.GOAL,
            importance=0.7,
        )

        goals = await memory_service.get_goals()
        assert len(goals) >= 1

    @pytest.mark.asyncio
    async def test_get_context(self, memory_service):
        await memory_service.add_message("user", "I love Python programming")
        await memory_service.store(
            content="User is a college student",
            memory_type=MemoryType.FACT,
        )

        context = await memory_service.get_context("Python")
        assert isinstance(context, str)
        # Should contain something from conversation or memories
        assert len(context) > 0

    @pytest.mark.asyncio
    async def test_search(self, memory_service):
        await memory_service.store(
            content="I have a meeting tomorrow at 3 PM",
            memory_type=MemoryType.EVENT,
            metadata={"event_date": "2025-08-08"},
        )

        results = memory_service.search("meeting schedule")
        assert results.total >= 1

    @pytest.mark.asyncio
    async def test_clear_conversation(self, memory_service):
        await memory_service.add_message("user", "Hello")
        memory_service.clear_conversation()
        assert len(memory_service.short_term) == 0
