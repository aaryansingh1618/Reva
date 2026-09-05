"""Pydantic schemas for System 8: Device Manager."""

from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field


class DeviceType(str, Enum):
    """Categories of connected devices."""

    PC = "pc"
    PHONE = "phone"
    WATCH = "watch"
    GLASSES = "glasses"
    SENSOR = "sensor"


class ConnectionStatus(str, Enum):
    """Device connection status."""

    ONLINE = "online"
    OFFLINE = "offline"
    BUSY = "busy"


class Device(BaseModel):
    """Model representing a registered device in Reva's ecosystem."""

    id: str
    name: str
    device_type: DeviceType = DeviceType.PC
    os_name: str = "unknown"
    battery_level: float = Field(default=100.0, ge=0.0, le=100.0)
    is_charging: bool = False
    connection_status: ConnectionStatus = ConnectionStatus.ONLINE
    ip_address: str | None = None
    last_seen: datetime = Field(default_factory=datetime.now)
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)


class RegisterDeviceRequest(BaseModel):
    """Request to register a new device."""

    name: str
    device_type: DeviceType = DeviceType.PC
    os_name: str = "unknown"
    ip_address: str | None = None


class HeartbeatRequest(BaseModel):
    """Telemetry heartbeat sent by connected devices."""

    device_id: str
    battery_level: float = 100.0
    is_charging: bool = False
    connection_status: ConnectionStatus = ConnectionStatus.ONLINE
    telemetry: dict = Field(default_factory=dict)


class SyncStatePayload(BaseModel):
    """Cross-device state synchronization payload."""

    device_id: str
    state_type: str = "active_context"
    payload: dict = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=datetime.now)
