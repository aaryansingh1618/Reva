"""SQLite table definitions for System 8: Device Manager."""

DEVICE_TABLES = {
    "devices": """
        CREATE TABLE IF NOT EXISTS devices (
            id                 TEXT PRIMARY KEY,
            name               TEXT NOT NULL,
            device_type        TEXT NOT NULL DEFAULT 'pc',
            os_name            TEXT DEFAULT 'unknown',
            battery_level      REAL DEFAULT 100.0,
            is_charging        INTEGER DEFAULT 0,
            connection_status  TEXT NOT NULL DEFAULT 'online',
            ip_address         TEXT,
            last_seen          TEXT NOT NULL,
            created_at         TEXT NOT NULL,
            updated_at         TEXT NOT NULL
        )
    """,
    "device_telemetry": """
        CREATE TABLE IF NOT EXISTS device_telemetry (
            id          TEXT PRIMARY KEY,
            device_id   TEXT NOT NULL,
            metric_key  TEXT NOT NULL,
            metric_val  TEXT NOT NULL,
            recorded_at TEXT NOT NULL,
            FOREIGN KEY (device_id) REFERENCES devices(id) ON DELETE CASCADE
        )
    """,
}

DEVICE_INDEXES = [
    "CREATE INDEX IF NOT EXISTS idx_devices_status ON devices(connection_status)",
    "CREATE INDEX IF NOT EXISTS idx_devices_type ON devices(device_type)",
    "CREATE INDEX IF NOT EXISTS idx_telemetry_device ON device_telemetry(device_id)",
]
