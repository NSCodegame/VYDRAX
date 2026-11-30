"""
VYDRAX Camera Service
Full CRUD for cameras and locations, plus connect_camera() and get_camera_stats().

All functions are async and use SQLAlchemy 2.0 AsyncSession patterns.
connect_camera() respects the DEMO_MODE setting from app.core.config.
"""

import logging
from datetime import datetime, timezone
from typing import Dict, List, Optional

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.models.camera import Camera, CameraStatus, CameraType
from app.models.organisation import Location
from app.schemas.camera import (
    CameraCreate,
    CameraUpdate,
    LocationCreate,
    LocationUpdate,
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Camera CRUD
# ---------------------------------------------------------------------------


async def list_cameras(
    db: AsyncSession,
    location_id: Optional[str] = None,
    status: Optional[str] = None,
    camera_type: Optional[str] = None,
    page: int = 1,
    page_size: int = 20,
) -> Dict:
    """Return a paginated list of cameras with optional filters.

    Supported filters:
    - location_id: only cameras belonging to this location
    - status: CameraStatus value (ONLINE / OFFLINE / MAINTENANCE / ERROR)
    - camera_type: CameraType value (IP / USB / RTSP / FILE)
    """
    q = select(Camera).options(selectinload(Camera.location))
    count_q = select(func.count()).select_from(Camera)

    filters = []
    if location_id:
        filters.append(Camera.location_id == location_id)
    if status:
        filters.append(Camera.status == status)
    if camera_type:
        filters.append(Camera.camera_type == camera_type)

    if filters:
        from sqlalchemy import and_
        q = q.where(and_(*filters))
        count_q = count_q.where(and_(*filters))

    total = (await db.execute(count_q)).scalar_one()
    cameras = (
        await db.execute(
            q.order_by(Camera.name)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()

    return {"cameras": list(cameras), "total": total}


async def get_camera(db: AsyncSession, camera_id: str) -> Camera:
    """Return a single camera by ID.

    Raises:
        HTTPException 404 — if camera does not exist.
    """
    result = await db.execute(
        select(Camera)
        .options(selectinload(Camera.location))
        .where(Camera.id == camera_id)
    )
    cam = result.scalar_one_or_none()
    if cam is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Camera '{camera_id}' not found",
        )
    return cam


async def create_camera(db: AsyncSession, camera_data: CameraCreate) -> Camera:
    """Create and persist a new camera record.

    Args:
        camera_data: Validated CameraCreate schema instance.

    Returns:
        The newly created Camera ORM object.
    """
    data = camera_data.model_dump(by_alias=False, exclude_none=False)
    cam = Camera(**data)
    db.add(cam)
    await db.commit()
    await db.refresh(cam)
    logger.info("Camera created: id=%s name=%s", cam.id, cam.name)
    return cam


async def update_camera(
    db: AsyncSession, camera_id: str, camera_data: CameraUpdate
) -> Camera:
    """Update an existing camera by ID.

    Only non-None fields in camera_data are applied, allowing partial updates.

    Raises:
        HTTPException 404 — if camera does not exist.
    """
    cam = await get_camera(db, camera_id)

    updates = camera_data.model_dump(by_alias=False, exclude_none=True)
    for field, value in updates.items():
        setattr(cam, field, value)

    cam.updated_at = datetime.now(timezone.utc)
    db.add(cam)
    await db.commit()
    await db.refresh(cam)
    logger.info("Camera updated: id=%s", camera_id)
    return cam


async def delete_camera(db: AsyncSession, camera_id: str) -> None:
    """Delete a camera by ID.

    Raises:
        HTTPException 404 — if camera does not exist.
    """
    cam = await get_camera(db, camera_id)
    await db.delete(cam)
    await db.commit()
    logger.info("Camera deleted: id=%s", camera_id)


async def connect_camera(db: AsyncSession, camera_id: str) -> Camera:
    """Attempt to connect a camera stream.

    Behaviour:
    - DEMO_MODE=True (default):  Immediately sets status → ONLINE and updates
      last_heartbeat for all camera types. No real network call is made.
    - DEMO_MODE=False: Performs a basic RTSP reachability test for IP/RTSP
      cameras. For USB and FILE types, sets ONLINE directly since no network
      handshake applies.

    Raises:
        HTTPException 404 — if camera does not exist.
        HTTPException 400 — if the RTSP connection test fails (non-demo only).
    """
    cam = await get_camera(db, camera_id)

    if settings.DEMO_MODE:
        cam.status = CameraStatus.ONLINE
        cam.last_heartbeat = datetime.now(timezone.utc)
        db.add(cam)
        await db.commit()
        await db.refresh(cam)
        logger.info("Camera %s set ONLINE (demo mode)", camera_id)
        return cam

    # --- Real mode: attempt a lightweight RTSP probe ---
    if cam.camera_type in (CameraType.IP, CameraType.RTSP):
        if not cam.stream_url:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Camera has no stream_url configured for connection test",
            )
        connected = await _probe_rtsp(cam.stream_url)
        if not connected:
            cam.status = CameraStatus.ERROR
            cam.last_heartbeat = datetime.now(timezone.utc)
            db.add(cam)
            await db.commit()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Could not reach stream at {cam.stream_url}",
            )

    cam.status = CameraStatus.ONLINE
    cam.last_heartbeat = datetime.now(timezone.utc)
    db.add(cam)
    await db.commit()
    await db.refresh(cam)
    logger.info("Camera %s connected (live mode)", camera_id)
    return cam


