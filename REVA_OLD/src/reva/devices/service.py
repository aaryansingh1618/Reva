"""Device Service — manages connected devices, telemetry, and cross-device state sync."""

from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime
from typing import Any

import aiosqlite

from reva.config import settings
from reva.devices.models import DEVICE_INDEXES, DEVICE_TABLES
from reva.devices.schemas import (
    ConnectionStatus,
    Device,
    DeviceType,
    HeartbeatRequest,
    RegisterDeviceRequest,
    SyncStatePayload,
)

logger = logging.getLogger(__name__)


class DeviceService:
    """
    System 8: Device Manager
    - Device registration & inventory management.
    - Telemetry heartbeats (battery, network status, timestamp updates).
    - Cross-device state synchronization payload cache.
    """

    def __init__(self, db_path: str | None = None) -> None:
        self._db_path = db_path or settings.sqlite_path
        self._db: aiosqlite.Connection | None = None
        self._state_cache: dict[str, Any] = {}

    async def initialize(self) -> None:
        """Initialize SQLite database and create tables."""
        from pathlib import Path
        Path(self._db_path).parent.mkdir(parents=True, exist_ok=True)
        self._db = await aiosqlite.connect(self._db_path)
        self._db.row_factory = aiosqlite.Row

        for sql in DEVICE_TABLES.values():
            await self._db.execute(sql)
        for sql in DEVICE_INDEXES:
            await self._db.execute(sql)

        await self._db.commit()
        logger.info("Device Manager SQLite database initialized")

    async def close(self) -> None:
        """Close DB connection."""
        if self._db:
            await self._db.close()
            self._db = None

    async def register_device(self, req: RegisterDeviceRequest) -> Device:
        """Register a new device into Reva's device inventory."""
        if not self._db:
            await self.initialize()

        dev_id = str(uuid.uuid4())
        now_str = datetime.now().isoformat()

        await self._db.execute(
            "INSERT INTO devices (id, name, device_type, os_name, battery_level, is_charging, connection_status, ip_address, last_seen, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, 100.0, 0, 'online', ?, ?, ?, ?)",
            (dev_id, req.name, req.device_type.value, req.os_name, req.ip_address, now_str, now_str, now_str),
        )
        await self._db.commit()

        return Device(
            id=dev_id,
            name=req.name,
            device_type=req.device_type,
            os_name=req.os_name,
            battery_level=100.0,
            is_charging=False,
            connection_status=ConnectionStatus.ONLINE,
            ip_address=req.ip_address,
            last_seen=datetime.fromisoformat(now_str),
            created_at=datetime.fromisoformat(now_str),
            updated_at=datetime.fromisoformat(now_str),
        )

    async def heartbeat(self, req: HeartbeatRequest) -> Device | None:
        """Update device telemetry, battery level, and last_seen timestamp."""
        if not self._db:
            await self.initialize()

        now_str = datetime.now().isoformat()
        is_charging_int = 1 if req.is_charging else 0

        cursor = await self._db.execute(
            "UPDATE devices SET battery_level = ?, is_charging = ?, connection_status = ?, last_seen = ?, updated_at = ? WHERE id = ?",
            (req.battery_level, is_charging_int, req.connection_status.value, now_str, now_str, req.device_id),
        )

        if cursor.rowcount == 0:
            return None

        # Log extra telemetry metrics if provided
        for k, v in req.telemetry.items():
            t_id = str(uuid.uuid4())
            await self._db.execute(
                "INSERT INTO device_telemetry (id, device_id, metric_key, metric_val, recorded_at) VALUES (?, ?, ?, ?, ?)",
                (t_id, req.device_id, str(k), str(v), now_str),
            )

        await self._db.commit()
        return await self.get_device(req.device_id)

    async def get_device(self, device_id: str) -> Device | None:
        """Retrieve details for a specific device."""
        if not self._db:
            await self.initialize()

        cursor = await self._db.execute("SELECT * FROM devices WHERE id = ?", (device_id,))
        row = await cursor.fetchone()
        if not row:
            return None

        return Device(
            id=row["id"],
            name=row["name"],
            device_type=DeviceType(row["device_type"]),
            os_name=row["os_name"],
            battery_level=row["battery_level"],
            is_charging=bool(row["is_charging"]),
            connection_status=ConnectionStatus(row["connection_status"]),
            ip_address=row["ip_address"],
            last_seen=datetime.fromisoformat(row["last_seen"]),
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
        )

    async def list_devices(self) -> list[Device]:
        """List all registered devices in ecosystem."""
        if not self._db:
            await self.initialize()

        cursor = await self._db.execute("SELECT * FROM devices ORDER BY last_seen DESC")
        rows = await cursor.fetchall()

        return [
            Device(
                id=r["id"],
                name=r["name"],
                device_type=DeviceType(r["device_type"]),
                os_name=r["os_name"],
                battery_level=r["battery_level"],
                is_charging=bool(r["is_charging"]),
                connection_status=ConnectionStatus(r["connection_status"]),
                ip_address=r["ip_address"],
                last_seen=datetime.fromisoformat(r["last_seen"]),
                created_at=datetime.fromisoformat(r["created_at"]),
                updated_at=datetime.fromisoformat(r["updated_at"]),
            )
            for r in rows
        ]

    def sync_state_payload(self, sync_req: SyncStatePayload) -> dict[str, Any]:
        """Cache state payload for cross-device synchronization."""
        self._state_cache[sync_req.state_type] = {
            "device_id": sync_req.device_id,
            "payload": sync_req.payload,
            "timestamp": sync_req.timestamp.isoformat(),
        }
        return {
            "status": "synced",
            "state_type": sync_req.state_type,
            "device_id": sync_req.device_id,
        }

    def get_synced_state(self, state_type: str = "active_context") -> dict[str, Any]:
        """Get latest synced state payload for a given state category."""
        return self._state_cache.get(state_type, {"status": "no_state", "payload": {}})
