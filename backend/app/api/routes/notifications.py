"""
VYDRAX Notification Routes
Endpoints: list, acknowledge, test, unread-count.

Route order is intentional: static paths (/unread-count, /test) are declared
before the wildcard path (/{notification_id}/...) so FastAPI matches them
correctly without shadowing.

Relates to: R7 Real-Time Alerts (R7.5 Notification delivery, R7.6 Acknowledge)
"""

import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user, get_db, require_role
from app.models.notification import Notification, NotificationChannel, NotificationStatus
from app.models.user import User
from app.schemas.notification import (
    AcknowledgeRequest,
    NotificationListResponse,
    NotificationTestRequest,
    UnreadCountResponse,
)
from app.services.notification_service import (
    acknowledge_notification,
    dispatch_dashboard_alert,
    get_notifications,
)

router = APIRouter()
logger = logging.getLogger(__name__)

ADMIN_ROLES = ["Super Administrator", "Security Administrator"]


# ---------------------------------------------------------------------------
# GET /api/notifications  — paginated list (authenticated)
# ---------------------------------------------------------------------------


@router.get("", response_model=NotificationListResponse, summary="List notifications (paginated)")
async def list_notifications(
    page: int = Query(1, ge=1, description="Page number (1-indexed)"),
    page_size: int = Query(20, ge=1, le=100, description="Results per page"),
    unread_only: bool = Query(False, description="Return only unread (non-acknowledged) items"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> NotificationListResponse:
    """Return a paginated list of notifications visible to the current user."""
    return await get_notifications(
        db,
        user_id=current_user.id,
        page=page,
        page_size=page_size,
        unread_only=unread_only,
    )


# ---------------------------------------------------------------------------
# GET /api/notifications/unread-count  — static path; must precede wildcard
# ---------------------------------------------------------------------------


@router.get(
    "/unread-count",
    response_model=UnreadCountResponse,
    summary="Get unread notification count",
)
async def unread_count(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> UnreadCountResponse:
    """Return the number of unread (non-acknowledged) notifications for the current user."""
    result = await get_notifications(
        db,
        user_id=current_user.id,
        page=1,
        page_size=1,
        unread_only=True,
    )
    return UnreadCountResponse(count=result.total)


# ---------------------------------------------------------------------------
# POST /api/notifications/test  — static path; must precede wildcard (admin only)
# ---------------------------------------------------------------------------


@router.post(
    "/test",
    status_code=status.HTTP_201_CREATED,
    summary="Send a test notification (admin only)",
)
async def test_notification(
    body: NotificationTestRequest,
    current_user: User = Depends(require_role(*ADMIN_ROLES)),
    db: AsyncSession = Depends(get_db),
):
    """Dispatch a test alert via the requested channel.

    Dashboard channel uses ``dispatch_dashboard_alert`` so the WebSocket
    broadcast path is exercised.  Other channels (EMAIL, SMS) create a
    SENT record directly — the full send path is covered by the dedicated
    alert services.
    """
    now = datetime.now(timezone.utc)
    title = "VYDRAX Test Notification"
    message = f"Test alert sent by {current_user.username} via {body.channel}."

    if body.channel == NotificationChannel.DASHBOARD:
        notif = await dispatch_dashboard_alert(
            db,
            incident_id="",
            title=title,
            message=message,
            severity="LOW",
            user_id=current_user.id,
        )
        if notif is None:
            # Cooldown active — still return a 201 with an informational message
            await db.commit()
            return {
                "message": "Test notification skipped (cooldown active)",
                "channel": body.channel,
            }
    else:
        notif = Notification(
            user_id=current_user.id,
            channel=NotificationChannel(body.channel),
            title=title,
            message=f"Test alert to {body.recipient}: {message}",
            severity="LOW",
            status=NotificationStatus.SENT,
            sent_at=now,
            created_at=now,
        )
        db.add(notif)

    await db.commit()
    logger.info(
        "Test notification sent by user=%s channel=%s recipient=%s",
        current_user.id,
        body.channel,
        body.recipient,
    )
    return {
        "message": "Test notification sent",
        "id": notif.id,
        "channel": str(notif.channel),
        "recipient": body.recipient,
    }


# ---------------------------------------------------------------------------
# POST /api/notifications/{notification_id}/acknowledge  — wildcard path last
# ---------------------------------------------------------------------------


@router.post(
    "/{notification_id}/acknowledge",
    summary="Acknowledge a notification",
)
async def acknowledge(
    notification_id: str,
    body: AcknowledgeRequest = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Mark a notification as ACKNOWLEDGED.

    Raises 404 if the notification does not exist, 403 if it belongs to a
    different user.
    """
    if body is None:
        body = AcknowledgeRequest()

    notif = await acknowledge_notification(
        db,
        notification_id=notification_id,
        user_id=current_user.id,
        note=body.note,
    )
    await db.commit()
    return {"message": "Acknowledged", "id": notif.id}
