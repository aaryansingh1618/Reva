"""SQLite table definitions for System 11: Health System."""

HEALTH_TABLES = {
    "health_logs": """
        CREATE TABLE IF NOT EXISTS health_logs (
            id           TEXT PRIMARY KEY,
            metric_type  TEXT NOT NULL,
            value        REAL NOT NULL,
            unit         TEXT NOT NULL,
            notes        TEXT DEFAULT '',
            logged_at    TEXT NOT NULL
        )
    """,
    "health_goals": """
        CREATE TABLE IF NOT EXISTS health_goals (
            id            TEXT PRIMARY KEY,
            metric_type   TEXT NOT NULL,
            target_value  REAL NOT NULL,
            unit          TEXT NOT NULL,
            period        TEXT NOT NULL DEFAULT 'daily',
            is_active     INTEGER DEFAULT 1,
            created_at    TEXT NOT NULL
        )
    """,
}

HEALTH_INDEXES = [
    "CREATE INDEX IF NOT EXISTS idx_health_logs_type ON health_logs(metric_type)",
    "CREATE INDEX IF NOT EXISTS idx_health_logs_date ON health_logs(logged_at)",
    "CREATE INDEX IF NOT EXISTS idx_health_goals_type ON health_goals(metric_type)",
    "CREATE INDEX IF NOT EXISTS idx_health_goals_active ON health_goals(is_active)",
]
