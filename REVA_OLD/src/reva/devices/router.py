"""Device Manager REST API and WebSocket endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect

from reva.devices.schemas import (
    Device,
    HeartbeatRequest,
    RegisterDeviceRequest,
    SyncStatePayload,
)
from reva.devices.service import DeviceService

router = APIRouter()

_device_service: DeviceService | None = None


async def get_device_service() -> DeviceService:
    global _device_service
    if _device_service is None:
        _device_service = DeviceService()
        await _device_service.initialize()
    return _device_service


@router.post("/register", response_model=Device)
async def register_device(
    request: RegisterDeviceRequest,
    devices: DeviceService = Depends(get_device_service),
):
    """Register a new device in Reva's ecosystem."""
    return await devices.register_device(request)


@router.post("/heartbeat", response_model=Device)
async def device_heartbeat(
    request: HeartbeatRequest,
    devices: DeviceService = Depends(get_device_service),
):
    """Receive telemetry heartbeat from a connected device."""
    updated = await devices.heartbeat(request)
    if not updated:
        raise HTTPException(status_code=404, detail="Device not found")
    return updated


@router.get("/", response_model=list[Device])
async def list_devices(
    devices: DeviceService = Depends(get_device_service),
):
    """List all registered devices and telemetry status."""
    return await devices.list_devices()


@router.get("/{device_id}", response_model=Device)
async def get_device(
    device_id: str,
    devices: DeviceService = Depends(get_device_service),
):
    """Get details for a specific device."""
    dev = await devices.get_device(device_id)
    if not dev:
        raise HTTPException(status_code=404, detail="Device not found")
    return dev


@router.post("/sync")
async def sync_state(
    request: SyncStatePayload,
    devices: DeviceService = Depends(get_device_service),
):
    """Sync state payload across devices."""
    return devices.sync_state_payload(request)


@router.get("/sync/{state_type}")
async def get_synced_state(
    state_type: str = "active_context",
    devices: DeviceService = Depends(get_device_service),
):
    """Fetch latest synced state payload for a given state type."""
    return devices.get_synced_state(state_type)


@router.websocket("/stream")
async def sync_websocket_stream(websocket: WebSocket):
    """WebSocket connection for real-time cross-device sync stream."""
    await websocket.accept()
    try:
        while True:
            data = await websocket.receive_json()
            # Echo back synced acknowledgment frame
            await websocket.send_json({
                "status": "received",
                "echo": data,
            })
    except WebSocketDisconnect:
        pass
