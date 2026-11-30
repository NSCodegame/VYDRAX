"""
VYDRAX AI Detection & Model Registry Models
Raw inference detections, bounding boxes, and active ML model weights metadata.
"""

import enum
import uuid
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Optional
from sqlalchemy import Boolean, DateTime, Enum as SAEnum, Float, ForeignKey, Index, Integer, JSON, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base

if TYPE_CHECKING:
    from app.models.camera import Camera
    from app.models.incident import Incident


class DetectionType(str, enum.Enum):
    """Categorical detection tags emitted by inference engines."""
    PERSON = "PERSON"
    WEAPON = "WEAPON"
    FIRE = "FIRE"
    SMOKE = "SMOKE"
    FALL = "FALL"
    FIGHT = "FIGHT"
    ABANDONED_OBJECT = "ABANDONED_OBJECT"
    ANOMALY = "ANOMALY"
    ZONE_INTRUSION = "ZONE_INTRUSION"
    VEHICLE = "VEHICLE"
    OTHER = "OTHER"


class Detection(Base):
    """Individual Frame Detection Record."""
    __tablename__ = "detections"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    camera_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("cameras.id", ondelete="CASCADE"), nullable=False, index=True
    )
    incident_id: Mapped[Optional[str]] = mapped_column(
        String(50), ForeignKey("incidents.id", ondelete="SET NULL"), nullable=True, index=True
    )
    detection_type: Mapped[DetectionType] = mapped_column(
        SAEnum(DetectionType), default=DetectionType.OTHER, nullable=False, index=True
    )
    model_name: Mapped[str] = mapped_column(String(100), nullable=False)
    model_version: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    bounding_box: Mapped[dict] = mapped_column(JSON, default=dict)  # {"x": .., "y": .., "w": .., "h": ..}
    # Map SQL column name 'metadata' to python attribute 'detection_metadata' to avoid conflict with Base.metadata
    detection_metadata: Mapped[Optional[dict]] = mapped_column("metadata", JSON, nullable=True)
    frame_number: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True
    )
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    # Relationships
    camera: Mapped["Camera"] = relationship("Camera", back_populates="detections")
    incident: Mapped[Optional["Incident"]] = relationship("Incident", back_populates="detections")

    __table_args__ = (
        Index("ix_detections_cam_time", "camera_id", "timestamp"),
    )

    def __repr__(self) -> str:
        return f"<Detection(id='{self.id}', type='{self.detection_type}', conf={self.confidence:.2f})>"


class ModelRegistry(Base):
    """Machine Learning & Vision Model Registry."""
    __tablename__ = "model_registry"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    name: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    version: Mapped[str] = mapped_column(String(50), nullable=False)
    model_type: Mapped[str] = mapped_column(String(100), nullable=False)  # OBJECT_DETECTION, POSE, VLM, ACTION
    file_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_loaded: Mapped[bool] = mapped_column(Boolean, default=False)
    accuracy_metrics: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    configuration: Mapped[dict] = mapped_column(JSON, default=dict)
    last_used: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    def __repr__(self) -> str:
        return f"<ModelRegistry(name='{self.name}', version='{self.version}', active={self.is_active})>"
