"""Long-term memory — structured facts stored in SQLite."""

from __future__ import annotations

import uuid
from datetime import datetime
from pathlib import Path

import aiosqlite

from reva.config import settings
from reva.memory.models import INDEXES, TABLES
from reva.memory.schemas import Memory, MemoryType


class LongTermMemory:
    """
    Structured persistent memory using SQLite.

    Stores categorized facts: goals, preferences, people, events, and
    conversation history. Provides CRUD operations for each category.
    """

    def __init__(self, db_path: str | None = None) -> None:
        self._db_path = db_path or settings.sqlite_path
        self._db: aiosqlite.Connection | None = None

    async def initialize(self) -> None:
        """Open database connection and create tables if needed."""
        Path(self._db_path).parent.mkdir(parents=True, exist_ok=True)
        self._db = await aiosqlite.connect(self._db_path)
        self._db.row_factory = aiosqlite.Row

        # Create all tables
        for table_sql in TABLES.values():
            await self._db.execute(table_sql)

        # Create indexes
        for index_sql in INDEXES:
            await self._db.execute(index_sql)

        await self._db.commit()

    async def close(self) -> None:
        """Close the database connection."""
        if self._db:
            await self._db.close()
            self._db = None

    # ── Store Operations ─────────────────────────

    async def store_fact(
        self,
        content: str,
        category: str = "general",
        importance: float = 0.5,
        source: str = "conversation",
    ) -> str:
        """Store a fact about the user. Returns the fact ID."""
        fact_id = str(uuid.uuid4())
        now = datetime.now().isoformat()
        await self._db.execute(
            "INSERT INTO facts (id, content, category, importance, source, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (fact_id, content, category, importance, source, now, now),
        )
        await self._db.commit()
        return fact_id

    async def store_goal(
        self,
        content: str,
        priority: float = 0.5,
        deadline: str | None = None,
        steps: str | None = None,
    ) -> str:
        """Store a user goal. Returns the goal ID."""
        goal_id = str(uuid.uuid4())
        now = datetime.now().isoformat()
        await self._db.execute(
            "INSERT INTO goals (id, content, status, priority, deadline, steps, created_at, updated_at) "
            "VALUES (?, ?, 'active', ?, ?, ?, ?, ?)",
            (goal_id, content, priority, deadline, steps, now, now),
        )
        await self._db.commit()
        return goal_id

    async def store_person(
        self,
        name: str,
        relationship: str = "unknown",
        details: str | None = None,
    ) -> str:
        """Store info about a person the user knows. Returns the person ID."""
        person_id = str(uuid.uuid4())
        now = datetime.now().isoformat()
        await self._db.execute(
            "INSERT INTO people (id, name, relationship, details, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (person_id, name, relationship, details, now, now),
        )
        await self._db.commit()
        return person_id

    async def store_event(
        self,
        title: str,
        description: str | None = None,
        event_date: str | None = None,
        recurrence: str | None = None,
    ) -> str:
        """Store an event. Returns the event ID."""
        event_id = str(uuid.uuid4())
        now = datetime.now().isoformat()
        await self._db.execute(
            "INSERT INTO events (id, title, description, event_date, recurrence, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (event_id, title, description, event_date, recurrence, now, now),
        )
        await self._db.commit()
        return event_id

    async def store_preference(self, key: str, value: str, category: str = "general") -> str:
        """Store or update a user preference. Returns the preference ID."""
        pref_id = str(uuid.uuid4())
        now = datetime.now().isoformat()
        await self._db.execute(
            "INSERT INTO preferences (id, key, value, category, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value=?, updated_at=?",
            (pref_id, key, value, category, now, now, value, now),
        )
        await self._db.commit()
        return pref_id

    async def store_conversation_message(
        self, session_id: str, role: str, content: str
    ) -> str:
        """Persist a conversation message to the database."""
        msg_id = str(uuid.uuid4())
        now = datetime.now().isoformat()
        await self._db.execute(
            "INSERT INTO conversations (id, session_id, role, content, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (msg_id, session_id, role, content, now),
        )
        await self._db.commit()
        return msg_id

    # ── Retrieval Operations ─────────────────────

    async def get_facts(self, category: str | None = None, limit: int = 50) -> list[Memory]:
        """Retrieve stored facts, optionally filtered by category."""
        if category:
            cursor = await self._db.execute(
                "SELECT * FROM facts WHERE category = ? ORDER BY importance DESC, created_at DESC LIMIT ?",
                (category, limit),
            )
        else:
            cursor = await self._db.execute(
                "SELECT * FROM facts ORDER BY importance DESC, created_at DESC LIMIT ?",
                (limit,),
            )
        rows = await cursor.fetchall()
        return [
            Memory(
                id=row["id"],
                content=row["content"],
                memory_type=MemoryType.FACT,
                metadata={"category": row["category"], "source": row["source"]},
                importance=row["importance"],
                created_at=datetime.fromisoformat(row["created_at"]),
            )
            for row in rows
        ]

    async def get_goals(self, status: str = "active") -> list[Memory]:
        """Retrieve user goals filtered by status."""
        cursor = await self._db.execute(
            "SELECT * FROM goals WHERE status = ? ORDER BY priority DESC",
            (status,),
        )
        rows = await cursor.fetchall()
        return [
            Memory(
                id=row["id"],
                content=row["content"],
                memory_type=MemoryType.GOAL,
                metadata={"status": row["status"], "deadline": row["deadline"]},
                importance=row["priority"],
                created_at=datetime.fromisoformat(row["created_at"]),
            )
            for row in rows
        ]

    async def get_people(self) -> list[Memory]:
        """Retrieve known people."""
        cursor = await self._db.execute(
            "SELECT * FROM people ORDER BY created_at DESC"
        )
        rows = await cursor.fetchall()
        return [
            Memory(
                id=row["id"],
                content=f"{row['name']} ({row['relationship']}): {row['details'] or 'No details'}",
                memory_type=MemoryType.PERSON,
                metadata={"name": row["name"], "relationship": row["relationship"]},
                created_at=datetime.fromisoformat(row["created_at"]),
            )
            for row in rows
        ]

    async def get_recent_conversations(
        self, session_id: str | None = None, limit: int = 20
    ) -> list[Memory]:
        """Retrieve recent conversation messages."""
        if session_id:
            cursor = await self._db.execute(
                "SELECT * FROM conversations WHERE session_id = ? ORDER BY created_at DESC LIMIT ?",
                (session_id, limit),
            )
        else:
            cursor = await self._db.execute(
                "SELECT * FROM conversations ORDER BY created_at DESC LIMIT ?",
                (limit,),
            )
        rows = await cursor.fetchall()
        return [
            Memory(
                id=row["id"],
                content=row["content"],
                memory_type=MemoryType.CONVERSATION,
                metadata={"role": row["role"], "session_id": row["session_id"]},
                created_at=datetime.fromisoformat(row["created_at"]),
            )
            for row in rows
        ]

    # ── Delete Operations ────────────────────────

    async def delete_fact(self, fact_id: str) -> bool:
        """Delete a fact by ID. Returns True if deleted."""
        cursor = await self._db.execute("DELETE FROM facts WHERE id = ?", (fact_id,))
        await self._db.commit()
        return cursor.rowcount > 0

    async def delete_goal(self, goal_id: str) -> bool:
        """Delete a goal by ID."""
        cursor = await self._db.execute("DELETE FROM goals WHERE id = ?", (goal_id,))
        await self._db.commit()
        return cursor.rowcount > 0

    # ── Summary ──────────────────────────────────

    async def get_user_summary(self) -> str:
        """Build a summary string of everything Reva knows about the user."""
        parts = []

        # Facts
        facts = await self.get_facts(limit=10)
        if facts:
            parts.append("Known facts:")
            for f in facts:
                parts.append(f"  - {f.content}")

        # Goals
        goals = await self.get_goals()
        if goals:
            parts.append("Active goals:")
            for g in goals:
                parts.append(f"  - {g.content}")

        # People
        people = await self.get_people()
        if people:
            parts.append("Known people:")
            for p in people:
                parts.append(f"  - {p.content}")

        return "\n".join(parts) if parts else "No long-term memories stored yet."
