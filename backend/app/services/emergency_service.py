"""
VYDRAX Emergency Service
Manages the emergency contacts directory and records operator-confirmed
response actions against incidents.

All mutations:
  - commit the session
  - write an audit log entry via audit_service.log_action()

record_response_action() raises HTTP 400 when confirmed=False, enforcing
requirement R8: never auto-contact real services; require explicit operator
confirmation before any dispatch.
"""

import logging
from datetime import datetime, timezone
from typing import List, Optional, Tuple

from fastapi import HTTPException, status
from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.emergency import EmergencyContact
from app.models.incident import ResponseAction
from app.schemas.emergency import EmergencyContactCreate, EmergencyContactUpdate
from app.services.audit_service import log_action

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

async def _get_contact_or_404(db: AsyncSession, contact_id: str) -> EmergencyContact:
    """Fetch an emergency contact by ID or raise HTTP 404."""
    result = await db.execute(
        select(EmergencyContact).where(EmergencyContact.id == contact_id)
    )
    contact = result.scalar_one_or_none()
    if contact is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Emergency contact '{contact_id}' not found",
        )
    return contact


# ---------------------------------------------------------------------------
# list_contacts
# ---------------------------------------------------------------------------

async def list_contacts(
    db: AsyncSession,
    *,
    organisation_id: Optional[str] = None,
    service_type: Optional[str] = None,
    active_only: bool = True,
    page: int = 1,
    page_size: int = 50,
) -> Tuple[List[EmergencyContact], int]:
    """Return a paginated list of emergency contacts with optional filters.

    Parameters
    ----------
    db : AsyncSession
    organisation_id : str, optional
        Filter to contacts belonging to a specific organisation.
    service_type : str, optional
        Filter by EmergencyServiceType (e.g. "POLICE", "AMBULANCE").
    active_only : bool
        When True (default) only return contacts where is_active=True.
    page : int
        1-based page number.
    page_size : int
        Number of records per page.

    Returns
    -------
    Tuple[List[EmergencyContact], int]
        Contacts for the requested page and total matching count.
    """
    clauses = []
    if active_only:
        clauses.append(EmergencyContact.is_active == True)  # noqa: E712
    if organisation_id:
        clauses.append(EmergencyContact.organisation_id == organisation_id)
    if service_type:
        clauses.append(EmergencyContact.service_type == service_type)

    base_q = select(EmergencyContact)
    count_q = select(func.count()).select_from(EmergencyContact)
    if clauses:
        condition = and_(*clauses)
        base_q = base_q.where(condition)
        count_q = count_q.where(condition)

    total: int = (await db.execute(count_q)).scalar_one()
    contacts = (
        await db.execute(
            base_q
            .order_by(EmergencyContact.priority.asc(), EmergencyContact.name.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()

    return list(contacts), total


# ---------------------------------------------------------------------------
# create_contact
# ---------------------------------------------------------------------------

async def create_contact(
    db: AsyncSession,
    data: EmergencyContactCreate,
    user_id: str,
) -> EmergencyContact:
    """Register a new emergency contact.

    Writes an audit log entry and commits the session.

    Parameters
    ----------
    db : AsyncSession
    data : EmergencyContactCreate
        Validated schema from the API layer.
    user_id : str
        ID of the operator creating the record.

    Returns
    -------
    EmergencyContact
        The persisted contact record.
    """
    contact = EmergencyContact(
        name=data.name,
        role=data.role,
        phone=data.phone,
        email=str(data.email) if data.email else None,
        service_type=data.service_type.value,
        priority=data.priority,
        notes=data.notes,
        organisation_id=data.organisation_id,
        is_active=data.is_active,
    )
    db.add(contact)
    await db.flush()  # populate ID before logging

    await log_action(
        db,
        "CREATE",
        "emergency_contact",
        user_id=user_id,
        resource_id=contact.id,
        details={
            "name": contact.name,
            "service_type": contact.service_type,
            "phone": contact.phone,
        },
    )

    await db.commit()
    await db.refresh(contact)

    logger.info(
        "Emergency contact created: id=%s name=%s user=%s",
        contact.id, contact.name, user_id,
    )
    return contact


# ---------------------------------------------------------------------------
# update_contact
# ---------------------------------------------------------------------------

async def update_contact(
    db: AsyncSession,
    contact_id: str,
    data: EmergencyContactUpdate,
    user_id: str,
) -> EmergencyContact:
    """Update fields on an existing emergency contact.

    Only fields explicitly set in *data* (non-None) are written.
    Raises HTTP 404 if the contact does not exist.

    Parameters
    ----------
    db : AsyncSession
    contact_id : str
        Primary key of the contact to update.
    data : EmergencyContactUpdate
        Partial update schema.
    user_id : str
        ID of the operator performing the update.

    Returns
    -------
    EmergencyContact
        The updated contact record.
    """
    contact = await _get_contact_or_404(db, contact_id)

    update_fields = data.model_dump(exclude_unset=True)
    changed: dict = {}

    for field, value in update_fields.items():
        if field == "service_type" and value is not None:
            # Coerce the enum to its string value for the ORM column
            value = value.value if hasattr(value, "value") else value
        if field == "email" and value is not None:
            value = str(value)
        setattr(contact, field, value)
        changed[field] = str(value)

    contact.updated_at = datetime.now(timezone.utc)
    db.add(contact)

    await log_action(
        db,
        "UPDATE",
        "emergency_contact",
        user_id=user_id,
        resource_id=contact_id,
        details={"changed_fields": list(changed.keys())},
    )

    await db.commit()
    await db.refresh(contact)

    logger.info(
        "Emergency contact updated: id=%s fields=%s user=%s",
        contact_id, list(changed.keys()), user_id,
    )
    return contact


# ---------------------------------------------------------------------------
# delete_contact
# ---------------------------------------------------------------------------

async def delete_contact(
    db: AsyncSession,
    contact_id: str,
    user_id: str,
) -> None:
    """Permanently delete an emergency contact.

    Raises HTTP 404 if the contact does not exist.

    Parameters
    ----------
    db : AsyncSession
    contact_id : str
        Primary key of the contact to delete.
    user_id : str
        ID of the operator performing the deletion.
    """
    contact = await _get_contact_or_404(db, contact_id)

    contact_name = contact.name  # capture before deletion

    await log_action(
        db,
        "DELETE",
        "emergency_contact",
        user_id=user_id,
        resource_id=contact_id,
        details={"name": contact_name, "phone": contact.phone},
    )

    await db.delete(contact)
    await db.commit()

    logger.info(
        "Emergency contact deleted: id=%s name=%s user=%s",
        contact_id, contact_name, user_id,
    )


# ---------------------------------------------------------------------------
# record_response_action
# ---------------------------------------------------------------------------

async def record_response_action(
    db: AsyncSession,
    *,
    incident_id: str,
    action_type: str,
    user_id: str,
    confirmed: bool,
    description: Optional[str] = None,
    contact_id: Optional[str] = None,
) -> ResponseAction:
    """Record an operator-confirmed emergency response action against an incident.

    This function enforces requirement R8: real emergency services must never
    be contacted automatically.  The caller MUST pass ``confirmed=True`` to
    acknowledge that a human operator has explicitly authorised the dispatch.

    Parameters
    ----------
    db : AsyncSession
    incident_id : str
        ID of the incident the action is attached to (e.g. "VYDRAX-INC-…").
    action_type : str
        Action verb — one of CALL, SMS, EMAIL, DISPATCH_SECURITY,
        CALL_EMS, ALARM, ESCALATE, etc.
    user_id : str
        ID of the operator who triggered the action.
    confirmed : bool
        Must be True.  Raises HTTP 400 when False.
    description : str, optional
        Human-readable notes for the action.
    contact_id : str, optional
        UUID of the EmergencyContact being notified.

    Returns
    -------
    ResponseAction
        The persisted response action record.

    Raises
    ------
    HTTPException 400
        When ``confirmed`` is False — explicit confirmation is required.
    HTTPException 404
        When ``contact_id`` is provided but references a non-existent contact.
    """
    # R8: Require explicit operator confirmation before any real dispatch
    if not confirmed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Emergency response action requires explicit operator confirmation "
                "(confirmed=true). Real emergency services must never be contacted automatically."
            ),
        )

    # Validate contact reference if supplied
    if contact_id:
        await _get_contact_or_404(db, contact_id)

    action = ResponseAction(
        incident_id=incident_id,
        user_id=user_id,
        action_type=action_type,
        description=description,
        contact_id=contact_id,
        status="INITIATED",
    )
    db.add(action)
    await db.flush()  # populate ID before logging

    await log_action(
        db,
        "EMERGENCY_ACTION",
        "incident",
        user_id=user_id,
        resource_id=incident_id,
        details={
            "action_id": action.id,
            "action_type": action_type,
            "contact_id": contact_id,
            "confirmed": True,
        },
    )

    await db.commit()
    await db.refresh(action)

    logger.info(
        "Emergency response action recorded: action_id=%s incident=%s type=%s user=%s",
        action.id, incident_id, action_type, user_id,
    )
    return action
