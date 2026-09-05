"""Tests for Smart Glasses / Wearable Gateway."""

from __future__ import annotations

import base64
import pytest
import pytest_asyncio

from reva.glasses.schemas import GlassesFrame, GlassesResponse
from reva.glasses.service import GlassesService


@pytest_asyncio.fixture
async def glasses_service():
    """Create GlassesService instance for testing."""
    return GlassesService()


class TestGlassesGateway:
    """Test smart glasses frame processing."""

    async def test_process_text_only_frame(self, glasses_service):
        frame = GlassesFrame(
            prompt="What is the weather?",
            device_id="test_glasses",
        )
        res = await glasses_service.process_frame(frame)
        assert isinstance(res, GlassesResponse)
        assert res.overlay is not None
        assert res.overlay.title == "Reva Vision AI"

    async def test_session_info_tracking(self, glasses_service):
        info_before = glasses_service.get_session_info()
        assert info_before.frames_processed == 0

        frame = GlassesFrame(prompt="Hello glasses")
        await glasses_service.process_frame(frame)

        info_after = glasses_service.get_session_info()
        assert info_after.frames_processed == 1
        assert info_after.last_frame_at is not None
