"""User schemas."""

from datetime import datetime
from typing import Any, List, Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class UserBase(BaseModel):
    """Base user schema with common attributes."""
    email: EmailStr
    username: str = Field(..., min_length=3, max_length=100, description="Unique username")
    full_name: Optional[str] = Field(default=None, max_length=255, description="User full name")

    model_config = ConfigDict(from_attributes=True)


class UserCreate(UserBase):
    """Schema for creating a new user."""
    password: str = Field(..., min_length=6, max_length=128, description="User password")
    role_id: Optional[int] = Field(default=None, description="Assigned role ID")
    is_active: bool = Field(default=True, description="Account active status")
    is_superadmin: bool = Field(default=False, description="Superadmin status")


class UserUpdate(BaseModel):
    """Schema for updating an existing user."""
    email: Optional[EmailStr] = None
    username: Optional[str] = Field(default=None, min_length=3, max_length=100)
    full_name: Optional[str] = Field(default=None, max_length=255)
    password: Optional[str] = Field(default=None, min_length=6, max_length=128)
    role_id: Optional[int] = None
    is_active: Optional[bool] = None
    is_superadmin: Optional[bool] = None

    model_config = ConfigDict(from_attributes=True)


class UserResponse(BaseModel):
    """Schema for user response representation."""
    id: int
    email: EmailStr
    username: str
    full_name: Optional[str] = None
    role: Optional[str] = None
    role_id: Optional[int] = None
    is_active: bool = True
    is_superadmin: bool = False
    last_login: Optional[datetime] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)

    @field_validator("role", mode="before")
    @classmethod
    def extract_role_name(cls, v: Any) -> Optional[str]:
        if v is None:
            return None
        if isinstance(v, str):
            return v
        if hasattr(v, "name"):
            return getattr(v, "name")
        if isinstance(v, dict):
            return v.get("name")
        return str(v)


class UserListResponse(BaseModel):
    """Schema for paginated list of users."""
    users: List[UserResponse] = Field(default_factory=list)
    total: int = Field(..., ge=0)
    page: int = Field(default=1, ge=1)
    per_page: int = Field(default=20, ge=1, le=100)

    model_config = ConfigDict(from_attributes=True)
