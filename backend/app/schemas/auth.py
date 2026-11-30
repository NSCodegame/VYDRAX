"""VYDRAX Authentication Schemas.

Pydantic v2 models for authentication request/response contracts:
- LoginRequest, TokenResponse, UserMeResponse,
- PasswordResetRequest, PasswordResetConfirm.
"""
from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


# ---------------------------------------------------------------------------
# Embedded helpers
# ---------------------------------------------------------------------------

class _RoleResponse(BaseModel):
    """Embedded role info inside UserMeResponse."""
    id: str
    name: str
    permissions: dict = Field(default_factory=dict)

    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------------------
# User profile response (GET /api/auth/me)
# ---------------------------------------------------------------------------

class UserMeResponse(BaseModel):
    """Authenticated user profile returned by /api/auth/me."""
    id: str
    email: str
    username: str
    full_name: Optional[str] = None
    is_active: bool = True
    is_superuser: bool = False
    role: Optional[_RoleResponse] = None
    organisation_id: Optional[str] = None
    last_login: Optional[datetime] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------------------
# Task 8 — Required schemas
# ---------------------------------------------------------------------------

class LoginRequest(BaseModel):
    """JSON body for /api/auth/login.

    Supports both email-based JSON login and OAuth2 form-compatible
    login (username). Either ``email`` or ``username`` may be supplied;
    the route uses whichever is present.
    """
    email: Optional[EmailStr] = Field(default=None, description="User email address")
    username: Optional[str] = Field(
        default=None, min_length=1, max_length=100,
        description="Username (OAuth2 form-compatible)",
    )
    password: str = Field(..., min_length=1, description="User password")

    model_config = ConfigDict(from_attributes=True)


class TokenResponse(BaseModel):
    """JWT access token response."""
    access_token: str
    token_type: str = "bearer"
    expires_in: int = Field(..., description="Token lifetime in seconds")
    user: Optional[UserMeResponse] = None
    refresh_token: Optional[str] = None


class PasswordResetRequest(BaseModel):
    """Request a password reset email."""
    email: EmailStr


class PasswordResetConfirm(BaseModel):
    """Confirm password reset with token."""
    token: str = Field(..., description="Reset token received via email")
    new_password: str = Field(..., min_length=8, description="New password")


class LogoutResponse(BaseModel):
    message: str = "Successfully logged out"


# ---------------------------------------------------------------------------
# Existing schemas — kept to avoid breaking __init__.py and existing routes
# ---------------------------------------------------------------------------

class RegisterRequest(BaseModel):
    """Request schema for user registration."""
    email: EmailStr = Field(..., description="User email address")
    username: str = Field(..., min_length=3, max_length=100, description="Desired username")
    full_name: Optional[str] = Field(default=None, max_length=255, description="Full name")
    password: str = Field(..., min_length=6, max_length=128, description="Password")
    role_id: Optional[int] = Field(default=None, description="Optional role ID")

    model_config = ConfigDict(from_attributes=True)


class PasswordChangeRequest(BaseModel):
    """Request schema for authenticated user password change."""
    old_password: str = Field(..., min_length=1, description="Current password")
    new_password: str = Field(..., min_length=6, max_length=128, description="New password")

    model_config = ConfigDict(from_attributes=True)
