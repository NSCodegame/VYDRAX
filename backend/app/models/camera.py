"""
VYDRAX Camera & Sensor Models
Surveillance cameras, live stream relays, and geospatial restricted zones.
"""

import enum
import uuid
from datetime import datetime, timezone
from typing import TYPE_CHECKING, List, Optional
from sqlalchemy import Boolean, DateTime, Enum as SAEnum, ForeignKey, Index, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base

if TYPE_CHECKING:
    from app.models.organisation import Location
    from app.models.incident import Incident
    from app.models.detection import Detection
    from app.models.video import Video


class CameraType(str, enum.Enum):
    """Camera hardware interface types."""
    IP = "IP"
    USB = "USB"
    RTSP = "RTSP"
    FILE = "FILE"


class CameraStatus(str, enum.Enum):
    """Operational statuses for surveillance nodes."""
    ONLINE = "ONLINE"
    OFFLINE = "OFFLINE"
    MAINTENANCE = "MAINTENANCE"
    ERROR = "ERROR"


class Camera(Base):
    """Surveillance Camera Sensor Node."""
    __tablename__ = "cameras"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    name: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    location_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("locations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    camera_type: Mapped[CameraType] = mapped_column(
        SAEnum(CameraType), default=CameraType.IP, nullable=False
    )
    stream_url: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    status: Mapped[CameraStatus] = mapped_column(
        SAEnum(CameraStatus), default=CameraStatus.OFFLINE, nullable=False, index=True
    )
    resolution: Mapped[Optional[str]] = mapped_column(String(50), default="1920x1080")
    fps: Mapped[Optional[int]] = mapped_column(Integer, default=30)
    is_recording: Mapped[bool] = mapped_column(Boolean, default=False)
    last_heartbeat: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    configuration: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    location: Mapped["Location"] = relationship("Location", back_populates="cameras")
    streams: Mapped[List["CameraStream"]] = relationship(
        "CameraStream", back_populates="camera", cascade="all, delete-orphan"
    )
    incidents: Mapped[List["Incident"]] = relationship("Incident", back_populates="camera")
    detections: Mapped[List["Detection"]] = relationship("Detection", back_populates="camera")
    restricted_zones: Mapped[List["RestrictedZone"]] = relationship("RestrictedZone", back_populates="camera")
    videos: Mapped[List["Video"]] = relationship("Video", back_populates="camera")

    __table_args__ = (
        Index("ix_cameras_loc_status", "location_id", "status"),
    )

    def __repr__(self) -> str:
        return f"<Camera(id='{self.id}', name='{self.name}', status='{self.status}')>"


class CameraStream(Base):
    """Relayed or Transcoded Live Video Stream."""
    __tablename__ = "camera_streams"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    camera_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("cameras.id", ondelete="CASCADE"), nullable=False, index=True
    )
    stream_type: Mapped[str] = mapped_column(String(50), default="HLS")  # HLS, WebRTC, RTSP
    stream_url: Mapped[str] = mapped_column(String(1000), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    # Relationships
    camera: Mapped["Camera"] = relationship("Camera", back_populates="streams")

    def __repr__(self) -> str:
        return f"<CameraStream(id='{self.id}', camera_id='{self.camera_id}', type='{self.stream_type}')>"


class RestrictedZone(Base):
    """Geofenced Polygon Boundary for Intrusion & Loitering Rules."""
    __tablename__ = "restricted_zones"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    name: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    location_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("locations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    camera_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("cameras.id", ondelete="SET NULL"), nullable=True, index=True
    )
    zone_type: Mapped[str] = mapped_column(String(100), default="RESTRICTED_ACCESS")
    polygon_coords: Mapped[list] = mapped_column(JSON, default=list)  # [[x1,y1], [x2,y2], ...]
    schedule: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)  # Active time windows
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    severity: Mapped[str] = mapped_column(String(50), default="HIGH")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    location: Mapped["Location"] = relationship("Location", back_populates="restricted_zones")
    camera: Mapped[Optional["Camera"]] = relationship("Camera", back_populates="restricted_zones")

    def __repr__(self) -> str:
        return f"<RestrictedZone(id='{self.id}', name='{self.name}', type='{self.zone_type}')>"
