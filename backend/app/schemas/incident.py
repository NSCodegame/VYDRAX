"""Incident schemas.

Pydantic v2 models for VYDRAX incident intelligence: incidents, operator
notes, and response actions.  Enum values are re-exported from the ORM
models so that schemas and DB models always stay in sync.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, field_validator

# Re-export enums from the ORM layer for consistent values across the codebase.
from app.models.incident import (
    IncidentCategory,
    IncidentSeverity,
    VerificationStatus,
)

# ---------------------------------------------------------------------------
# Backwards-compatible aliases used by __init__.py and other modules.
# ---------------------------------------------------------------------------

IncidentVerificationStatus = VerificationStatus
IncidentStatus = VerificationStatus  # legacy alias


# ---------------------------------------------------------------------------
# Incident Note schemas
# ---------------------------------------------------------------------------

class IncidentNoteCreate(BaseModel):
    """Request body for adding a note to an incident."""

    content: str = Field(..., min_length=1, description="Note content")

    model_config = ConfigDict(from_attributes=True)


class IncidentNoteResponse(BaseModel):
    """Response schema for an incident note."""

    id: str
    incident_id: str
    user_id: str
    content: str
    created_at: datetime
    author_name: Optional[str] = Field(
        default=None, description="Display name of the note author"
    )

    model_config = ConfigDict(from_attributes=True)

    @field_validator("author_name", mode="before")
    @classmethod
    def _extract_author_name(cls, v: Any) -> Optional[str]:
        """Resolve author name from a nested User ORM object or plain value."""
        if v is None:
            return None
        if isinstance(v, str):
            return v
        if hasattr(v, "full_name") and getattr(v, "full_name"):
            return getattr(v, "full_name")
        if hasattr(v, "username"):
            return getattr(v, "username")
        if isinstance(v, dict):
            return v.get("full_name") or v.get("username")
        return None


# ---------------------------------------------------------------------------
# Response Action schemas
# ---------------------------------------------------------------------------

class ResponseActionCreate(BaseModel):
    """Request body for recording a response action on an incident."""

    incident_id: str = Field(..., description="Target incident ID (VYDRAX-INC-xxx)")
    action_type: str = Field(
        ..., max_length=100,
        description="Action type e.g. DISPATCH_SECURITY, CALL_EMS, ALARM",
    )
    description: Optional[str] = Field(default=None, description="Human-readable action detail")
    confirmed: bool = Field(
        default=False, description="Operator explicit confirmation flag"
    )

    model_config = ConfigDict(from_attributes=True)


class ResponseActionResponse(BaseModel):
    """Response schema for a dispatched response action."""

    id: str
    incident_id: str
    action_type: str
    description: Optional[str] = None
    operator_id: Optional[str] = Field(
        default=None, description="ID of the operator who triggered the action"
    )
    operator_name: Optional[str] = Field(
        default=None, description="Display name of the operator"
    )
    confirmed: bool = Field(default=False)
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

    @field_validator("operator_name", mode="before")
    @classmethod
    def _extract_operator_name(cls, v: Any) -> Optional[str]:
        if v is None:
            return None
        if isinstance(v, str):
            return v
        if hasattr(v, "full_name") and getattr(v, "full_name"):
            return getattr(v, "full_name")
        if hasattr(v, "username"):
            return getattr(v, "username")
        if isinstance(v, dict):
            return v.get("full_name") or v.get("username")
        return None


# ---------------------------------------------------------------------------
# Incident Create / Update
# ---------------------------------------------------------------------------

class IncidentBase(BaseModel):
    """Shared incident fields."""

    category: IncidentCategory = Field(
        default=IncidentCategory.OTHER, description="Incident threat category"
    )
    severity: IncidentSeverity = Field(
        default=IncidentSeverity.MEDIUM, description="Threat severity tier"
    )
    title: str = Field(..., max_length=255, description="Brief incident title")
    description: Optional[str] = Field(
        default=None, description="Detailed incident description"
    )

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class IncidentCreate(IncidentBase):
    """Request body for creating a new incident."""

    camera_id: Optional[str] = Field(
        default=None, description="UUID of the camera that detected the event"
    )
    location_id: Optional[str] = Field(
        default=None, description="UUID of the physical location"
    )
    confidence: Optional[float] = Field(
        default=None, ge=0.0, le=1.0,
        description="Detection confidence score (0–1)",
    )
    evidence_snapshot_path: Optional[str] = Field(
        default=None, max_length=500,
        description="Filesystem path or URL of the evidence snapshot",
    )
    is_demo: bool = Field(default=False, description="Mark as demo/synthetic data")
    detection_data: Optional[Dict[str, Any]] = Field(
        default=None, description="Raw detection payload metadata"
    )


class IncidentUpdate(BaseModel):
    """Request body for updating mutable incident fields."""

    title: Optional[str] = Field(default=None, max_length=255)
    description: Optional[str] = None
    severity: Optional[IncidentSeverity] = None
    verification_status: Optional[VerificationStatus] = Field(
        default=None,
        validation_alias=AliasChoices("verification_status", "status"),
    )
    assigned_to: Optional[str] = Field(
        default=None, description="UUID of the operator to assign"
    )
    resolution_notes: Optional[str] = None

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


# ---------------------------------------------------------------------------
# Incident Response
# ---------------------------------------------------------------------------

class IncidentResponse(BaseModel):
    """Full incident response returned by list and single-item endpoints."""

    id: str = Field(description="VYDRAX-INC-xxx formatted identifier")
    category: IncidentCategory
    severity: IncidentSeverity
    title: str
    description: Optional[str] = None
    camera_id: Optional[str] = None
    camera_name: Optional[str] = None
    location_id: Optional[str] = None
    location_name: Optional[str] = None
    detection_confidence: Optional[float] = Field(
        default=None,
        validation_alias=AliasChoices("detection_confidence", "confidence"),
    )
    verification_status: VerificationStatus = Field(
        default=VerificationStatus.PENDING,
        validation_alias=AliasChoices("verification_status", "status"),
    )
    assigned_to: Optional[str] = None
    assigned_name: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    resolved_at: Optional[datetime] = None
    is_demo: bool = False

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    @field_validator("camera_name", mode="before")
    @classmethod
    def _extract_camera_name(cls, v: Any) -> Optional[str]:
        if v is None:
            return None
        if isinstance(v, str):
            return v
        if hasattr(v, "name"):
            return getattr(v, "name")
        if isinstance(v, dict):
            return v.get("name")
        return None

    @field_validator("location_name", mode="before")
    @classmethod
    def _extract_location_name(cls, v: Any) -> Optional[str]:
        if v is None:
            return None
        if isinstance(v, str):
            return v
        if hasattr(v, "name"):
            return getattr(v, "name")
        if isinstance(v, dict):
            return v.get("name")
        return None

    @field_validator("assigned_name", mode="before")
    @classmethod
    def _extract_assigned_name(cls, v: Any) -> Optional[str]:
        if v is None:
            return None
        if isinstance(v, str):
            return v
        if hasattr(v, "full_name") and getattr(v, "full_name"):
            return getattr(v, "full_name")
        if hasattr(v, "username"):
            return getattr(v, "username")
        if isinstance(v, dict):
            return v.get("full_name") or v.get("username")
        return None


class IncidentDetailResponse(IncidentResponse):
    """Extended incident response including notes, actions, and raw evidence."""

    notes: List[IncidentNoteResponse] = Field(default_factory=list)
    response_actions: List[ResponseActionResponse] = Field(default_factory=list)
    evidence_snapshot_path: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices(
            "evidence_snapshot_path", "evidence_snapshot_url"
        ),
    )
    detection_data: Optional[Dict[str, Any]] = None
    resolution_notes: Optional[str] = None

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class IncidentListResponse(BaseModel):
    """Paginated list of incidents."""

    items: List[IncidentResponse] = Field(default_factory=list)
    total: int = Field(..., ge=0)
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)

    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------------------
# Workflow request bodies (kept for backwards compatibility)
# ---------------------------------------------------------------------------

class IncidentVerifyRequest(BaseModel):
    """Request body for verifying or rejecting an incident."""

    verification_status: VerificationStatus = Field(
        ..., description="New verification status"
    )
    notes: Optional[str] = Field(
        default=None, max_length=1000, description="Verification notes"
    )

    model_config = ConfigDict(from_attributes=True)


class IncidentAssignRequest(BaseModel):
    """Request body for assigning an incident to an operator."""

    assigned_to: str = Field(..., description="UUID of the target operator")
    notes: Optional[str] = Field(
        default=None, max_length=1000, description="Assignment remarks"
    )

    model_config = ConfigDict(from_attributes=True)


class IncidentEscalateRequest(BaseModel):
    """Request body for escalating an incident."""

    severity: IncidentSeverity = Field(
        default=IncidentSeverity.CRITICAL, description="New escalated severity"
    )
    notes: Optional[str] = Field(
        default=None, max_length=1000, description="Escalation explanation"
    )
    notify_contacts: bool = Field(
        default=True, description="Whether to notify emergency contacts"
    )

    model_config = ConfigDict(from_attributes=True)


class IncidentResolveRequest(BaseModel):
    """Request body for resolving an incident."""

    resolution_notes: str = Field(
        ..., min_length=1, max_length=2000, description="Resolution summary"
    )
    false_positive: bool = Field(
        default=False, description="Mark as false-positive detection"
    )

    model_config = ConfigDict(from_attributes=True)


class IncidentFilterParams(BaseModel):
    """Query parameter model for filtering incident lists."""

    category: Optional[str] = None
    severity: Optional[IncidentSeverity] = None
    verification_status: Optional[str] = None
    camera_id: Optional[str] = None
    location_id: Optional[str] = None
    date_from: Optional[datetime] = None
    date_to: Optional[datetime] = None
    assigned_to: Optional[str] = None
    search: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)
