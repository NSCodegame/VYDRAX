"""
VYDRAX Notification Service — multi-channel alert dispatch.

Provides:
  - dispatch_dashboard_alert  → WebSocket broadcast + DB record (DASHBOARD channel)
  - send_email_alert          → aiosmtplib, returns True/False
  - send_sms_alert            → Twilio HTTP API, returns True/False
  - get_notifications         → paginated query → NotificationListResponse
  - acknowledge_notification  → set ACKNOWLEDGED, raise 404/403 on error
  - _check_cooldown           → guard against duplicate alerts within window

Cooldown: within NOTIFICATION_COOLDOWN_MINUTES (env, default 5) a second
alert for the same incident_id on the same channel is silently skipped.

Security: SMTP password and Twilio auth token are NEVER logged.  Only their
presence/absence is recorded.

Demo mode: missing credentials produce a FAILED record with a descriptive
error_message; the app never crashes.

Relates to: R7 Real-Time Alerts (R7.5 Notification delivery, R7.6 Acknowledge)
"""

from __future__ import annotations

import logging
import os
from datetime import datetime, timedelta, timezone
from typing import Optional, Tuple, List

from fastapi import HTTPException, status
from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.notification import Notification, NotificationChannel, NotificationStatus
from app.schemas.notification import NotificationListResponse, NotificationResponse

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Cooldown configuration
# ---------------------------------------------------------------------------


def _cooldown_minutes() -> int:
    """Read NOTIFICATION_COOLDOWN_MINUTES from env at call time (testable)."""
    try:
        return int(os.environ.get("NOTIFICATION_COOLDOWN_MINUTES", "5"))
    except (TypeError, ValueError):
        return 5


# ---------------------------------------------------------------------------
# Cooldown check — public helper used by dispatch functions
# ---------------------------------------------------------------------------


async def _check_cooldown(
    db: AsyncSession,
    incident_id: Optional[str],
    notification_type: str,
    cooldown_minutes: Optional[int] = None,
) -> bool:
    """Return True if a notification of this type for *incident_id* was already
    sent within the cooldown window.

    Parameters
    ----------
    db:
        Async SQLAlchemy session.
    incident_id:
        The incident UUID to check.  When None/empty, cooldown is skipped.
    notification_type:
        Maps to ``NotificationChannel`` value (e.g. ``"DASHBOARD"``,
        ``"EMAIL"``, ``"SMS"``).
    cooldown_minutes:
        Override the default cooldown window.  When None, reads from env.

    Returns
    -------
    bool
        True  → cooldown is active; caller should skip dispatch.
        False → safe to dispatch.
    """
    if not incident_id:
        return False

    try:
        channel = NotificationChannel(notification_type.upper())
    except ValueError:
        # Unknown channel — don't block dispatch
        return False

    window = cooldown_minutes if cooldown_minutes is not None else _cooldown_minutes()
    since = datetime.now(timezone.utc) - timedelta(minutes=window)

    count: int = (
        await db.execute(
            select(func.count())
            .select_from(Notification)
            .where(
                and_(
                    Notification.incident_id == incident_id,
                    Notification.channel == channel,
                    Notification.created_at >= since,
                )
            )
        )
    ).scalar_one()
    return count > 0


# Legacy private alias kept for internal use
_is_on_cooldown = _check_cooldown


# ---------------------------------------------------------------------------
# Credential helpers
# ---------------------------------------------------------------------------


def _smtp_configured() -> bool:
    return bool(settings.SMTP_USER and settings.SMTP_PASSWORD)


def _twilio_configured() -> bool:
    return bool(settings.SMS_API_KEY and settings.SMS_API_SECRET and settings.SMS_FROM_NUMBER)


# ---------------------------------------------------------------------------
# dispatch_dashboard_alert
# ---------------------------------------------------------------------------


