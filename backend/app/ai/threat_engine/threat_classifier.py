"""
VYDRAX Threat Classifier
Maps (detection_type, confidence, context) → (IncidentCategory, IncidentSeverity)
with configurable-window deduplication.
"""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from app.ai.base import Detection, DetectionType
from app.models.incident import IncidentCategory, IncidentSeverity

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Result type
# ---------------------------------------------------------------------------

@dataclass
class ClassificationResult:
    """Structured output from ThreatClassifier.classify_one() / classify()."""

    category: IncidentCategory
    severity: IncidentSeverity
    title: str
    description: str
    camera_id: str
    location_id: Optional[str]
    detection_confidence: float
    detection_data: Dict[str, Any]
    is_demo: bool

    def to_incident_payload(self) -> Dict[str, Any]:
        """Return a dict suitable for incident_service.create_incident()."""
        return {
            "category": self.category,
            "severity": self.severity,
            "title": self.title,
            "description": self.description,
            "camera_id": self.camera_id,
            "location_id": self.location_id,
            "detection_confidence": self.detection_confidence,
            "detection_data": self.detection_data,
            "is_demo": self.is_demo,
        }


# ---------------------------------------------------------------------------
# Mapping tables
# ---------------------------------------------------------------------------

# Base (category, severity) for each detection type.
# Detection types use the string values from DetectionType (e.g. "fall").
_DETECTION_MAP: Dict[str, Tuple[IncidentCategory, IncidentSeverity]] = {
    DetectionType.FALL.value:             (IncidentCategory.FALL_DETECTED,    IncidentSeverity.HIGH),
    DetectionType.FIGHT.value:            (IncidentCategory.VIOLENCE,         IncidentSeverity.CRITICAL),
    DetectionType.FIRE.value:             (IncidentCategory.FIRE_SMOKE,       IncidentSeverity.CRITICAL),
    DetectionType.SMOKE.value:            (IncidentCategory.FIRE_SMOKE,       IncidentSeverity.HIGH),
    DetectionType.ABANDONED_OBJECT.value: (IncidentCategory.SUSPICIOUS_OBJECT, IncidentSeverity.HIGH),
    DetectionType.ZONE_VIOLATION.value:   (IncidentCategory.INTRUSION,        IncidentSeverity.HIGH),
    DetectionType.LOITERING.value:        (IncidentCategory.LOITERING,        IncidentSeverity.MEDIUM),
    DetectionType.CROWD_DENSITY.value:    (IncidentCategory.CROWD_ANOMALY,    IncidentSeverity.MEDIUM),
    DetectionType.CROWD_MOVEMENT.value:   (IncidentCategory.CROWD_ANOMALY,    IncidentSeverity.HIGH),
    DetectionType.PERSON.value:           (IncidentCategory.OTHER,            IncidentSeverity.INFORMATIONAL),
    DetectionType.ERRATIC_MOVEMENT.value: (IncidentCategory.UNAUTHORIZED_ACCESS, IncidentSeverity.MEDIUM),
    DetectionType.MEDICAL_DISTRESS.value: (IncidentCategory.FALL_DETECTED,    IncidentSeverity.CRITICAL),
}

# Human-readable titles per detection type value.
_TITLES: Dict[str, str] = {
    DetectionType.FALL.value:             "Person Fall Detected",
    DetectionType.FIGHT.value:            "Possible Physical Altercation",
    DetectionType.FIRE.value:             "Fire Detected (Preliminary)",
    DetectionType.SMOKE.value:            "Smoke Detected (Preliminary)",
    DetectionType.ABANDONED_OBJECT.value: "Unattended Object Detected",
    DetectionType.ZONE_VIOLATION.value:   "Restricted Zone Intrusion",
    DetectionType.LOITERING.value:        "Prolonged Loitering Detected",
    DetectionType.CROWD_DENSITY.value:    "High Crowd Density Alert",
    DetectionType.CROWD_MOVEMENT.value:   "Sudden Crowd Movement Detected",
    DetectionType.ERRATIC_MOVEMENT.value: "Erratic Movement Detected",
    DetectionType.MEDICAL_DISTRESS.value: "Possible Medical Emergency",
}

# Ordered severity tiers used for confidence-based escalation.
_SEVERITY_ORDER: List[IncidentSeverity] = [
    IncidentSeverity.INFORMATIONAL,
    IncidentSeverity.LOW,
    IncidentSeverity.MEDIUM,
    IncidentSeverity.HIGH,
    IncidentSeverity.CRITICAL,
]

