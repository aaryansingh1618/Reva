"""Tests for the Brain (LLM) engine — uses mocked Ollama."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from reva.brain.schemas import ChatRequest


class TestBrainService:
    @pytest.mark.asyncio
    async def test_chat_calls_llm(self, memory_service, personality_service):
        """Brain should call the LLM and return a response."""
        from reva.brain.service import BrainService

        brain = BrainService(
            memory_service=memory_service,
            personality_service=personality_service,
        )

        # Mock the LLM
        mock_response = MagicMock()
        mock_response.content = "Hello! I'm Reva, nice to meet you!"

        mock_llm = AsyncMock()
        mock_llm.ainvoke = AsyncMock(return_value=mock_response)
        brain._llm = mock_llm

        response = await brain.chat("Hi Reva!")

        assert response.response == "Hello! I'm Reva, nice to meet you!"
        assert response.personality_mode == "friend"
        assert response.conversation_id is not None

    @pytest.mark.asyncio
    async def test_chat_stores_messages(self, memory_service, personality_service):
        """Chat should store both user and assistant messages in memory."""
        from reva.brain.service import BrainService

        brain = BrainService(
            memory_service=memory_service,
            personality_service=personality_service,
        )

        mock_response = MagicMock()
        mock_response.content = "That's great!"

        mock_llm = AsyncMock()
        mock_llm.ainvoke = AsyncMock(return_value=mock_response)
        brain._llm = mock_llm

        await brain.chat("I love coding")

        # Check messages were stored
        history = memory_service.short_term.get_history()
        assert len(history) == 2
        assert history[0].role == "user"
        assert history[0].content == "I love coding"
        assert history[1].role == "assistant"

    @pytest.mark.asyncio
    async def test_chat_uses_personality_mode(self, memory_service, personality_service):
        """Brain should use the current personality mode."""
        from reva.brain.service import BrainService

        personality_service.switch_mode("programmer")

        brain = BrainService(
            memory_service=memory_service,
            personality_service=personality_service,
        )

        mock_response = MagicMock()
        mock_response.content = "Let me help with that code."

        mock_llm = AsyncMock()
        mock_llm.ainvoke = AsyncMock(return_value=mock_response)
        brain._llm = mock_llm

        response = await brain.chat("How do I write a FastAPI app?")
        assert response.personality_mode == "programmer"

    @pytest.mark.asyncio
    async def test_chat_stream(self, memory_service, personality_service):
        """Streaming should yield tokens and store the complete response."""
        from reva.brain.service import BrainService

        brain = BrainService(
            memory_service=memory_service,
            personality_service=personality_service,
        )

        # Mock streaming LLM
        async def mock_stream(*args, **kwargs):
            for token in ["Hello", " ", "world", "!"]:
                chunk = MagicMock()
                chunk.content = token
                yield chunk

        mock_llm = MagicMock()
        mock_llm.astream = mock_stream
        brain._llm = mock_llm

        tokens = []
        async for token in brain.chat_stream("Hi"):
            tokens.append(token)

        assert "".join(tokens) == "Hello world!"

        # Check complete response was stored
        history = memory_service.short_term.get_history()
        assert any("Hello world!" in m.content for m in history)
