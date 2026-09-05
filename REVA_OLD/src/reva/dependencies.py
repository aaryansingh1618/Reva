"""FastAPI dependency injection — provides singleton engine instances to route handlers."""

from __future__ import annotations

from functools import lru_cache

from reva.brain.service import BrainService
from reva.memory.service import MemoryService
from reva.personality.service import PersonalityService
from reva.voice.service import VoiceService


@lru_cache(maxsize=1)
def get_memory_service() -> MemoryService:
    """Return the singleton MemoryService instance."""
    return MemoryService()


@lru_cache(maxsize=1)
def get_personality_service() -> PersonalityService:
    """Return the singleton PersonalityService instance."""
    return PersonalityService()


@lru_cache(maxsize=1)
def get_brain_service() -> BrainService:
    """Return the singleton BrainService instance."""
    return BrainService(
        memory_service=get_memory_service(),
        personality_service=get_personality_service(),
    )


@lru_cache(maxsize=1)
def get_voice_service() -> VoiceService:
    """Return the singleton VoiceService instance."""
    return VoiceService(brain_service=get_brain_service())
