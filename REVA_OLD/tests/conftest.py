"""Shared test fixtures for Reva tests."""

from __future__ import annotations

import os
import tempfile

import pytest
import pytest_asyncio


@pytest.fixture(autouse=True)
def temp_data_dirs(tmp_path):
    """Set environment variables to use temporary directories for all tests."""
    os.environ["REVA_SQLITE_PATH"] = str(tmp_path / "test.db")
    os.environ["REVA_CHROMA_PATH"] = str(tmp_path / "chroma")
    os.environ["REVA_DATA_DIR"] = str(tmp_path / "data")
    os.environ["REVA_VOICE_MODELS_DIR"] = str(tmp_path / "voice_models")
    os.environ["REVA_LOG_DIR"] = str(tmp_path / "logs")
    os.environ["REVA_DEBUG"] = "true"
    yield
    # Clean up env vars
    for key in [
        "REVA_SQLITE_PATH", "REVA_CHROMA_PATH", "REVA_DATA_DIR",
        "REVA_VOICE_MODELS_DIR", "REVA_LOG_DIR",
    ]:
        os.environ.pop(key, None)


@pytest_asyncio.fixture
async def memory_service(tmp_path):
    """Create a MemoryService with temporary storage."""
    from reva.memory.service import MemoryService

    # Override paths for testing
    service = MemoryService()
    service.long_term._db_path = str(tmp_path / "test.db")
    service.semantic._persist_path = str(tmp_path / "chroma")

    await service.initialize()
    yield service
    await service.close()


@pytest.fixture
def personality_service():
    """Create a PersonalityService for testing."""
    from reva.personality.service import PersonalityService

    return PersonalityService()
