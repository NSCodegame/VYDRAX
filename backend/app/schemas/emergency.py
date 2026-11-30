"""Emergency contact and response action schemas.

Pydantic v2 models for VYDRAX emergency services directory, priority routing,
and organisation caretaker contacts.  Enum values are aligned with the ORM
layer (EmergencyServiceType) so schemas and DB models stay in sync.
"""

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import AliasChoices, BaseModel, ConfigDict, EmailStr, Field, field_validator

# ---------------------------------------------------------------------------
# Enums — values match app.models.emergency.EmergencyServiceType
# EmergencyContactType is kept as the public schema name for backwards
# compatibility with __init__.py and existing API consumers.
# ---------------------------------------------------------------------------

class EmergencyContactType(str, Enum):
    """Emergency service provider types (mirrors EmergencyServiceType ORM enum)."""
    POLICE = "POLICE"
    AMBULANCE = "AMBULANCE"
    FIRE = "FIRE"
    GENERAL_EMERGENCY = "GENERAL_EMERGENCY"
    ORGANISATION = "ORGANISATION"
    CARETAKER = "CARETAKER"


class EmergencyActionType(str, Enum):
    """Emergency response action types."""
    CALL = "CALL"
    SMS = "SMS"
    EMAIL = "EMAIL"
    ESCALATE = "ESCALATE"
    DISPATCH_SECURITY = "DISPATCH_SECURITY"
    CALL_EMS = "CALL_EMS"
    ALARM = "ALARM"


# ---------------------------------------------------------------------------
# Emergency Contact schemas
# ---------------------------------------------------------------------------

class EmergencyContactBase(BaseModel):
    """Shared fields for emergency contact create/update/response."""

    name: str = Field(..., max_length=255, description="Contact name")
    role: Optional[str] = Field(default=None, max_length=100, description="Contact role or title")
    phone: str = Field(..., max_length=50, description="Primary phone number")
    email: Optional[EmailStr] = Field(default=None, description="Contact email address")
    service_type: EmergencyContactType = Field(
        default=EmergencyContactType.GENERAL_EMERGENCY,
        validation_alias=AliasChoices("service_type", "type"),
        description="Emergency service category",
    )
    priority: int = Field(default=1, ge=1, description="Contact priority (1 = highest)")
    notes: Optional[str] = Field(default=None, description="Additional notes")

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class EmergencyContactCreate(EmergencyContactBase):
    """Request body for registering a new emergency contact."""

    organisation_id: Optional[str] = Field(
        default=None, description="UUID of the associated organisation"
    )
    is_active: bool = Field(default=True, description="Whether the contact is active")


class EmergencyContactUpdate(BaseModel):
    """Request body for updating an emergency contact (all fields optional)."""

    name: Optional[str] = Field(default=None, max_length=255)
    role: Optional[str] = Field(default=None, max_length=100)
    phone: Optional[str] = Field(default=None, max_length=50)
    email: Optional[EmailStr] = None
    service_type: Optional[EmergencyContactType] = Field(
        default=None,
        validation_alias=AliasChoices("service_type", "type"),
    )
    priority: Optional[int] = Field(default=None, ge=1)
    notes: Optional[str] = None
    is_active: Optional[bool] = None
    organisation_id: Optional[str] = None

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class EmergencyContactResponse(EmergencyContactBase):
    """Full emergency contact returned by the API."""

    id: str = Field(description="UUID of the emergency contact")
    organisation_id: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("organisation_id", "org_id"),
        description="UUID of the associated organisation",
    )
    is_active: bool = True
    created_at: datetime
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class EmergencyContactListResponse(BaseModel):
    """Paginated list of emergency contacts."""

    contacts: List[EmergencyContactResponse] = Field(default_factory=list)
    total: int = Field(..., ge=0)

    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------------------
# Response Action schemas
# These cover emergency-triggered dispatch actions recorded against an incident.
# ---------------------------------------------------------------------------

class ResponseActionCreate(BaseModel):
    """Request body for recording an emergency response action."""

    incident_id: str = Field(..., description="ID of the incident (VYDRAX-INC-xxx)")
    action_type: str = Field(
        ..., max_length=100,
        description="Action type e.g. CALL, DISPATCH_SECURITY, ALARM",
    )
    description: Optional[str] = Field(
        default=None, description="Human-readable action detail"
    )
    contact_id: Optional[str] = Field(
        default=None, description="UUID of the emergency contact being notified"
    )
    confirmed: bool = Field(
        default=False,
        description="Operator explicit confirmation flag — must be true to dispatch",
    )

    model_config = ConfigDict(from_attributes=True)


class ResponseActionResponse(BaseModel):
    """Response schema for a dispatched response action."""

    id: str = Field(description="UUID of the response action record")
    incident_id: str
    action_type: str
    description: Optional[str] = None
    contact_id: Optional[str] = None
    contact_name: Optional[str] = Field(
        default=None, description="Name of the notified emergency contact"
    )
    operator_id: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("operator_id", "user_id"),
        description="ID of the operator who triggered the action",
    )
    status: str = Field(default="INITIATED", description="Dispatch status")
    result: Optional[Dict[str, Any]] = Field(
        default=None, description="Dispatch result payload"
    )
    created_at: datetime

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    @field_validator("contact_name", mode="before")
    @classmethod
    def _extract_contact_name(cls, v: Any) -> Optional[str]:
        """Resolve contact name from a nested EmergencyContact ORM object or plain value."""
        if v is None:
            return None
        if isinstance(v, str):
            return v
        if hasattr(v, "name"):
            return getattr(v, "name")
        if isinstance(v, dict):
            return v.get("name")
        return None


# ---------------------------------------------------------------------------
# Emergency Action request / response (kept for backwards compatibility with
# __init__.py and existing API consumers)
# ---------------------------------------------------------------------------

class EmergencyActionRequest(BaseModel):
    """Request schema for executing an emergency response action via the
    /api/emergency/actions endpoint."""

    incident_id: str = Field(..., description="ID of the incident triggering the action")
    contact_id: Optional[str] = Field(
        default=None, description="UUID of the target emergency contact"
    )
    action_type: EmergencyActionType = Field(
        ..., description="Action type: CALL, SMS, EMAIL, ESCALATE, DISPATCH_SECURITY …"
    )
    description: Optional[str] = Field(
        default=None, description="Context notes for the action"
    )
    confirmed: bool = Field(
        default=False, description="Explicit operator confirmation to dispatch emergency action"
    )

    model_config = ConfigDict(from_attributes=True)


class EmergencyActionResponse(BaseModel):
    """Response schema for an executed emergency response action."""

    id: str = Field(description="UUID of the response action record")
    action_type: str
    status: str = "INITIATED"
    contact_name: Optional[str] = None
    incident_id: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

    @field_validator("contact_name", mode="before")
    @classmethod
    def _extract_contact_name(cls, v: Any) -> Optional[str]:
        """Resolve contact name from a nested ORM object or plain value."""
        if v is None:
            return None
        if isinstance(v, str):
            return v
        if hasattr(v, "name"):
            return getattr(v, "name")
        if isinstance(v, dict):
            return v.get("name")
        return None
