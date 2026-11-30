"""Report and After Action Review schemas."""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class ReportRequest(BaseModel):
    """Request schema for generating surveillance and incident analytics reports."""
    incident_id: Optional[int] = Field(default=None, description="Specific incident ID for after-action report")
    date_from: Optional[datetime] = Field(default=None, description="Start date filter")
    date_to: Optional[datetime] = Field(default=None, description="End date filter")
    categories: Optional[List[str]] = Field(default=None, description="Filter specific incident categories")
    include_resolved: bool = Field(default=True, description="Whether to include resolved incidents")

    model_config = ConfigDict(from_attributes=True)


class ReportSummary(BaseModel):
    """Aggregated statistical report summary."""
    total_incidents: int = Field(default=0, ge=0, description="Total number of incidents in window")
    by_severity: Dict[str, int] = Field(default_factory=dict, description="Incidents broken down by severity")
    by_category: Dict[str, int] = Field(default_factory=dict, description="Incidents broken down by category")
    avg_response_time: float = Field(default=0.0, ge=0.0, description="Average response time in seconds")
    false_positive_rate: float = Field(default=0.0, ge=0.0, le=100.0, description="False positive rate %")
    top_cameras: List[Dict[str, Any]] = Field(default_factory=list, description="Cameras with most incidents")

    model_config = ConfigDict(from_attributes=True)


class AfterActionReport(BaseModel):
    """Comprehensive post-incident debrief and after-action report."""
    incident_id: int = Field(..., description="Target incident ID")
    incident_summary: str = Field(..., description="Summary of the incident event")
    timeline: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="Chronological event and detection milestones",
    )
    detection_accuracy: Optional[float] = Field(
        default=None,
        ge=0.0,
        le=100.0,
        description="Model confidence / confirmed accuracy %",
    )
    response_time_seconds: Optional[float] = Field(
        default=None,
        ge=0.0,
        description="Time taken from detection to first action in seconds",
    )
    actions_taken: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="Recorded operator and emergency response actions",
    )
    outcome: str = Field(..., description="Final incident resolution outcome")
    lessons_learned: Optional[str] = Field(default=None, description="Observations and operational learnings")
    recommendations: List[str] = Field(
        default_factory=list,
        description="Actionable security and protocol recommendations",
    )
    generated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp when report was generated",
    )

    model_config = ConfigDict(from_attributes=True)
