"""VYDRAX Emergency Response Routes.

GET  /api/emergency/contacts                 — paginated list of emergency contacts
POST /api/emergency/contacts                 — register a new contact
GET  /api/emergency/contacts/{id}            — single contact detail
PUT  /api/emergency/contacts/{id}            — update a contact
DELETE /api/emergency/contacts/{id}          — remove a contact
POST /api/emergency/actions                  — record response action (confirmed=true required)
GET  /api/emergency/actions/{incident_id}    — list actions for an incident

R8 enforcement: POST /api/emergency/actions refuses requests where confirmed != true.
"""
import logging

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user, get_db
from app.models.incident import ResponseAction
from app.models.user import User
from app.models.emergency import EmergencyContact
from app.schemas.emergency import (
    EmergencyActionRequest,
    EmergencyContactCreate,
    EmergencyContactListResponse,
    EmergencyContactResponse,
    EmergencyContactUpdate,
    ResponseActionResponse,
)
from app.services.emergency_service import (
    create_contact,
    delete_contact,
    list_contacts,
    record_response_action,
    update_contact,
)

router = APIRouter()
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# GET /contacts
# ---------------------------------------------------------------------------

@router.get(
    "/contacts",
    response_model=EmergencyContactListResponse,
    summary="List emergency contacts",
)
async def list_contacts_route(
    organisation_id: str | None = Query(default=None),
    service_type: str | None = Query(default=None),
    active_only: bool = Query(default=True),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> EmergencyContactListResponse:
    contacts, total = await list_contacts(
        db,
        organisation_id=organisation_id,
        service_type=service_type,
        active_only=active_only,
        page=page,
        page_size=page_size,
    )
    return EmergencyContactListResponse(
        contacts=[EmergencyContactResponse.model_validate(c) for c in contacts],
        total=total,
    )


# ---------------------------------------------------------------------------
# POST /contacts
# ---------------------------------------------------------------------------

@router.post(
    "/contacts",
    response_model=EmergencyContactResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new emergency contact",
)
async def create_contact_route(
    body: EmergencyContactCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> EmergencyContactResponse:
    contact = await create_contact(db, body, current_user.id)
    return EmergencyContactResponse.model_validate(contact)


# ---------------------------------------------------------------------------
# GET /contacts/{contact_id}
# ---------------------------------------------------------------------------

@router.get(
    "/contacts/{contact_id}",
    response_model=EmergencyContactResponse,
    summary="Get a single emergency contact",
)
async def get_contact_route(
    contact_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> EmergencyContactResponse:
    result = await db.execute(
        select(EmergencyContact).where(EmergencyContact.id == contact_id)
    )
    contact = result.scalar_one_or_none()
    if contact is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Contact not found")
    return EmergencyContactResponse.model_validate(contact)


# ---------------------------------------------------------------------------
# PUT /contacts/{contact_id}
# ---------------------------------------------------------------------------

@router.put(
    "/contacts/{contact_id}",
    response_model=EmergencyContactResponse,
    summary="Update an emergency contact",
)
async def update_contact_route(
    contact_id: str,
    body: EmergencyContactUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> EmergencyContactResponse:
    contact = await update_contact(db, contact_id, body, current_user.id)
    return EmergencyContactResponse.model_validate(contact)


# ---------------------------------------------------------------------------
# DELETE /contacts/{contact_id}
# ---------------------------------------------------------------------------

@router.delete(
    "/contacts/{contact_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete an emergency contact",
)
async def delete_contact_route(
    contact_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    await delete_contact(db, contact_id, current_user.id)


# ---------------------------------------------------------------------------
# POST /actions
# ---------------------------------------------------------------------------

@router.post(
    "/actions",
    response_model=ResponseActionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Record an emergency response action (requires confirmed=true)",
)
async def record_action_route(
    body: EmergencyActionRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ResponseActionResponse:
    # Service layer enforces the confirmed guard (HTTP 400 if False).
    action = await record_response_action(
        db,
        incident_id=body.incident_id,
        action_type=body.action_type.value,
        description=body.description,
        user_id=current_user.id,
        contact_id=body.contact_id,
        confirmed=body.confirmed,
    )
    return ResponseActionResponse.model_validate(action)


# ---------------------------------------------------------------------------
# GET /actions/{incident_id}
# ---------------------------------------------------------------------------

@router.get(
    "/actions/{incident_id}",
    summary="List response actions recorded for an incident",
)
async def get_actions_route(
    incident_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    actions = (
        await db.execute(
            select(ResponseAction)
            .where(ResponseAction.incident_id == incident_id)
            .order_by(ResponseAction.created_at.desc())
        )
    ).scalars().all()
    return {
        "incident_id": incident_id,
        "actions": [ResponseActionResponse.model_validate(a).model_dump() for a in actions],
        "total": len(actions),
    }
