"""
VYDRAX Incident Service
Full workflow for incidents: list, fetch, create, verify, assign, escalate,
resolve, add notes, and dispatch response actions.

All mutations:
  - commit the session
  - write an audit log entry
  - broadcast an ``incident_updated`` WebSocket event (non-fatal if WS unavailable)

All lookup helpers raise ``HTTPException(404)`` when the target is not found.
"""

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from fastapi import HTTPException, status
from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.incident import (
    Incident,
    IncidentAssignment,
    IncidentCategory,
    IncidentNote,
    IncidentSeverity,
    ResponseAction,
    VerificationStatus,
    generate_incident_id,
)
from app.schemas.incident import IncidentCreate, ResponseActionCreate
from app.services.audit_service import log_action

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# WebSocket broadcast helper (non-fatal import)
# ---------------------------------------------------------------------------

try:
    from app.api.routes.websocket import manager as _ws_manager
except ImportError:  # pragma: no cover
    _ws_manager = None  # type: ignore[assignment]


async def _broadcast(event_type: str, data: Dict[str, Any]) -> None:
    """Broadcast a WebSocket event; silently swallowed if WS is unavailable."""
    if _ws_manager is None:
        return
    try:
        await _ws_manager.broadcast_event(event_type, data)
    except Exception as exc:  # noqa: BLE001
        logger.warning("WS broadcast failed (%s): %s", event_type, exc)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _incident_summary(incident: Incident) -> Dict[str, Any]:
    """Return a small dict suitable for broadcasting over WebSocket."""
    return {
        "id": incident.id,
        "title": incident.title,
        "severity": incident.severity,
        "verification_status": incident.verification_status,
        "category": incident.category,
        "resolved_at": incident.resolved_at.isoformat() if incident.resolved_at else None,
        "updated_at": incident.updated_at.isoformat() if incident.updated_at else None,
    }


async def _get_incident_or_404(db: AsyncSession, incident_id: str) -> Incident:
    """Fetch an incident by ID or raise HTTP 404."""
    result = await db.execute(
        select(Incident).where(Incident.id == incident_id)
    )
    inc = result.scalar_one_or_none()
    if inc is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Incident '{incident_id}' not found",
        )
    return inc


# ---------------------------------------------------------------------------
# list_incidents
# ---------------------------------------------------------------------------

