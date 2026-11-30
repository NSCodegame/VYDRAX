"""Abstract base detector, Detection dataclass, and DetectorRegistry."""

from __future__ import annotations

import logging
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple, Type

logger = logging.getLogger(__name__)


class DetectionType(str, Enum):
    """Enumeration of detection categories."""

    PERSON = "person"
    VEHICLE = "vehicle"
    OBJECT = "object"
    FALL = "fall"
    FIGHT = "fight"
    LOITERING = "loitering"
    ZONE_VIOLATION = "zone_violation"
    ERRATIC_MOVEMENT = "erratic_movement"
    MEDICAL_DISTRESS = "medical_distress"
    CROWD_DENSITY = "crowd_density"
    CROWD_MOVEMENT = "crowd_movement"
    FIRE = "fire"
    SMOKE = "smoke"
    ABANDONED_OBJECT = "abandoned_object"
    POSE = "pose"
    UNKNOWN = "unknown"


@dataclass
class Detection:
    """Single detection result returned by any detector."""

    type: str
    confidence: float
    bbox: Tuple[float, float, float, float]  # (x1, y1, x2, y2) normalised 0-1
    metadata: Dict[str, Any] = field(default_factory=dict)
    timestamp: float = field(default_factory=time.time)
    is_simulated: bool = False
    track_id: Optional[int] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "type": self.type,
            "confidence": round(self.confidence, 4),
            "bbox": self.bbox,
            "metadata": self.metadata,
            "timestamp": self.timestamp,
            "is_simulated": self.is_simulated,
            "track_id": self.track_id,
        }


class BaseDetector(ABC):
    """Abstract base class for all VYDRAX detectors."""

    name: str = "base"
    _initialised: bool = False

    @abstractmethod
    def initialize(self) -> None:
        """Load model weights / resources. Must set _initialised."""
        ...

    @abstractmethod
    def detect(self, frame) -> List[Detection]:
        """Run detection on a single BGR frame (numpy array).

        Returns a list of Detection instances. Must be safe to call even when
        the model failed to load (return []).
        """
        ...

    def cleanup(self) -> None:
        """Release resources held by the detector."""
        self._initialised = False

    @property
    def is_ready(self) -> bool:
        return self._initialised


class DetectorRegistry:
    """Central registry for detector instances."""

    def __init__(self) -> None:
        self._detectors: Dict[str, BaseDetector] = {}

    def register(self, detector: BaseDetector) -> None:
        self._detectors[detector.name] = detector
        logger.info("Registered detector: %s", detector.name)

    def get(self, name: str) -> Optional[BaseDetector]:
        return self._detectors.get(name)

    def all(self) -> Dict[str, BaseDetector]:
        return dict(self._detectors)

    def health_check(self) -> Dict[str, bool]:
        """Return readiness status for every registered detector."""
        return {name: det.is_ready for name, det in self._detectors.items()}

    def initialize_all(self) -> None:
        for name, det in self._detectors.items():
            try:
                det.initialize()
                logger.info("Detector %s initialised successfully.", name)
            except Exception:
                logger.exception("Failed to initialise detector %s", name)
