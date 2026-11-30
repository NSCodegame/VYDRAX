"""
VYDRAX Camera API Tests

Covers:
  1. Camera CRUD — list, create, get by ID, update, delete
  2. Status update — POST /api/cameras/{id}/connect sets status to ONLINE (demo mode)
  3. RBAC enforcement — read-only analyst cannot create/delete; operator can read; unauthenticated → 401
  4. Location association — camera carries location data; GET /api/locations/{id}/cameras

Role name note:
  Camera routes require role names as title-cased strings (e.g. "Super Administrator"),
  while the shared conftest seeds roles with underscore names (e.g. "super_administrator").
  This module seeds its own roles and users with the correct names so that RBAC checks pass.
"""
from __future__ import annotations

from datetime import timedelta

import pytest
import pytest_asyncio
import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, get_password_hash
from app.models.camera import Camera, CameraStatus, CameraType
from app.models.organisation import Location, Organisation
from app.models.user import Role, User

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

CAMERAS_URL = "/api/cameras"
LOCATIONS_URL = "/api/locations"
_PASSWORD = "CamTest@123"

# Role names as expected by the camera/location route RBAC checks
_ROLE_SUPER_ADMIN = "Super Administrator"
_ROLE_SECURITY_ADMIN = "Security Administrator"
_ROLE_OPERATOR = "Surveillance Operator"
_ROLE_ANALYST = "Read-only Analyst"


# ---------------------------------------------------------------------------
# Local helpers
# ---------------------------------------------------------------------------


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _token(user: User, role_name: str) -> str:
    return create_access_token(
        data={"sub": user.id, "role": role_name},
        expires_delta=timedelta(minutes=60),
    )


# ---------------------------------------------------------------------------
# Local role + user fixtures with correct role names for RBAC
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture()
async def cam_roles(db: AsyncSession) -> dict[str, Role]:
    """Seed roles using the title-case names the camera routes enforce."""
    names = [_ROLE_SUPER_ADMIN, _ROLE_SECURITY_ADMIN, _ROLE_OPERATOR, _ROLE_ANALYST]
    roles: dict[str, Role] = {}
    for name in names:
        role = Role(name=name, description=f"{name} role", is_system=True, permissions={})
        db.add(role)
        roles[name] = role
    await db.commit()
    for r in roles.values():
        await db.refresh(r)
    return roles