# Confidence thresholds: minimum confidence → severity floor
_CONFIDENCE_THRESHOLDS: List[Tuple[float, IncidentSeverity]] = [
    (0.90, IncidentSeverity.CRITICAL),
    (0.75, IncidentSeverity.HIGH),
    (0.60, IncidentSeverity.MEDIUM),
    (0.40, IncidentSeverity.LOW),
    (0.0,  IncidentSeverity.INFORMATIONAL),
]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _severity_from_confidence(confidence: float) -> IncidentSeverity:
    """Return a severity tier derived purely from confidence score."""
    for threshold, severity in _CONFIDENCE_THRESHOLDS:
        if confidence >= threshold:
            return severity
    return IncidentSeverity.INFORMATIONAL


def _max_severity(a: IncidentSeverity, b: IncidentSeverity) -> IncidentSeverity:
    """Return the more severe of two IncidentSeverity values."""
    if _SEVERITY_ORDER.index(a) >= _SEVERITY_ORDER.index(b):
        return a
    return b


# ---------------------------------------------------------------------------
# Classifier
# ---------------------------------------------------------------------------

class ThreatClassifier:
    """Convert detection events into structured incident classification results.

    Parameters
    ----------
    confidence_threshold : float
        Detections with confidence below this value are ignored. Default 0.40.
    dedup_window_seconds : float
        A (detection_type, camera_id) pair will not produce a new result
        within this many seconds of the previous one. Default 60.
    """

    def __init__(
        self,
        confidence_threshold: float = 0.40,
        dedup_window_seconds: float = 60.0,
    ) -> None:
        self.confidence_threshold = confidence_threshold
        self.dedup_window = dedup_window_seconds
        # Tracks last-seen timestamp per (detection_type_value, camera_id) key.
        self._recent: Dict[str, float] = {}

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def classify(
        self,
        detections: List[Detection],
        camera_id: str,
        location_id: Optional[str] = None,
    ) -> List[ClassificationResult]:
        """Classify a batch of detections for a single camera frame.

        Parameters
        ----------
        detections :
            Detection objects produced by any VYDRAX detector/analyser.
        camera_id :
            The source camera identifier (used in dedup key and result).
        location_id :
            Optional location identifier passed through to the result.

        Returns
        -------
        list of ClassificationResult
            One entry per detection that passes the confidence threshold and
            is not suppressed by the deduplication window.
        """
        now = time.monotonic()
        self._prune(now)
        results: List[ClassificationResult] = []

        for det in detections:
            result = self._classify_one(det, camera_id, location_id, now)
            if result is not None:
                results.append(result)

        return results

    def classify_one(
        self,
        detection: Detection,
        camera_id: str,
        location_id: Optional[str] = None,
    ) -> Optional[ClassificationResult]:
        """Classify a single detection.

        Returns ``None`` when the detection is filtered out (low confidence,
        unknown type, or within the deduplication window).
        """
        now = time.monotonic()
        self._prune(now)
        return self._classify_one(detection, camera_id, location_id, now)

    def reset_dedup(self) -> None:
        """Clear all deduplication state (useful between videos/sessions)."""
        self._recent.clear()

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _classify_one(
        self,
        det: Detection,
        camera_id: str,
        location_id: Optional[str],
        now: float,
    ) -> Optional[ClassificationResult]:
        """Core classification logic (no pruning; caller must prune first)."""
        det_type_value = det.type  # always a string on Detection.type

        if det_type_value not in _DETECTION_MAP:
            logger.debug("No classification rule for detection type '%s'", det_type_value)
            return None

        if det.confidence < self.confidence_threshold:
            logger.debug(
                "Detection '%s' confidence %.2f below threshold %.2f",
                det_type_value, det.confidence, self.confidence_threshold,
            )
            return None

        dedup_key = f"{det_type_value}:{camera_id}"
        if dedup_key in self._recent:
            logger.debug("Dedup suppressed '%s' on camera '%s'", det_type_value, camera_id)
            return None

        # Record this event in the dedup window.
        self._recent[dedup_key] = now

        base_category, base_severity = _DETECTION_MAP[det_type_value]
        conf_severity = _severity_from_confidence(det.confidence)
        final_severity = _max_severity(base_severity, conf_severity)

        title = _TITLES.get(det_type_value, f"{det_type_value.replace('_', ' ').title()} Detected")
        description = det.metadata.get(
            "note",
            f"{det_type_value.replace('_', ' ').title()} detected with confidence {det.confidence:.0%}.",
        )

        return ClassificationResult(
            category=base_category,
            severity=final_severity,
            title=title,
            description=description,
            camera_id=camera_id,
            location_id=location_id,
            detection_confidence=det.confidence,
            detection_data=det.to_dict(),
            is_demo=det.is_simulated,
        )

    def _prune(self, now: float) -> None:
        """Remove dedup entries older than the configured window."""
        stale = [k for k, t in self._recent.items() if now - t > self.dedup_window]
        for k in stale:
            del self._recent[k]
