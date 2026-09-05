"""Notification Service — dispatches desktop OS toast notifications via Plyer."""

from __future__ import annotations

import logging
import uuid
from datetime import datetime

from reva.notifications.schemas import Notification, NotificationPriority

logger = logging.getLogger(__name__)


class NotificationService:
    """
    Notification Engine:
    - Sends native OS desktop toast notifications using `plyer`.
    - Tracks notification history in memory & SQLite log.
    """

    def __init__(self) -> None:
        self._history: list[Notification] = []

    def send_notification(
        self,
        title: str = "Reva Notification",
        message: str = "",
        priority: NotificationPriority = NotificationPriority.NORMAL,
    ) -> Notification:
        """
        Dispatch a desktop toast notification.
        """
        notif_id = str(uuid.uuid4())
        notif = Notification(
            id=notif_id,
            title=title,
            message=message,
            priority=priority,
            created_at=datetime.now(),
        )

        self._history.append(notif)

        # Dispatch via Plyer
        try:
            from plyer import notification

            notification.notify(
                title=f"🧠 Reva — {title}",
                message=message,
                app_name="Reva AI",
                timeout=5,
            )
            logger.info(f"Desktop notification sent: '{title}' - '{message}'")
        except Exception as e:
            logger.warning(f"Plyer desktop notification fallback triggered: {e}")

        return notif

    def list_notifications(self, limit: int = 20) -> list[Notification]:
        """Get history of sent notifications."""
        return self._history[-limit:]
