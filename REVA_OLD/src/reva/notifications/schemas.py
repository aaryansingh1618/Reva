"""Pydantic schemas for Notification Engine."""

from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field


class NotificationPriority(str, Enum):
    """Notification priority levels."""

    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"


class Notification(BaseModel):
    """Model representing a sent notification."""

    id: str
    title: str
    message: str
    priority: NotificationPriority = NotificationPriority.NORMAL
    app_name: str = "Reva AI"
    created_at: datetime = Field(default_factory=datetime.now)


class SendNotificationRequest(BaseModel):
    """Request to send a notification."""

    title: str = "Reva Notification"
    message: str
    priority: NotificationPriority = NotificationPriority.NORMAL
