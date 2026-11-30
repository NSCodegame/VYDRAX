"""
VYDRAX Incident Routes
Production-quality router for the full incident intelligence workflow.

All endpoints require authentication.  Mutations use typed Pydantic bodies,
call the shared service layer, write audit log entries, and broadcast
WebSocket events where appropriate.
"""

import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user, get_db
from app.models.incident import Incident
from app.models.user import User
from app.schemas.incident import (
    IncidentAssignRequest,
    IncidentCreate,
    IncidentDetailResponse,
    IncidentEscalateRequest,
    IncidentNoteCreate,
    IncidentNoteResponse,
    IncidentResolveRequest,
    IncidentResponse,
    IncidentUpdate,
    IncidentVerifyRequest,
)
from app.services.audit_service import log_action
from app.services.incident_service import (
    add_note,
    assign_incident,
    create_incident,
    escalate_incident,
    get_incident,
    list_incidents,
    resolve_incident,
    verify_incident,
)

# ---------------------------------------------------------------------------
# WebSocket broadcast helper (non-fatal import)
# ---------------------------------------------------------------------------

try:
    from app.api.routes.websocket import manager as _ws_manager
except ImportError:  # pragma: no cover
    _ws_manager = None  # type: ignore[assignment]

router = APIRouter()
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# GET /  — paginated, filtered list
# ---------------------------------------------------------------------------


@router.get("", summary="List incidents with filters")
async def list_incidents_route(
    page: int = Query(1, ge=1, description="Page number (1-indexed)"),
    page_size: int = Query(20, ge=1, le=100, description="Results per page"),
    severity: Optional[str] = Query(None, description="Filter by severity tier"),
    category: Optional[str] = Query(None, description="Filter by threat category"),
    verification_status: Optional[str] = Query(None, description="Filter by verification status"),
    camera_id: Optional[str] = Query(None, description="Filter by camera UUID"),
    location_id: Optional[str] = Query(None, description="Filter by location UUID"),
    assigned_to: Optional[str] = Query(None, description="Filter by assignee user UUID"),
    search: Optional[str] = Query(None, description="Full-text search on title/description"),
    resolved: Optional[bool] = Query(None, description="True = resolved only, False = open only"),
    date_from: Optional[datetime] = Query(None, description="Earliest created_at (ISO 8601)"),
    date_to: Optional[datetime] = Query(None, description="Latest created_at (ISO 8601)"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    incidents, total = await list_incidents(
        db,
        page=page,
        page_size=page_size,
        severity=severity,
        category=category,
        verification_status=verification_status,
        camera_id=camera_id,
        location_id=location_id,
        assigned_to=assigned_to,
        search=search,
        resolved=resolved,
        date_from=date_from,
        date_to=date_to,
    )
    return {
        "incidents": [IncidentResponse.model_validate(i).model_dump() for i in incidents],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


# ---------------------------------------------------------------------------
# POST /  — create incident manually
# ---------------------------------------------------------------------------


@router.post("", status_code=status.HTTP_201_CREATED, summary="Create incident manually")
async def create_incident_route(
    body: IncidentCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    incident = await create_incident(db, body, user_id=current_user.id)
    return IncidentResponse.model_validate(incident).model_dump()


# ---------------------------------------------------------------------------
# GET /{incident_id}  — full incident detail
# ---------------------------------------------------------------------------


@router.get("/{incident_id}", summary="Get incident detail")
async def get_incident_route(
    incident_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    incident = await get_incident(db, incident_id, user_id=current_user.id)
    return IncidentDetailResponse.model_validate(incident).model_dump()


# ---------------------------------------------------------------------------
# PUT /{incident_id}  — update mutable fields
# ---------------------------------------------------------------------------


@router.put("/{incident_id}", summary="Update mutable incident fields")
async def update_incident_route(
    incident_id: str,
    body: IncidentUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    incident: Incident = await get_incident(db, incident_id, user_id=current_user.id)

    # Apply only the fields that were explicitly provided (non-None)
    update_data = body.model_dump(exclude_none=True)
    for field, value in update_data.items():
        setattr(incident, field, value)

    db.add(incident)

    await log_action(
        db,
        "UPDATE",
        "incident",
        user_id=current_user.id,
        resource_id=incident_id,
        details=update_data,
    )

    await db.commit()
    await db.refresh(incident)

    if _ws_manager is not None:
        try:
            await _ws_manager.broadcast_event(
                "incident_updated",
                {
                    "id": incident.id,
                    "severity": str(incident.severity),
                    "verification_status": str(incident.verification_status),
                    "updated_at": incident.updated_at.isoformat(),
                },
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("WS broadcast failed (incident_updated): %s", exc)

    return IncidentResponse.model_validate(incident).model_dump()


# ---------------------------------------------------------------------------
# POST /{incident_id}/verify  — confirm or reject
# ---------------------------------------------------------------------------


@router.post("/{incident_id}/verify", summary="Confirm or reject an incident")
async def verify_incident_route(
    incident_id: str,
    body: IncidentVerifyRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    incident = await verify_incident(
        db,
        incident_id,
        verification_status=body.verification_status,
        notes=body.notes,
        user_id=current_user.id,
    )
    return {
        "success": True,
        "incident_id": incident_id,
        "verification_status": incident.verification_status.value,
    }


# ---------------------------------------------------------------------------
# POST /{incident_id}/assign  — assign to operator
# ---------------------------------------------------------------------------


@router.post("/{incident_id}/assign", summary="Assign incident to an operator")
async def assign_incident_route(
    incident_id: str,
    body: IncidentAssignRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    incident = await assign_incident(
        db,
        incident_id,
        assigned_to=body.assigned_to,
        notes=body.notes,
        user_id=current_user.id,
    )
    return {
        "success": True,
        "incident_id": incident_id,
        "assigned_to": incident.assigned_to,
    }


# ---------------------------------------------------------------------------
# POST /{incident_id}/escalate  — escalate severity
# ---------------------------------------------------------------------------


@router.post("/{incident_id}/escalate", summary="Escalate incident severity")
async def escalate_incident_route(
    incident_id: str,
    body: IncidentEscalateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    incident = await escalate_incident(
        db,
        incident_id,
        severity=body.severity,
        notes=body.notes,
        user_id=current_user.id,
    )
    return {
        "success": True,
        "incident_id": incident_id,
        "severity": incident.severity.value,
        "verification_status": incident.verification_status.value,
    }


# ---------------------------------------------------------------------------
# POST /{incident_id}/resolve  — resolve incident
# ---------------------------------------------------------------------------


@router.post("/{incident_id}/resolve", summary="Resolve an incident")
async def resolve_incident_route(
    incident_id: str,
    body: IncidentResolveRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    incident = await resolve_incident(
        db,
        incident_id,
        resolution_notes=body.resolution_notes,
        false_positive=body.false_positive,
        user_id=current_user.id,
    )
    return {
        "success": True,
        "incident_id": incident_id,
        "resolved_at": incident.resolved_at.isoformat() if incident.resolved_at else None,
        "verification_status": incident.verification_status.value,
    }


# ---------------------------------------------------------------------------
# POST /{incident_id}/notes  — add operator note
# ---------------------------------------------------------------------------


@router.post("/{incident_id}/notes", summary="Add an operator note to an incident")
async def add_note_route(
    incident_id: str,
    body: IncidentNoteCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    note = await add_note(db, incident_id, content=body.content, user_id=current_user.id)
    return IncidentNoteResponse.model_validate(note).model_dump()
