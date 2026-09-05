"""Personality Service — manages Reva's communication modes."""

from __future__ import annotations

import logging

from reva.personality.modes import MODE_DEFINITIONS
from reva.personality.schemas import ModeInfo, PersonalityMode

logger = logging.getLogger(__name__)


class PersonalityService:
    """
    Manages Reva's personality modes.

    Each mode changes the system prompt and communication style
    while keeping core identity consistent. The Brain queries
    this service to get the active mode before each response.
    """

    def __init__(self, default_mode: str = "friend") -> None:
        self._current_mode = default_mode
        self._modes = MODE_DEFINITIONS

    @property
    def current_mode(self) -> str:
        """Get the active personality mode name."""
        return self._current_mode

    def switch_mode(self, mode: str | PersonalityMode) -> dict:
        """
        Switch to a different personality mode.

        Returns a dict with previous/current mode and a transition message.
        """
        mode_str = mode.value if isinstance(mode, PersonalityMode) else mode

        if mode_str not in self._modes:
            raise ValueError(
                f"Unknown mode: {mode_str}. "
                f"Available: {', '.join(self._modes.keys())}"
            )

        previous = self._current_mode
        self._current_mode = mode_str

        mode_info = self._modes[mode_str]
        message = (
            f"Switched from {self._modes[previous].display_name} "
            f"to {mode_info.display_name} {mode_info.emoji} mode."
        )

        logger.info(message)

        return {
            "previous_mode": previous,
            "current_mode": mode_str,
            "message": message,
        }

    def get_mode_info(self, mode: str | None = None) -> ModeInfo:
        """Get detailed info about a mode (defaults to current)."""
        mode = mode or self._current_mode
        info = self._modes.get(mode)
        if not info:
            raise ValueError(f"Unknown mode: {mode}")
        # Mark active
        info.is_active = mode == self._current_mode
        return info

    def list_modes(self) -> list[ModeInfo]:
        """List all available personality modes."""
        modes = []
        for name, info in self._modes.items():
            info.is_active = name == self._current_mode
            modes.append(info)
        return modes
