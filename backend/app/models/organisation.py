"""
VYDRAX Organisation & Location Models
Multi-tenant organizational structure and physical monitoring locations.
"""

import uuid
from datetime import datetime, timezone
from typing import TYPE_CHECKING, List, Optional
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base

if TYPE_CHECKING:
    from app.models.user import User
    from app.models.camera import Camera, RestrictedZone
    from app.models.incident import Incident
    from app.models.emergency import EmergencyContact


class Organisation(Base):
    """Enterprise or Agency Tenant Organisation."""
    __tablename__ = "organisations"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    name: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    address: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    city: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    state: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    country: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    logo_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    settings: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    users: Mapped[List["User"]] = relationship("User", back_populates="organisation")
    locations: Mapped[List["Location"]] = relationship(
        "Location", back_populates="organisation", cascade="all, delete-orphan"
    )
    emergency_contacts: Mapped[List["EmergencyContact"]] = relationship(
        "EmergencyContact", back_populates="organisation"
    )

    def __repr__(self) -> str:
        return f"<Organisation(id='{self.id}', name='{self.name}')>"


class Location(Base):
    """Physical Facility, Site, or Compound Area."""
    __tablename__ = "locations"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    name: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    address: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    latitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    longitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    organisation_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organisations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    location_type: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    floor_plan_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    organisation: Mapped["Organisation"] = relationship("Organisation", back_populates="locations")
    cameras: Mapped[List["Camera"]] = relationship(
        "Camera", back_populates="location", cascade="all, delete-orphan"
    )
    incidents: Mapped[List["Incident"]] = relationship("Incident", back_populates="location")
    restricted_zones: Mapped[List["RestrictedZone"]] = relationship(
        "RestrictedZone", back_populates="location", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_locations_org_active", "organisation_id", "is_active"),
    )

    def __repr__(self) -> str:
        return f"<Location(id='{self.id}', name='{self.name}', type='{self.location_type}')>"
