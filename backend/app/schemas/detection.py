"""Detection and AI model schemas."""

from typing import Any, Dict, List, Optional, Union
from pydantic import AliasChoices, BaseModel, ConfigDict, Field


class DetectionResult(BaseModel):
    """Schema for an individual AI detection result."""
    detection_type: str = Field(
        ...,
        max_length=100,
        description="Type of detection (weapon, fight, fire, intrusion, etc.)",
    )
    confidence: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Detection confidence score between 0.0 and 1.0",
    )
    bounding_box: Optional[Dict[str, Any]] = Field(
        default=None,
        validation_alias=AliasChoices("bounding_box", "bbox"),
        description="Coordinates of detection bounding box {x, y, w, h}",
    )
    metadata: Optional[Dict[str, Any]] = Field(
        default=None,
        validation_alias=AliasChoices("metadata", "raw_output"),
        description="Detector-specific raw metadata",
    )
    model_name: Optional[str] = Field(
        default=None,
        max_length=100,
        description="Name of AI model that performed inference",
    )

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class VideoAnalysisRequest(BaseModel):
    """Request schema for initiating video analysis."""
    video_id: Union[int, str] = Field(..., description="ID or key of video to analyze")
    detection_types: Optional[List[str]] = Field(
        default=None,
        description="Optional subset of detector types to execute",
    )
    confidence_threshold: Optional[float] = Field(
        default=0.5,
        ge=0.0,
        le=1.0,
        description="Minimum confidence threshold",
    )

    model_config = ConfigDict(from_attributes=True)


class VideoAnalysisResponse(BaseModel):
    """Response schema for completed or in-progress video analysis."""
    video_id: Union[int, str]
    status: str = Field(default="COMPLETED", description="Job execution status")
    detections: List[DetectionResult] = Field(default_factory=list)
    incidents_created: int = Field(default=0, ge=0, description="Count of incidents flagged")
    processing_time: float = Field(default=0.0, ge=0.0, description="Processing duration in seconds")

    model_config = ConfigDict(from_attributes=True)


class ModelStatusResponse(BaseModel):
    """Response schema for AI model registry and execution health."""
    name: str = Field(..., max_length=255, description="Model identifier name")
    version: Optional[str] = Field(default=None, max_length=50, description="Model version")
    is_active: bool = Field(default=True, description="Whether model is enabled")
    is_loaded: bool = Field(default=False, description="Whether weights are currently loaded in VRAM/RAM")
    model_type: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("model_type", "type"),
        max_length=100,
        description="Detector category (yolo, classification, pose, etc.)",
    )

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)
