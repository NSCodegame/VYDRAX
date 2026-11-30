"""Camera, Location, and RestrictedZone schemas.

Pydantic v2 models for surveillance cameras, physical locations, and
geofenced restricted zones. All primary keys are UUID strings (str)
to match the SQLAlchemy models using String(36).
"""

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import AliasChoices, BaseModel, ConfigDict, Field, field_validator


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class CameraType(str, Enum):
    """Supported camera types."""
    IP = "IP"
    USB = "USB"
    RTSP = "RTSP"
    FILE = "FILE"


class CameraStatus(str, Enum):
    """Camera operational status."""
    ONLINE = "ONLINE"
    OFFLINE = "OFFLINE"
    MAINTENANCE = "MAINTENANCE"
    ERROR = "ERROR"


# ---------------------------------------------------------------------------
# Camera schemas
# ---------------------------------------------------------------------------

class CameraBase(BaseModel):
    """Base camera schema."""
    name: str = Field(..., max_length=255, description="Camera display name")
    description: Optional[str] = Field(default=None, max_length=500, description="Camera description")
    location_id: Optional[str] = Field(default=None, description="Associated location UUID")
    camera_type: CameraType = Field(
        default=CameraType.IP,
        validation_alias=AliasChoices("camera_type", "type"),
        description="Camera connection/hardware type",
    )
    stream_url: Optional[str] = Field(default=None, max_length=500, description="RTSP/HTTP stream URL")
    resolution: Optional[str] = Field(default="1920x1080", max_length=20, description="Resolution e.g. 1920x1080")
    fps: Optional[float] = Field(default=30.0, ge=1.0, le=120.0, description="Frames per second")

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class CameraCreate(CameraBase):
    """Schema for creating a camera."""
    is_recording: bool = Field(
        default=False,
        validation_alias=AliasChoices("is_recording", "recording_enabled"),
        description="Whether recording is enabled",
    )


class CameraUpdate(BaseModel):
    """Schema for updating camera attributes."""
    name: Optional[str] = Field(default=None, max_length=255)
    description: Optional[str] = Field(default=None, max_length=500)
    location_id: Optional[str] = None
    camera_type: Optional[CameraType] = Field(
        default=None,
        validation_alias=AliasChoices("camera_type", "type"),
    )
    stream_url: Optional[str] = Field(default=None, max_length=500)
    resolution: Optional[str] = Field(default=None, max_length=20)
    fps: Optional[float] = Field(default=None, ge=1.0, le=120.0)
    is_recording: Optional[bool] = Field(
        default=None,
        validation_alias=AliasChoices("is_recording", "recording_enabled"),
    )
    status: Optional[CameraStatus] = None

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class CameraResponse(CameraBase):
    """Response schema for camera details."""
    id: str
    status: CameraStatus = CameraStatus.OFFLINE
    is_recording: bool = Field(
        default=False,
        validation_alias=AliasChoices("is_recording", "recording_enabled"),
    )
    last_heartbeat: Optional[datetime] = None
    location_name: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    @field_validator("location_name", mode="before")
    @classmethod
    def extract_location_name(cls, v: Any) -> Optional[str]:
        if v is not None:
            if isinstance(v, str):
                return v
            if hasattr(v, "name"):
                return getattr(v, "name")
            if isinstance(v, dict):
                return v.get("name")
        return None


class CameraListResponse(BaseModel):
    """Response schema for listing cameras."""
    cameras: List[CameraResponse] = Field(default_factory=list)
    total: int = Field(..., ge=0)

    model_config = ConfigDict(from_attributes=True)


class CameraConnectRequest(BaseModel):
    """Request schema for testing or initiating a camera stream connection."""
    stream_url: str = Field(..., min_length=1, max_length=500, description="Stream URL to connect")
    stream_type: Optional[str] = Field(default="RTSP", description="Stream protocol/type (RTSP, HLS, USB, etc.)")

    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------------------
# RestrictedZone schemas
# ---------------------------------------------------------------------------

class RestrictedZoneCreate(BaseModel):
    """Schema for creating a restricted zone."""
    name: str = Field(..., max_length=255, description="Zone identifier name")
    description: Optional[str] = Field(default=None, max_length=500, description="Zone description")
    location_id: str = Field(..., description="Associated location UUID")
    camera_id: Optional[str] = Field(default=None, description="Associated camera UUID")
    zone_type: str = Field(default="RESTRICTED_ACCESS", max_length=100, description="Zone classification type")
    polygon_coords: List[List[float]] = Field(
        default_factory=list,
        description="Polygon vertices [[x1, y1], [x2, y2], ...]",
    )
    schedule: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Active schedule e.g. {'days': [0,1,2,3,4], 'start': '18:00', 'end': '06:00'}",
    )
    is_active: bool = Field(default=True, description="Whether zone monitoring is active")
    severity: str = Field(default="HIGH", max_length=50, description="Alert severity when zone is violated")

    model_config = ConfigDict(from_attributes=True)


class RestrictedZoneResponse(RestrictedZoneCreate):
    """Response schema for restricted zone details."""
    id: str
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------------------
# Location schemas
# ---------------------------------------------------------------------------

class LocationCreate(BaseModel):
    """Schema for creating a location."""
    name: str = Field(..., max_length=255, description="Location site name")
    description: Optional[str] = Field(default=None, max_length=500, description="Site description")
    address: Optional[str] = Field(default=None, max_length=500, description="Physical address")
    latitude: Optional[float] = Field(default=None, ge=-90.0, le=90.0, description="GPS latitude")
    longitude: Optional[float] = Field(default=None, ge=-180.0, le=180.0, description="GPS longitude")
    is_active: bool = Field(default=True, description="Whether location is active")

    model_config = ConfigDict(from_attributes=True)


class LocationUpdate(BaseModel):
    """Schema for updating a location."""
    name: Optional[str] = Field(default=None, max_length=255)
    description: Optional[str] = Field(default=None, max_length=500)
    address: Optional[str] = Field(default=None, max_length=500)
    latitude: Optional[float] = Field(default=None, ge=-90.0, le=90.0)
    longitude: Optional[float] = Field(default=None, ge=-180.0, le=180.0)
    is_active: Optional[bool] = None

    model_config = ConfigDict(from_attributes=True)


class LocationResponse(LocationCreate):
    """Response schema for location details."""
    id: str
    organisation_id: str = Field(..., description="Owning organisation UUID")
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
