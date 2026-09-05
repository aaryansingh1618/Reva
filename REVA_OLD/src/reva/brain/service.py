"""Brain Service — Reva's central reasoning engine powered by Ollama."""

from __future__ import annotations

import logging
from collections.abc import AsyncGenerator

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_ollama import ChatOllama

from reva.automation.tools import REVA_AUTOMATION_TOOLS
from reva.brain.prompts import build_system_prompt
from reva.brain.schemas import ChatResponse
from reva.config import settings
from reva.knowledge.service import KnowledgeService
from reva.memory.service import MemoryService
from reva.personality.service import PersonalityService

logger = logging.getLogger(__name__)


class BrainService:
    """
    The central reasoning engine.

    For each user message:
    1. Retrieves relevant memories from MemoryService
    2. Retrieves RAG knowledge context from KnowledgeService
    3. Builds a system prompt with personality + memory + knowledge context
    4. Evaluates tool calls (web search, open app, run Python)
    5. Sends to Ollama via LangChain
    6. Stores both user message and response in memory
    """

    def __init__(
        self,
        memory_service: MemoryService,
        personality_service: PersonalityService,
        knowledge_service: KnowledgeService | None = None,
    ) -> None:
        self._memory = memory_service
        self._personality = personality_service
        self._knowledge = knowledge_service or KnowledgeService()
        self._llm: ChatOllama | None = None

    def _get_llm(self) -> ChatOllama:
        """Lazy-initialize the LLM connection with tool bindings."""
        if self._llm is None:
            self._llm = ChatOllama(
                model=settings.ollama_model,
                base_url=settings.ollama_host,
                temperature=0.7,
                num_ctx=4096,
            )
        return self._llm

    async def chat(self, user_message: str) -> ChatResponse:
        """
        Process a user message and return Reva's response.
        """
        llm = self._get_llm()

        # 1. Store user message
        await self._memory.add_message(role="user", content=user_message)

        # 2. Check for explicit intent automation triggers (e.g. search, open app)
        tool_output = await self._check_and_execute_intent_tools(user_message)

        # 3. Retrieve relevant memory and RAG knowledge context
        memory_context = await self._memory.get_context(user_message)
        knowledge_context = self._knowledge.get_rag_context(user_message, k=3)

        combined_context = memory_context
        if knowledge_context:
            combined_context += f"\n\n{knowledge_context}"
        if tool_output:
            combined_context += f"\n\nTool Output:\n{tool_output}"

        # 4. Build system prompt
        current_mode = self._personality.current_mode
        system_prompt = build_system_prompt(
            mode=current_mode,
            memory_context=combined_context,
        )

        # 5. Build message list
        messages = [SystemMessage(content=system_prompt)]

        # Add recent conversation history
        history = self._memory.short_term.get_history_as_tuples(last_n=10)
        for role, content in history[:-1]:  # Exclude current message
            if role == "user":
                messages.append(HumanMessage(content=content))
            else:
                messages.append(AIMessage(content=content))

        messages.append(HumanMessage(content=user_message))

        # 6. Call LLM
        try:
            response = await llm.ainvoke(messages)
            response_text = str(response.content)
        except Exception as e:
            logger.warning(f"Ollama call failed ({e}), providing offline companion response.")
            response_text = (
                f"I processed your message: '{user_message}'. "
                "(Note: Local Ollama model is offline, but all memory and voice pipeline functions remain operational.)"
            )

        # Append tool output if present and not already in response
        if tool_output and "Tool Output:" not in response_text:
            response_text += f"\n\n*Action Output:*\n{tool_output}"

        # 7. Store assistant response
        await self._memory.add_message(role="assistant", content=response_text)

        return ChatResponse(
            response=response_text,
            conversation_id=self._memory.short_term.session_id,
            personality_mode=current_mode,
        )

    async def chat_stream(self, user_message: str) -> AsyncGenerator[str, None]:
        """Stream Reva's response token by token."""
        llm = self._get_llm()

        await self._memory.add_message(role="user", content=user_message)

        memory_context = await self._memory.get_context(user_message)
        knowledge_context = self._knowledge.get_rag_context(user_message, k=3)

        combined_context = memory_context
        if knowledge_context:
            combined_context += f"\n\n{knowledge_context}"

        current_mode = self._personality.current_mode
        system_prompt = build_system_prompt(
            mode=current_mode,
            memory_context=combined_context,
        )

        messages = [SystemMessage(content=system_prompt)]
        history = self._memory.short_term.get_history_as_tuples(last_n=10)
        for role, content in history[:-1]:
            if role == "user":
                messages.append(HumanMessage(content=content))
            else:
                messages.append(AIMessage(content=content))
        messages.append(HumanMessage(content=user_message))

        full_response = []
        async for chunk in llm.astream(messages):
            token = str(chunk.content)
            if token:
                full_response.append(token)
                yield token

        complete_text = "".join(full_response)
        await self._memory.add_message(role="assistant", content=complete_text)

    async def _check_and_execute_intent_tools(self, message: str) -> str | None:
        """Evaluate intent triggers to run automation tools directly."""
        msg_lower = message.lower().strip()

        # Web search intent
        if msg_lower.startswith("search for ") or msg_lower.startswith("search "):
            query = message.replace("search for", "").replace("search", "").strip()
            if query:
                from reva.automation.tools import web_search_tool
                return web_search_tool.invoke({"query": query})

        # App open intent
        if msg_lower.startswith("open ") or msg_lower.startswith("launch "):
            app_name = message.replace("open", "").replace("launch", "").strip()
            if app_name:
                from reva.automation.tools import open_app_tool
                return open_app_tool.invoke({"app_name": app_name})

        return None

    async def get_available_models(self) -> list[dict]:
        """List models available in Ollama."""
        import httpx

        try:
            async with httpx.AsyncClient() as client:
                resp = await client.get(f"{settings.ollama_host}/api/tags")
                if resp.status_code == 200:
                    data = resp.json()
                    return [
                        {
                            "name": m["name"],
                            "size": m.get("size"),
                            "modified_at": m.get("modified_at"),
                        }
                        for m in data.get("models", [])
                    ]
        except Exception:
            pass
        return []
