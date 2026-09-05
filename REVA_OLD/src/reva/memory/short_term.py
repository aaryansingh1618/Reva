"""Short-term memory — current conversation buffer using an in-memory deque."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from datetime import datetime
import uuid


@dataclass
class ChatMessage:
    """A single message in the conversation."""

    role: str  # "user" or "assistant"
    content: str
    timestamp: datetime = field(default_factory=datetime.now)


class ShortTermMemory:
    """
    Sliding-window buffer for the current conversation.

    Stores the most recent `max_messages` exchanges in-memory.
    This is NOT persisted to disk — it lives only for the current session.
    For persistence, messages are also written to the conversations table in SQLite.
    """

    def __init__(self, max_messages: int = 50) -> None:
        self._buffer: deque[ChatMessage] = deque(maxlen=max_messages)
        self._session_id: str = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"

    @property
    def session_id(self) -> str:
        return self._session_id

    def add(self, role: str, content: str) -> ChatMessage:
        """Add a message to the conversation buffer."""
        msg = ChatMessage(role=role, content=content)
        self._buffer.append(msg)
        return msg

    def get_history(self, last_n: int | None = None) -> list[ChatMessage]:
        """Return conversation history, optionally limited to last N messages."""
        messages = list(self._buffer)
        if last_n is not None:
            return messages[-last_n:]
        return messages

    def get_history_as_tuples(self, last_n: int | None = None) -> list[tuple[str, str]]:
        """Return history as (role, content) tuples — useful for LangChain prompts."""
        return [(m.role, m.content) for m in self.get_history(last_n)]

    def get_context_string(self, last_n: int = 10) -> str:
        """Format recent history as a readable context string for the LLM."""
        messages = self.get_history(last_n)
        if not messages:
            return "No recent conversation."

        lines = []
        for msg in messages:
            prefix = "User" if msg.role == "user" else "Reva"
            lines.append(f"{prefix}: {msg.content}")
        return "\n".join(lines)

    def clear(self) -> None:
        """Clear the conversation buffer and start a new session."""
        self._buffer.clear()
        self._session_id = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"

    def __len__(self) -> int:
        return len(self._buffer)
