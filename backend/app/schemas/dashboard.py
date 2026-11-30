"""VYDRAX Dashboard Schemas.

Pydantic v2 models for dashboard and analytics API contracts:
- DashboardOverviewResponse: live counts for cameras and incidents
- AnalyticsResponse: analytics data for incidents, response times, notifications
- TimeSeriesPoint: a single (timestamp, value) data point
- SeverityCount: a severity label + count pair
- CategoryCount: a category label + count pair

Legacy aliases (DashboardOverview, DashboardAnalytics, SystemHealthResponse) are
preserved for backward compatibility.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional, Union

from pydantic import BaseModel, ConfigDict, Field


# ---------------------------------------------------------------------------
# Primitive building blocks
# ---------------------------------------------------------------------------

class TimeSeriesPoint(BaseModel):
    """A single point in a time series chart."""
    timestamp: datetime = Field(..., description="UTC timestamp for this data point")
    value: float = Field(..., description="Numeric value at this point in time")

    model_config = ConfigDict(from_attributes=True)


class SeverityCount(BaseModel):
    """Incident count grouped by severity level."""
    severity: str = Field(..., description="Severity label (e.g. CRITICAL, HIGH, MEDIUM, LOW, INFORMATIONAL)")
    count: int = Field(..., ge=0, description="Number of incidents with this severity")

    model_config = ConfigDict(from_attributes=True)


class CategoryCount(BaseModel):
    """Incident count grouped by category."""
    category: str = Field(..., description="Incident category label (e.g. INTRUSION, FIRE_SMOKE)")
    count: int = Field(..., ge=0, description="Number of incidents in this category")

    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------------------
# Primary response models (task 12)
# ---------------------------------------------------------------------------

class DashboardOverviewResponse(BaseModel):
    """Live counts returned by GET /api/dashboard/overview."""
    total_cameras: int = Field(default=0, ge=0, description="Total configured cameras")
    connected_cameras: int = Field(default=0, ge=0, description="Cameras currently ONLINE")
    offline_cameras: int = Field(default=0, ge=0, description="Cameras currently OFFLINE")
    active_incidents: int = Field(default=0, ge=0, description="Unresolved incidents")
    critical_incidents: int = Field(default=0, ge=0, description="Active CRITICAL severity incidents")
    pending_verification: int = Field(default=0, ge=0, description="Incidents awaiting human verification")
    resolved_incidents: int = Field(default=0, ge=0, description="Total resolved incidents")

    model_config = ConfigDict(from_attributes=True)


class AnalyticsResponse(BaseModel):
    """Analytics data returned by GET /api/dashboard/analytics."""
    # Incident breakdowns
    incidents_by_severity: List[SeverityCount] = Field(
        default_factory=list,
        description="Incident counts grouped by severity level",
    )
    incidents_by_category: List[CategoryCount] = Field(
        default_factory=list,
        description="Incident counts grouped by category",
    )
    # Time series
    incident_trend: List[TimeSeriesPoint] = Field(
        default_factory=list,
        description="Daily incident count over the reporting period",
    )
    # Response time statistics (seconds)
    avg_response_time_seconds: float = Field(
        default=0.0, ge=0.0,
        description="Average time from incident creation to first response action (seconds)",
    )
    min_response_time_seconds: float = Field(
        default=0.0, ge=0.0,
        description="Minimum response time in the period (seconds)",
    )
    max_response_time_seconds: float = Field(
        default=0.0, ge=0.0,
        description="Maximum response time in the period (seconds)",
    )
    # Notification delivery rates
    notification_delivery_rate: float = Field(
        default=0.0, ge=0.0, le=100.0,
        description="Percentage of notifications successfully delivered",
    )
    notification_total: int = Field(
        default=0, ge=0,
        description="Total notifications dispatched in the period",
    )
    notification_delivered: int = Field(
        default=0, ge=0,
        description="Notifications confirmed delivered or acknowledged",
    )
    # Reporting window
    period_days: int = Field(
        default=30, ge=1,
        description="Number of days covered by this analytics snapshot",
    )

    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------------------
# Legacy models — kept to avoid breaking existing imports
# ---------------------------------------------------------------------------

class DashboardOverview(BaseModel):
    """Aggregated real-time metrics for surveillance dashboard (legacy alias)."""
    total_cameras: int = Field(default=0, ge=0, description="Total configured cameras")
    online_cameras: int = Field(default=0, ge=0, description="Currently streaming cameras")
    offline_cameras: int = Field(default=0, ge=0, description="Currently offline cameras")
    active_incidents: int = Field(default=0, ge=0, description="Unresolved incidents count")
    critical_incidents: int = Field(default=0, ge=0, description="High/Critical active incidents")
    pending_verification: int = Field(default=0, ge=0, description="Incidents awaiting human verification")
    resolved_today: int = Field(default=0, ge=0, description="Incidents resolved today")
    system_health: Union[str, Dict[str, Any]] = Field(default="HEALTHY", description="Overall health indicator")

    model_config = ConfigDict(from_attributes=True)


class DashboardAnalytics(BaseModel):
    """Historical and analytical trends for platform metrics (legacy alias)."""
    incident_by_category: Dict[str, int] = Field(default_factory=dict, description="Incidents count per category")
    incident_by_severity: Dict[str, int] = Field(default_factory=dict, description="Incidents count per severity")
    incident_trend: List[Dict[str, Any]] = Field(default_factory=list, description="Timeline data points")
    camera_status_distribution: Dict[str, int] = Field(default_factory=dict, description="Cameras count by status")
    top_locations: List[Dict[str, Any]] = Field(default_factory=list, description="Locations with highest incident counts")
    detection_accuracy: float = Field(default=0.0, ge=0.0, le=100.0, description="Average verified detection accuracy %")
    avg_response_time: float = Field(default=0.0, ge=0.0, description="Average response time in seconds")

    model_config = ConfigDict(from_attributes=True)


class SystemHealthResponse(BaseModel):
    """Current hardware, service, and backend system health status."""
    cpu_usage: float = Field(default=0.0, ge=0.0, le=100.0, description="CPU utilization %")
    memory_usage: float = Field(default=0.0, ge=0.0, le=100.0, description="RAM utilization %")
    disk_usage: float = Field(default=0.0, ge=0.0, le=100.0, description="Disk utilization %")
    ai_models_loaded: int = Field(default=0, ge=0, description="Number of loaded neural network models")
    websocket_connections: int = Field(default=0, ge=0, description="Active WebSocket client count")
    uptime_seconds: float = Field(default=0.0, ge=0.0, description="Service uptime in seconds")
    database_status: str = Field(default="ONLINE", description="Database connection health")
    redis_status: str = Field(default="ONLINE", description="Redis cache/queue connection health")

    model_config = ConfigDict(from_attributes=True)
