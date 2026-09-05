"""Tests for System 8: Device Manager & Cross-Device Sync."""

from __future__ import annotations

import pytest
from pytest_asyncio import fixture as pytest_asyncio_fixture

from reva.devices.schemas import (
    ConnectionStatus,
    DeviceType,
    HeartbeatRequest,
    RegisterDeviceRequest,
    SyncStatePayload,
)
from reva.devices.service import DeviceService


@pytest_asyncio_fixture
async def device_service(tmp_path):
    db_path = str(tmp_path / "devices_test.db")
    service = DeviceService(db_path=db_path)
    await service.initialize()
    yield service
    await service.close()


class TestDeviceService:
    @pytest.mark.asyncio
    async def test_register_device(self, device_service):
        req = RegisterDeviceRequest(
            name="Aaryan's Workstation",
            device_type=DeviceType.PC,
            os_name="Windows 11",
            ip_address="192.168.1.10",
        )
        device = await device_service.register_device(req)

        assert device.id is not None
        assert device.name == "Aaryan's Workstation"
        assert device.device_type == DeviceType.PC
        assert device.connection_status == ConnectionStatus.ONLINE

    @pytest.mark.asyncio
    async def test_device_heartbeat(self, device_service):
        dev = await device_service.register_device(
            RegisterDeviceRequest(name="Reva Smart Glasses", device_type=DeviceType.GLASSES)
        )

        hb = HeartbeatRequest(
            device_id=dev.id,
            battery_level=85.0,
            is_charging=True,
            connection_status=ConnectionStatus.ONLINE,
            telemetry={"camera_state": "active"},
        )
        updated = await device_service.heartbeat(hb)

        assert updated is not None
        assert updated.battery_level == 85.0
        assert updated.is_charging is True

    @pytest.mark.asyncio
    async def test_list_devices(self, device_service):
        await device_service.register_device(RegisterDeviceRequest(name="Phone", device_type=DeviceType.PHONE))
        await device_service.register_device(RegisterDeviceRequest(name="Watch", device_type=DeviceType.WATCH))

        devs = await device_service.list_devices()
        assert len(devs) >= 2

    def test_sync_state_payload(self, device_service):
        payload = SyncStatePayload(
            device_id="dev-123",
            state_type="active_workout",
            payload={"workout": "boxing", "round": 3},
        )
        res = device_service.sync_state_payload(payload)

        assert res["status"] == "synced"
        synced = device_service.get_synced_state("active_workout")
        assert synced["payload"]["workout"] == "boxing"
