"""
VYDRAX Notification Schemas
Pydantic v2 request/response models for the notification alert system.

Relates to: R7 Real-Time Alerts (R7.5 Notification delivery, R7.6 Acknowledge workflow)
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


# ---------------------------------------------------------------------------
# Enumerations (mirror app.models.notification for schema independence)
# ---------------------------------------------------------------------------


class NotificationChannel(str, Enum):
    """Alert delivery channel."""

    DASHBOARD = "DASHBOARD"
    EMAIL = "EMAIL"
    SMS = "SMS"


class NotificationStatus(str, Enum):
    """Lifecycle status of a dispatched notification."""

    QUEUED = "QUEUED"
    SENT = "SENT"
    DELIVERED = "DELIVERED"
    FAILED = "FAILED"
    ACKNOWLEDGED = "ACKNOWLEDGED"


# ---------------------------------------------------------------------------
# Core response schema
# ---------------------------------------------------------------------------


class NotificationResponse(BaseModel):
    """Full notification detail — maps 1-to-1 to the Notification ORM model."""

    model_config = ConfigDict(from_attributes=True)

    id: str = Field(..., description="UUID primary key")
    user_id: Optional[str] = Field(default=None, description="Target user UUID")
    incident_id: Optional[str] = Field(default=None, description="Associated incident UUID")

    channel: NotificationChannel = Field(
        default=NotificationChannel.DASHBOARD,
        description="Delivery channel used",
    )
    title: str = Field(..., max_length=255, description="Notification headline")
    message: str = Field(..., description="Full notification body")
    severity: str = Field(default="MEDIUM", max_length=50, description="Severity label")
    status: NotificationStatus = Field(
        default=NotificationStatus.QUEUED,
        description="Current delivery lifecycle status",
    )

    # Timestamps
    created_at: datetime = Field(..., description="When the notification was created")
    sent_at: Optional[datetime] = Field(default=None, description="When dispatch was attempted")
    delivered_at: Optional[datetime] = Field(default=None, description="When delivery was confirmed")
    acknowledged_at: Optional[datetime] = Field(
        default=None, description="When the recipient acknowledged the alert"
    )

    # Delivery diagnostics
    error_message: Optional[str] = Field(default=None, description="Error detail if dispatch failed")
    retry_count: int = Field(default=0, ge=0, description="Number of delivery retries attempted")

    @property
    def is_read(self) -> bool:
        """Convenience flag: True when status is ACKNOWLEDGED."""
        return self.status == NotificationStatus.ACKNOWLEDGED


# ---------------------------------------------------------------------------
# Paginated list wrapper
# ---------------------------------------------------------------------------


class NotificationListResponse(BaseModel):
    """Paginated collection of notifications."""

    model_config = ConfigDict(from_attributes=True)

    items: List[NotificationResponse] = Field(
        default_factory=list, description="Notification records for the current page"
    )
    total: int = Field(..., ge=0, description="Total matching records across all pages")
    page: int = Field(..., ge=1, description="Current page number (1-indexed)")
    page_size: int = Field(..., ge=1, description="Number of items per page")


# ---------------------------------------------------------------------------
# Request schemas
# ---------------------------------------------------------------------------


class AcknowledgeRequest(BaseModel):
    """Request body for acknowledging a notification."""

    model_config = ConfigDict(from_attributes=True)

    note: Optional[str] = Field(
        default=None,
        max_length=1000,
        description="Optional operator note attached to the acknowledgement",
    )


# ---------------------------------------------------------------------------
# Utility response schemas
# ---------------------------------------------------------------------------


class UnreadCountResponse(BaseModel):
    """Response carrying the number of unread notifications for the caller."""

    model_config = ConfigDict(from_attributes=True)

    count: int = Field(..., ge=0, description="Number of unread (non-acknowledged) notifications")


# ---------------------------------------------------------------------------
# Retained helper schemas (used by notification_service / test endpoint)
# ---------------------------------------------------------------------------


class NotificationBase(BaseModel):
    """Shared fields for notification create/update schemas."""

    model_config = ConfigDict(from_attributes=True)

    title: str = Field(..., max_length=255, description="Notification headline")
    message: str = Field(..., max_length=4000, description="Notification body")
    severity: str = Field(default="MEDIUM", max_length=50, description="Severity label")
    channel: NotificationChannel = Field(
        default=NotificationChannel.DASHBOARD, description="Delivery channel"
    )


class NotificationCreate(NotificationBase):
    """Internal schema for creating a notification record."""

    model_config = ConfigDict(from_attributes=True)

    incident_id: Optional[str] = Field(default=None)
    user_id: Optional[str] = Field(default=None)


class NotificationTestRequest(BaseModel):
    """Request body for the test-notification endpoint."""

    model_config = ConfigDict(from_attributes=True)

    channel: NotificationChannel = Field(
        default=NotificationChannel.EMAIL, description="Channel to exercise"
    )
    recipient: str = Field(
        ..., min_length=1, max_length=255, description="Destination address or phone number"
    )