async def _probe_rtsp(stream_url: str) -> bool:
    """Non-blocking TCP reachability check for an RTSP/HTTP stream URL.

    Parses the URL and attempts a TCP handshake with a 3-second timeout.
    Returns True if the host/port is reachable, False otherwise.
    """
    import asyncio
    from urllib.parse import urlparse

    try:
        parsed = urlparse(stream_url)
        host = parsed.hostname
        port = parsed.port or (554 if parsed.scheme in ("rtsp", "rtsps") else 80)
        if not host:
            return False
        _, writer = await asyncio.wait_for(
            asyncio.open_connection(host, port), timeout=3.0
        )
        writer.close()
        await writer.wait_closed()
        return True
    except Exception as exc:  # noqa: BLE001
        logger.debug("RTSP probe failed for %s: %s", stream_url, exc)
        return False


async def get_camera_stats(db: AsyncSession) -> Dict:
    """Return aggregate counts broken down by CameraStatus.

    Returns a dict with keys:
        total, online, offline, maintenance, error
    """
    total = (await db.execute(select(func.count()).select_from(Camera))).scalar_one()
    online = (
        await db.execute(
            select(func.count())
            .select_from(Camera)
            .where(Camera.status == CameraStatus.ONLINE)
        )
    ).scalar_one()
    offline = (
        await db.execute(
            select(func.count())
            .select_from(Camera)
            .where(Camera.status == CameraStatus.OFFLINE)
        )
    ).scalar_one()
    maintenance = (
        await db.execute(
            select(func.count())
            .select_from(Camera)
            .where(Camera.status == CameraStatus.MAINTENANCE)
        )
    ).scalar_one()
    error = (
        await db.execute(
            select(func.count())
            .select_from(Camera)
            .where(Camera.status == CameraStatus.ERROR)
        )
    ).scalar_one()

    return {
        "total": total,
        "online": online,
        "offline": offline,
        "maintenance": maintenance,
        "error": error,
    }


# ---------------------------------------------------------------------------
# Location CRUD
# ---------------------------------------------------------------------------


async def list_locations(
    db: AsyncSession, org_id: Optional[str] = None
) -> List[Location]:
    """Return all active locations, optionally filtered by organisation.

    Args:
        org_id: If provided, only locations belonging to this organisation are
                returned.
    """
    q = select(Location).where(Location.is_active == True)  # noqa: E712
    if org_id:
        q = q.where(Location.organisation_id == org_id)
    result = await db.execute(q.order_by(Location.name))
    return list(result.scalars().all())


async def get_location(db: AsyncSession, location_id: str) -> Location:
    """Return a single location by ID.

    Raises:
        HTTPException 404 — if location does not exist.
    """
    result = await db.execute(
        select(Location).where(Location.id == location_id)
    )
    loc = result.scalar_one_or_none()
    if loc is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Location '{location_id}' not found",
        )
    return loc


async def create_location(
    db: AsyncSession,
    location_data: LocationCreate,
    org_id: str,
) -> Location:
    """Create a new location under the given organisation.

    Args:
        location_data: Validated LocationCreate schema instance.
        org_id: The organisation this location belongs to.

    Returns:
        The newly created Location ORM object.
    """
    data = location_data.model_dump(by_alias=False, exclude_none=False)
    loc = Location(**data, organisation_id=org_id)
    db.add(loc)
    await db.commit()
    await db.refresh(loc)
    logger.info("Location created: id=%s name=%s org=%s", loc.id, loc.name, org_id)
    return loc


async def update_location(
    db: AsyncSession,
    location_id: str,
    location_data: LocationUpdate,
) -> Location:
    """Update an existing location by ID.

    Only non-None fields in location_data are applied.

    Raises:
        HTTPException 404 — if location does not exist.
    """
    loc = await get_location(db, location_id)

    updates = location_data.model_dump(by_alias=False, exclude_none=True)
    for field, value in updates.items():
        setattr(loc, field, value)

    loc.updated_at = datetime.now(timezone.utc)
    db.add(loc)
    await db.commit()
    await db.refresh(loc)
    logger.info("Location updated: id=%s", location_id)
    return loc


async def delete_location(db: AsyncSession, location_id: str) -> None:
    """Delete a location by ID.

    Raises:
        HTTPException 404 — if location does not exist.
    """
    loc = await get_location(db, location_id)
    await db.delete(loc)
    await db.commit()
    logger.info("Location deleted: id=%s", location_id)


async def get_location_cameras(
    db: AsyncSession,
    location_id: str,
    status: Optional[str] = None,
) -> List[Camera]:
    """Return all cameras that belong to a given location.

    Args:
        location_id: UUID of the location to query.
        status: Optional CameraStatus filter (ONLINE / OFFLINE / MAINTENANCE / ERROR).

    Returns:
        Ordered list of Camera ORM objects for the location.

    Raises:
        HTTPException 404 — if the location does not exist.
    """
    # Validate location exists first
    await get_location(db, location_id)

    q = (
        select(Camera)
        .options(selectinload(Camera.location))
        .where(Camera.location_id == location_id)
    )
    if status:
        q = q.where(Camera.status == status)

    result = await db.execute(q.order_by(Camera.name))
    cameras = list(result.scalars().all())
    logger.debug(
        "get_location_cameras: location=%s status_filter=%s count=%d",
        location_id,
        status,
        len(cameras),
    )
    return cameras
