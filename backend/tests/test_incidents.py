"""
VYDRAX Incident API Tests

Covers:
  1. Incident creation — POST /api/incidents, correct fields and VYDRAX-INC-XXXXXXXX ID format
  2. List filtering   — GET  /api/incidents with severity, category, status, date range, camera_id
  3. Verify/reject    — POST /api/incidents/{id}/verify (CONFIRMED, FALSE_POSITIVE)
  4. Assign           — POST /api/incidents/{id}/assign
  5. Escalate         — POST /api/incidents/{id}/escalate
  6. Resolve          — POST /api/incidents/{id}/resolve
  7. Note addition    — POST /api/incidents/{id}/notes
  8. Audit trail      — verify/assign/resolve mutations create AuditLog entries
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

import httpx
import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, get_password_hash
from app.models.audit import AuditLog
from app.models.camera import Camera, CameraStatus, CameraType
from app.models.incident import (
    Incident,
    IncidentCategory,
    IncidentSeverity,
    VerificationStatus,
)
from app.models.organisation import Location, Organisation
from app.models.user import Role, User

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

INCIDENTS_URL = "/api/incidents"
_PASSWORD = "IncTest@456"
_ID_PATTERN = re.compile(r"^VYDRAX-INC-[0-9A-F]{8}$")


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
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture()
async def inc_roles(db: AsyncSession) -> dict[str, Role]:
    names = [
        "super_administrator",
        "security_administrator",
        "surveillance_operator",
        "read_only_analyst",
    ]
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
async def inc_users(db: AsyncSession, inc_roles: dict[str, Role]) -> dict[str, User]:
    hashed = get_password_hash(_PASSWORD)
    users: dict[str, User] = {}
    for role_name, role in inc_roles.items():
        slug = role_name.replace("_", "")
        user = User(
            email=f"{slug}@inc.test",
            username=f"inc_{slug}",
            full_name=f"Inc {role_name.replace('_', ' ').title()}",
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
async def inc_tokens(inc_users: dict[str, User]) -> dict[str, str]:
    return {role: _token(user, role) for role, user in inc_users.items()}


# ---------------------------------------------------------------------------
# Shared location + camera fixtures (local to this module)
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture()
async def org(db: AsyncSession) -> Organisation:
    o = Organisation(
        name="Inc Test Org",
        description="Incident test organisation",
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
        name="Inc Test Facility",
        address="1 Incident Street",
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
        name="Inc Camera 01",
        location_id=location.id,
        camera_type=CameraType.IP,
        stream_url="rtsp://inc.local/stream",
        status=CameraStatus.ONLINE,
        resolution="1920x1080",
        fps=30,
        is_recording=False,
    )
    db.add(cam)
    await db.commit()
    await db.refresh(cam)
    return cam


# ---------------------------------------------------------------------------
# Factory helper — create an incident directly in the DB
# ---------------------------------------------------------------------------


async def _seed_incident(
    db: AsyncSession,
    *,
    title: str = "Test Incident",
    category: IncidentCategory = IncidentCategory.INTRUSION,
    severity: IncidentSeverity = IncidentSeverity.MEDIUM,
    verification_status: VerificationStatus = VerificationStatus.PENDING,
    camera_id: str | None = None,
    location_id: str | None = None,
    created_at: datetime | None = None,
) -> Incident:
    from app.models.incident import generate_incident_id

    kwargs: dict = dict(
        id=generate_incident_id(),
        title=title,
        category=category,
        severity=severity,
        verification_status=verification_status,
        camera_id=camera_id,
        location_id=location_id,
    )
    if created_at is not None:
        kwargs["created_at"] = created_at

    inc = Incident(**kwargs)
    db.add(inc)
    await db.commit()
    await db.refresh(inc)
    return inc


# ---------------------------------------------------------------------------
# 1. Incident creation
# ---------------------------------------------------------------------------


async def test_create_incident_returns_201(
    client: httpx.AsyncClient,
    inc_tokens: dict[str, str],
):
    """POST /api/incidents with minimal fields → 201 and correct body."""
    payload = {
        "title": "Suspicious intrusion detected",
        "category": "INTRUSION",
        "severity": "HIGH",
    }
    resp = await client.post(
        INCIDENTS_URL,
        json=payload,
        headers=_bearer(inc_tokens["super_administrator"]),
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["title"] == "Suspicious intrusion detected"
    assert body["category"] == "INTRUSION"
    assert body["severity"] == "HIGH"
    assert body["verification_status"] == "PENDING"


async def test_create_incident_id_format(
    client: httpx.AsyncClient,
    inc_tokens: dict[str, str],
):
    """Created incident ID must match VYDRAX-INC-XXXXXXXX (8 uppercase hex chars)."""
    resp = await client.post(
        INCIDENTS_URL,
        json={"title": "ID Format Check", "category": "OTHER", "severity": "LOW"},
        headers=_bearer(inc_tokens["super_administrator"]),
    )
    assert resp.status_code == 201, resp.text
    incident_id = resp.json()["id"]
    assert _ID_PATTERN.match(incident_id), (
        f"ID '{incident_id}' does not match VYDRAX-INC-XXXXXXXX pattern"
    )


async def test_create_incident_with_camera_and_confidence(
    client: httpx.AsyncClient,
    inc_tokens: dict[str, str],
    camera: Camera,
    location: Location,
):
    """POST /api/incidents with optional camera_id, location_id, and confidence."""
    payload = {
        "title": "Fire detected",
        "category": "FIRE_SMOKE",
        "severity": "CRITICAL",
        "camera_id": camera.id,
        "location_id": location.id,
        "confidence": 0.95,
    }
    resp = await client.post(
        INCIDENTS_URL,
        json=payload,
        headers=_bearer(inc_tokens["super_administrator"]),
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["camera_id"] == camera.id
    assert body["location_id"] == location.id
    assert body["detection_confidence"] == pytest.approx(0.95, abs=1e-6)


async def test_create_incident_unauthenticated_returns_401(
    client: httpx.AsyncClient,
):
    """POST /api/incidents without a token → 401."""
    resp = await client.post(
        INCIDENTS_URL,
        json={"title": "No auth", "category": "OTHER", "severity": "LOW"},
    )
    assert resp.status_code == 401


# ---------------------------------------------------------------------------
# 2. List filtering
# ---------------------------------------------------------------------------


async def test_list_incidents_empty(
    client: httpx.AsyncClient,
    inc_tokens: dict[str, str],
):
    """GET /api/incidents with no data → 200, empty list, total=0."""
    resp = await client.get(INCIDENTS_URL, headers=_bearer(inc_tokens["surveillance_operator"]))
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 0
    assert body["incidents"] == []


async def test_list_incidents_returns_created_incident(
    client: httpx.AsyncClient,
    inc_tokens: dict[str, str],
    db: AsyncSession,
):
    """GET /api/incidents lists the seeded incident."""
    await _seed_incident(db, title="Listed Incident")
    resp = await client.get(INCIDENTS_URL, headers=_bearer(inc_tokens["surveillance_operator"]))
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 1
    assert body["incidents"][0]["title"] == "Listed Incident"


async def test_list_filter_by_severity(
    client: httpx.AsyncClient,
    inc_tokens: dict[str, str],
    db: AsyncSession,
):
    """GET /api/incidents?severity=CRITICAL returns only CRITICAL incidents."""
    await _seed_incident(db, title="Critical Inc", severity=IncidentSeverity.CRITICAL)
    await _seed_incident(db, title="Low Inc", severity=IncidentSeverity.LOW)

    resp = await client.get(
        INCIDENTS_URL,
        params={"severity": "CRITICAL"},
        headers=_bearer(inc_tokens["surveillance_operator"]),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 1
    assert body["incidents"][0]["severity"] == "CRITICAL"


async def test_list_filter_by_category(
    client: httpx.AsyncClient,
    inc_tokens: dict[str, str],
    db: AsyncSession,
):
    """GET /api/incidents?category=FIRE_SMOKE returns only matching incidents."""
    await _seed_incident(db, title="Fire Inc", category=IncidentCategory.FIRE_SMOKE)
    await _seed_incident(db, title="Intrusion Inc", category=IncidentCategory.INTRUSION)

    resp = await client.get(
        INCIDENTS_URL,
        params={"category": "FIRE_SMOKE"},
        headers=_bearer(inc_tokens["surveillance_operator"]),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 1
    assert body["incidents"][0]["category"] == "FIRE_SMOKE"


async def test_list_filter_by_verification_status(
    client: httpx.AsyncClient,
    inc_tokens: dict[str, str],
    db: AsyncSession,
):
    """GET /api/incidents?verification_status=CONFIRMED returns only confirmed incidents."""
    await _seed_incident(db, title="Confirmed Inc", verification_status=VerificationStatus.CONFIRMED)
    await _seed_incident(db, title="Pending Inc", verification_status=VerificationStatus.PENDING)

    resp = await client.get(
        INCIDENTS_URL,
        params={"verification_status": "CONFIRMED"},
        headers=_bearer(inc_tokens["surveillance_operator"]),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 1
    assert body["incidents"][0]["verification_status"] == "CONFIRMED"


async def test_list_filter_by_camera_id(
    client: httpx.AsyncClient,
    inc_tokens: dict[str, str],
    db: AsyncSession,
    camera: Camera,
):
    """GET /api/incidents?camera_id=... filters by camera."""
    await _seed_incident(db, title="Camera Inc", camera_id=camera.id)
    await _seed_incident(db, title="No Camera Inc")

    resp = await client.get(
        INCIDENTS_URL,
        params={"camera_id": camera.id},
        headers=_bearer(inc_tokens["surveillance_operator"]),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 1
    assert body["incidents"][0]["camera_id"] == camera.id


async def test_list_filter_by_date_range(
    client: httpx.AsyncClient,
    inc_tokens: dict[str, str],
    db: AsyncSession,
):
    """GET /api/incidents?date_from=...&date_to=... restricts by created_at."""
    now = datetime.now(timezone.utc)
    old_time = now - timedelta(days=10)
    recent_time = now - timedelta(hours=1)

    await _seed_incident(db, title="Old Incident", created_at=old_time)
    await _seed_incident(db, title="Recent Incident", created_at=recent_time)

    cutoff = (now - timedelta(days=5)).isoformat()
    resp = await client.get(
        INCIDENTS_URL,
        params={"date_from": cutoff},
        headers=_bearer(inc_tokens["surveillance_operator"]),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 1
    assert body["incidents"][0]["title"] == "Recent Incident"


async def test_list_pagination(
    client: httpx.AsyncClient,
    inc_tokens: dict[str, str],
    db: AsyncSession,
):
    """Pagination: page_size=2 on 3 incidents returns 2 items, total=3."""
    for i in range(3):
        await _seed_incident(db, title=f"Paged Incident {i}")

    resp = await client.get(
        INCIDENTS_URL,
        params={"page": 1, "page_size": 2},
        headers=_bearer(inc_tokens["surveillance_operator"]),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 3
    assert len(body["incidents"]) == 2
    assert body["page"] == 1
    assert body["page_size"] == 2


# ---------------------------------------------------------------------------
# 3. Verify / reject workflow
# ---------------------------------------------------------------------------


async def test_verify_incident_confirmed(
    client: httpx.AsyncClient,
    inc_tokens: dict[str, str],
    db: AsyncSession,
):
    """POST /api/incidents/{id}/verify with CONFIRMED sets status."""
    inc = await _seed_incident(db)
    resp = await client.post(
        f"{INCIDENTS_URL}/{inc.id}/verify",
        json={"verification_status": "CONFIRMED", "notes": "Visually confirmed"},
        headers=_bearer(inc_tokens["super_administrator"]),
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["success"] is True
    assert body["verification_status"] == "CONFIRMED"
    assert body["incident_id"] == inc.id


async def test_verify_incident_false_positive(
    client: httpx.AsyncClient,
    inc_tokens: dict[str, str],
    db: AsyncSession,
):
    """POST /api/incidents/{id}/verify with FALSE_POSITIVE rejects the incident."""
    inc = await _seed_incident(db)
    resp = await client.post(
        f"{INCIDENTS_URL}/{inc.id}/verify",
        json={"verification_status": "FALSE_POSITIVE", "notes": "Shadow on wall"},
        headers=_bearer(inc_tokens["super_administrator"]),
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["verification_status"] == "FALSE_POSITIVE"


async def test_verify_incident_under_review(
    client: httpx.AsyncClient,
    inc_tokens: dict[str, str],
    db: AsyncSession,
):
    """POST /api/incidents/{id}/verify with UNDER_REVIEW transitions correctly."""
    inc = await _seed_incident(db)
    resp = await client.post(
        f"{INCIDENTS_URL}/{inc.id}/verify",
        json={"verification_status": "UNDER_REVIEW"},
        headers=_bearer(inc_tokens["super_administrator"]),
    )
    assert resp.status_code == 200
    assert resp.json()["verification_status"] == "UNDER_REVIEW"


async def test_verify_nonexistent_incident_returns_404(
    client: httpx.AsyncClient,
    inc_tokens: dict[str, str],
):
    """POST /api/incidents/{id}/verify on unknown ID → 404."""
    resp = await client.post(
        f"{INCIDENTS_URL}/VYDRAX-INC-00000000/verify",
        json={"verification_status": "CONFIRMED"},
        headers=_bearer(inc_tokens["super_administrator"]),
    )
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# 4. Assign workflow
# ---------------------------------------------------------------------------


async def test_assign_incident(
    client: httpx.AsyncClient,
    inc_tokens: dict[str, str],
    inc_users: dict[str, User],
    db: AsyncSession,
):
    """POST /api/incidents/{id}/assign sets the assigned_to field."""
    inc = await _seed_incident(db)
    operator = inc_users["surveillance_operator"]

    resp = await client.post(
        f"{INCIDENTS_URL}/{inc.id}/assign",
        json={"assigned_to": operator.id, "notes": "Assigned for follow-up"},
        headers=_bearer(inc_tokens["super_administrator"]),
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["success"] is True
    assert body["assigned_to"] == operator.id
    assert body["incident_id"] == inc.id


async def test_assign_nonexistent_incident_returns_404(
    client: httpx.AsyncClient,
    inc_tokens: dict[str, str],
    inc_users: dict[str, User],
):
    """POST /api/incidents/{id}/assign on unknown ID → 404."""
    resp = await client.post(
        f"{INCIDENTS_URL}/VYDRAX-INC-00000000/assign",
        json={"assigned_to": inc_users["surveillance_operator"].id},
        headers=_bearer(inc_tokens["super_administrator"]),
    )
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# 5. Escalate workflow
# ---------------------------------------------------------------------------


async def test_escalate_incident_changes_severity(
    client: httpx.AsyncClient,
    inc_tokens: dict[str, str],
    db: AsyncSession,
):
    """POST /api/incidents/{id}/escalate upgrades severity and sets UNDER_REVIEW."""
    inc = await _seed_incident(db, severity=IncidentSeverity.MEDIUM)

    resp = await client.post(
        f"{INCIDENTS_URL}/{inc.id}/escalate",
        json={"severity": "CRITICAL", "notes": "Escalating — weapon sighted"},
        headers=_bearer(inc_tokens["super_administrator"]),
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["success"] is True
    assert body["severity"] == "CRITICAL"
    assert body["verification_status"] == "UNDER_REVIEW"
    assert body["incident_id"] == inc.id


async def test_escalate_nonexistent_incident_returns_404(
    client: httpx.AsyncClient,
    inc_tokens: dict[str, str],
):
    """POST /api/incidents/{id}/escalate on unknown ID → 404."""
    resp = await client.post(
        f"{INCIDENTS_URL}/VYDRAX-INC-00000000/escalate",
        json={"severity": "CRITICAL"},
        headers=_bearer(inc_tokens["super_administrator"]),
    )
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# 6. Resolve workflow
# ---------------------------------------------------------------------------


async def test_resolve_incident(
    client: httpx.AsyncClient,
    inc_tokens: dict[str, str],
    db: AsyncSession,
):
    """POST /api/incidents/{id}/resolve sets resolved_at and status."""
    inc = await _seed_incident(db)

    resp = await client.post(
        f"{INCIDENTS_URL}/{inc.id}/resolve",
        json={
            "resolution_notes": "Threat neutralised by security team",
            "false_positive": False,
        },
        headers=_bearer(inc_tokens["super_administrator"]),
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["success"] is True
    assert body["resolved_at"] is not None
    assert body["verification_status"] == "CONFIRMED"
    assert body["incident_id"] == inc.id


async def test_resolve_incident_as_false_positive(
    client: httpx.AsyncClient,
    inc_tokens: dict[str, str],
    db: AsyncSession,
):
    """POST /api/incidents/{id}/resolve with false_positive=True marks FALSE_POSITIVE."""
    inc = await _seed_incident(db)

    resp = await client.post(
        f"{INCIDENTS_URL}/{inc.id}/resolve",
        json={
            "resolution_notes": "No actual threat, motion triggered by pet",
            "false_positive": True,
        },
        headers=_bearer(inc_tokens["super_administrator"]),
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["verification_status"] == "FALSE_POSITIVE"
    assert body["resolved_at"] is not None


async def test_resolve_incident_requires_resolution_notes(
    client: httpx.AsyncClient,
    inc_tokens: dict[str, str],
    db: AsyncSession,
):
    """POST /api/incidents/{id}/resolve without resolution_notes → 422."""
    inc = await _seed_incident(db)

    resp = await client.post(
        f"{INCIDENTS_URL}/{inc.id}/resolve",
        json={"false_positive": False},
        headers=_bearer(inc_tokens["super_administrator"]),
    )
    assert resp.status_code == 422


async def test_resolve_nonexistent_incident_returns_404(
    client: httpx.AsyncClient,
    inc_tokens: dict[str, str],
):
    """POST /api/incidents/{id}/resolve on unknown ID → 404."""
    resp = await client.post(
        f"{INCIDENTS_URL}/VYDRAX-INC-00000000/resolve",
        json={"resolution_notes": "Nothing here", "false_positive": False},
        headers=_bearer(inc_tokens["super_administrator"]),
    )
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# 7. Note addition
# ---------------------------------------------------------------------------


async def test_add_note_to_incident(
    client: httpx.AsyncClient,
    inc_tokens: dict[str, str],
    db: AsyncSession,
):
    """POST /api/incidents/{id}/notes creates a note and returns it."""
    inc = await _seed_incident(db)

    resp = await client.post(
        f"{INCIDENTS_URL}/{inc.id}/notes",
        json={"content": "Reviewed footage — suspect wearing dark jacket"},
        headers=_bearer(inc_tokens["surveillance_operator"]),
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["content"] == "Reviewed footage — suspect wearing dark jacket"
    assert body["incident_id"] == inc.id
    assert "id" in body
    assert "created_at" in body


async def test_add_note_appears_in_incident_detail(
    client: httpx.AsyncClient,
    inc_tokens: dict[str, str],
    db: AsyncSession,
):
    """Notes added via POST show up in GET /api/incidents/{id} detail response."""
    inc = await _seed_incident(db)

    await client.post(
        f"{INCIDENTS_URL}/{inc.id}/notes",
        json={"content": "Detail check note"},
        headers=_bearer(inc_tokens["surveillance_operator"]),
    )

    resp = await client.get(
        f"{INCIDENTS_URL}/{inc.id}",
        headers=_bearer(inc_tokens["surveillance_operator"]),
    )
    assert resp.status_code == 200, resp.text
    detail = resp.json()
    assert any(n["content"] == "Detail check note" for n in detail["notes"])


async def test_add_note_empty_content_returns_422(
    client: httpx.AsyncClient,
    inc_tokens: dict[str, str],
    db: AsyncSession,
):
    """POST /api/incidents/{id}/notes with empty content → 422."""
    inc = await _seed_incident(db)

    resp = await client.post(
        f"{INCIDENTS_URL}/{inc.id}/notes",
        json={"content": ""},
        headers=_bearer(inc_tokens["surveillance_operator"]),
    )
    assert resp.status_code == 422


async def test_add_note_nonexistent_incident_returns_404(
    client: httpx.AsyncClient,
    inc_tokens: dict[str, str],
):
    """POST /api/incidents/{id}/notes on unknown ID → 404."""
    resp = await client.post(
        f"{INCIDENTS_URL}/VYDRAX-INC-00000000/notes",
        json={"content": "Ghost note"},
        headers=_bearer(inc_tokens["surveillance_operator"]),
    )
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# 8. Audit trail
# ---------------------------------------------------------------------------


async def _get_audit_entries(db: AsyncSession, action: str, resource_id: str) -> list[AuditLog]:
    result = await db.execute(
        select(AuditLog).where(
            AuditLog.action == action,
            AuditLog.resource_id == resource_id,
        )
    )
    return list(result.scalars().all())


async def test_create_incident_writes_audit_log(
    client: httpx.AsyncClient,
    inc_tokens: dict[str, str],
    db: AsyncSession,
):
    """Creating an incident via POST writes a CREATE audit log entry."""
    resp = await client.post(
        INCIDENTS_URL,
        json={"title": "Audit Create Test", "category": "OTHER", "severity": "LOW"},
        headers=_bearer(inc_tokens["super_administrator"]),
    )
    assert resp.status_code == 201
    incident_id = resp.json()["id"]

    entries = await _get_audit_entries(db, "CREATE", incident_id)
    assert len(entries) >= 1
    assert entries[0].resource_type == "incident"


async def test_verify_incident_writes_audit_log(
    client: httpx.AsyncClient,
    inc_tokens: dict[str, str],
    db: AsyncSession,
):
    """Verifying an incident writes a VERIFY audit log entry."""
    inc = await _seed_incident(db)

    await client.post(
        f"{INCIDENTS_URL}/{inc.id}/verify",
        json={"verification_status": "CONFIRMED"},
        headers=_bearer(inc_tokens["super_administrator"]),
    )

    entries = await _get_audit_entries(db, "VERIFY", inc.id)
    assert len(entries) >= 1
    assert entries[0].resource_type == "incident"


async def test_assign_incident_writes_audit_log(
    client: httpx.AsyncClient,
    inc_tokens: dict[str, str],
    inc_users: dict[str, User],
    db: AsyncSession,
):
    """Assigning an incident writes an ASSIGN audit log entry."""
    inc = await _seed_incident(db)
    operator = inc_users["surveillance_operator"]

    await client.post(
        f"{INCIDENTS_URL}/{inc.id}/assign",
        json={"assigned_to": operator.id},
        headers=_bearer(inc_tokens["super_administrator"]),
    )

    entries = await _get_audit_entries(db, "ASSIGN", inc.id)
    assert len(entries) >= 1
    assert entries[0].resource_type == "incident"


async def test_resolve_incident_writes_audit_log(
    client: httpx.AsyncClient,
    inc_tokens: dict[str, str],
    db: AsyncSession,
):
    """Resolving an incident writes a RESOLVE audit log entry."""
    inc = await _seed_incident(db)

    await client.post(
        f"{INCIDENTS_URL}/{inc.id}/resolve",
        json={"resolution_notes": "All clear", "false_positive": False},
        headers=_bearer(inc_tokens["super_administrator"]),
    )

    entries = await _get_audit_entries(db, "RESOLVE", inc.id)
    assert len(entries) >= 1
    assert entries[0].resource_type == "incident"


async def test_note_addition_writes_audit_log(
    client: httpx.AsyncClient,
    inc_tokens: dict[str, str],
    db: AsyncSession,
):
    """Adding a note writes a NOTE_ADDED audit log entry."""
    inc = await _seed_incident(db)

    await client.post(
        f"{INCIDENTS_URL}/{inc.id}/notes",
        json={"content": "Audit trail note check"},
        headers=_bearer(inc_tokens["surveillance_operator"]),
    )

    entries = await _get_audit_entries(db, "NOTE_ADDED", inc.id)
    assert len(entries) >= 1
    assert entries[0].resource_type == "incident"


# ---------------------------------------------------------------------------
# GET /{id} — single incident detail
# ---------------------------------------------------------------------------


async def test_get_incident_by_id(
    client: httpx.AsyncClient,
    inc_tokens: dict[str, str],
    db: AsyncSession,
):
    """GET /api/incidents/{id} returns the full detail for a known incident."""
    inc = await _seed_incident(db, title="Detail Test", category=IncidentCategory.VIOLENCE)

    resp = await client.get(
        f"{INCIDENTS_URL}/{inc.id}",
        headers=_bearer(inc_tokens["surveillance_operator"]),
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["id"] == inc.id
    assert body["title"] == "Detail Test"
    assert body["category"] == "VIOLENCE"
    assert "notes" in body
    assert "response_actions" in body


async def test_get_incident_not_found(
    client: httpx.AsyncClient,
    inc_tokens: dict[str, str],
):
    """GET /api/incidents/{id} with unknown ID → 404."""
    resp = await client.get(
        f"{INCIDENTS_URL}/VYDRAX-INC-00000000",
        headers=_bearer(inc_tokens["surveillance_operator"]),
    )
    assert resp.status_code == 404
