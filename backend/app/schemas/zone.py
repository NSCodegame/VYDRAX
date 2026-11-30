"""Restricted Zone schemas.

Re-exports from camera.py for backwards compatibility.
The canonical definitions live in app.schemas.camera.
"""

from app.schemas.camera import (
    RestrictedZoneCreate,
    RestrictedZoneResponse,
)
from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class RestrictedZoneBase(BaseModel):
    """Base schema for restricted security zones."""
    name: str = Field(..., max_length=255, description="Zone identifier name")
    description: Optional[str] = Field(default=None, max_length=500, description="Zone description")
    location_id: Optional[str] = Field(default=None, description="Associated location UUID")
    camera_id: Optional[str] = Field(default=None, description="Associated camera UUID")
    zone_type: str = Field(default="RESTRICTED_ACCESS", max_length=100, description="Zone classification")
    polygon_coords: List[List[float]] = Field(
        default_factory=list,
        description="List of polygon coordinate vertices [[x1, y1], [x2, y2], ...]",
    )
    schedule: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Active schedule restrictions e.g. {'days': [0,1,2,3,4], 'start': '18:00', 'end': '06:00'}",
    )
    severity: str = Field(default="HIGH", max_length=50, description="Alarm severity when violated")

    model_config = ConfigDict(from_attributes=True)


class RestrictedZoneUpdate(BaseModel):
    """Schema for updating a restricted zone."""
    name: Optional[str] = Field(default=None, max_length=255)
    description: Optional[str] = Field(default=None, max_length=500)
    location_id: Optional[str] = None
    camera_id: Optional[str] = None
    zone_type: Optional[str] = Field(default=None, max_length=100)
    polygon_coords: Optional[List[List[float]]] = None
    schedule: Optional[Dict[str, Any]] = None
    severity: Optional[str] = Field(default=None, max_length=50)
    is_active: Optional[bool] = None

    model_config = ConfigDict(from_attributes=True)


class RestrictedZoneListResponse(BaseModel):
    """Response schema for listing restricted zones."""
    zones: List[RestrictedZoneResponse] = Field(default_factory=list)
    total: int = Field(..., ge=0)

    model_config = ConfigDict(from_attributes=True)


__all__ = [
    "RestrictedZoneBase",
    "RestrictedZoneCreate",
    "RestrictedZoneUpdate",
    "RestrictedZoneResponse",
    "RestrictedZoneListResponse",
]
