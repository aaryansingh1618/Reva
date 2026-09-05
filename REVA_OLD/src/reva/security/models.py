"""SQLite table definitions for System 12: Security Layer."""

SECURITY_TABLES = {
    "permissions": """
        CREATE TABLE IF NOT EXISTS permissions (
            id                TEXT PRIMARY KEY,
            action_category   TEXT NOT NULL UNIQUE,
            is_allowed        INTEGER NOT NULL DEFAULT 1,
            granted_at        TEXT NOT NULL,
            expires_at        TEXT
        )
    """,
    "audit_logs": """
        CREATE TABLE IF NOT EXISTS audit_logs (
            id         TEXT PRIMARY KEY,
            action     TEXT NOT NULL,
            category   TEXT NOT NULL,
            details    TEXT DEFAULT '',
            result     TEXT NOT NULL DEFAULT 'allowed',
            timestamp  TEXT NOT NULL
        )
    """,
}

SECURITY_INDEXES = [
    "CREATE INDEX IF NOT EXISTS idx_permissions_category ON permissions(action_category)",
    "CREATE INDEX IF NOT EXISTS idx_audit_action ON audit_logs(action)",
    "CREATE INDEX IF NOT EXISTS idx_audit_category ON audit_logs(category)",
    "CREATE INDEX IF NOT EXISTS idx_audit_timestamp ON audit_logs(timestamp)",
]
