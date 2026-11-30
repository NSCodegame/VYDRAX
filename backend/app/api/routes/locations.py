"""VYDRAX Location Routes.

Endpoints:
  GET    /api/locations                   — list all active locations
  POST   /api/locations                   — create a location (admin roles)
  GET    /api/locations/{id}              — get location by ID
  PUT    /api/locations/{id}              — update location (admin roles)
  DELETE /api/locations/{id}             — delete location (Super Administrator only)
  GET    /api/locations/{id}/cameras     — list cameras at a location

RBAC (R3.4, R1.4):
  Read             — all authenticated users
  Create / Update  — Security Administrator, Organisation Manager, Super Administrator
  Delete           — Super Administrator only
"""
import logging
from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user, get_db, require_role
from app.models.user import User
from app.schemas.camera import (
    CameraListResponse,
    CameraResponse,
    LocationCreate,
    LocationResponse,
    LocationUpdate,
)
from app.schemas.location import LocationListResponse
from app.services.audit_service import log_action
from app.services.camera_service import (
    create_location as svc_create_location,
    delete_location as svc_delete_location,
    get_location as svc_get_location,
    get_location_cameras as svc_get_location_cameras,
    list_locations as svc_list_locations,
    update_location as svc_update_location,
)

router = APIRouter()
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Role sets (R1.4 role names as seeded)
# ---------------------------------------------------------------------------

_READ_ROLES = [
    "Super Administrator",
    "Security Administrator",
    "Surveillance Operator",
    "Emergency Response Operator",
    "Organisation Manager",
    "Read-only Analyst",
]

_WRITE_ROLES = [
    "Super Administrator",
    "Security Administrator",
    "Organisation Manager",
]

_ADMIN_ONLY = [
    "Super Administrator",
]


# ---------------------------------------------------------------------------
# GET /api/locations
# ---------------------------------------------------------------------------

@router.get(
    "",
    response_model=LocationListResponse,
    summary="List all active locations",
    dependencies=[Depends(require_role(*_READ_ROLES))],
)
async def list_locations(
    org_id: Optional[str] = Query(None, description="Filter by organisation UUID"),
    db: AsyncSession = Depends(get_db),
):
    """Return all active locations, optionally filtered by organisation.

    Accessible by all authenticated users with Operator-level access and above.
    """
    locations = await svc_list_locations(db, org_id=org_id)
    return {"locations": locations, "total": len(locations)}


# ---------------------------------------------------------------------------
# POST /api/locations
# ---------------------------------------------------------------------------

@router.post(
    "",
    response_model=LocationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a location (admin/supervisor roles)",
    dependencies=[Depends(require_role(*_WRITE_ROLES))],
)
async def create_location(
    body: LocationCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Create a new location under the authenticated user's organisation.

    The organisation_id is derived from the requesting user's organisation.
    Restricted to Security Administrator, Organisation Manager, and
    Super Administrator.
    """
    org_id = str(current_user.organisation_id) if current_user.organisation_id else None
    loc = await svc_create_location(db, body, org_id=org_id)
    await log_action(
        db,
        "CREATE",
        "location",
        user_id=current_user.id,
        resource_id=loc.id,
        details={"name": loc.name},
    )
    await db.commit()
    return loc


# ---------------------------------------------------------------------------
# GET /api/locations/{id}
# ---------------------------------------------------------------------------

@router.get(
    "/{location_id}",
    response_model=LocationResponse,
    summary="Get location by ID",
    dependencies=[Depends(require_role(*_READ_ROLES))],
)
async def get_location(
    location_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Return full details for a single location.

    Raises 404 if the location does not exist.
    """
    return await svc_get_location(db, location_id)


# ---------------------------------------------------------------------------
# PUT /api/locations/{id}
# ---------------------------------------------------------------------------

@router.put(
    "/{location_id}",
    response_model=LocationResponse,
    summary="Update location (admin/supervisor roles)",
    dependencies=[Depends(require_role(*_WRITE_ROLES))],
)
async def update_location(
    location_id: str,
    body: LocationUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Apply a partial update to an existing location.

    Only provided (non-null) fields are changed.  Restricted to write-role
    users (Security Administrator, Organisation Manager, Super Administrator).
    """
    loc = await svc_update_location(db, location_id, body)
    await log_action(
        db,
        "UPDATE",
        "location",
        user_id=current_user.id,
        resource_id=location_id,
        details={"name": loc.name},
    )
    await db.commit()
    return loc


# ---------------------------------------------------------------------------
# DELETE /api/locations/{id}
# ---------------------------------------------------------------------------

@router.delete(
    "/{location_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete location (Super Administrator only)",
    dependencies=[Depends(require_role(*_ADMIN_ONLY))],
)
async def delete_location(
    location_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Permanently remove a location record.

    Restricted to Super Administrator.  Writes an audit entry before deletion.
    """
    await log_action(
        db,
        "DELETE",
        "location",
        user_id=current_user.id,
        resource_id=location_id,
    )
    await svc_delete_location(db, location_id)  # 404 guard + delete + commit


# ---------------------------------------------------------------------------
# GET /api/locations/{id}/cameras
# ---------------------------------------------------------------------------

@router.get(
    "/{location_id}/cameras",
    response_model=CameraListResponse,
    summary="List cameras at a location",
    dependencies=[Depends(require_role(*_READ_ROLES))],
)
async def list_location_cameras(
    location_id: str,
    cam_status: Optional[str] = Query(
        None,
        alias="status",
        description="Filter by camera status (ONLINE/OFFLINE/MAINTENANCE/ERROR)",
    ),
    db: AsyncSession = Depends(get_db),
):
    """Return all cameras registered at the given location.

    Raises 404 if the location does not exist.  Optionally filter by camera
    status.  Accessible by all authenticated users with Operator-level access
    and above.
    """
    cameras = await svc_get_location_cameras(db, location_id, status=cam_status)
    return {"cameras": cameras, "total": len(cameras)}
