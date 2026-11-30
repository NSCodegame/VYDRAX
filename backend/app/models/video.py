"""
VYDRAX Video Upload & Processing Pipeline Models
Uploaded surveillance footage, batch video analysis, and pipeline progress tracking.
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
    from app.models.user import User


class VideoProcessingStatus(str, enum.Enum):
    """State machine for asynchronous video processing workers."""
    PENDING = "PENDING"
    PROCESSING = "PROCESSING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class Video(Base):
    """Archived Footage or User-Uploaded Video Clip."""
    __tablename__ = "videos"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_path: Mapped[str] = mapped_column(String(1000), nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)  # in bytes
    duration: Mapped[Optional[float]] = mapped_column(Float, nullable=True)  # in seconds
    resolution: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)  # e.g., "1920x1080"
    fps: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    format: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)  # e.g., "mp4"
    camera_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("cameras.id", ondelete="SET NULL"), nullable=True, index=True
    )
    upload_by: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    processing_status: Mapped[VideoProcessingStatus] = mapped_column(
        SAEnum(VideoProcessingStatus), default=VideoProcessingStatus.PENDING, nullable=False, index=True
    )
    processing_progress: Mapped[float] = mapped_column(Float, default=0.0)  # 0.0 to 100.0%
    analysis_results: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    camera: Mapped[Optional["Camera"]] = relationship("Camera", back_populates="videos")
    uploader: Mapped[Optional["User"]] = relationship("User", foreign_keys=[upload_by])

    __table_args__ = (
        Index("ix_videos_status_created", "processing_status", "created_at"),
    )

    def __repr__(self) -> str:
        return f"<Video(id='{self.id}', filename='{self.filename}', status='{self.processing_status}')>"
