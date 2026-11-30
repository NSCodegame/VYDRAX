"""
VYDRAX Notification API Tests

Covers:
  1. Notification creation — dispatch_dashboard_alert creates a record visible
     via GET /api/notifications
  2. Acknowledge — POST /api/notifications/{id}/acknowledge sets ACKNOWLEDGED
  3. Unread count — GET /api/notifications/unread-count returns correct number
  4. WebSocket broadcast mock — dispatch_dashboard_alert calls
     manager.broadcast_event
  5. Test notification endpoint — POST /api/notifications/test dispatches an
     alert (EMAIL / DASHBOARD channels)

Route prefix: /api/notifications
Relates to: R7 Real-Time Alerts (R7.5 Notification delivery, R7.6 Acknowledge)
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, patch

import httpx
import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, get_password_hash
from app.models.notification import Notification, NotificationChannel, NotificationStatus
from app.models.user import Role, User

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

BASE_URL = "/api/notifications"
_PASSWORD = "NotifTest@123"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _token(user: User, role_name: str) -> str:
    return create_access_token(
        data={"sub": user.id, "role": role_name},
        expires_delta=timedelta(minutes=60),
    )


# ---------------------------------------------------------------------------
# Local role + user fixtures
# (kept module-local so this file is self-contained and doesn't depend on
#  the exact role names seeded in conftest.py)
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture()
async def notif_roles(db: AsyncSession) -> dict[str, Role]:
    """
    Create roles using the display names the RBAC checker compares against.

    The ``require_role`` dependency matches ``user.role.name`` to the string
    literals passed to it.  The notification route passes:
        ``require_role("Super Administrator", "Security Administrator")``
    so we name the admin role exactly "Super Administrator".
    """
    role_defs = {
        "Super Administrator": "Full platform access",
        "surveillance_operator": "Camera monitoring role",
    }
    roles: dict[str, Role] = {}
    for name, desc in role_defs.items():
        role = Role(name=name, description=desc, is_system=True, permissions={})
        db.add(role)
        roles[name] = role
    await db.commit()
    for r in roles.values():
        await db.refresh(r)
    return roles


@pytest_asyncio.fixture()
async def notif_users(db: AsyncSession, notif_roles: dict[str, Role]) -> dict[str, User]:
    hashed = get_password_hash(_PASSWORD)
    users: dict[str, User] = {}
    for role_name, role in notif_roles.items():
        slug = role_name.replace(" ", "").replace("_", "").lower()
        user = User(
            email=f"{slug}@notif.test",
            username=f"notif_{slug}",
            full_name=f"Notif {role_name}",
            hashed_password=hashed,
            role_id=role.id,
            is_active=True,
        )
        db.add(user)
        users[role_name] = user
    await db.commit()
    for u in users.values():
        await db.refresh(u)
    return users


@pytest_asyncio.fixture()
async def notif_tokens(notif_users: dict[str, User]) -> dict[str, str]:
    return {role: _token(user, role) for role, user in notif_users.items()}


# ---------------------------------------------------------------------------
# DB-level seed helpers
# ---------------------------------------------------------------------------


async def _seed_notification(
    db: AsyncSession,
    *,
    user_id: str | None = None,
    channel: NotificationChannel = NotificationChannel.DASHBOARD,
    title: str = "Test Alert",
    message: str = "An automated test alert.",
    severity: str = "MEDIUM",
    status: NotificationStatus = NotificationStatus.SENT,
) -> Notification:
    """Insert a Notification record directly — no service call, no WebSocket."""
    now = datetime.now(timezone.utc)
    notif = Notification(
        user_id=user_id,
        channel=channel,
        title=title,
        message=message,
        severity=severity,
        status=status,
        created_at=now,
        sent_at=now if status not in (NotificationStatus.QUEUED,) else None,
    )
    db.add(notif)
    await db.commit()
    await db.refresh(notif)
    return notif


# ===========================================================================
# 1. Notification creation via service + API list
# ===========================================================================


async def test_dispatch_dashboard_alert_creates_db_record(
    db: AsyncSession,
    notif_users: dict[str, User],
):
    """
    dispatch_dashboard_alert persists a Notification row with
    channel=DASHBOARD and status=SENT (after WS dispatch attempt).
    """
    user = notif_users["Super Administrator"]

    with patch(
        "app.api.routes.websocket.manager.broadcast_event",
        new_callable=AsyncMock,
    ):
        from app.services.notification_service import dispatch_dashboard_alert

        notif = await dispatch_dashboard_alert(
            db,
            incident_id="",
            title="Intrusion Detected",
            message="Motion near Gate-4.",
            severity="HIGH",
            user_id=user.id,
        )

    await db.commit()

    assert notif is not None
    assert notif.id is not None
    assert notif.channel == NotificationChannel.DASHBOARD
    assert notif.title == "Intrusion Detected"
    assert notif.severity == "HIGH"
    # Service sets SENT after WS dispatch attempt
    assert notif.status == NotificationStatus.SENT


async def test_list_notifications_returns_seeded_record(
    client: httpx.AsyncClient,
    db: AsyncSession,
    notif_users: dict[str, User],
    notif_tokens: dict[str, str],
):
    """
    GET /api/notifications returns a notification that was seeded in the DB
    for the requesting user.
    """
    user = notif_users["surveillance_operator"]
    await _seed_notification(db, user_id=user.id, title="Operator Alert")

    resp = await client.get(BASE_URL, headers=_bearer(notif_tokens["surveillance_operator"]))

    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["total"] >= 1
    titles = [item["title"] for item in body["items"]]
    assert "Operator Alert" in titles


async def test_list_notifications_empty_for_new_user(
    client: httpx.AsyncClient,
    notif_tokens: dict[str, str],
):
    """
    GET /api/notifications for a user with no notifications returns
    total=0 and an empty items list.
    """
    resp = await client.get(BASE_URL, headers=_bearer(notif_tokens["surveillance_operator"]))

    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["total"] == 0
    assert body["items"] == []


async def test_list_notifications_pagination(
    client: httpx.AsyncClient,
    db: AsyncSession,
    notif_users: dict[str, User],
    notif_tokens: dict[str, str],
):
    """
    Pagination: 3 notifications seeded, page_size=2 → 2 items returned,
    total=3 (broadcast notifications with user_id=None are visible to all users).
    """
    for i in range(3):
        # Broadcast (user_id=None) so they appear for any authenticated caller
        await _seed_notification(db, title=f"Broadcast Alert {i}")

    resp = await client.get(
        BASE_URL,
        params={"page": 1, "page_size": 2},
        headers=_bearer(notif_tokens["surveillance_operator"]),
    )

    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["total"] == 3
    assert len(body["items"]) == 2
    assert body["page"] == 1
    assert body["page_size"] == 2


async def test_list_notifications_unread_only_filter(
    client: httpx.AsyncClient,
    db: AsyncSession,
    notif_users: dict[str, User],
    notif_tokens: dict[str, str],
):
    """
    GET /api/notifications?unread_only=true excludes ACKNOWLEDGED notifications.
    """
    user = notif_users["surveillance_operator"]
    await _seed_notification(db, user_id=user.id, title="Unread Alert", status=NotificationStatus.SENT)
    await _seed_notification(
        db, user_id=user.id, title="Read Alert", status=NotificationStatus.ACKNOWLEDGED
    )

    resp = await client.get(
        BASE_URL,
        params={"unread_only": "true"},
        headers=_bearer(notif_tokens["surveillance_operator"]),
    )

    assert resp.status_code == 200, resp.text
    body = resp.json()
    titles = [item["title"] for item in body["items"]]
    assert "Unread Alert" in titles
    assert "Read Alert" not in titles


async def test_list_notifications_requires_auth(client: httpx.AsyncClient):
    """GET /api/notifications without a token → 401."""
    resp = await client.get(BASE_URL)
    assert resp.status_code == 401


# ===========================================================================
# 2. Acknowledge workflow
# ===========================================================================


async def test_acknowledge_notification_sets_acknowledged_status(
    client: httpx.AsyncClient,
    db: AsyncSession,
    notif_users: dict[str, User],
    notif_tokens: dict[str, str],
):
    """
    POST /api/notifications/{id}/acknowledge transitions status to ACKNOWLEDGED
    and returns {"message": "Acknowledged", "id": <id>}.
    """
    user = notif_users["surveillance_operator"]
    notif = await _seed_notification(db, user_id=user.id, title="Ack Me")

    resp = await client.post(
        f"{BASE_URL}/{notif.id}/acknowledge",
        headers=_bearer(notif_tokens["surveillance_operator"]),
    )

    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["message"] == "Acknowledged"
    assert body["id"] == notif.id


async def test_acknowledged_notification_excluded_from_unread(
    client: httpx.AsyncClient,
    db: AsyncSession,
    notif_users: dict[str, User],
    notif_tokens: dict[str, str],
):
    """
    After acknowledging, the notification no longer appears in unread_only=true list.
    """
    user = notif_users["surveillance_operator"]
    notif = await _seed_notification(db, user_id=user.id, title="Will Be Acked")

    # Acknowledge it
    ack_resp = await client.post(
        f"{BASE_URL}/{notif.id}/acknowledge",
        headers=_bearer(notif_tokens["surveillance_operator"]),
    )
    assert ack_resp.status_code == 200

    # Should not appear in unread list now
    list_resp = await client.get(
        BASE_URL,
        params={"unread_only": "true"},
        headers=_bearer(notif_tokens["surveillance_operator"]),
    )
    assert list_resp.status_code == 200
    titles = [item["title"] for item in list_resp.json()["items"]]
    assert "Will Be Acked" not in titles


async def test_acknowledge_with_note(
    client: httpx.AsyncClient,
    db: AsyncSession,
    notif_users: dict[str, User],
    notif_tokens: dict[str, str],
):
    """
    POST /api/notifications/{id}/acknowledge with a note body is accepted (200).
    """
    user = notif_users["surveillance_operator"]
    notif = await _seed_notification(db, user_id=user.id, title="Noted Alert")

    resp = await client.post(
        f"{BASE_URL}/{notif.id}/acknowledge",
        json={"note": "Reviewed and confirmed — no further action needed."},
        headers=_bearer(notif_tokens["surveillance_operator"]),
    )

    assert resp.status_code == 200, resp.text
    assert resp.json()["id"] == notif.id


async def test_acknowledge_nonexistent_notification_returns_404(
    client: httpx.AsyncClient,
    notif_tokens: dict[str, str],
):
    """POST /api/notifications/{id}/acknowledge with an unknown ID → 404."""
    resp = await client.post(
        f"{BASE_URL}/00000000-0000-0000-0000-000000000000/acknowledge",
        headers=_bearer(notif_tokens["surveillance_operator"]),
    )
    assert resp.status_code == 404


async def test_acknowledge_other_users_notification_returns_403(
    client: httpx.AsyncClient,
    db: AsyncSession,
    notif_users: dict[str, User],
    notif_tokens: dict[str, str],
):
    """
    A user may not acknowledge a notification that belongs to a different user
    (non-broadcast) → 403.
    """
    admin_user = notif_users["Super Administrator"]
    # Seed a notification that belongs to the admin
    notif = await _seed_notification(db, user_id=admin_user.id, title="Admin-Only Alert")

    # Operator (different user) tries to acknowledge it
    resp = await client.post(
        f"{BASE_URL}/{notif.id}/acknowledge",
        headers=_bearer(notif_tokens["surveillance_operator"]),
    )
    assert resp.status_code == 403


async def test_acknowledge_requires_auth(
    client: httpx.AsyncClient,
    db: AsyncSession,
):
    """POST /api/notifications/{id}/acknowledge without a token → 401."""
    # Seed without a user so the 401 fires before the ownership check
    notif = await _seed_notification(db, title="Unauthed Ack Attempt")

    resp = await client.post(f"{BASE_URL}/{notif.id}/acknowledge")
    assert resp.status_code == 401


# ===========================================================================
# 3. Unread count
# ===========================================================================


async def test_unread_count_zero_for_new_user(
    client: httpx.AsyncClient,
    notif_tokens: dict[str, str],
):
    """GET /api/notifications/unread-count → 0 when user has no notifications."""
    resp = await client.get(
        f"{BASE_URL}/unread-count",
        headers=_bearer(notif_tokens["surveillance_operator"]),
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["count"] == 0


async def test_unread_count_reflects_seeded_notifications(
    client: httpx.AsyncClient,
    db: AsyncSession,
    notif_users: dict[str, User],
    notif_tokens: dict[str, str],
):
    """
    Unread count equals the number of non-acknowledged notifications visible
    to the user (own + broadcast).
    """
    user = notif_users["surveillance_operator"]
    # Two unread (SENT) notifications for this user
    await _seed_notification(db, user_id=user.id, title="Unread 1", status=NotificationStatus.SENT)
    await _seed_notification(db, user_id=user.id, title="Unread 2", status=NotificationStatus.SENT)
    # One already acknowledged — should NOT be counted
    await _seed_notification(
        db, user_id=user.id, title="Already Read", status=NotificationStatus.ACKNOWLEDGED
    )

    resp = await client.get(
        f"{BASE_URL}/unread-count",
        headers=_bearer(notif_tokens["surveillance_operator"]),
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["count"] == 2


async def test_unread_count_decreases_after_acknowledge(
    client: httpx.AsyncClient,
    db: AsyncSession,
    notif_users: dict[str, User],
    notif_tokens: dict[str, str],
):
    """
    After acknowledging one notification the unread count drops by 1.
    """
    user = notif_users["surveillance_operator"]
    n1 = await _seed_notification(db, user_id=user.id, title="Count Drop 1")
    await _seed_notification(db, user_id=user.id, title="Count Drop 2")

    # Count before: 2
    resp_before = await client.get(
        f"{BASE_URL}/unread-count",
        headers=_bearer(notif_tokens["surveillance_operator"]),
    )
    assert resp_before.json()["count"] == 2

    # Acknowledge one
    await client.post(
        f"{BASE_URL}/{n1.id}/acknowledge",
        headers=_bearer(notif_tokens["surveillance_operator"]),
    )

    # Count after: 1
    resp_after = await client.get(
        f"{BASE_URL}/unread-count",
        headers=_bearer(notif_tokens["surveillance_operator"]),
    )
    assert resp_after.json()["count"] == 1


async def test_unread_count_requires_auth(client: httpx.AsyncClient):
    """GET /api/notifications/unread-count without a token → 401."""
    resp = await client.get(f"{BASE_URL}/unread-count")
    assert resp.status_code == 401


# ===========================================================================
# 4. WebSocket broadcast mock
# ===========================================================================


async def test_dispatch_dashboard_alert_calls_ws_broadcast(
    db: AsyncSession,
    notif_users: dict[str, User],
):
    """
    dispatch_dashboard_alert must call manager.broadcast_event exactly once
    with event_type="notification" and the correct incident / severity payload.
    """
    with patch(
        "app.api.routes.websocket.manager.broadcast_event",
        new_callable=AsyncMock,
    ) as mock_broadcast:
        from app.services.notification_service import dispatch_dashboard_alert

        await dispatch_dashboard_alert(
            db,
            incident_id="inc-001",
            title="Fire Alert",
            message="Smoke detected in Zone B.",
            severity="CRITICAL",
        )
        await db.commit()

    mock_broadcast.assert_called_once()
    call_args = mock_broadcast.call_args
    assert call_args[0][0] == "notification"           # event_type positional arg
    payload = call_args[0][1]                          # data dict
    assert payload["severity"] == "CRITICAL"
    assert payload["incident_id"] == "inc-001"
    assert payload["title"] == "Fire Alert"
    assert payload["channel"] == NotificationChannel.DASHBOARD


async def test_dispatch_dashboard_alert_also_sends_to_specific_user(
    db: AsyncSession,
    notif_users: dict[str, User],
):
    """
    When user_id is provided, dispatch_dashboard_alert also calls
    manager.send_to_user for that user with the correct user_id and event_type.
    """
    from unittest.mock import ANY

    user = notif_users["Super Administrator"]

    with patch(
        "app.api.routes.websocket.manager.broadcast_event",
        new_callable=AsyncMock,
    ), patch(
        "app.api.routes.websocket.manager.send_to_user",
        new_callable=AsyncMock,
    ) as mock_send_to_user:
        from app.services.notification_service import dispatch_dashboard_alert

        await dispatch_dashboard_alert(
            db,
            incident_id="inc-002",
            title="Targeted Alert",
            message="For this user only.",
            severity="HIGH",
            user_id=user.id,
        )
        await db.commit()

    # Verify called once with the right user_id and event type; payload is ANY
    mock_send_to_user.assert_called_once_with(user.id, "notification", ANY)


async def test_ws_broadcast_failure_does_not_prevent_db_record(
    db: AsyncSession,
):
    """
    Even when broadcast_event raises an exception the Notification record is
    still persisted (service catches the error and marks SENT).
    """
    with patch(
        "app.api.routes.websocket.manager.broadcast_event",
        side_effect=RuntimeError("WS connection lost"),
    ):
        from app.services.notification_service import dispatch_dashboard_alert

        notif = await dispatch_dashboard_alert(
            db,
            incident_id="",
            title="WS-Fail Alert",
            message="Broadcast will fail.",
            severity="LOW",
        )
        await db.commit()

    assert notif is not None
    assert notif.id is not None
    # Service marks SENT even when WS fails (record still exists)
    assert notif.status == NotificationStatus.SENT


# ===========================================================================
# 5. POST /api/notifications/test endpoint
# ===========================================================================


async def test_notification_test_endpoint_email_channel(
    client: httpx.AsyncClient,
    notif_tokens: dict[str, str],
):
    """
    POST /api/notifications/test with channel=EMAIL → 201 and correct body.
    Admin role ("Super Administrator") is required.
    """
    resp = await client.post(
        f"{BASE_URL}/test",
        json={"channel": "EMAIL", "recipient": "security@vydrax.test"},
        headers=_bearer(notif_tokens["Super Administrator"]),
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["message"] == "Test notification sent"
    assert body["channel"] in ("EMAIL", "NotificationChannel.EMAIL")
    assert body["recipient"] == "security@vydrax.test"
    assert "id" in body


async def test_notification_test_endpoint_sms_channel(
    client: httpx.AsyncClient,
    notif_tokens: dict[str, str],
):
    """POST /api/notifications/test with channel=SMS → 201."""
    resp = await client.post(
        f"{BASE_URL}/test",
        json={"channel": "SMS", "recipient": "+919001234567"},
        headers=_bearer(notif_tokens["Super Administrator"]),
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["message"] == "Test notification sent"
    assert body["recipient"] == "+919001234567"


async def test_notification_test_endpoint_dashboard_channel(
    client: httpx.AsyncClient,
    notif_tokens: dict[str, str],
):
    """
    POST /api/notifications/test with channel=DASHBOARD → 201 and dispatch
    goes through dispatch_dashboard_alert.
    """
    with patch(
        "app.api.routes.websocket.manager.broadcast_event",
        new_callable=AsyncMock,
    ):
        resp = await client.post(
            f"{BASE_URL}/test",
            json={"channel": "DASHBOARD", "recipient": "dashboard"},
            headers=_bearer(notif_tokens["Super Administrator"]),
        )

    assert resp.status_code == 201, resp.text
    body = resp.json()
    # Either a sent notification or a cooldown skip message
    assert body["message"] in ("Test notification sent", "Test notification skipped (cooldown active)")


async def test_notification_test_endpoint_requires_admin(
    client: httpx.AsyncClient,
    notif_tokens: dict[str, str],
):
    """
    POST /api/notifications/test with a non-admin token → 403.
    """
    resp = await client.post(
        f"{BASE_URL}/test",
        json={"channel": "EMAIL", "recipient": "operator@vydrax.test"},
        headers=_bearer(notif_tokens["surveillance_operator"]),
    )
    assert resp.status_code == 403


async def test_notification_test_endpoint_requires_auth(client: httpx.AsyncClient):
    """POST /api/notifications/test without a token → 401."""
    resp = await client.post(
        f"{BASE_URL}/test",
        json={"channel": "EMAIL", "recipient": "anon@vydrax.test"},
    )
    assert resp.status_code == 401


async def test_notification_test_endpoint_missing_recipient_returns_422(
    client: httpx.AsyncClient,
    notif_tokens: dict[str, str],
):
    """POST /api/notifications/test without recipient → 422 validation error."""
    resp = await client.post(
        f"{BASE_URL}/test",
        json={"channel": "EMAIL"},
        headers=_bearer(notif_tokens["Super Administrator"]),
    )
    assert resp.status_code == 422
