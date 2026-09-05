"""SQLite table definitions for Task Planner."""

PLANNER_TABLES = {
    "plans": """
        CREATE TABLE IF NOT EXISTS plans (
            id          TEXT PRIMARY KEY,
            goal        TEXT NOT NULL,
            timeframe   TEXT NOT NULL DEFAULT 'flexible',
            status      TEXT NOT NULL DEFAULT 'active',
            progress    REAL NOT NULL DEFAULT 0.0,
            created_at  TEXT NOT NULL,
            updated_at  TEXT NOT NULL
        )
    """,
    "plan_steps": """
        CREATE TABLE IF NOT EXISTS plan_steps (
            id          TEXT PRIMARY KEY,
            plan_id     TEXT NOT NULL,
            title       TEXT NOT NULL,
            description TEXT,
            category    TEXT DEFAULT 'general',
            status      TEXT NOT NULL DEFAULT 'pending',
            order_index INTEGER NOT NULL DEFAULT 0,
            due_date    TEXT,
            created_at  TEXT NOT NULL,
            updated_at  TEXT NOT NULL,
            FOREIGN KEY (plan_id) REFERENCES plans(id) ON DELETE CASCADE
        )
    """,
}

PLANNER_INDEXES = [
    "CREATE INDEX IF NOT EXISTS idx_plans_status ON plans(status)",
    "CREATE INDEX IF NOT EXISTS idx_plan_steps_plan ON plan_steps(plan_id)",
    "CREATE INDEX IF NOT EXISTS idx_plan_steps_status ON plan_steps(status)",
]
