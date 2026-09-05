"""SQLite table definitions for System 10: Learning Engine."""

LEARNING_TABLES = {
    "user_patterns": """
        CREATE TABLE IF NOT EXISTS user_patterns (
            id             TEXT PRIMARY KEY,
            pattern_type   TEXT NOT NULL DEFAULT 'habit',
            pattern_key    TEXT NOT NULL,
            pattern_value  TEXT NOT NULL,
            confidence     REAL DEFAULT 0.5,
            occurrences    INTEGER DEFAULT 1,
            first_seen     TEXT NOT NULL,
            last_seen      TEXT NOT NULL
        )
    """,
    "user_preferences": """
        CREATE TABLE IF NOT EXISTS user_preferences (
            id          TEXT PRIMARY KEY,
            category    TEXT NOT NULL DEFAULT 'general',
            key         TEXT NOT NULL,
            value       TEXT NOT NULL,
            source      TEXT NOT NULL DEFAULT 'explicit',
            created_at  TEXT NOT NULL,
            updated_at  TEXT NOT NULL
        )
    """,
    "interaction_log": """
        CREATE TABLE IF NOT EXISTS interaction_log (
            id                TEXT PRIMARY KEY,
            interaction_type  TEXT NOT NULL DEFAULT 'chat',
            content_summary   TEXT NOT NULL,
            metadata_json     TEXT DEFAULT '{}',
            created_at        TEXT NOT NULL
        )
    """,
}

LEARNING_INDEXES = [
    "CREATE INDEX IF NOT EXISTS idx_patterns_type ON user_patterns(pattern_type)",
    "CREATE INDEX IF NOT EXISTS idx_patterns_key ON user_patterns(pattern_key)",
    "CREATE INDEX IF NOT EXISTS idx_preferences_category ON user_preferences(category)",
    "CREATE INDEX IF NOT EXISTS idx_preferences_key ON user_preferences(key)",
    "CREATE INDEX IF NOT EXISTS idx_interactions_type ON interaction_log(interaction_type)",
    "CREATE INDEX IF NOT EXISTS idx_interactions_created ON interaction_log(created_at)",
]
