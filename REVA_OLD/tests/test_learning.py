"""Tests for System 10: Learning Engine."""

from __future__ import annotations

import pytest
import pytest_asyncio

from reva.learning.schemas import (
    InteractionType,
    LogInteractionRequest,
    PatternType,
    PreferenceCategory,
    PreferenceSource,
    SetPreferenceRequest,
)
from reva.learning.service import LearningService


@pytest_asyncio.fixture
async def learning_service(tmp_path):
    """Create a LearningService with temporary storage."""
    svc = LearningService(db_path=str(tmp_path / "test_learning.db"))
    await svc.initialize()
    yield svc
    await svc.close()


class TestInteractionLogging:
    """Tests for interaction logging."""

    async def test_log_interaction(self, learning_service):
        req = LogInteractionRequest(
            interaction_type=InteractionType.CHAT,
            content_summary="Asked about Python decorators",
            metadata={"topic": "python"},
        )
        log = await learning_service.log_interaction(req)

        assert log.id is not None
        assert log.interaction_type == InteractionType.CHAT
        assert log.content_summary == "Asked about Python decorators"
        assert "python" in log.metadata_json

    async def test_log_multiple_interactions(self, learning_service):
        for i in range(5):
            await learning_service.log_interaction(
                LogInteractionRequest(
                    interaction_type=InteractionType.CHAT,
                    content_summary=f"Chat message {i}",
                )
            )

        # Verify via insights — should show engagement count
        insights = await learning_service.get_insights()
        engagement = [i for i in insights if i.category == "engagement"]
        assert len(engagement) == 1
        assert "5" in engagement[0].insight


class TestPreferences:
    """Tests for user preference management."""

    async def test_set_and_get_preference(self, learning_service):
        req = SetPreferenceRequest(
            category=PreferenceCategory.CODING,
            key="language",
            value="Python",
            source=PreferenceSource.EXPLICIT,
        )
        pref = await learning_service.set_preference(req)

        assert pref.key == "language"
        assert pref.value == "Python"
        assert pref.category == PreferenceCategory.CODING

        # Retrieve
        prefs = await learning_service.get_preferences(PreferenceCategory.CODING)
        assert len(prefs) == 1
        assert prefs[0].value == "Python"

    async def test_update_existing_preference(self, learning_service):
        req = SetPreferenceRequest(
            category=PreferenceCategory.CODING,
            key="editor",
            value="VS Code",
        )
        await learning_service.set_preference(req)

        # Update same key
        req2 = SetPreferenceRequest(
            category=PreferenceCategory.CODING,
            key="editor",
            value="Cursor",
        )
        updated = await learning_service.set_preference(req2)
        assert updated.value == "Cursor"

        # Should have only 1 preference for this key
        prefs = await learning_service.get_preferences(PreferenceCategory.CODING)
        assert len(prefs) == 1

    async def test_filter_preferences_by_category(self, learning_service):
        await learning_service.set_preference(SetPreferenceRequest(
            category=PreferenceCategory.CODING, key="lang", value="Python",
        ))
        await learning_service.set_preference(SetPreferenceRequest(
            category=PreferenceCategory.COMMUNICATION, key="style", value="casual",
        ))

        coding_prefs = await learning_service.get_preferences(PreferenceCategory.CODING)
        assert len(coding_prefs) == 1
        assert coding_prefs[0].key == "lang"

        all_prefs = await learning_service.get_preferences()
        assert len(all_prefs) == 2


class TestPatternDetection:
    """Tests for behavioral pattern detection."""

    async def test_detect_habit_patterns(self, learning_service):
        # Log enough interactions to trigger pattern detection
        for _ in range(5):
            await learning_service.log_interaction(
                LogInteractionRequest(
                    interaction_type=InteractionType.CHAT,
                    content_summary="general chat",
                )
            )
        for _ in range(3):
            await learning_service.log_interaction(
                LogInteractionRequest(
                    interaction_type=InteractionType.COMMAND,
                    content_summary="ran a command",
                )
            )

        patterns = await learning_service.detect_patterns()
        habit_patterns = [p for p in patterns if p.pattern_type == PatternType.HABIT]
        assert len(habit_patterns) >= 2  # chat and command patterns

    async def test_get_patterns_filtered(self, learning_service):
        for _ in range(3):
            await learning_service.log_interaction(
                LogInteractionRequest(
                    interaction_type=InteractionType.CHAT,
                    content_summary="talking about python programming code",
                )
            )

        await learning_service.detect_patterns()

        habits = await learning_service.get_patterns(PatternType.HABIT)
        assert all(p.pattern_type == PatternType.HABIT for p in habits)


class TestInsights:
    """Tests for insight generation."""

    async def test_empty_insights(self, learning_service):
        insights = await learning_service.get_insights()
        # With no data, should be empty or have zero counts
        assert isinstance(insights, list)

    async def test_insights_with_data(self, learning_service):
        # Log interactions
        for _ in range(3):
            await learning_service.log_interaction(
                LogInteractionRequest(
                    interaction_type=InteractionType.CHAT,
                    content_summary="test chat",
                )
            )

        # Set preferences
        await learning_service.set_preference(SetPreferenceRequest(
            category=PreferenceCategory.GENERAL, key="name", value="Aaryan",
        ))

        insights = await learning_service.get_insights()
        assert len(insights) >= 2  # engagement + preferences at minimum

        categories = [i.category for i in insights]
        assert "engagement" in categories
        assert "preferences" in categories
