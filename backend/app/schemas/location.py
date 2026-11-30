"""Location schemas.

Re-exports from camera.py for backwards compatibility.
The canonical definitions live in app.schemas.camera.
"""

from app.schemas.camera import (
    LocationCreate,
    LocationUpdate,
    LocationResponse,
)
from datetime import datetime
from typing import List, Optional
from pydantic import AliasChoices, BaseModel, ConfigDict, Field


class LocationBase(BaseModel):
    """Base location schema (extended with location_type for legacy use)."""
    name: str = Field(..., max_length=255, description="Location site name")
    description: Optional[str] = Field(default=None, max_length=500, description="Site description")
    address: Optional[str] = Field(default=None, max_length=500, description="Physical address")
    latitude: Optional[float] = Field(default=None, ge=-90.0, le=90.0, description="GPS latitude")
    longitude: Optional[float] = Field(default=None, ge=-180.0, le=180.0, description="GPS longitude")
    location_type: Optional[str] = Field(
        default=None,
        max_length=50,
        validation_alias=AliasChoices("location_type", "type"),
        description="Location category (campus, hospital, warehouse, etc.)",
    )

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class LocationListResponse(BaseModel):
    """Response schema for listing locations."""
    locations: List[LocationResponse] = Field(default_factory=list)
    total: int = Field(..., ge=0)

    model_config = ConfigDict(from_attributes=True)


__all__ = [
    "LocationBase",
    "LocationCreate",
    "LocationUpdate",
    "LocationResponse",
    "LocationListResponse",
]
