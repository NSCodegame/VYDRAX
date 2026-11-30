"""
VYDRAX Emergency Services & First Responder Models
Emergency service directory, priority routing, and organization caretaker contacts.
"""

import enum
import uuid
from datetime import datetime, timezone
from typing import TYPE_CHECKING, List, Optional
from sqlalchemy import Boolean, DateTime, Enum as SAEnum, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base

if TYPE_CHECKING:
    from app.models.organisation import Organisation
    from app.models.incident import ResponseAction


class EmergencyServiceType(str, enum.Enum):
    """Emergency responder service categorization."""
    POLICE = "POLICE"
    AMBULANCE = "AMBULANCE"
    FIRE = "FIRE"
    GENERAL_EMERGENCY = "GENERAL_EMERGENCY"
    ORGANISATION = "ORGANISATION"
    CARETAKER = "CARETAKER"


class EmergencyContact(Base):
    """Emergency Services & First Responder Directory Entry."""
    __tablename__ = "emergency_contacts"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    phone: Mapped[str] = mapped_column(String(50), nullable=False)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    service_type: Mapped[EmergencyServiceType] = mapped_column(
        SAEnum(EmergencyServiceType), default=EmergencyServiceType.GENERAL_EMERGENCY, nullable=False, index=True
    )
    priority: Mapped[int] = mapped_column(Integer, default=1)  # 1 = highest priority
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    organisation_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("organisations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    organisation: Mapped[Optional["Organisation"]] = relationship(
        "Organisation", back_populates="emergency_contacts"
    )
    response_actions: Mapped[List["ResponseAction"]] = relationship(
        "ResponseAction", back_populates="contact"
    )

    def __repr__(self) -> str:
        return f"<EmergencyContact(name='{self.name}', phone='{self.phone}', type='{self.service_type}')>"
