"""Tests for the Personality Engine."""

from __future__ import annotations

import pytest

from reva.personality.schemas import PersonalityMode
from reva.personality.service import PersonalityService


class TestPersonalityService:
    def test_default_mode(self):
        service = PersonalityService()
        assert service.current_mode == "friend"

    def test_switch_mode(self):
        service = PersonalityService()
        result = service.switch_mode("teacher")

        assert result["previous_mode"] == "friend"
        assert result["current_mode"] == "teacher"
        assert service.current_mode == "teacher"

    def test_switch_mode_with_enum(self):
        service = PersonalityService()
        result = service.switch_mode(PersonalityMode.PROGRAMMER)

        assert result["current_mode"] == "programmer"

    def test_switch_to_invalid_mode(self):
        service = PersonalityService()
        with pytest.raises(ValueError, match="Unknown mode"):
            service.switch_mode("wizard")

    def test_list_modes(self):
        service = PersonalityService()
        modes = service.list_modes()

        assert len(modes) == 7
        names = [m.name for m in modes]
        assert "friend" in names
        assert "teacher" in names
        assert "programmer" in names
        assert "coach" in names
        assert "researcher" in names
        assert "business_advisor" in names
        assert "professional" in names

    def test_active_mode_marked(self):
        service = PersonalityService()
        modes = service.list_modes()

        active = [m for m in modes if m.is_active]
        assert len(active) == 1
        assert active[0].name == "friend"

    def test_get_mode_info(self):
        service = PersonalityService()
        info = service.get_mode_info("coach")

        assert info.name == "coach"
        assert info.display_name == "Coach"
        assert info.emoji == "💪"
        assert "Motivating" in info.description

    def test_mode_info_unknown(self):
        service = PersonalityService()
        with pytest.raises(ValueError):
            service.get_mode_info("nonexistent")

    def test_switch_preserves_modes(self):
        """Switching modes should not affect the available modes list."""
        service = PersonalityService()
        service.switch_mode("researcher")
        service.switch_mode("coach")
        service.switch_mode("friend")

        modes = service.list_modes()
        assert len(modes) == 7


class TestPromptBuilding:
    def test_build_system_prompt(self):
        from reva.brain.prompts import build_system_prompt

        prompt = build_system_prompt(mode="friend")
        assert "Reva" in prompt
        assert "Friend" in prompt or "friend" in prompt.lower()
        assert "Warm" in prompt or "casual" in prompt

    def test_prompt_with_memory_context(self):
        from reva.brain.prompts import build_system_prompt

        prompt = build_system_prompt(
            mode="teacher",
            memory_context="User is learning Python. Started coding 2 months ago.",
        )
        assert "Python" in prompt
        assert "Patient" in prompt or "educational" in prompt.lower()

    def test_all_modes_have_prompts(self):
        from reva.brain.prompts import MODE_PROMPTS

        expected_modes = [
            "friend", "teacher", "researcher", "coach",
            "programmer", "business_advisor", "professional",
        ]
        for mode in expected_modes:
            assert mode in MODE_PROMPTS, f"Missing prompt for mode: {mode}"
