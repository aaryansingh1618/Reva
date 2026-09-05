"""Notification Engine REST API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from reva.notifications.schemas import Notification, SendNotificationRequest
from reva.notifications.service import NotificationService

router = APIRouter()

_notification_service: NotificationService | None = None


def get_notification_service() -> NotificationService:
    global _notification_service
    if _notification_service is None:
        _notification_service = NotificationService()
    return _notification_service


@router.post("/send", response_model=Notification)
async def send_notification(
    request: SendNotificationRequest,
    notifications: NotificationService = Depends(get_notification_service),
):
    """Dispatch a desktop toast notification."""
    return notifications.send_notification(
        title=request.title,
        message=request.message,
        priority=request.priority,
    )


@router.get("/", response_model=list[Notification])
async def list_notifications(
    notifications: NotificationService = Depends(get_notification_service),
):
    """List sent notifications history."""
    return notifications.list_notifications()
