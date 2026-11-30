"""
VYDRAX Incident Intelligence Models
Threat events, operator notes, incident assignments, and response workflows.
"""

import enum
import uuid
from datetime import datetime, timezone
from typing import TYPE_CHECKING, List, Optional
from sqlalchemy import Boolean, DateTime, Enum as SAEnum, Float, ForeignKey, Index, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base

if TYPE_CHECKING:
    from app.models.user import User
    from app.models.camera import Camera
    from app.models.organisation import Location
    from app.models.detection import Detection
    from app.models.notification import Notification
    from app.models.emergency import EmergencyContact


class IncidentCategory(str, enum.Enum):
    """Categorization of detected surveillance threats."""
    INTRUSION = "INTRUSION"
    WEAPON_DETECTED = "WEAPON_DETECTED"
    VIOLENCE = "VIOLENCE"
    FALL_DETECTED = "FALL_DETECTED"
    FIRE_SMOKE = "FIRE_SMOKE"
    SUSPICIOUS_OBJECT = "SUSPICIOUS_OBJECT"
    CROWD_ANOMALY = "CROWD_ANOMALY"
    LOITERING = "LOITERING"
    UNAUTHORIZED_ACCESS = "UNAUTHORIZED_ACCESS"
    PERIMETER_BREACH = "PERIMETER_BREACH"
    OTHER = "OTHER"


class IncidentSeverity(str, enum.Enum):
    """Tactical threat severity tiers."""
    INFORMATIONAL = "INFORMATIONAL"
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class VerificationStatus(str, enum.Enum):
    """Human-in-the-loop verification states."""
    PENDING = "PENDING"
    CONFIRMED = "CONFIRMED"
    FALSE_POSITIVE = "FALSE_POSITIVE"
    UNDER_REVIEW = "UNDER_REVIEW"


def generate_incident_id() -> str:
    """Generate human-readable VYDRAX Incident Identifier."""
    return f"VYDRAX-INC-{uuid.uuid4().hex[:8].upper()}"


class Incident(Base):
    """Actionable Security and Safety Incident Event."""
    __tablename__ = "incidents"

    id: Mapped[str] = mapped_column(
        String(50), primary_key=True, default=generate_incident_id
    )
    category: Mapped[IncidentCategory] = mapped_column(
        SAEnum(IncidentCategory), default=IncidentCategory.OTHER, nullable=False, index=True
    )
    severity: Mapped[IncidentSeverity] = mapped_column(
        SAEnum(IncidentSeverity), default=IncidentSeverity.MEDIUM, nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    camera_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("cameras.id", ondelete="SET NULL"), nullable=True, index=True
    )
    location_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("locations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    detection_confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    evidence_snapshot_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    video_clip_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    detection_data: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    verification_status: Mapped[VerificationStatus] = mapped_column(
        SAEnum(VerificationStatus), default=VerificationStatus.PENDING, nullable=False, index=True
    )
    assigned_to: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    resolution_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    camera: Mapped[Optional["Camera"]] = relationship("Camera", back_populates="incidents")
    location: Mapped[Optional["Location"]] = relationship("Location", back_populates="incidents")
    assigned_user: Mapped[Optional["User"]] = relationship(
        "User", foreign_keys=[assigned_to], back_populates="assigned_incidents"
    )
    notes: Mapped[List["IncidentNote"]] = relationship(
        "IncidentNote", back_populates="incident", cascade="all, delete-orphan"
    )
    assignments: Mapped[List["IncidentAssignment"]] = relationship(
        "IncidentAssignment", back_populates="incident", cascade="all, delete-orphan"
    )
    response_actions: Mapped[List["ResponseAction"]] = relationship(
        "ResponseAction", back_populates="incident", cascade="all, delete-orphan"
    )
    detections: Mapped[List["Detection"]] = relationship("Detection", back_populates="incident")
    notifications: Mapped[List["Notification"]] = relationship("Notification", back_populates="incident")

    __table_args__ = (
        Index("ix_incidents_sev_status", "severity", "verification_status"),
        Index("ix_incidents_created_sev", "created_at", "severity"),
    )

    def __repr__(self) -> str:
        return f"<Incident(id='{self.id}', title='{self.title}', severity='{self.severity}')>"


class IncidentNote(Base):
    """Operator Triage Note."""
    __tablename__ = "incident_notes"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    incident_id: Mapped[str] = mapped_column(
        String(50), ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    # Relationships
    incident: Mapped["Incident"] = relationship("Incident", back_populates="notes")
    user: Mapped["User"] = relationship("User", back_populates="incident_notes")


class IncidentAssignment(Base):
    """Audit Trail of Incident Operator Assignments."""
    __tablename__ = "incident_assignments"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    incident_id: Mapped[str] = mapped_column(
        String(50), ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    assigned_by: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    assigned_to: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    # Relationships
    incident: Mapped["Incident"] = relationship("Incident", back_populates="assignments")
    assigner: Mapped["User"] = relationship("User", foreign_keys=[assigned_by])
    assignee: Mapped["User"] = relationship("User", foreign_keys=[assigned_to])


class ResponseAction(Base):
    """Automated or Manual Dispatch Action."""
    __tablename__ = "response_actions"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    incident_id: Mapped[str] = mapped_column(
        String(50), ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    action_type: Mapped[str] = mapped_column(String(100), nullable=False)  # DISPATCH_SECURITY, CALL_EMS, ALARM
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    contact_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("emergency_contacts.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(50), default="INITIATED")  # INITIATED, DISPATCHED, COMPLETED, FAILED
    result: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    # Relationships
    incident: Mapped["Incident"] = relationship("Incident", back_populates="response_actions")
    user: Mapped[Optional["User"]] = relationship("User", back_populates="response_actions")
    contact: Mapped[Optional["EmergencyContact"]] = relationship("EmergencyContact", back_populates="response_actions")
