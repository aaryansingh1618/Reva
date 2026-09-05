"""Tests for Notification Engine."""

from __future__ import annotations

import pytest

from reva.notifications.schemas import NotificationPriority
from reva.notifications.service import NotificationService


class TestNotificationService:
    def test_send_notification(self):
        service = NotificationService()
        notif = service.send_notification(
            title="Daily Workout Alert",
            message="Time for your afternoon workout!",
            priority=NotificationPriority.HIGH,
        )

        assert notif.id is not None
        assert notif.title == "Daily Workout Alert"
        assert notif.priority == NotificationPriority.HIGH

    def test_list_notifications(self):
        service = NotificationService()
        service.send_notification(title="Alert 1", message="Message 1")
        service.send_notification(title="Alert 2", message="Message 2")

        history = service.list_notifications()
        assert len(history) >= 2
        assert history[-1].title == "Alert 2"
