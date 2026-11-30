"""Organisation and tenant schemas."""

from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field


class OrganisationBase(BaseModel):
    """Base schema for organisation."""
    name: str = Field(..., max_length=255, description="Organisation legal or company name")
    description: Optional[str] = Field(default=None, max_length=500, description="Organisation description")
    address: Optional[str] = Field(default=None, max_length=500, description="Street address")
    city: Optional[str] = Field(default=None, max_length=100, description="City")
    state: Optional[str] = Field(default=None, max_length=100, description="State/Province")
    country: Optional[str] = Field(default=None, max_length=100, description="Country")
    phone: Optional[str] = Field(default=None, max_length=20, description="Contact phone")
    email: Optional[EmailStr] = Field(default=None, description="Contact email")

    model_config = ConfigDict(from_attributes=True)


class OrganisationCreate(OrganisationBase):
    """Schema for registering a new organisation."""
    logo_url: Optional[str] = Field(default=None, max_length=500, description="Organisation logo image URL")
    settings: Optional[Dict[str, Any]] = Field(default=None, description="Custom organisation settings")


class OrganisationUpdate(BaseModel):
    """Schema for updating organisation attributes."""
    name: Optional[str] = Field(default=None, max_length=255)
    description: Optional[str] = Field(default=None, max_length=500)
    address: Optional[str] = Field(default=None, max_length=500)
    city: Optional[str] = Field(default=None, max_length=100)
    state: Optional[str] = Field(default=None, max_length=100)
    country: Optional[str] = Field(default=None, max_length=100)
    phone: Optional[str] = Field(default=None, max_length=20)
    email: Optional[EmailStr] = None
    logo_url: Optional[str] = Field(default=None, max_length=500)
    settings: Optional[Dict[str, Any]] = None

    model_config = ConfigDict(from_attributes=True)


class OrganisationResponse(OrganisationBase):
    """Response schema for organisation details."""
    id: int
    user_count: int = Field(default=0, ge=0, description="Number of users in organisation")
    location_count: int = Field(default=0, ge=0, description="Number of registered sites/locations")
    logo_url: Optional[str] = None
    settings: Optional[Dict[str, Any]] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class OrganisationListResponse(BaseModel):
    """Response schema for listing organisations."""
    organisations: List[OrganisationResponse] = Field(default_factory=list)
    total: int = Field(..., ge=0)

    model_config = ConfigDict(from_attributes=True)
