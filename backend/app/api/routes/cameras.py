"""VYDRAX Camera Routes.

Endpoints:
  GET    /api/cameras                  — paginated list (operators and above)
  POST   /api/cameras                  — create camera (admin/security-admin)
  GET    /api/cameras/{id}             — get camera by ID (operators and above)
  PUT    /api/cameras/{id}             — update camera (admin/security-admin)
  DELETE /api/cameras/{id}             — delete camera (Super Administrator only)
  POST   /api/cameras/{id}/connect     — trigger connect_camera() (operators and above)
  GET    /api/cameras/{id}/status      — return current status (operators and above)

RBAC (R3, R1.4):
  Read / connect  — Surveillance Operator, Emergency Response Operator,
                    Security Administrator, Organisation Manager,
                    Read-only Analyst, Super Administrator
  Create / Update — Security Administrator, Organisation Manager,
                    Super Administrator
  Delete          — Super Administrator only
"""
import logging
from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user, get_db, require_role
from app.models.user import User
from app.schemas.camera import (
    CameraCreate,
    CameraListResponse,
    CameraResponse,
    CameraUpdate,
)
from app.services.audit_service import log_action
from app.services.camera_service import (
    connect_camera as svc_connect_camera,
    create_camera as svc_create_camera,
    delete_camera as svc_delete_camera,
    get_camera as svc_get_camera,
    list_cameras as svc_list_cameras,
    update_camera as svc_update_camera,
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
# GET /api/cameras
# ---------------------------------------------------------------------------

@router.get(
    "",
    response_model=CameraListResponse,
    summary="List cameras (paginated)",
    dependencies=[Depends(require_role(*_READ_ROLES))],
)
async def list_cameras(
    location_id: Optional[str] = Query(None, description="Filter by location UUID"),
    cam_status: Optional[str] = Query(None, alias="status", description="Filter by status (ONLINE/OFFLINE/MAINTENANCE/ERROR)"),
    cam_type: Optional[str] = Query(None, alias="type", description="Filter by type (IP/USB/RTSP/FILE)"),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Results per page"),
    db: AsyncSession = Depends(get_db),
):
    """Return a paginated, optionally filtered list of cameras.

    Accessible by all authenticated users with Operator-level access and above.
    """
    result = await svc_list_cameras(
        db,
        location_id=location_id,
        status=cam_status,
        camera_type=cam_type,
        page=page,
        page_size=page_size,
    )
    return result


# ---------------------------------------------------------------------------
# POST /api/cameras
# ---------------------------------------------------------------------------

@router.post(
    "",
    response_model=CameraResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a camera (admin/supervisor roles)",
    dependencies=[Depends(require_role(*_WRITE_ROLES))],
)
async def create_camera(
    body: CameraCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Register a new camera.

    Restricted to Security Administrator, Organisation Manager, and
    Super Administrator (R3.1 write path).
    """
    cam = await svc_create_camera(db, body)
    await log_action(
        db,
        "CREATE",
        "camera",
        user_id=current_user.id,
        resource_id=cam.id,
        details={"name": cam.name},
    )
    await db.commit()
    return cam


# ---------------------------------------------------------------------------
# GET /api/cameras/{id}
# ---------------------------------------------------------------------------

@router.get(
    "/{camera_id}",
    response_model=CameraResponse,
    summary="Get camera by ID",
    dependencies=[Depends(require_role(*_READ_ROLES))],
)
async def get_camera(
    camera_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Return full details for a single camera.

    Raises 404 if the camera does not exist.
    """
    return await svc_get_camera(db, camera_id)


# ---------------------------------------------------------------------------
# PUT /api/cameras/{id}
# ---------------------------------------------------------------------------

@router.put(
    "/{camera_id}",
    response_model=CameraResponse,
    summary="Update camera (admin/supervisor roles)",
    dependencies=[Depends(require_role(*_WRITE_ROLES))],
)
async def update_camera(
    camera_id: str,
    body: CameraUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Apply a partial update to an existing camera.

    Only provided (non-null) fields are changed.  Restricted to write-role
    users (Security Administrator, Organisation Manager, Super Administrator).
    """
    cam = await svc_update_camera(db, camera_id, body)
    await log_action(
        db,
        "UPDATE",
        "camera",
        user_id=current_user.id,
        resource_id=camera_id,
    )
    await db.commit()
    return cam


# ---------------------------------------------------------------------------
# DELETE /api/cameras/{id}
# ---------------------------------------------------------------------------

@router.delete(
    "/{camera_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete camera (Super Administrator only)",
    dependencies=[Depends(require_role(*_ADMIN_ONLY))],
)
async def delete_camera(
    camera_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Permanently remove a camera record.

    Restricted to Super Administrator.  Writes an audit entry before deletion.
    """
    # log_action stages an audit entry in the session; svc_delete_camera then
    # deletes the camera and calls db.commit(), which flushes both together.
    await log_action(
        db,
        "DELETE",
        "camera",
        user_id=current_user.id,
        resource_id=camera_id,
    )
    await svc_delete_camera(db, camera_id)  # 404 guard + delete + commit


# ---------------------------------------------------------------------------
# POST /api/cameras/{id}/connect
# ---------------------------------------------------------------------------

@router.post(
    "/{camera_id}/connect",
    response_model=CameraResponse,
    summary="Connect camera stream",
    dependencies=[Depends(require_role(*_READ_ROLES))],
)
async def connect_camera(
    camera_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Trigger a connection attempt for the camera.

    In DEMO_MODE (default) the camera is immediately set to ONLINE.
    In live mode a TCP probe is attempted against the stream URL.

    Accessible by Operator-level users and above (they need to be able to
    activate cameras from the surveillance page).
    """
    cam = await svc_connect_camera(db, camera_id)
    await log_action(
        db,
        "CONNECT",
        "camera",
        user_id=current_user.id,
        resource_id=camera_id,
        details={"status": cam.status},
    )
    # svc_connect_camera already commits; commit audit only.
    await db.commit()
    return cam


# ---------------------------------------------------------------------------
# GET /api/cameras/{id}/status
# ---------------------------------------------------------------------------

@router.get(
    "/{camera_id}/status",
    summary="Get camera connection status",
    dependencies=[Depends(require_role(*_READ_ROLES))],
)
async def camera_status(
    camera_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Return the current operational status of a camera.

    Returns a lightweight dict (no full camera object) for fast polling.
    """
    cam = await svc_get_camera(db, camera_id)
    return {
        "camera_id": camera_id,
        "status": cam.status,
        "last_heartbeat": cam.last_heartbeat.isoformat() if cam.last_heartbeat else None,
        "is_recording": cam.is_recording,
    }
