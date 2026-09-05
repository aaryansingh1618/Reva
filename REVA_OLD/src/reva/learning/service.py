"""Learning Service — learns user habits, preferences, and behavioral patterns."""

from __future__ import annotations

import json
import logging
import uuid
from collections import Counter
from datetime import datetime

import aiosqlite

from reva.config import settings
from reva.learning.models import LEARNING_INDEXES, LEARNING_TABLES
from reva.learning.schemas import (
    InteractionLog,
    InteractionType,
    LearningInsight,
    LogInteractionRequest,
    PatternType,
    PreferenceCategory,
    PreferenceSource,
    SetPreferenceRequest,
    UserPattern,
    UserPreference,
)

logger = logging.getLogger(__name__)


class LearningService:
    """
    System 10: Learning Engine

    - Logs every interaction (chat, command, tool use) for pattern analysis.
    - Detects recurring behavioral patterns (schedule, habits, topics).
    - Stores explicit and inferred user preferences.
    - Generates high-level insights about the user.
    """

    def __init__(self, db_path: str | None = None) -> None:
        self._db_path = db_path or settings.sqlite_path
        self._db: aiosqlite.Connection | None = None

    async def initialize(self) -> None:
        """Initialize SQLite database and create tables."""
        from pathlib import Path
        Path(self._db_path).parent.mkdir(parents=True, exist_ok=True)
        self._db = await aiosqlite.connect(self._db_path)
        self._db.row_factory = aiosqlite.Row

        for sql in LEARNING_TABLES.values():
            await self._db.execute(sql)
        for sql in LEARNING_INDEXES:
            await self._db.execute(sql)

        await self._db.commit()
        logger.info("Learning Engine SQLite database initialized")

    async def close(self) -> None:
        """Close DB connection."""
        if self._db:
            await self._db.close()
            self._db = None

    # ── Interaction Logging ──────────────────────────

    async def log_interaction(self, req: LogInteractionRequest) -> InteractionLog:
        """Record a user interaction for pattern analysis."""
        if not self._db:
            await self.initialize()

        log_id = str(uuid.uuid4())
        now_str = datetime.now().isoformat()

        await self._db.execute(
            "INSERT INTO interaction_log (id, interaction_type, content_summary, metadata_json, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (log_id, req.interaction_type.value, req.content_summary, json.dumps(req.metadata), now_str),
        )
        await self._db.commit()

        return InteractionLog(
            id=log_id,
            interaction_type=req.interaction_type,
            content_summary=req.content_summary,
            metadata_json=json.dumps(req.metadata),
            created_at=datetime.fromisoformat(now_str),
        )

    # ── Pattern Detection ────────────────────────────

    async def detect_patterns(self) -> list[UserPattern]:
        """Analyze interaction logs and detect recurring behavioral patterns."""
        if not self._db:
            await self.initialize()

        # Analyze interaction types frequency
        cursor = await self._db.execute(
            "SELECT interaction_type, COUNT(*) as cnt FROM interaction_log GROUP BY interaction_type ORDER BY cnt DESC"
        )
        type_rows = await cursor.fetchall()

        # Analyze content for recurring topics (word frequency in summaries)
        cursor = await self._db.execute(
            "SELECT content_summary FROM interaction_log ORDER BY created_at DESC LIMIT 100"
        )
        content_rows = await cursor.fetchall()

        words = Counter()
        for row in content_rows:
            summary = row["content_summary"].lower()
            for word in summary.split():
                clean = word.strip(".,!?;:'\"()[]{}").lower()
                if len(clean) > 3:  # Skip short words
                    words[clean] += 1

        patterns: list[UserPattern] = []
        now_str = datetime.now().isoformat()

        # Create patterns from interaction type frequencies
        for row in type_rows:
            count = row["cnt"]
            if count >= 2:  # Only track if at least 2 occurrences
                pattern_id = str(uuid.uuid4())
                confidence = min(count / 20.0, 1.0)  # Confidence scales with usage

                # Check if pattern already exists
                existing = await self._db.execute(
                    "SELECT id, occurrences FROM user_patterns WHERE pattern_key = ? AND pattern_type = ?",
                    (f"interaction_{row['interaction_type']}", PatternType.HABIT.value),
                )
                existing_row = await existing.fetchone()

                if existing_row:
                    await self._db.execute(
                        "UPDATE user_patterns SET occurrences = ?, confidence = ?, last_seen = ? WHERE id = ?",
                        (count, confidence, now_str, existing_row["id"]),
                    )
                    pattern_id = existing_row["id"]
                else:
                    await self._db.execute(
                        "INSERT INTO user_patterns (id, pattern_type, pattern_key, pattern_value, confidence, occurrences, first_seen, last_seen) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                        (pattern_id, PatternType.HABIT.value, f"interaction_{row['interaction_type']}", f"User frequently uses {row['interaction_type']}", confidence, count, now_str, now_str),
                    )

                patterns.append(UserPattern(
                    id=pattern_id,
                    pattern_type=PatternType.HABIT,
                    pattern_key=f"interaction_{row['interaction_type']}",
                    pattern_value=f"User frequently uses {row['interaction_type']}",
                    confidence=confidence,
                    occurrences=count,
                    first_seen=datetime.fromisoformat(now_str),
                    last_seen=datetime.fromisoformat(now_str),
                ))

        # Create patterns from top recurring topics
        for word, count in words.most_common(5):
            if count >= 3:
                pattern_id = str(uuid.uuid4())
                confidence = min(count / 15.0, 1.0)

                existing = await self._db.execute(
                    "SELECT id FROM user_patterns WHERE pattern_key = ? AND pattern_type = ?",
                    (f"topic_{word}", PatternType.TOPIC.value),
                )
                existing_row = await existing.fetchone()

                if existing_row:
                    await self._db.execute(
                        "UPDATE user_patterns SET occurrences = ?, confidence = ?, last_seen = ? WHERE id = ?",
                        (count, confidence, now_str, existing_row["id"]),
                    )
                    pattern_id = existing_row["id"]
                else:
                    await self._db.execute(
                        "INSERT INTO user_patterns (id, pattern_type, pattern_key, pattern_value, confidence, occurrences, first_seen, last_seen) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                        (pattern_id, PatternType.TOPIC.value, f"topic_{word}", f"User frequently discusses '{word}'", confidence, count, now_str, now_str),
                    )

                patterns.append(UserPattern(
                    id=pattern_id,
                    pattern_type=PatternType.TOPIC,
                    pattern_key=f"topic_{word}",
                    pattern_value=f"User frequently discusses '{word}'",
                    confidence=confidence,
                    occurrences=count,
                    first_seen=datetime.fromisoformat(now_str),
                    last_seen=datetime.fromisoformat(now_str),
                ))

        await self._db.commit()
        return patterns

    async def get_patterns(self, pattern_type: PatternType | None = None) -> list[UserPattern]:
        """Retrieve detected patterns, optionally filtered by type."""
        if not self._db:
            await self.initialize()

        if pattern_type:
            cursor = await self._db.execute(
                "SELECT * FROM user_patterns WHERE pattern_type = ? ORDER BY occurrences DESC",
                (pattern_type.value,),
            )
        else:
            cursor = await self._db.execute(
                "SELECT * FROM user_patterns ORDER BY occurrences DESC"
            )

        rows = await cursor.fetchall()
        return [
            UserPattern(
                id=r["id"],
                pattern_type=PatternType(r["pattern_type"]),
                pattern_key=r["pattern_key"],
                pattern_value=r["pattern_value"],
                confidence=r["confidence"],
                occurrences=r["occurrences"],
                first_seen=datetime.fromisoformat(r["first_seen"]),
                last_seen=datetime.fromisoformat(r["last_seen"]),
            )
            for r in rows
        ]

    # ── Preference Management ────────────────────────

    async def set_preference(self, req: SetPreferenceRequest) -> UserPreference:
        """Set or update a user preference."""
        if not self._db:
            await self.initialize()

        now_str = datetime.now().isoformat()

        # Check if preference already exists for this category+key
        cursor = await self._db.execute(
            "SELECT id FROM user_preferences WHERE category = ? AND key = ?",
            (req.category.value, req.key),
        )
        existing = await cursor.fetchone()

        if existing:
            pref_id = existing["id"]
            await self._db.execute(
                "UPDATE user_preferences SET value = ?, source = ?, updated_at = ? WHERE id = ?",
                (req.value, req.source.value, now_str, pref_id),
            )
        else:
            pref_id = str(uuid.uuid4())
            await self._db.execute(
                "INSERT INTO user_preferences (id, category, key, value, source, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (pref_id, req.category.value, req.key, req.value, req.source.value, now_str, now_str),
            )

        await self._db.commit()

        return UserPreference(
            id=pref_id,
            category=req.category,
            key=req.key,
            value=req.value,
            source=req.source,
            created_at=datetime.fromisoformat(now_str),
            updated_at=datetime.fromisoformat(now_str),
        )

    async def get_preferences(self, category: PreferenceCategory | None = None) -> list[UserPreference]:
        """Retrieve user preferences, optionally filtered by category."""
        if not self._db:
            await self.initialize()

        if category:
            cursor = await self._db.execute(
                "SELECT * FROM user_preferences WHERE category = ? ORDER BY updated_at DESC",
                (category.value,),
            )
        else:
            cursor = await self._db.execute(
                "SELECT * FROM user_preferences ORDER BY updated_at DESC"
            )

        rows = await cursor.fetchall()
        return [
            UserPreference(
                id=r["id"],
                category=PreferenceCategory(r["category"]),
                key=r["key"],
                value=r["value"],
                source=PreferenceSource(r["source"]),
                created_at=datetime.fromisoformat(r["created_at"]),
                updated_at=datetime.fromisoformat(r["updated_at"]),
            )
            for r in rows
        ]

    # ── Insights Generation ──────────────────────────

    async def get_insights(self) -> list[LearningInsight]:
        """Generate high-level insights about the user from patterns and preferences."""
        if not self._db:
            await self.initialize()

        insights: list[LearningInsight] = []

        # Insight from interaction count
        cursor = await self._db.execute("SELECT COUNT(*) as cnt FROM interaction_log")
        row = await cursor.fetchone()
        total_interactions = row["cnt"]

        if total_interactions > 0:
            insights.append(LearningInsight(
                category="engagement",
                insight=f"You've had {total_interactions} total interactions with Reva.",
                confidence=1.0,
                based_on=total_interactions,
            ))

        # Insight from most-used interaction type
        cursor = await self._db.execute(
            "SELECT interaction_type, COUNT(*) as cnt FROM interaction_log "
            "GROUP BY interaction_type ORDER BY cnt DESC LIMIT 1"
        )
        top_type = await cursor.fetchone()
        if top_type:
            insights.append(LearningInsight(
                category="usage",
                insight=f"Your most common interaction type is '{top_type['interaction_type']}' ({top_type['cnt']} times).",
                confidence=min(top_type["cnt"] / 10.0, 1.0),
                based_on=top_type["cnt"],
            ))

        # Insights from preferences
        prefs = await self.get_preferences()
        if prefs:
            insights.append(LearningInsight(
                category="preferences",
                insight=f"Reva has learned {len(prefs)} preference(s) about you.",
                confidence=1.0,
                based_on=len(prefs),
            ))

        # Insights from patterns
        patterns = await self.get_patterns()
        for p in patterns[:3]:  # Top 3 patterns
            insights.append(LearningInsight(
                category=p.pattern_type.value,
                insight=p.pattern_value,
                confidence=p.confidence,
                based_on=p.occurrences,
            ))

        return insights