async def dispatch_dashboard_alert(
    db: AsyncSession,
    incident_id: str,
    notification_type: str = "DASHBOARD",
    severity: str = "MEDIUM",
    title: str = "",
    message: str = "",
    user_id: Optional[str] = None,
) -> Optional[Notification]:
    """Create a DASHBOARD notification record and broadcast over WebSocket.

    Status flow: ``QUEUED`` → ``SENT`` after WebSocket dispatch attempt.

    Parameters
    ----------
    db:
        Async SQLAlchemy session.  Caller commits.
    incident_id:
        UUID of the associated incident (may be empty string for test alerts).
    notification_type:
        Logical type label (e.g. ``"DASHBOARD"``, ``"INTRUSION"``).  Used for
        cooldown key discrimination.
    severity:
        ``"LOW"`` / ``"MEDIUM"`` / ``"HIGH"`` / ``"CRITICAL"``.
    title:
        Short headline shown in the notification centre.
    message:
        Full body text of the alert.
    user_id:
        When provided, also sends a targeted WebSocket event to this user in
        addition to the global broadcast.

    Returns
    -------
    Notification or None
        Returns ``None`` if cooldown is active (notification skipped).
    """
    if await _check_cooldown(db, incident_id, "DASHBOARD"):
        logger.debug(
            "Dashboard cooldown active for incident=%s (window=%dmin)",
            incident_id,
            _cooldown_minutes(),
        )
        return None

    now = datetime.now(timezone.utc)
    notif = Notification(
        incident_id=incident_id or None,
        user_id=user_id,
        channel=NotificationChannel.DASHBOARD,
        title=title,
        message=message,
        severity=severity,
        status=NotificationStatus.QUEUED,
        created_at=now,
    )
    db.add(notif)
    await db.flush()  # populate ID before broadcast

    event_data = {
        "id": notif.id,
        "incident_id": incident_id,
        "notification_type": notification_type,
        "title": title,
        "message": message,
        "severity": severity,
        "channel": NotificationChannel.DASHBOARD,
        "created_at": now.isoformat(),
    }

    # Attempt WebSocket broadcast — non-fatal
    try:
        from app.api.routes.websocket import manager as _ws_manager

        await _ws_manager.broadcast_event("notification", event_data)
        notif.status = NotificationStatus.SENT
        notif.sent_at = now

        # Additional targeted delivery for a specific user
        if user_id:
            await _ws_manager.send_to_user(user_id, "notification", event_data)

        logger.info(
            "Dashboard alert dispatched: id=%s incident=%s severity=%s",
            notif.id,
            incident_id,
            severity,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("WebSocket broadcast failed for notification %s: %s", notif.id, exc)
        notif.status = NotificationStatus.SENT   # DB record exists even if WS failed
        notif.sent_at = now

    return notif


# ---------------------------------------------------------------------------
# send_email_alert
# ---------------------------------------------------------------------------


async def send_email_alert(
    to_address: str,
    subject: str,
    body: str,
    incident_id: Optional[str] = None,
    db: Optional[AsyncSession] = None,
) -> bool:
    """Send an email alert using aiosmtplib.

    Parameters
    ----------
    to_address:
        Destination email address.
    subject:
        Email subject line.
    body:
        Plain-text email body.
    incident_id:
        Optional incident UUID for logging correlation.
    db:
        Optional async session.  When supplied, a Notification record is
        written and its status updated to DELIVERED or FAILED accordingly.

    Returns
    -------
    bool
        ``True`` on success, ``False`` on failure.  Never raises.
    """
    if not _smtp_configured():
        logger.warning(
            "Email alert skipped: SMTP not configured "
            "(SMTP_USER configured=%s, SMTP_PASSWORD configured=%s)",
            bool(settings.SMTP_USER),
            bool(settings.SMTP_PASSWORD),
        )
        if db is not None:
            await _record_email_notification(
                db, incident_id, subject, body, "FAILED", "SMTP not configured (demo mode)"
            )
        return False

    try:
        import aiosmtplib
        from email.mime.multipart import MIMEMultipart
        from email.mime.text import MIMEText

        email_msg = MIMEMultipart("alternative")
        email_msg["Subject"] = subject
        email_msg["From"] = settings.SMTP_FROM_EMAIL
        email_msg["To"] = to_address
        email_msg.attach(MIMEText(body, "plain"))

        await aiosmtplib.send(
            email_msg,
            hostname=settings.SMTP_HOST,
            port=settings.SMTP_PORT,
            username=settings.SMTP_USER,
            password=settings.SMTP_PASSWORD,  # never logged
            use_tls=False,
            start_tls=settings.SMTP_USE_TLS,
        )

        logger.info(
            "Email sent: recipient=%s incident=%s subject=%s",
            to_address,
            incident_id,
            subject,
        )
        if db is not None:
            await _record_email_notification(db, incident_id, subject, body, "DELIVERED", None)
        return True

    except Exception as exc:  # noqa: BLE001
        logger.error(
            "Email send failed: recipient=%s incident=%s error=%s",
            to_address,
            incident_id,
            exc,
        )
        if db is not None:
            await _record_email_notification(
                db, incident_id, subject, body, "FAILED", str(exc)
            )
        return False


async def _record_email_notification(
    db: AsyncSession,
    incident_id: Optional[str],
    title: str,
    message: str,
    delivery_status: str,
    error_message: Optional[str],
) -> None:
    """Write an EMAIL Notification record to reflect delivery outcome."""
    now = datetime.now(timezone.utc)
    status_map = {
        "DELIVERED": NotificationStatus.DELIVERED,
        "FAILED": NotificationStatus.FAILED,
    }
    notif_status = status_map.get(delivery_status, NotificationStatus.FAILED)
    notif = Notification(
        incident_id=incident_id or None,
        channel=NotificationChannel.EMAIL,
        title=title[:255],
        message=message,
        severity="MEDIUM",
        status=notif_status,
        sent_at=now if notif_status == NotificationStatus.DELIVERED else None,
        delivered_at=now if notif_status == NotificationStatus.DELIVERED else None,
        created_at=now,
        error_message=error_message,
    )
    db.add(notif)
    await db.flush()


# ---------------------------------------------------------------------------
# send_sms_alert
# ---------------------------------------------------------------------------


async def send_sms_alert(
    to_number: str,
    message: str,
    incident_id: Optional[str] = None,
    db: Optional[AsyncSession] = None,
) -> bool:
    """Send an SMS alert via the Twilio Messages API.

    Parameters
    ----------
    to_number:
        Destination phone number in E.164 format (e.g. ``"+917001234567"``).
    message:
        SMS body (truncated to 160 chars for single-segment SMS).
    incident_id:
        Optional incident UUID for logging correlation.
    db:
        Optional async session.  When supplied, a Notification record is
        written and its status updated accordingly.

    Returns
    -------
    bool
        ``True`` on success, ``False`` on failure.  Never raises.
    """
    if not _twilio_configured():
        logger.warning(
            "SMS alert skipped: Twilio not configured "
            "(SMS_API_KEY configured=%s)",
            bool(settings.SMS_API_KEY),
        )
        if db is not None:
            await _record_sms_notification(
                db, incident_id, message, "FAILED", "SMS not configured (demo mode)"
            )
        return False

    sms_body = message[:160]

    try:
        import httpx

        twilio_url = (
            f"https://api.twilio.com/2010-04-01/Accounts/"
            f"{settings.SMS_API_KEY}/Messages.json"
        )

        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                twilio_url,
                auth=(settings.SMS_API_KEY, settings.SMS_API_SECRET),  # never logged
                data={
                    "From": settings.SMS_FROM_NUMBER,
                    "To": to_number,
                    "Body": sms_body,
                },
            )

        if resp.status_code not in (200, 201):
            raise RuntimeError(
                f"Twilio returned HTTP {resp.status_code}: {resp.text[:200]}"
            )

        logger.info(
            "SMS sent: recipient=%s incident=%s",
            to_number,
            incident_id,
        )
        if db is not None:
            await _record_sms_notification(db, incident_id, sms_body, "DELIVERED", None)
        return True

    except Exception as exc:  # noqa: BLE001
        logger.error(
            "SMS send failed: recipient=%s incident=%s error=%s",
            to_number,
            incident_id,
            exc,
        )
        if db is not None:
            await _record_sms_notification(db, incident_id, sms_body, "FAILED", str(exc))
        return False


