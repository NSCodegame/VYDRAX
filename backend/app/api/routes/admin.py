"""VYDRAX Administration Routes.

All endpoints require at minimum the Security Administrator role; several
destructive or sensitive operations are locked to Super Administrator only.

Endpoints
---------
GET    /api/admin/users                — paginated user list
POST   /api/admin/users                — create user with role assignment
PUT    /api/admin/users/{user_id}      — update user fields / role
DELETE /api/admin/users/{user_id}      — deactivate user (soft delete)

GET    /api/admin/settings             — list all system settings
PUT    /api/admin/settings             — bulk-update settings (key/value pairs)

GET    /api/admin/audit-logs           — paginated audit log with filters
GET    /api/admin/model-registry       — list registered AI models + status
GET    /api/admin/system-health        — aggregate system health metrics

RBAC
----
Most routes: Security Administrator, Super Administrator.
DELETE /users:  Super Administrator only.
"""
import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user, get_db, require_role
from app.models.user import User
from app.services.admin_service import (
    create_user,
    deactivate_user,
    get_model_registry,
    get_system_health,
    list_audit_logs,
    list_models,
    list_settings,
    list_users,
    update_setting,
    update_user,
)

router = APIRouter()
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Role sets
# ---------------------------------------------------------------------------

_ADMIN_ROLES = ["Super Administrator", "Security Administrator"]
_SUPER_ADMIN_ONLY = ["Super Administrator"]


# ---------------------------------------------------------------------------
# Request / response helpers
# ---------------------------------------------------------------------------

class UserCreateRequest(BaseModel):
    """Body for POST /api/admin/users."""

    email: EmailStr
    username: str = Field(..., min_length=2, max_length=100)
    full_name: Optional[str] = Field(default=None, max_length=255)
    password: Optional[str] = Field(default=None, min_length=8)
    role_id: Optional[str] = None
    organisation_id: Optional[str] = None
    is_active: bool = True
    is_superuser: bool = False


class UserUpdateRequest(BaseModel):
    """Body for PUT /api/admin/users/{user_id}."""

    email: Optional[EmailStr] = None
    username: Optional[str] = Field(default=None, min_length=2, max_length=100)
    full_name: Optional[str] = Field(default=None, max_length=255)
    password: Optional[str] = Field(default=None, min_length=8)
    role_id: Optional[str] = None
    organisation_id: Optional[str] = None
    is_active: Optional[bool] = None
    is_superuser: Optional[bool] = None


class SettingEntry(BaseModel):
    """A single key/value pair for bulk settings update."""

    key: str = Field(..., min_length=1, max_length=100)
    value: str = Field(..., max_length=2000)


class BulkSettingsUpdateRequest(BaseModel):
    """Body for PUT /api/admin/settings."""

    updates: List[SettingEntry] = Field(..., min_length=1)


# ---------------------------------------------------------------------------
# Serialisation helpers
# ---------------------------------------------------------------------------

def _serialize_user(u: User) -> dict:
    """Return a JSON-safe dict for a User ORM object."""
    return {
        "id": u.id,
        "email": u.email,
        "username": u.username,
        "full_name": u.full_name,
        "is_active": u.is_active,
        "is_superuser": u.is_superuser,
        "role_id": u.role_id,
        "role_name": u.role.name if u.role else None,
        "organisation_id": u.organisation_id,
        "last_login": u.last_login.isoformat() if u.last_login else None,
        "created_at": u.created_at.isoformat(),
    }


def _serialize_setting(s) -> dict:
    """Return a JSON-safe dict for a SystemSetting ORM object."""
    return {
        "id": s.id,
        "key": s.key,
        # Mask sensitive values so they never leave the server in plain text.
        "value": "***" if s.is_sensitive else s.value,
        "value_type": s.value_type,
        "category": s.category,
        "description": s.description,
        "is_sensitive": s.is_sensitive,
        "updated_at": s.updated_at.isoformat() if s.updated_at else None,
    }