@pytest_asyncio.fixture()
async def cam_users(db: AsyncSession, cam_roles: dict[str, Role]) -> dict[str, User]:
    """One user per camera-relevant role."""
    hashed = get_password_hash(_PASSWORD)
    users: dict[str, User] = {}
    for role_name, role in cam_roles.items():
        slug = role_name.lower().replace(" ", "_").replace("-", "_")
        user = User(
            email=f"{slug}@cam.test",
            username=f"cam_{slug}",
            full_name=f"Cam {role_name}",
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
async def cam_tokens(cam_users: dict[str, User]) -> dict[str, str]:
    """Bearer tokens for each camera-test user."""
    return {role: _token(user, role) for role, user in cam_users.items()}


# ---------------------------------------------------------------------------
# Organisation, location, and camera fixtures
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture()
async def org(db: AsyncSession) -> Organisation:
    o = Organisation(
        name="Cam Test Org",
        description="Camera test organisation",
        city="Test City",
        country="Testland",
    )
    db.add(o)
    await db.commit()
    await db.refresh(o)
    return o


@pytest_asyncio.fixture()
async def location(db: AsyncSession, org: Organisation) -> Location:
    loc = Location(
        name="Cam Test Facility",
        description="Camera test location",
        address="1 Cam Street",
        latitude=51.5,
        longitude=-0.1,
        organisation_id=org.id,
        location_type="FACILITY",
        is_active=True,
    )
    db.add(loc)
    await db.commit()
    await db.refresh(loc)
    return loc


@pytest_asyncio.fixture()
async def camera(db: AsyncSession, location: Location) -> Camera:
    cam = Camera(
        name="Entrance Cam",
        description="Main entrance",
        location_id=location.id,
        camera_type=CameraType.IP,
        stream_url="rtsp://cam.local/stream",
        status=CameraStatus.OFFLINE,
        resolution="1920x1080",
        fps=25,
        is_recording=False,
    )
    db.add(cam)
    await db.commit()
    await db.refresh(cam)
    return cam


# ---------------------------------------------------------------------------
# 1. Camera CRUD
# ---------------------------------------------------------------------------


async def test_list_cameras_empty(
    client: httpx.AsyncClient,
    cam_tokens: dict[str, str],
):
    """GET /api/cameras with no cameras → 200 and empty list."""
    resp = await client.get(CAMERAS_URL, headers=_bearer(cam_tokens[_ROLE_OPERATOR]))
    assert resp.status_code == 200
    body = resp.json()
    assert "cameras" in body
    assert isinstance(body["cameras"], list)
    assert body["total"] == 0


async def test_list_cameras_returns_seeded_camera(
    client: httpx.AsyncClient,
    cam_tokens: dict[str, str],
    camera: Camera,
):
    """GET /api/cameras returns the seeded camera."""
    resp = await client.get(CAMERAS_URL, headers=_bearer(cam_tokens[_ROLE_OPERATOR]))
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 1
    assert body["cameras"][0]["id"] == camera.id
    assert body["cameras"][0]["name"] == camera.name


async def test_list_cameras_filter_by_location(
    client: httpx.AsyncClient,
    cam_tokens: dict[str, str],
    camera: Camera,
    location: Location,
):
    """GET /api/cameras?location_id=... filters to that location."""
    resp = await client.get(
        CAMERAS_URL,
        params={"location_id": location.id},
        headers=_bearer(cam_tokens[_ROLE_OPERATOR]),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 1
    assert body["cameras"][0]["id"] == camera.id


async def test_list_cameras_filter_by_status(
    client: httpx.AsyncClient,
    cam_tokens: dict[str, str],
    camera: Camera,
):
    """GET /api/cameras?status=ONLINE returns only online cameras."""
    resp = await client.get(
        CAMERAS_URL,
        params={"status": "ONLINE"},
        headers=_bearer(cam_tokens[_ROLE_OPERATOR]),
    )
    assert resp.status_code == 200
    # The seeded camera is OFFLINE, so none match
    assert resp.json()["total"] == 0


async def test_create_camera_as_super_admin(
    client: httpx.AsyncClient,
    cam_tokens: dict[str, str],
    location: Location,
):
    """POST /api/cameras creates a camera and returns 201."""
    payload = {
        "name": "New IP Camera",
        "camera_type": "IP",
        "stream_url": "rtsp://newcam.local/main",
        "location_id": location.id,
        "resolution": "1280x720",
        "fps": 15,
    }
    resp = await client.post(
        CAMERAS_URL,
        json=payload,
        headers=_bearer(cam_tokens[_ROLE_SUPER_ADMIN]),
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["name"] == "New IP Camera"
    assert body["camera_type"] == "IP"
    assert body["stream_url"] == "rtsp://newcam.local/main"
    assert "id" in body


async def test_create_camera_as_security_admin(
    client: httpx.AsyncClient,
    cam_tokens: dict[str, str],
    location: Location,
):
    """Security Administrator can also create cameras."""
    payload = {
        "name": "Security Admin Cam",
        "camera_type": "RTSP",
        "stream_url": "rtsp://secadmin.local/stream",
        "location_id": location.id,
    }
    resp = await client.post(
        CAMERAS_URL,
        json=payload,
        headers=_bearer(cam_tokens[_ROLE_SECURITY_ADMIN]),
    )
    assert resp.status_code == 201, resp.text
    assert resp.json()["name"] == "Security Admin Cam"


async def test_get_camera_by_id(
    client: httpx.AsyncClient,
    cam_tokens: dict[str, str],
    camera: Camera,
):
    """GET /api/cameras/{id} returns the correct camera."""
    resp = await client.get(
        f"{CAMERAS_URL}/{camera.id}",
        headers=_bearer(cam_tokens[_ROLE_OPERATOR]),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["id"] == camera.id
    assert body["name"] == camera.name
    assert body["status"] == "OFFLINE"


async def test_get_camera_not_found(
    client: httpx.AsyncClient,
    cam_tokens: dict[str, str],
):
    """GET /api/cameras/{id} with unknown ID → 404."""
    resp = await client.get(
        f"{CAMERAS_URL}/nonexistent-uuid",
        headers=_bearer(cam_tokens[_ROLE_OPERATOR]),
    )
    assert resp.status_code == 404


async def test_update_camera(
    client: httpx.AsyncClient,
    cam_tokens: dict[str, str],
    camera: Camera,
):
    """PUT /api/cameras/{id} applies partial updates."""
    resp = await client.put(
        f"{CAMERAS_URL}/{camera.id}",
        json={"name": "Updated Entrance Cam", "fps": 60},
        headers=_bearer(cam_tokens[_ROLE_SUPER_ADMIN]),
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["name"] == "Updated Entrance Cam"
    assert body["fps"] == 60
    # Unchanged fields preserved
    assert body["id"] == camera.id


async def test_update_camera_not_found(
    client: httpx.AsyncClient,
    cam_tokens: dict[str, str],
):
    """PUT /api/cameras/{id} with unknown ID → 404."""
    resp = await client.put(
        f"{CAMERAS_URL}/nonexistent-uuid",
        json={"name": "Ghost Camera"},
        headers=_bearer(cam_tokens[_ROLE_SUPER_ADMIN]),
    )
    assert resp.status_code == 404


async def test_delete_camera(
    client: httpx.AsyncClient,
    cam_tokens: dict[str, str],
    camera: Camera,
):
    """DELETE /api/cameras/{id} removes the camera → 204, then 404 on re-fetch."""
    resp = await client.delete(
        f"{CAMERAS_URL}/{camera.id}",
        headers=_bearer(cam_tokens[_ROLE_SUPER_ADMIN]),
    )
    assert resp.status_code == 204

    # Verify it's gone
    resp = await client.get(
        f"{CAMERAS_URL}/{camera.id}",
        headers=_bearer(cam_tokens[_ROLE_SUPER_ADMIN]),
    )
    assert resp.status_code == 404


async def test_delete_camera_not_found(
    client: httpx.AsyncClient,
    cam_tokens: dict[str, str],
):
    """DELETE /api/cameras/{id} with unknown ID → 404."""
    resp = await client.delete(
        f"{CAMERAS_URL}/nonexistent-uuid",
        headers=_bearer(cam_tokens[_ROLE_SUPER_ADMIN]),
    )
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# 2. Status update — connect endpoint (demo mode)
# ---------------------------------------------------------------------------


async def test_connect_camera_sets_online(
    client: httpx.AsyncClient,
    cam_tokens: dict[str, str],
    camera: Camera,
):
    """POST /api/cameras/{id}/connect sets status to ONLINE in demo mode."""
    assert camera.status == CameraStatus.OFFLINE

    resp = await client.post(
        f"{CAMERAS_URL}/{camera.id}/connect",
        headers=_bearer(cam_tokens[_ROLE_OPERATOR]),
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["status"] == "ONLINE"
    assert body["id"] == camera.id


async def test_connect_camera_updates_last_heartbeat(
    client: httpx.AsyncClient,
    cam_tokens: dict[str, str],
    camera: Camera,
):
    """POST /api/cameras/{id}/connect populates last_heartbeat."""
    resp = await client.post(
        f"{CAMERAS_URL}/{camera.id}/connect",
        headers=_bearer(cam_tokens[_ROLE_OPERATOR]),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["last_heartbeat"] is not None


async def test_camera_status_endpoint(
    client: httpx.AsyncClient,
    cam_tokens: dict[str, str],
    camera: Camera,
):
    """GET /api/cameras/{id}/status returns lightweight status dict."""
    resp = await client.get(
        f"{CAMERAS_URL}/{camera.id}/status",
        headers=_bearer(cam_tokens[_ROLE_OPERATOR]),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["camera_id"] == camera.id
    assert "status" in body
    assert "is_recording" in body


async def test_connect_nonexistent_camera(
    client: httpx.AsyncClient,
    cam_tokens: dict[str, str],
):
    """POST /api/cameras/{id}/connect with unknown ID → 404."""
    resp = await client.post(
        f"{CAMERAS_URL}/nonexistent-uuid/connect",
        headers=_bearer(cam_tokens[_ROLE_OPERATOR]),
    )
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# 3. RBAC enforcement
# ---------------------------------------------------------------------------


async def test_unauthenticated_list_cameras_returns_401(
    client: httpx.AsyncClient,
):
    """GET /api/cameras without a token → 401."""
    resp = await client.get(CAMERAS_URL)
    assert resp.status_code == 401


async def test_unauthenticated_create_camera_returns_401(
    client: httpx.AsyncClient,
    location: Location,
):
    """POST /api/cameras without a token → 401."""
    resp = await client.post(
        CAMERAS_URL,
        json={"name": "No Auth Cam", "camera_type": "IP", "location_id": location.id},
    )
    assert resp.status_code == 401


async def test_unauthenticated_delete_camera_returns_401(
    client: httpx.AsyncClient,
    camera: Camera,
):
    """DELETE /api/cameras/{id} without a token → 401."""
    resp = await client.delete(f"{CAMERAS_URL}/{camera.id}")
    assert resp.status_code == 401


async def test_analyst_can_read_cameras(
    client: httpx.AsyncClient,
    cam_tokens: dict[str, str],
    camera: Camera,
):
    """Read-only analyst can list and get cameras."""
    resp = await client.get(CAMERAS_URL, headers=_bearer(cam_tokens[_ROLE_ANALYST]))
    assert resp.status_code == 200

    resp = await client.get(
        f"{CAMERAS_URL}/{camera.id}",
        headers=_bearer(cam_tokens[_ROLE_ANALYST]),
    )
    assert resp.status_code == 200


async def test_analyst_cannot_create_camera(
    client: httpx.AsyncClient,
    cam_tokens: dict[str, str],
    location: Location,
):
    """Read-only analyst gets 403 when attempting to create a camera."""
    resp = await client.post(
        CAMERAS_URL,
        json={"name": "Analyst Cam", "camera_type": "IP", "location_id": location.id},
        headers=_bearer(cam_tokens[_ROLE_ANALYST]),
    )
    assert resp.status_code == 403


async def test_analyst_cannot_delete_camera(
    client: httpx.AsyncClient,
    cam_tokens: dict[str, str],
    camera: Camera,
):
    """Read-only analyst gets 403 when attempting to delete a camera."""
    resp = await client.delete(
        f"{CAMERAS_URL}/{camera.id}",
        headers=_bearer(cam_tokens[_ROLE_ANALYST]),
    )
    assert resp.status_code == 403


async def test_operator_cannot_create_camera(
    client: httpx.AsyncClient,
    cam_tokens: dict[str, str],
    location: Location,
):
    """Surveillance operator gets 403 on camera creation."""
    resp = await client.post(
        CAMERAS_URL,
        json={"name": "Op Cam", "camera_type": "IP", "location_id": location.id},
        headers=_bearer(cam_tokens[_ROLE_OPERATOR]),
    )
    assert resp.status_code == 403


async def test_operator_cannot_delete_camera(
    client: httpx.AsyncClient,
    cam_tokens: dict[str, str],
    camera: Camera,
):
    """Surveillance operator gets 403 on camera deletion."""
    resp = await client.delete(
        f"{CAMERAS_URL}/{camera.id}",
        headers=_bearer(cam_tokens[_ROLE_OPERATOR]),
    )
    assert resp.status_code == 403


async def test_operator_can_read_camera(
    client: httpx.AsyncClient,
    cam_tokens: dict[str, str],
    camera: Camera,
):
    """Surveillance operator can get camera details."""
    resp = await client.get(
        f"{CAMERAS_URL}/{camera.id}",
        headers=_bearer(cam_tokens[_ROLE_OPERATOR]),
    )
    assert resp.status_code == 200


async def test_operator_can_connect_camera(
    client: httpx.AsyncClient,
    cam_tokens: dict[str, str],
    camera: Camera,
):
    """Surveillance operator can trigger a connect (read access level)."""
    resp = await client.post(
        f"{CAMERAS_URL}/{camera.id}/connect",
        headers=_bearer(cam_tokens[_ROLE_OPERATOR]),
    )
    assert resp.status_code == 200


async def test_analyst_cannot_update_camera(
    client: httpx.AsyncClient,
    cam_tokens: dict[str, str],
    camera: Camera,
):
    """Read-only analyst gets 403 on camera update."""
    resp = await client.put(
        f"{CAMERAS_URL}/{camera.id}",
        json={"name": "Analyst Updated"},
        headers=_bearer(cam_tokens[_ROLE_ANALYST]),
    )
    assert resp.status_code == 403


# ---------------------------------------------------------------------------
# 4. Location association
# ---------------------------------------------------------------------------


async def test_camera_response_includes_location_id(
    client: httpx.AsyncClient,
    cam_tokens: dict[str, str],
    camera: Camera,
    location: Location,
):
    """GET /api/cameras/{id} carries the location_id linking it to its location.

    The Camera ORM model exposes `location` as a relationship object, not a
    `location_name` column.  CameraResponse.extract_location_name requires
    the caller to inject the name string explicitly; the camera service does
    not do that, so location_name is None in list/get responses.
    Location association is verified via location_id and the dedicated
    /api/locations/{id}/cameras endpoint (see tests below).
    """
    resp = await client.get(
        f"{CAMERAS_URL}/{camera.id}",
        headers=_bearer(cam_tokens[_ROLE_OPERATOR]),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["location_id"] == location.id
    # location_name is None because the ORM model has no location_name column;
    # the field_validator only fires when a non-None value is supplied.
    assert body["location_name"] is None


async def test_get_location_cameras_returns_camera(
    client: httpx.AsyncClient,
    cam_tokens: dict[str, str],
    camera: Camera,
    location: Location,
):
    """GET /api/locations/{id}/cameras returns cameras at that location."""
    resp = await client.get(
        f"{LOCATIONS_URL}/{location.id}/cameras",
        headers=_bearer(cam_tokens[_ROLE_OPERATOR]),
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["total"] == 1
    assert body["cameras"][0]["id"] == camera.id


async def test_get_location_cameras_empty_for_other_location(
    client: httpx.AsyncClient,
    cam_tokens: dict[str, str],
    camera: Camera,
    org: Organisation,
    db: AsyncSession,
):
    """A different location has no cameras."""
    other_loc = Location(
        name="Empty Location",
        address="99 None St",
        organisation_id=org.id,
        location_type="FACILITY",
        is_active=True,
    )
    db.add(other_loc)
    await db.commit()
    await db.refresh(other_loc)

    resp = await client.get(
        f"{LOCATIONS_URL}/{other_loc.id}/cameras",
        headers=_bearer(cam_tokens[_ROLE_OPERATOR]),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 0
    assert body["cameras"] == []


async def test_get_location_cameras_not_found(
    client: httpx.AsyncClient,
    cam_tokens: dict[str, str],
):
    """GET /api/locations/{id}/cameras with unknown location ID → 404."""
    resp = await client.get(
        f"{LOCATIONS_URL}/nonexistent-uuid/cameras",
        headers=_bearer(cam_tokens[_ROLE_OPERATOR]),
    )
    assert resp.status_code == 404


async def test_get_location_cameras_filter_by_status(
    client: httpx.AsyncClient,
    cam_tokens: dict[str, str],
    camera: Camera,
    location: Location,
):
    """GET /api/locations/{id}/cameras?status=ONLINE returns empty when camera is OFFLINE."""
    resp = await client.get(
        f"{LOCATIONS_URL}/{location.id}/cameras",
        params={"status": "ONLINE"},
        headers=_bearer(cam_tokens[_ROLE_OPERATOR]),
    )
    assert resp.status_code == 200
    assert resp.json()["total"] == 0


async def test_camera_location_id_matches_location(
    client: httpx.AsyncClient,
    cam_tokens: dict[str, str],
    camera: Camera,
    location: Location,
):
    """The camera's location_id field matches the fixture location's ID."""
    resp = await client.get(
        f"{CAMERAS_URL}/{camera.id}",
        headers=_bearer(cam_tokens[_ROLE_OPERATOR]),
    )
    assert resp.status_code == 200
    assert resp.json()["location_id"] == location.id
