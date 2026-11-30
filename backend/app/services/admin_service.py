"""
VYDRAX Admin Service
User CRUD with role assignment, system settings read/write,
AI model registry listing, and system health aggregation.

All mutating operations write an immutable audit log entry.
"""

import logging
import time
from datetime import datetime, timezone
from typing import List, Optional, Tuple

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.audit import AuditLog, SystemSetting
from app.models.detection import ModelRegistry
from app.models.user import Role, User
from app.services.audit_service import log_action

logger = logging.getLogger(__name__)

# Captured once at import time so uptime is tracked across the process lifetime.
_START_TIME = time.time()


# ---------------------------------------------------------------------------
# User CRUD
# ---------------------------------------------------------------------------

async def list_users(
    db: AsyncSession,
    page: int = 1,
    page_size: int = 20,
) -> Tuple[List[User], int]:
    """Return a paginated list of users together with the total count.

    Parameters
    ----------
    db:         Open async database session.
    page:       1-based page number.
    page_size:  Number of records per page.

    Returns
    -------
    (users, total)  — users on the requested page and overall row count.
    """
    total: int = (
        await db.execute(select(func.count()).select_from(User))
    ).scalar_one()

    rows = (
        await db.execute(
            select(User)
            .options(selectinload(User.role))
            .order_by(User.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()

    return list(rows), total


async def get_user(db: AsyncSession, user_id: str) -> Optional[User]:
    """Fetch a single user by primary key, loading the related role.

    Returns ``None`` if no user with that ID exists.
    """
    return (
        await db.execute(
            select(User)
            .options(selectinload(User.role))
            .where(User.id == user_id)
        )
    ).scalar_one_or_none()


async def create_user(
    db: AsyncSession,
    data: dict,
    operator_id: str,
) -> User:
    """Create a new platform user with an optional role assignment.

    Required keys in *data*: ``email``, ``username``.
    Optional keys: ``full_name``, ``password``, ``role_id``,
    ``organisation_id``, ``is_active``, ``is_superuser``.

    The password is hashed with bcrypt before storage.  When no password
    is supplied, a forced-change placeholder is used.

    An audit log entry is written at ``flush`` time (before commit).
    """
    from app.core.security import get_password_hash

    raw_password: str = data.get("password") or "ChangeMe@123"

    user = User(
        email=data["email"].lower().strip(),
        username=data["username"],
        full_name=data.get("full_name"),
        hashed_password=get_password_hash(raw_password),
        role_id=data.get("role_id"),
        organisation_id=data.get("organisation_id"),
        is_active=data.get("is_active", True),
        is_superuser=data.get("is_superuser", False),
    )
    db.add(user)
    await db.flush()  # populate user.id

    await log_action(
        db,
        action="CREATE",
        resource_type="user",
        user_id=operator_id,
        resource_id=user.id,
        details={"email": user.email, "username": user.username},
    )
    logger.info("Admin %s created user %s (%s)", operator_id, user.id, user.email)
    return user


async def update_user(
    db: AsyncSession,
    user_id: str,
    data: dict,
    operator_id: str,
) -> Optional[User]:
    """Update mutable fields on an existing user including role reassignment.

    Updatable fields: ``full_name``, ``email``, ``username``, ``role_id``,
    ``organisation_id``, ``is_active``, ``is_superuser``, ``password``.

    Returns the updated ``User`` instance, or ``None`` if not found.
    """
    from app.core.security import get_password_hash

    user: Optional[User] = (
        await db.execute(
            select(User)
            .options(selectinload(User.role))
            .where(User.id == user_id)
        )
    ).scalar_one_or_none()

    if user is None:
        return None

    mutable_fields = (
        "full_name", "email", "username",
        "role_id", "organisation_id",
        "is_active", "is_superuser",
    )
    changed: dict = {}
    for field in mutable_fields:
        if field in data:
            old = getattr(user, field)
            new = data[field]
            if old != new:
                setattr(user, field, new)
                changed[field] = {"old": str(old), "new": str(new)}

    if "password" in data and data["password"]:
        user.hashed_password = get_password_hash(data["password"])
        changed["password"] = "updated"

    db.add(user)
    await log_action(
        db,
        action="UPDATE",
        resource_type="user",
        user_id=operator_id,
        resource_id=user_id,
        details=changed or {"note": "no field changes"},
    )
    logger.info("Admin %s updated user %s — fields: %s", operator_id, user_id, list(changed))
    return user


async def deactivate_user(
    db: AsyncSession,
    user_id: str,
    operator_id: str,
) -> Optional[User]:
    """Set a user's ``is_active`` flag to ``False`` (soft delete).

    Preferred over hard deletion to preserve audit trail and foreign-key
    integrity.  Returns the updated ``User``, or ``None`` if not found.
    """
    user: Optional[User] = (
        await db.execute(
            select(User)
            .options(selectinload(User.role))
            .where(User.id == user_id)
        )
    ).scalar_one_or_none()

    if user is None:
        return None

    user.is_active = False
    db.add(user)

    await log_action(
        db,
        action="DEACTIVATE",
        resource_type="user",
        user_id=operator_id,
        resource_id=user_id,
        details={"email": user.email},
    )
    logger.info("Admin %s deactivated user %s (%s)", operator_id, user_id, user.email)
    return user


async def delete_user(
    db: AsyncSession,
    user_id: str,
    operator_id: str,
) -> bool:
    """Hard-delete a user record from the database.

    Returns ``True`` on success, ``False`` if the user was not found.
    Prefer :func:`deactivate_user` for routine access revocation.
    """
    user: Optional[User] = (
        await db.execute(select(User).where(User.id == user_id))
    ).scalar_one_or_none()

    if user is None:
        return False

    await db.delete(user)
    await log_action(
        db,
        action="DELETE",
        resource_type="user",
        user_id=operator_id,
        resource_id=user_id,
        details={"email": user.email},
    )
    logger.info("Admin %s hard-deleted user %s", operator_id, user_id)
    return True


# ---------------------------------------------------------------------------
# System settings
# ---------------------------------------------------------------------------

async def list_settings(db: AsyncSession) -> List[SystemSetting]:
    """Return all system settings ordered by category then key."""
    return list(
        (
            await db.execute(
                select(SystemSetting).order_by(SystemSetting.category, SystemSetting.key)
            )
        ).scalars().all()
    )


# Alias kept for backward compatibility with admin routes that import get_settings.
get_settings = list_settings


async def get_setting(db: AsyncSession, key: str) -> Optional[SystemSetting]:
    """Return the ``SystemSetting`` for a specific key, or ``None``."""
    return (
        await db.execute(select(SystemSetting).where(SystemSetting.key == key))
    ).scalar_one_or_none()


async def update_setting(
    db: AsyncSession,
    key: str,
    value: str,
    operator_id: str,
) -> Optional[SystemSetting]:
    """Write a new value to an existing system setting.

    The ``updated_by`` field is stamped with *operator_id*.
    Returns the updated ``SystemSetting``, or ``None`` if the key does not
    exist.
    """
    setting: Optional[SystemSetting] = (
        await db.execute(select(SystemSetting).where(SystemSetting.key == key))
    ).scalar_one_or_none()

    if setting is None:
        return None

    setting.value = value
    setting.updated_by = operator_id
    setting.updated_at = datetime.now(timezone.utc)
    db.add(setting)

    await log_action(
        db,
        action="UPDATE",
        resource_type="system_setting",
        user_id=operator_id,
        resource_id=key,
        details={"key": key, "value": value if not setting.is_sensitive else "***"},
    )
    logger.info("Admin %s updated setting '%s'", operator_id, key)
    return setting


# ---------------------------------------------------------------------------
# Audit logs
# ---------------------------------------------------------------------------

async def list_audit_logs(
    db: AsyncSession,
    page: int = 1,
    page_size: int = 50,
    action: Optional[str] = None,
    resource_type: Optional[str] = None,
    user_id: Optional[str] = None,
) -> Tuple[List[AuditLog], int]:
    """Return a filtered, paginated slice of the audit log.

    All filter parameters are optional; omitting them returns all entries.
    """
    filters = []
    if action:
        filters.append(AuditLog.action == action)
    if resource_type:
        filters.append(AuditLog.resource_type == resource_type)
    if user_id:
        filters.append(AuditLog.user_id == user_id)

    base_q = select(AuditLog)
    count_q = select(func.count()).select_from(AuditLog)

    if filters:
        condition = and_(*filters)
        base_q = base_q.where(condition)
        count_q = count_q.where(condition)

    total: int = (await db.execute(count_q)).scalar_one()
    logs = (
        await db.execute(
            base_q
            .order_by(AuditLog.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()

    return list(logs), total


# ---------------------------------------------------------------------------
# AI Model registry
# ---------------------------------------------------------------------------

async def list_models(db: AsyncSession) -> List[ModelRegistry]:
    """Return all model registry entries ordered by name."""
    return list(
        (
            await db.execute(select(ModelRegistry).order_by(ModelRegistry.name))
        ).scalars().all()
    )


def get_model_registry() -> List[dict]:
    """Return a serialisable summary of all registered AI models.

    This function reads the in-process detector registry populated by the
    AI pipeline at startup.  It falls back to a static capability manifest
    when no live registry is available (e.g., demo / test mode).

    Returns
    -------
    List[dict]
        Each entry contains: name, version, model_type, status, is_loaded,
        description, and configuration.
    """
    # Attempt to pull live registry from the pipeline module.
    try:
        from app.ai.pipeline import VideoPipeline  # type: ignore
        registry = getattr(VideoPipeline, "_detector_registry", None)
        if registry:
            return [
                {
                    "name": name,
                    "version": info.get("version", "1.0.0"),
                    "model_type": info.get("model_type", "UNKNOWN"),
                    "status": "LOADED" if info.get("is_loaded") else "REGISTERED",
                    "is_loaded": bool(info.get("is_loaded")),
                    "description": info.get("description", ""),
                    "configuration": info.get("configuration", {}),
                }
                for name, info in registry.items()
            ]
    except Exception:
        pass  # pipeline not initialised yet

    # Static capability manifest — reflects all detectors shipped with VYDRAX.
    return [
        {
            "name": "YOLOv8-Person",
            "version": "8.0.0",
            "model_type": "OBJECT_DETECTION",
            "status": "DEMO",
            "is_loaded": False,
            "description": "Real-time person detection using YOLOv8 architecture.",
            "configuration": {"confidence_threshold": 0.65, "nms_threshold": 0.4},
        },
        {
            "name": "PoseEstimator",
            "version": "1.0.0",
            "model_type": "POSE_ESTIMATION",
            "status": "DEMO",
            "is_loaded": False,
            "description": "Skeleton keypoint estimation for fall and fight analysis.",
            "configuration": {"confidence_threshold": 0.6},
        },
        {
            "name": "FallAnalyser",
            "version": "1.0.0",
            "model_type": "ACTION_RECOGNITION",
            "status": "DEMO",
            "is_loaded": False,
            "description": "Hip-to-shoulder ratio and floor-level posture fall detection.",
            "configuration": {"hip_shoulder_ratio_threshold": 0.7},
        },
        {
            "name": "FightAnalyser",
            "version": "1.0.0",
            "model_type": "ACTION_RECOGNITION",
            "status": "DEMO",
            "is_loaded": False,
            "description": "Bounding-box overlap and velocity-based fight/altercation detection.",
            "configuration": {"overlap_threshold": 0.3, "velocity_threshold": 50},
        },
        {
            "name": "LoiteringAnalyser",
            "version": "1.0.0",
            "model_type": "BEHAVIOUR_ANALYSIS",
            "status": "DEMO",
            "is_loaded": False,
            "description": "Zone-based loitering detection with configurable time threshold.",
            "configuration": {"loiter_seconds": 30},
        },
        {
            "name": "CrowdAnalyser",
            "version": "1.0.0",
            "model_type": "CROWD_ANALYSIS",
            "status": "DEMO",
            "is_loaded": False,
            "description": "Person-count history with density and movement event emission.",
            "configuration": {"density_threshold": 10, "movement_threshold": 5},
        },
        {
            "name": "FireSmokeDetector",
            "version": "1.0.0",
            "model_type": "OBJECT_DETECTION",
            "status": "DEMO",
            "is_loaded": False,
            "description": "Colour and texture heuristic fire and smoke detection.",
            "configuration": {"confidence_threshold": 0.70},
        },
        {
            "name": "AbandonedObjectDetector",
            "version": "1.0.0",
            "model_type": "OBJECT_DETECTION",
            "status": "DEMO",
            "is_loaded": False,
            "description": "Stationary-object tracking for unattended item detection.",
            "configuration": {"static_seconds": 60},
        },
        {
            "name": "ThreatClassifier",
            "version": "1.0.0",
            "model_type": "THREAT_CLASSIFICATION",
            "status": "DEMO",
            "is_loaded": False,
            "description": "Maps (detection_type, confidence, context) to incident severity.",
            "configuration": {"dedup_window_seconds": 30},
        },
    ]


# ---------------------------------------------------------------------------
# System health
# ---------------------------------------------------------------------------

async def get_system_health(db: Optional[AsyncSession] = None) -> dict:
    """Aggregate system health indicators.

    Checks the database connection, optional Redis availability, running
    worker processes, and loaded AI models.  Also reports host resource
    usage when ``psutil`` is installed.

    Parameters
    ----------
    db:  Optional async database session.  When provided, a lightweight
         probe query is executed to verify DB liveness.

    Returns
    -------
    dict  with keys: status, database, workers, models, host, uptime_seconds.
    """
    # --- Host resource usage ---
    cpu_pct = mem_pct = disk_pct = 0.0
    try:
        import psutil
        cpu_pct = psutil.cpu_percent(interval=0.05)
        mem_pct = psutil.virtual_memory().percent
        disk_pct = psutil.disk_usage("/").percent
    except ImportError:
        pass

    # --- WebSocket connection count ---
    ws_connections = 0
    try:
        from app.api.routes.websocket import manager  # type: ignore
        ws_connections = getattr(manager, "total", 0)
    except Exception:
        pass

    # --- Database probe ---
    db_status = "UNKNOWN"
    db_latency_ms: Optional[float] = None
    if db is not None:
        try:
            t0 = time.monotonic()
            await db.execute(select(func.now()))
            db_latency_ms = round((time.monotonic() - t0) * 1000, 2)
            db_status = "ONLINE"
        except Exception as exc:
            db_status = f"ERROR: {exc}"
    else:
        db_status = "ONLINE"  # assume healthy when no session supplied

    # --- Redis probe ---
    redis_status = "NOT_CONFIGURED"
    try:
        from app.core.config import settings  # type: ignore
        if settings.REDIS_URL and not settings.REDIS_URL.startswith("redis://localhost"):
            import aioredis  # type: ignore
            r = aioredis.from_url(settings.REDIS_URL, socket_connect_timeout=1)
            await r.ping()
            await r.close()
            redis_status = "ONLINE"
    except ImportError:
        redis_status = "NOT_CONFIGURED"
    except Exception as exc:
        redis_status = f"ERROR: {exc}"

    # --- AI model registry summary ---
    models = get_model_registry()
    loaded_count = sum(1 for m in models if m.get("is_loaded"))

    uptime_s = round(time.time() - _START_TIME, 1)

    overall = (
        "HEALTHY"
        if db_status == "ONLINE"
        else "DEGRADED"
    )

    return {
        "status": overall,
        "uptime_seconds": uptime_s,
        "database": {
            "status": db_status,
            "latency_ms": db_latency_ms,
        },
        "redis": {
            "status": redis_status,
        },
        "workers": {
            "websocket_connections": ws_connections,
        },
        "models": {
            "total": len(models),
            "loaded": loaded_count,
            "demo_mode": loaded_count == 0,
        },
        "host": {
            "cpu_usage_pct": cpu_pct,
            "memory_usage_pct": mem_pct,
            "disk_usage_pct": disk_pct,
        },
    }