async def list_incidents(
    db: AsyncSession,
    *,
    filters: Optional[Dict[str, Any]] = None,
    page: int = 1,
    page_size: int = 20,
    user_id: Optional[str] = None,
    # Also accept individual filter kwargs for backwards-compat
    severity: Optional[str] = None,
    category: Optional[str] = None,
    verification_status: Optional[str] = None,
    camera_id: Optional[str] = None,
    location_id: Optional[str] = None,
    assigned_to: Optional[str] = None,
    search: Optional[str] = None,
    resolved: Optional[bool] = None,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
) -> Tuple[List[Incident], int]:
    """Return a paginated list of incidents with optional filters.

    Accepts both a ``filters`` dict (from API layer) and individual keyword
    arguments for backwards compatibility.  Dict values take precedence.

    Returns
    -------
    Tuple[List[Incident], int]
        A list of Incident ORM objects for the requested page and the total
        count across all pages.
    """
    # Merge dict-style filters with individual kwargs (dict wins)
    f = filters or {}
    _sev = f.get("severity", severity)
    _cat = f.get("category", category)
    _vs = f.get("verification_status", verification_status)
    _cam = f.get("camera_id", camera_id)
    _loc = f.get("location_id", location_id)
    _ass = f.get("assigned_to", assigned_to)
    _srch = f.get("search", search)
    _res = f.get("resolved", resolved)
    _df = f.get("date_from", date_from)
    _dt = f.get("date_to", date_to)

    clauses = []
    if _sev:
        clauses.append(Incident.severity == _sev)
    if _cat:
        clauses.append(Incident.category == _cat)
    if _vs:
        clauses.append(Incident.verification_status == _vs)
    if _cam:
        clauses.append(Incident.camera_id == _cam)
    if _loc:
        clauses.append(Incident.location_id == _loc)
    if _ass:
        clauses.append(Incident.assigned_to == _ass)
    if _srch:
        clauses.append(or_(
            Incident.title.ilike(f"%{_srch}%"),
            Incident.description.ilike(f"%{_srch}%"),
        ))
    if _res is True:
        clauses.append(Incident.resolved_at.is_not(None))
    elif _res is False:
        clauses.append(Incident.resolved_at.is_(None))
    if _df:
        clauses.append(Incident.created_at >= _df)
    if _dt:
        clauses.append(Incident.created_at <= _dt)

    base_q = select(Incident)
    count_q = select(func.count()).select_from(Incident)
    if clauses:
        condition = and_(*clauses)
        base_q = base_q.where(condition)
        count_q = count_q.where(condition)

    total: int = (await db.execute(count_q)).scalar_one()
    incidents = (
        await db.execute(
            base_q
            .options(
                selectinload(Incident.assigned_user),
            )
            .order_by(Incident.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()

    return list(incidents), total


# ---------------------------------------------------------------------------
# get_incident
# ---------------------------------------------------------------------------

async def get_incident(
    db: AsyncSession,
    incident_id: str,
    user_id: Optional[str] = None,
) -> Incident:
    """Fetch a single incident with notes and response_actions loaded via selectin.

    Raises
    ------
    HTTPException 404
        If no incident with the given ID exists.
    """
    result = await db.execute(
        select(Incident)
        .options(
            selectinload(Incident.assigned_user),
            selectinload(Incident.notes).selectinload(IncidentNote.user),
            selectinload(Incident.response_actions),
            selectinload(Incident.detections),
            selectinload(Incident.notifications),
        )
        .where(Incident.id == incident_id)
    )
    inc = result.scalar_one_or_none()
    if inc is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Incident '{incident_id}' not found",
        )
    return inc


# ---------------------------------------------------------------------------
# create_incident
# ---------------------------------------------------------------------------

async def create_incident(
    db: AsyncSession,
    data: IncidentCreate,
    user_id: Optional[str] = None,
) -> Incident:
    """Create a new incident with auto-generated VYDRAX-INC-xxx identifier.

    Writes an audit log entry and broadcasts ``incident_updated`` over WebSocket.
    """
    incident = Incident(
        id=generate_incident_id(),
        category=data.category,
        severity=data.severity,
        title=data.title,
        description=data.description,
        camera_id=data.camera_id,
        location_id=data.location_id,
        detection_confidence=data.confidence,
        evidence_snapshot_url=data.evidence_snapshot_path,
        detection_data=data.detection_data,
        verification_status=VerificationStatus.PENDING,
        is_demo=data.is_demo,
    )
    db.add(incident)
    await db.flush()  # populate ID before logging

    await log_action(
        db,
        "CREATE",
        "incident",
        user_id=user_id,
        resource_id=incident.id,
        details={"category": incident.category, "severity": incident.severity},
    )

    await db.commit()
    await db.refresh(incident)

    await _broadcast("incident_updated", _incident_summary(incident))
    logger.info("Incident created: id=%s user=%s", incident.id, user_id)
    return incident


# ---------------------------------------------------------------------------
# verify_incident
# ---------------------------------------------------------------------------

async def verify_incident(
    db: AsyncSession,
    incident_id: str,
    verification_status: str,
    notes: Optional[str],
    user_id: str,
) -> Incident:
    """Set the verification status of an incident.

    Accepted statuses: CONFIRMED, FALSE_POSITIVE, UNDER_REVIEW, PENDING.

    Raises
    ------
    HTTPException 404
        If the incident does not exist.
    """
    incident = await _get_incident_or_404(db, incident_id)
    old_status = incident.verification_status
    incident.verification_status = verification_status
    incident.updated_at = datetime.now(timezone.utc)

    if notes:
        note = IncidentNote(incident_id=incident_id, user_id=user_id, content=notes)
        db.add(note)

    db.add(incident)
    await log_action(
        db,
        "VERIFY",
        "incident",
        user_id=user_id,
        resource_id=incident_id,
        details={"old_status": old_status, "new_status": verification_status},
    )

    await db.commit()
    await db.refresh(incident)

    await _broadcast("incident_updated", _incident_summary(incident))
    logger.info(
        "Incident verified: id=%s status=%s user=%s", incident_id, verification_status, user_id
    )
    return incident


# ---------------------------------------------------------------------------
# assign_incident
# ---------------------------------------------------------------------------

async def assign_incident(
    db: AsyncSession,
    incident_id: str,
    assigned_to: str,
    notes: Optional[str],
    user_id: str,
) -> Incident:
    """Assign an incident to an operator.

    Creates an ``IncidentAssignment`` history record, writes an audit log
    entry, and broadcasts ``incident_updated``.

    Raises
    ------
    HTTPException 404
        If the incident does not exist.
    """
    incident = await _get_incident_or_404(db, incident_id)
    incident.assigned_to = assigned_to
    incident.updated_at = datetime.now(timezone.utc)

    assignment = IncidentAssignment(
        incident_id=incident_id,
        assigned_by=user_id,
        assigned_to=assigned_to,
        notes=notes,
    )
    db.add(incident)
    db.add(assignment)

    await log_action(
        db,
        "ASSIGN",
        "incident",
        user_id=user_id,
        resource_id=incident_id,
        details={"assigned_to": assigned_to},
    )

    await db.commit()
    await db.refresh(incident)

    await _broadcast("incident_updated", _incident_summary(incident))
    logger.info(
        "Incident assigned: id=%s to=%s by=%s", incident_id, assigned_to, user_id
    )
    return incident


# ---------------------------------------------------------------------------
# escalate_incident
# ---------------------------------------------------------------------------

async def escalate_incident(
    db: AsyncSession,
    incident_id: str,
    severity: str,
    notes: Optional[str],
    user_id: str,
) -> Incident:
    """Escalate the severity of an incident.

    Sets verification_status to UNDER_REVIEW and optionally appends an
    escalation note, writes an audit log entry, and broadcasts ``incident_updated``.

    Raises
    ------
    HTTPException 404
        If the incident does not exist.
    """
    incident = await _get_incident_or_404(db, incident_id)
    old_severity = incident.severity
    incident.severity = severity
    incident.verification_status = VerificationStatus.UNDER_REVIEW
    incident.updated_at = datetime.now(timezone.utc)

    if notes:
        note = IncidentNote(
            incident_id=incident_id,
            user_id=user_id,
            content=f"[ESCALATED] {notes}",
        )
        db.add(note)

    db.add(incident)
    await log_action(
        db,
        "ESCALATE",
        "incident",
        user_id=user_id,
        resource_id=incident_id,
        details={"old_severity": old_severity, "new_severity": severity},
    )

    await db.commit()
    await db.refresh(incident)

    await _broadcast("incident_updated", _incident_summary(incident))
    logger.info(
        "Incident escalated: id=%s severity=%s user=%s", incident_id, severity, user_id
    )
    return incident


# ---------------------------------------------------------------------------
# resolve_incident
# ---------------------------------------------------------------------------

async def resolve_incident(
    db: AsyncSession,
    incident_id: str,
    resolution_notes: str,
    false_positive: bool,
    user_id: str,
) -> Incident:
    """Resolve an incident.

    Sets ``resolved_at`` timestamp, stores resolution notes, and updates
    verification_status (FALSE_POSITIVE if ``false_positive`` is True,
    otherwise CONFIRMED).  Writes an audit log entry and broadcasts
    ``incident_updated``.

    Raises
    ------
    HTTPException 404
        If the incident does not exist.
    """
    incident = await _get_incident_or_404(db, incident_id)
    incident.resolved_at = datetime.now(timezone.utc)
    incident.resolution_notes = resolution_notes
    incident.verification_status = (
        VerificationStatus.FALSE_POSITIVE if false_positive else VerificationStatus.CONFIRMED
    )
    incident.updated_at = datetime.now(timezone.utc)

    db.add(incident)
    await log_action(
        db,
        "RESOLVE",
        "incident",
        user_id=user_id,
        resource_id=incident_id,
        details={
            "false_positive": false_positive,
            "resolution_notes": resolution_notes[:200] if resolution_notes else None,
        },
    )

    await db.commit()
    await db.refresh(incident)

    await _broadcast("incident_updated", _incident_summary(incident))
    logger.info(
        "Incident resolved: id=%s false_positive=%s user=%s",
        incident_id, false_positive, user_id,
    )
    return incident


# ---------------------------------------------------------------------------
# add_note
# ---------------------------------------------------------------------------

async def add_note(
    db: AsyncSession,
    incident_id: str,
    content: str,
    user_id: str,
) -> IncidentNote:
    """Add an operator triage note to an incident.

    Raises
    ------
    HTTPException 404
        If the incident does not exist.
    """
    # Validate incident exists (raises 404 if not)
    await _get_incident_or_404(db, incident_id)

    note = IncidentNote(
        incident_id=incident_id,
        user_id=user_id,
        content=content,
    )
    db.add(note)
    await log_action(
        db,
        "NOTE_ADDED",
        "incident",
        user_id=user_id,
        resource_id=incident_id,
    )

    await db.commit()
    await db.refresh(note)

    logger.info("Note added to incident: id=%s user=%s", incident_id, user_id)
    return note


# ---------------------------------------------------------------------------
# add_response_action
# ---------------------------------------------------------------------------

async def add_response_action(
    db: AsyncSession,
    data: ResponseActionCreate,
    user_id: str,
) -> ResponseAction:
    """Record a response action against an incident.

    The caller must set ``data.confirmed = True``; this guards against
    accidental dispatches.

    Raises
    ------
    HTTPException 400
        If ``data.confirmed`` is False.
    HTTPException 404
        If the target incident does not exist.
    """
    if not data.confirmed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Response action requires explicit confirmation (confirmed=true)",
        )

    # Validate incident exists
    await _get_incident_or_404(db, data.incident_id)

    action = ResponseAction(
        incident_id=data.incident_id,
        user_id=user_id,
        action_type=data.action_type,
        description=data.description,
        status="INITIATED",
    )
    db.add(action)
    await log_action(
        db,
        "RESPONSE_ACTION",
        "incident",
        user_id=user_id,
        resource_id=data.incident_id,
        details={"action_type": data.action_type},
    )

    await db.commit()
    await db.refresh(action)

    logger.info(
        "Response action added: incident=%s type=%s user=%s",
        data.incident_id, data.action_type, user_id,
    )
    return action