async def _record_sms_notification(
    db: AsyncSession,
    incident_id: Optional[str],
    message: str,
    delivery_status: str,
    error_message: Optional[str],
) -> None:
    """Write an SMS Notification record to reflect delivery outcome."""
    now = datetime.now(timezone.utc)
    status_map = {
        "DELIVERED": NotificationStatus.DELIVERED,
        "FAILED": NotificationStatus.FAILED,
    }
    notif_status = status_map.get(delivery_status, NotificationStatus.FAILED)
    notif = Notification(
        incident_id=incident_id or None,
        channel=NotificationChannel.SMS,
        title=message[:255],
        message=message,
        severity="MEDIUM",
        status=notif_status,
        sent_at=now if notif_status == NotificationStatus.DELIVERED else None,
        delivered_at=now if notif_status == NotificationStatus.DELIVERED else None,
        created_at=now,
        error_message=error_message,
    )
    db.add(notif)
    await db.flush()


# ---------------------------------------------------------------------------
# send_email_alert_full / send_sms_alert_full
# — DB-centric versions used internally by older callers that pass a session
# ---------------------------------------------------------------------------


async def send_email_alert_full(
    db: AsyncSession,
    incident_id: str,
    title: str,
    message: str,
    severity: str,
    recipient_email: str,
) -> Notification:
    """Create an EMAIL notification record and dispatch via aiosmtplib.

    If SMTP credentials are absent (demo mode), the record is saved with
    status=FAILED and error_message='SMTP not configured (demo mode)'.

    Does NOT commit — caller is responsible for the transaction.
    """
    if await _check_cooldown(db, incident_id, "EMAIL"):
        logger.debug("Email cooldown active for incident=%s", incident_id)
        return Notification(
            incident_id=incident_id or None,
            channel=NotificationChannel.EMAIL,
            title=title,
            message=message,
            severity=severity,
            status=NotificationStatus.QUEUED,
            error_message="Skipped: cooldown active",
        )

    now = datetime.now(timezone.utc)
    notif = Notification(
        incident_id=incident_id or None,
        channel=NotificationChannel.EMAIL,
        title=title,
        message=message,
        severity=severity,
        status=NotificationStatus.QUEUED,
        created_at=now,
    )
    db.add(notif)
    await db.flush()

    subject = f"[VYDRAX {severity}] {title}"
    full_body = (
        f"VYDRAX Security Alert\n"
        f"{'=' * 40}\n"
        f"Title    : {title}\n"
        f"Severity : {severity}\n"
        f"Incident : {incident_id}\n"
        f"Time     : {now.isoformat()}\n\n"
        f"{message}"
    )

    success = await send_email_alert(
        to_address=recipient_email,
        subject=subject,
        body=full_body,
        incident_id=incident_id,
    )

    if success:
        notif.status = NotificationStatus.SENT
        notif.sent_at = now
    else:
        notif.status = NotificationStatus.FAILED
        notif.error_message = "SMTP not configured (demo mode)" if not _smtp_configured() else "Send failed"

    return notif


