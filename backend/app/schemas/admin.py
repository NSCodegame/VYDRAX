"""Admin, audit log, and role schemas."""

from datetime import datetime
from typing import Any, Dict, List, Optional, Union
from pydantic import BaseModel, ConfigDict, Field, field_validator


class AuditLogResponse(BaseModel):
    """Response schema for system audit trail entry."""
    id: int
    user_email: Optional[str] = None
    action: str = Field(..., description="Action performed e.g. USER_LOGIN, CAMERA_CREATE")
    resource_type: Optional[str] = Field(default=None, description="Target entity type")
    resource_id: Optional[str] = Field(default=None, description="Target entity ID")
    details: Optional[Dict[str, Any]] = Field(default=None, description="Additional context metadata")
    ip_address: Optional[str] = Field(default=None, description="Client IP address")
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

    @field_validator("user_email", mode="before")
    @classmethod
    def extract_user_email(cls, v: Any) -> Optional[str]:
        if v is not None:
            if isinstance(v, str):
                return v
            if hasattr(v, "email"):
                return getattr(v, "email")
            if isinstance(v, dict):
                return v.get("email")
        return None


class AuditLogListResponse(BaseModel):
    """Response schema for paginated audit log entries."""
    logs: List[AuditLogResponse] = Field(default_factory=list)
    total: int = Field(..., ge=0)
    page: int = Field(default=1, ge=1)
    per_page: int = Field(default=20, ge=1, le=100)

    model_config = ConfigDict(from_attributes=True)


class SystemSettingResponse(BaseModel):
    """Response schema for platform configuration parameter."""
    id: int
    key: str = Field(..., max_length=255, description="Configuration key")
    value: Optional[str] = Field(default=None, max_length=2000, description="Configuration value")
    category: Optional[str] = Field(default=None, max_length=100, description="Group category")
    description: Optional[str] = Field(default=None, description="Setting explanation")
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class SystemSettingUpdate(BaseModel):
    """Request schema for updating a system configuration parameter."""
    value: str = Field(..., max_length=2000, description="New setting value")

    model_config = ConfigDict(from_attributes=True)


class RoleResponse(BaseModel):
    """Response schema for access control role."""
    id: int
    name: str = Field(..., max_length=100)
    description: Optional[str] = Field(default=None, max_length=500)
    permissions: Optional[Dict[str, Any]] = Field(default=None, description="Role permissions map")
    user_count: int = Field(default=0, ge=0)

    model_config = ConfigDict(from_attributes=True)


class RoleCreate(BaseModel):
    """Schema for creating a new role."""
    name: str = Field(..., min_length=2, max_length=100, description="Unique role identifier name")
    description: Optional[str] = Field(default=None, max_length=500, description="Role description")
    permissions: Union[List[str], Dict[str, Any]] = Field(
        default_factory=list,
        description="List of permission strings or permission dictionary",
    )

    model_config = ConfigDict(from_attributes=True)


class RoleUpdate(BaseModel):
    """Schema for updating an existing role."""
    name: Optional[str] = Field(default=None, min_length=2, max_length=100)
    description: Optional[str] = Field(default=None, max_length=500)
    permissions: Optional[Union[List[str], Dict[str, Any]]] = None

    model_config = ConfigDict(from_attributes=True)
