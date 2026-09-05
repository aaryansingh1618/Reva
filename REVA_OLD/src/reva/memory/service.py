"""Memory Service — unified interface across all three memory tiers."""

from __future__ import annotations

from reva.memory.long_term import LongTermMemory
from reva.memory.schemas import Memory, MemoryType, SearchResponse
from reva.memory.semantic import SemanticMemory
from reva.memory.short_term import ShortTermMemory


class MemoryService:
    """
    Unified memory manager that coordinates across:
    - Short-term: current conversation buffer (in-memory deque)
    - Long-term: structured facts, goals, people (SQLite)
    - Semantic: vector-based recall for everything (ChromaDB)

    The Brain calls `get_context()` before each response to inject
    relevant memories into the LLM prompt.
    """

    def __init__(self) -> None:
        self.short_term = ShortTermMemory()
        self.long_term = LongTermMemory()
        self.semantic = SemanticMemory()

    async def initialize(self) -> None:
        """Initialize all memory backends."""
        await self.long_term.initialize()
        self.semantic.initialize()

    async def close(self) -> None:
        """Clean up resources."""
        await self.long_term.close()

    # ── Store Operations ─────────────────────────

    async def store(
        self,
        content: str,
        memory_type: MemoryType = MemoryType.FACT,
        metadata: dict | None = None,
        importance: float = 0.5,
    ) -> str:
        """
        Store a memory in both semantic (ChromaDB) and structured (SQLite) storage.

        Routes to the appropriate SQLite table based on memory_type,
        and always stores in ChromaDB for semantic search.
        """
        metadata = metadata or {}

        # Always store in semantic memory for vector search
        doc_id = self.semantic.store(
            content=content,
            memory_type=memory_type,
            metadata=metadata,
            importance=importance,
        )

        # Also store in structured long-term memory based on type
        if memory_type == MemoryType.FACT:
            await self.long_term.store_fact(
                content=content,
                category=metadata.get("category", "general"),
                importance=importance,
            )
        elif memory_type == MemoryType.GOAL:
            await self.long_term.store_goal(
                content=content,
                priority=importance,
                deadline=metadata.get("deadline"),
            )
        elif memory_type == MemoryType.PERSON:
            await self.long_term.store_person(
                name=metadata.get("name", "Unknown"),
                relationship=metadata.get("relationship", "unknown"),
                details=content,
            )
        elif memory_type == MemoryType.EVENT:
            await self.long_term.store_event(
                title=content,
                event_date=metadata.get("event_date"),
            )
        elif memory_type == MemoryType.PREFERENCE:
            key = metadata.get("key", content[:50])
            await self.long_term.store_preference(key=key, value=content)

        return doc_id

    async def add_message(self, role: str, content: str) -> None:
        """
        Record a conversation message in both short-term and long-term memory.

        Called by the Brain after each user message and assistant response.
        """
        # Short-term (in-memory for immediate context)
        self.short_term.add(role=role, content=content)

        # Long-term (SQLite for persistence across sessions)
        await self.long_term.store_conversation_message(
            session_id=self.short_term.session_id,
            role=role,
            content=content,
        )

        # Semantic (ChromaDB — so past conversations are searchable)
        self.semantic.store(
            content=content,
            memory_type=MemoryType.CONVERSATION,
            metadata={"role": role, "session_id": self.short_term.session_id},
            importance=0.3,
        )

    # ── Retrieval Operations ─────────────────────

    def search(
        self,
        query: str,
        k: int = 5,
        memory_type: MemoryType | None = None,
    ) -> SearchResponse:
        """Semantic search across all memories."""
        results = self.semantic.search(query=query, k=k, memory_type=memory_type)
        return SearchResponse(query=query, results=results, total=len(results))

    async def get_context(self, query: str) -> str:
        """
        Build a comprehensive context string for the Brain.

        Combines:
        1. Recent conversation history (short-term)
        2. Relevant semantic memories (ChromaDB)
        3. User summary (goals, facts, people from SQLite)
        """
        parts = []

        # 1. Recent conversation
        recent = self.short_term.get_context_string(last_n=10)
        if recent and recent != "No recent conversation.":
            parts.append(f"Recent conversation:\n{recent}")

        # 2. Relevant memories from vector search
        semantic_context = self.semantic.get_context(query, k=5)
        if semantic_context:
            parts.append(semantic_context)

        # 3. User summary from structured storage
        summary = await self.long_term.get_user_summary()
        if summary and summary != "No long-term memories stored yet.":
            parts.append(f"User profile:\n{summary}")

        return "\n\n".join(parts) if parts else ""

    async def get_facts(self) -> list[Memory]:
        """Get all stored facts from long-term memory."""
        return await self.long_term.get_facts()

    async def get_goals(self) -> list[Memory]:
        """Get active goals."""
        return await self.long_term.get_goals()

    # ── Delete Operations ────────────────────────

    async def delete(self, memory_id: str) -> bool:
        """Delete a memory by ID from semantic storage."""
        return self.semantic.delete(memory_id)

    def clear_conversation(self) -> None:
        """Clear current conversation buffer."""
        self.short_term.clear()