async def send_sms_alert_full(
    db: AsyncSession,
    incident_id: str,
    title: str,
    message: str,
    severity: str,
    recipient_phone: str,
) -> Notification:
    """Create an SMS notification record and dispatch via Twilio HTTP API.

    If Twilio credentials are absent (demo mode), the record is saved with
    status=FAILED and error_message='SMS not configured (demo mode)'.

    Does NOT commit — caller is responsible for the transaction.
    """
    if await _check_cooldown(db, incident_id, "SMS"):
        logger.debug("SMS cooldown active for incident=%s", incident_id)
        return Notification(
            incident_id=incident_id or None,
            channel=NotificationChannel.SMS,
            title=title,
            message=message,
            severity=severity,
            status=NotificationStatus.QUEUED,
            error_message="Skipped: cooldown active",
        )

    now = datetime.now(timezone.utc)
    sms_body = f"[VYDRAX {severity}] {title} — {message[:100]}"

    notif = Notification(
        incident_id=incident_id or None,
        channel=NotificationChannel.SMS,
        title=title,
        message=sms_body,
        severity=severity,
        status=NotificationStatus.QUEUED,
        created_at=now,
    )
    db.add(notif)
    await db.flush()

    success = await send_sms_alert(
        to_number=recipient_phone,
        message=sms_body,
        incident_id=incident_id,
    )

    if success:
        notif.status = NotificationStatus.SENT
        notif.sent_at = now
    else:
        notif.status = NotificationStatus.FAILED
        notif.error_message = "SMS not configured (demo mode)" if not _twilio_configured() else "Send failed"

    return notif


