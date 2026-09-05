"""SQLite table definitions for long-term structured memory."""

# These are raw SQL statements — no ORM overhead for Phase 1.
# We use a simple migration pattern: each table is created if not exists.

TABLES = {
    "facts": """
        CREATE TABLE IF NOT EXISTS facts (
            id          TEXT PRIMARY KEY,
            content     TEXT NOT NULL,
            category    TEXT NOT NULL DEFAULT 'general',
            importance  REAL NOT NULL DEFAULT 0.5,
            source      TEXT DEFAULT 'conversation',
            created_at  TEXT NOT NULL,
            updated_at  TEXT NOT NULL
        )
    """,
    "goals": """
        CREATE TABLE IF NOT EXISTS goals (
            id          TEXT PRIMARY KEY,
            content     TEXT NOT NULL,
            status      TEXT NOT NULL DEFAULT 'active',
            priority    REAL NOT NULL DEFAULT 0.5,
            deadline    TEXT,
            steps       TEXT,
            created_at  TEXT NOT NULL,
            updated_at  TEXT NOT NULL
        )
    """,
    "preferences": """
        CREATE TABLE IF NOT EXISTS preferences (
            id          TEXT PRIMARY KEY,
            key         TEXT NOT NULL UNIQUE,
            value       TEXT NOT NULL,
            category    TEXT NOT NULL DEFAULT 'general',
            created_at  TEXT NOT NULL,
            updated_at  TEXT NOT NULL
        )
    """,
    "people": """
        CREATE TABLE IF NOT EXISTS people (
            id          TEXT PRIMARY KEY,
            name        TEXT NOT NULL,
            relationship TEXT DEFAULT 'unknown',
            details     TEXT,
            created_at  TEXT NOT NULL,
            updated_at  TEXT NOT NULL
        )
    """,
    "events": """
        CREATE TABLE IF NOT EXISTS events (
            id          TEXT PRIMARY KEY,
            title       TEXT NOT NULL,
            description TEXT,
            event_date  TEXT,
            recurrence  TEXT,
            created_at  TEXT NOT NULL,
            updated_at  TEXT NOT NULL
        )
    """,
    "conversations": """
        CREATE TABLE IF NOT EXISTS conversations (
            id          TEXT PRIMARY KEY,
            session_id  TEXT NOT NULL,
            role        TEXT NOT NULL,
            content     TEXT NOT NULL,
            created_at  TEXT NOT NULL
        )
    """,
}

INDEXES = [
    "CREATE INDEX IF NOT EXISTS idx_facts_category ON facts(category)",
    "CREATE INDEX IF NOT EXISTS idx_goals_status ON goals(status)",
    "CREATE INDEX IF NOT EXISTS idx_conversations_session ON conversations(session_id)",
    "CREATE INDEX IF NOT EXISTS idx_events_date ON events(event_date)",
]