def _serialize_audit_log(log) -> dict:
    """Return a JSON-safe dict for an AuditLog ORM object."""
    return {
        "id": log.id,
        "user_id": log.user_id,
        "action": log.action,
        "resource_type": log.resource_type,
        "resource_id": log.resource_id,
        "details": log.details,
        "ip_address": log.ip_address,
        "user_agent": log.user_agent,
        "created_at": log.created_at.isoformat(),
    }


def _serialize_db_model(m) -> dict:
    """Return a JSON-safe dict for a ModelRegistry ORM object."""
    return {
        "id": m.id,
        "name": m.name,
        "version": m.version,
        "model_type": m.model_type,
        "is_active": m.is_active,
        "is_loaded": m.is_loaded,
        "file_path": m.file_path,
        "configuration": m.configuration,
        "last_used": m.last_used.isoformat() if m.last_used else None,
    }


# ---------------------------------------------------------------------------
# User management endpoints
# ---------------------------------------------------------------------------

@router.get(
    "/users",
    summary="List all platform users (paginated)",
    dependencies=[Depends(require_role(*_ADMIN_ROLES))],
)
async def list_users_route(
    page: int = Query(1, ge=1, description="Page number (1-based)"),
    page_size: int = Query(20, ge=1, le=100, description="Results per page"),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Return a paginated list of all users with their role information.

    Accessible by Security Administrator and Super Administrator.
    """
    users, total = await list_users(db, page=page, page_size=page_size)
    return {
        "users": [_serialize_user(u) for u in users],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.post(
    "/users",
    status_code=status.HTTP_201_CREATED,
    summary="Create a new platform user",
    dependencies=[Depends(require_role(*_ADMIN_ROLES))],
)
async def create_user_route(
    body: UserCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Create a new user with optional role and organisation assignment.

    The password is bcrypt-hashed before storage.  When no password is
    provided a temporary placeholder (``ChangeMe@123``) is used and the
    user will be prompted to change it on first login.
    """
    user = await create_user(db, body.model_dump(), current_user.id)
    await db.commit()
    await db.refresh(user)
    logger.info("Admin %s created user %s", current_user.id, user.id)
    return _serialize_user(user)


@router.put(
    "/users/{user_id}",
    summary="Update user fields or role assignment",
    dependencies=[Depends(require_role(*_ADMIN_ROLES))],
)
async def update_user_route(
    user_id: str,
    body: UserUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Apply a partial update to an existing user.

    Only fields that are explicitly provided in the request body are changed.
    Raises 404 if no user with the given ID exists.
    """
    # Exclude unset fields so only intentional changes are applied.
    payload = body.model_dump(exclude_unset=True)
    user = await update_user(db, user_id, payload, current_user.id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    await db.commit()
    logger.info("Admin %s updated user %s", current_user.id, user_id)
    return _serialize_user(user)


@router.delete(
    "/users/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Deactivate a user (Super Administrator only)",
    dependencies=[Depends(require_role(*_SUPER_ADMIN_ONLY))],
)
async def deactivate_user_route(
    user_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Soft-delete a user by setting ``is_active = False``.

    Soft deletion preserves the audit trail and all foreign-key references.
    The user loses the ability to authenticate immediately.  Hard deletion
    is intentionally not exposed through the API.

    Raises 404 if no user with the given ID exists.
    Raises 400 if an administrator attempts to deactivate their own account.
    """
    if user_id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot deactivate your own account",
        )
    user = await deactivate_user(db, user_id, current_user.id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    await db.commit()
    logger.info("Admin %s deactivated user %s", current_user.id, user_id)


# ---------------------------------------------------------------------------
# System settings endpoints
# ---------------------------------------------------------------------------

@router.get(
    "/settings",
    summary="List all system settings",
    dependencies=[Depends(require_role(*_ADMIN_ROLES))],
)
async def get_settings_route(
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Return all system configuration settings grouped by category.

    Sensitive values (SMTP password, API keys, etc.) are masked as ``***``
    and must be updated blindly via the PUT endpoint.
    """
    settings = await list_settings(db)
    return {
        "settings": [_serialize_setting(s) for s in settings],
        "total": len(settings),
    }


@router.put(
    "/settings",
    summary="Bulk-update system settings",
    dependencies=[Depends(require_role(*_ADMIN_ROLES))],
)
async def update_settings_route(
    body: BulkSettingsUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Apply one or more setting updates in a single request.

    Each entry in ``updates`` must reference an existing setting key.
    Unknown keys are reported in ``not_found``; they do not cause the
    entire request to fail — all valid keys are still applied.

    Returns a summary of updated keys and any keys that were not found.
    """
    updated: List[str] = []
    not_found: List[str] = []

    for entry in body.updates:
        setting = await update_setting(db, entry.key, entry.value, current_user.id)
        if setting is None:
            not_found.append(entry.key)
        else:
            updated.append(entry.key)

    if updated:
        await db.commit()

    return {
        "updated": updated,
        "not_found": not_found,
        "message": (
            f"Updated {len(updated)} setting(s)."
            + (f" {len(not_found)} key(s) not found." if not_found else "")
        ),
    }


# ---------------------------------------------------------------------------
# Audit log endpoint
# ---------------------------------------------------------------------------

@router.get(
    "/audit-logs",
    summary="Retrieve paginated audit log with optional filters",
    dependencies=[Depends(require_role(*_ADMIN_ROLES))],
)
async def list_audit_logs_route(
    page: int = Query(1, ge=1, description="Page number (1-based)"),
    page_size: int = Query(50, ge=1, le=200, description="Results per page"),
    action: Optional[str] = Query(None, description="Filter by action type (e.g. LOGIN, CREATE)"),
    resource_type: Optional[str] = Query(None, description="Filter by resource type (e.g. user, camera)"),
    user_id: Optional[str] = Query(None, description="Filter by user UUID"),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Return a filtered, paginated slice of the immutable audit trail.

    All filter parameters are optional and may be combined.  Results are
    ordered newest-first.
    """
    logs, total = await list_audit_logs(
        db,
        page=page,
        page_size=page_size,
        action=action,
        resource_type=resource_type,
        user_id=user_id,
    )
    return {
        "logs": [_serialize_audit_log(log) for log in logs],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


# ---------------------------------------------------------------------------
# AI model registry endpoint
# ---------------------------------------------------------------------------

@router.get(
    "/model-registry",
    summary="List registered AI models and their runtime status",
    dependencies=[Depends(require_role(*_ADMIN_ROLES))],
)
async def model_registry_route(
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Return a merged view of database-registered models and the in-process
    detector registry.

    Database records (if any) are returned first so live deployment metadata
    takes precedence.  When no database records exist the static capability
    manifest from ``admin_service.get_model_registry()`` is used, ensuring
    this endpoint is always useful even in a fresh demo environment.
    """
    db_models = await list_models(db)

    if db_models:
        models_payload: List[Dict[str, Any]] = [_serialize_db_model(m) for m in db_models]
    else:
        # Fall back to in-process registry / static manifest.
        models_payload = get_model_registry()

    return {
        "models": models_payload,
        "total": len(models_payload),
        "source": "database" if db_models else "registry",
    }


# ---------------------------------------------------------------------------
# System health endpoint
# ---------------------------------------------------------------------------

@router.get(
    "/system-health",
    summary="Aggregate system health metrics",
    dependencies=[Depends(require_role(*_ADMIN_ROLES))],
)
async def system_health_route(
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Return a comprehensive health snapshot of the platform.

    Checks the following subsystems and returns their status:

    * **database** — connection probe with round-trip latency
    * **redis** — ping if configured
    * **workers** — active WebSocket connections
    * **models** — loaded count vs total registered
    * **host** — CPU / memory / disk usage (requires ``psutil``)

    Overall ``status`` is ``"HEALTHY"`` when the database is reachable,
    ``"DEGRADED"`` otherwise.
    """
    return await get_system_health(db)
