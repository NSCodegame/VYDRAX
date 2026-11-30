"""VYDRAX Dashboard Routes.

Endpoints:
    GET /api/dashboard/overview  — live camera/incident counts
    GET /api/dashboard/analytics — incidents by severity/category (last 30 days),
                                   response-time stats, notification delivery rates
"""
import logging
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user, get_db
from app.models.camera import Camera, CameraStatus
from app.models.incident import Incident, IncidentCategory, IncidentSeverity, VerificationStatus
from app.models.notification import Notification, NotificationStatus
from app.models.user import User
from app.schemas.dashboard import (
    AnalyticsResponse,
    CategoryCount,
    DashboardOverviewResponse,
    SeverityCount,
    TimeSeriesPoint,
)

router = APIRouter()
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# GET /api/dashboard/overview
# ---------------------------------------------------------------------------

@router.get(
    "/overview",
    response_model=DashboardOverviewResponse,
    summary="Live dashboard overview metrics",
)
async def dashboard_overview(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DashboardOverviewResponse:
    """Return live camera and incident counts for the operations dashboard."""

    # --- Camera counts -------------------------------------------------------
    total_cameras: int = (await db.execute(
        select(func.count()).select_from(Camera)
    )).scalar_one()

    connected_cameras: int = (await db.execute(
        select(func.count()).select_from(Camera)
        .where(Camera.status == CameraStatus.ONLINE)
    )).scalar_one()

    offline_cameras: int = (await db.execute(
        select(func.count()).select_from(Camera)
        .where(Camera.status == CameraStatus.OFFLINE)
    )).scalar_one()

    # --- Incident counts -----------------------------------------------------
    active_incidents: int = (await db.execute(
        select(func.count()).select_from(Incident)
        .where(Incident.resolved_at.is_(None))
    )).scalar_one()

    critical_incidents: int = (await db.execute(
        select(func.count()).select_from(Incident)
        .where(
            Incident.severity == IncidentSeverity.CRITICAL,
            Incident.resolved_at.is_(None),
        )
    )).scalar_one()

    pending_verification: int = (await db.execute(
        select(func.count()).select_from(Incident)
        .where(Incident.verification_status == VerificationStatus.PENDING)
    )).scalar_one()

    resolved_incidents: int = (await db.execute(
        select(func.count()).select_from(Incident)
        .where(Incident.resolved_at.is_not(None))
    )).scalar_one()

    return DashboardOverviewResponse(
        total_cameras=total_cameras,
        connected_cameras=connected_cameras,
        offline_cameras=offline_cameras,
        active_incidents=active_incidents,
        critical_incidents=critical_incidents,
        pending_verification=pending_verification,
        resolved_incidents=resolved_incidents,
    )


# ---------------------------------------------------------------------------
# GET /api/dashboard/analytics
# ---------------------------------------------------------------------------

@router.get(
    "/analytics",
    response_model=AnalyticsResponse,
    summary="Analytics: severity/category breakdowns, response times, notification rates",
)
async def dashboard_analytics(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> AnalyticsResponse:
    """Return 30-day analytics: incident breakdowns, response-time stats, and
    notification delivery rates."""

    period_days = 30
    since = datetime.now(timezone.utc) - timedelta(days=period_days)

    # --- Incidents by severity -----------------------------------------------
    sev_rows = (await db.execute(
        select(Incident.severity, func.count().label("cnt"))
        .where(Incident.created_at >= since)
        .group_by(Incident.severity)
    )).all()
    incidents_by_severity = [
        SeverityCount(severity=str(row.severity.value if hasattr(row.severity, "value") else row.severity), count=row.cnt)
        for row in sev_rows
    ]

    # --- Incidents by category -----------------------------------------------
    cat_rows = (await db.execute(
        select(Incident.category, func.count().label("cnt"))
        .where(Incident.created_at >= since)
        .group_by(Incident.category)
    )).all()
    incidents_by_category = [
        CategoryCount(category=str(row.category.value if hasattr(row.category, "value") else row.category), count=row.cnt)
        for row in cat_rows
    ]

    # --- Daily incident trend (last 30 days) ---------------------------------
    today_start = datetime.now(timezone.utc).replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    incident_trend: list[TimeSeriesPoint] = []
    for days_back in range(period_days - 1, -1, -1):
        day_start = today_start - timedelta(days=days_back)
        day_end = day_start + timedelta(days=1)
        cnt = (await db.execute(
            select(func.count()).select_from(Incident)
            .where(Incident.created_at >= day_start, Incident.created_at < day_end)
        )).scalar_one()
        incident_trend.append(TimeSeriesPoint(timestamp=day_start, value=float(cnt)))

    # --- Response time statistics --------------------------------------------
    # "Response time" = seconds from incident created_at to resolved_at.
    # We only consider incidents resolved within the period that actually have
    # a resolved_at timestamp.
    resolved_rows = (await db.execute(
        select(Incident.created_at, Incident.resolved_at)
        .where(
            Incident.resolved_at.is_not(None),
            Incident.resolved_at >= since,
        )
    )).all()

    response_times: list[float] = []
    for row in resolved_rows:
        created = row.created_at
        resolved = row.resolved_at
        # Ensure both are timezone-aware before subtracting
        if created is not None and resolved is not None:
            if created.tzinfo is None:
                created = created.replace(tzinfo=timezone.utc)
            if resolved.tzinfo is None:
                resolved = resolved.replace(tzinfo=timezone.utc)
            delta = (resolved - created).total_seconds()
            if delta >= 0:
                response_times.append(delta)

    avg_response_time = sum(response_times) / len(response_times) if response_times else 0.0
    min_response_time = min(response_times) if response_times else 0.0
    max_response_time = max(response_times) if response_times else 0.0

    # --- Notification delivery rates -----------------------------------------
    notif_rows = (await db.execute(
        select(Notification.status, func.count().label("cnt"))
        .where(Notification.created_at >= since)
        .group_by(Notification.status)
    )).all()
    notif_stats: dict[str, int] = {
        str(row.status.value if hasattr(row.status, "value") else row.status): row.cnt
        for row in notif_rows
    }

    notification_total = sum(notif_stats.values())
    notification_delivered = notif_stats.get(NotificationStatus.DELIVERED.value, 0) + \
                             notif_stats.get(NotificationStatus.ACKNOWLEDGED.value, 0)

    delivery_rate = (
        round(notification_delivered / notification_total * 100, 2)
        if notification_total > 0
        else 0.0
    )

    return AnalyticsResponse(
        incidents_by_severity=incidents_by_severity,
        incidents_by_category=incidents_by_category,
        incident_trend=incident_trend,
        avg_response_time_seconds=round(avg_response_time, 2),
        min_response_time_seconds=round(min_response_time, 2),
        max_response_time_seconds=round(max_response_time, 2),
        notification_delivery_rate=delivery_rate,
        notification_total=notification_total,
        notification_delivered=notification_delivered,
        period_days=period_days,
    )