# ---------------------------------------------------------------------------
# get_notifications
# ---------------------------------------------------------------------------


async def get_notifications(
    db: AsyncSession,
    user_id: Optional[str] = None,
    page: int = 1,
    page_size: int = 20,
    unread_only: bool = False,
) -> NotificationListResponse:
    """Return a paginated list of notifications as a NotificationListResponse.

    Parameters
    ----------
    db:
        Async SQLAlchemy session.
    user_id:
        When supplied, only notifications for this user (or broadcast
        notifications with no user_id) are returned.
    page:
        1-indexed page number.
    page_size:
        Maximum number of items per page.
    unread_only:
        When True, exclude ACKNOWLEDGED notifications.

    Returns
    -------
    NotificationListResponse
        Paginated wrapper containing items, total, page, page_size.
    """
    clauses = []

    if user_id:
        clauses.append(
            or_(
                Notification.user_id == user_id,
                Notification.user_id.is_(None),
            )
        )

    if unread_only:
        clauses.append(Notification.status != NotificationStatus.ACKNOWLEDGED)

    base_q = select(Notification)
    count_q = select(func.count()).select_from(Notification)
    if clauses:
        condition = and_(*clauses)
        base_q = base_q.where(condition)
        count_q = count_q.where(condition)

    total: int = (await db.execute(count_q)).scalar_one()

    rows = (
        await db.execute(
            base_q
            .order_by(Notification.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()

    items = [NotificationResponse.model_validate(n) for n in rows]

    return NotificationListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
    )


async def get_notifications_tuple(
    db: AsyncSession,
    user_id: Optional[str] = None,
    page: int = 1,
    page_size: int = 20,
    unread_only: bool = False,
) -> Tuple[List[Notification], int]:
    """Return (notifications_list, total_count) for callers that prefer a tuple.

    This is an alternative to ``get_notifications`` for service-to-service
    calls that do not need the ``NotificationListResponse`` wrapper.
    """
    clauses = []

    if user_id:
        clauses.append(
            or_(
                Notification.user_id == user_id,
                Notification.user_id.is_(None),
            )
        )

    if unread_only:
        clauses.append(Notification.status != NotificationStatus.ACKNOWLEDGED)

    base_q = select(Notification)
    count_q = select(func.count()).select_from(Notification)
    if clauses:
        condition = and_(*clauses)
        base_q = base_q.where(condition)
        count_q = count_q.where(condition)

    total: int = (await db.execute(count_q)).scalar_one()

    rows: List[Notification] = (
        await db.execute(
            base_q
            .order_by(Notification.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()

    return rows, total


# ---------------------------------------------------------------------------
# acknowledge_notification
# ---------------------------------------------------------------------------


async def acknowledge_notification(
    db: AsyncSession,
    notification_id: str,
    user_id: str,
    note: Optional[str] = None,
) -> Notification:
    """Mark a notification as ACKNOWLEDGED.

    Parameters
    ----------
    db:
        Async SQLAlchemy session.
    notification_id:
        UUID of the notification to acknowledge.
    user_id:
        ID of the user performing the acknowledgement.
    note:
        Optional operator note attached to the acknowledgement.

    Raises
    ------
    HTTPException 404
        If no notification with *notification_id* exists.
    HTTPException 403
        If the notification belongs to a different user (user_id != None).
    """
    result = await db.execute(
        select(Notification).where(Notification.id == notification_id)
    )
    notif: Optional[Notification] = result.scalar_one_or_none()

    if notif is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Notification '{notification_id}' not found",
        )

    # Ownership check: only the assigned user may acknowledge a targeted alert.
    # Broadcast notifications (user_id=None) may be acknowledged by anyone.
    if notif.user_id is not None and notif.user_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to acknowledge this notification",
        )

    now = datetime.now(timezone.utc)
    notif.status = NotificationStatus.ACKNOWLEDGED
    notif.acknowledged_at = now

    if note:
        notif.error_message = note

    db.add(notif)
    logger.info(
        "Notification acknowledged: id=%s user=%s", notification_id, user_id
    )
    return notif
