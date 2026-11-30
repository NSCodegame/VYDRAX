"""Fall detection analyser — pose-based rules.

Rules applied (all coordinates are normalised 0–1):
  1. Hip-to-shoulder inversion: hips Y < shoulders Y means the person is
     inverted/fallen (higher Y = lower in frame).
  2. Floor-level posture: average shoulder Y > 0.70 means shoulders are near
     the bottom of the frame, indicating a prone/fallen posture.

If DEMO_MODE is active, or no pose detections are available, a simulated fall
event is emitted with configurable probability.
"""
from __future__ import annotations

import logging
import os
import random
import time
from collections import deque
from typing import Dict, List, Optional

from app.ai.base import BaseDetector, Detection, DetectionType

logger = logging.getLogger(__name__)

# COCO keypoint names (index matches standard COCO ordering)
KEYPOINT_NAMES = [
    "nose", "left_eye", "right_eye", "left_ear", "right_ear",
    "left_shoulder", "right_shoulder", "left_elbow", "right_elbow",
    "left_wrist", "right_wrist", "left_hip", "right_hip",
    "left_knee", "right_knee", "left_ankle", "right_ankle",
]

# Thresholds
FLOOR_LEVEL_THRESHOLD = 0.70   # shoulder Y > this fraction of frame height → floor-level
HIP_ABOVE_SHOULDER_MARGIN = 0.0  # hips Y strictly less than shoulders Y (inverted)
DEMO_FALL_PROBABILITY = 0.05   # 5 % chance per frame in demo mode


def _get_kp_y(kps: dict, name: str) -> Optional[float]:
    """Return the normalised Y coordinate of a keypoint, or None if absent."""
    v = kps.get(name)
    if v is None:
        return None
    # Support (x, y) tuple/list or {"x": ..., "y": ...} dict
    if isinstance(v, (list, tuple)) and len(v) >= 2:
        return float(v[1])
    if isinstance(v, dict):
        return float(v.get("y", 0.5))
    return None


def _avg_y(kps: dict, *names: str) -> Optional[float]:
    """Return the average Y of multiple keypoints, or None if none are present."""
    vals = [y for n in names if (y := _get_kp_y(kps, n)) is not None]
    return sum(vals) / len(vals) if vals else None


class FallAnalyser(BaseDetector):
    """Detect potential falls from pose estimation data.

    Usage (normal mode)::

        analyser = FallAnalyser()
        analyser.initialize()
        # frame is a BGR numpy array; pose_detections come from PoseEstimator
        fall_events = analyser.detect(frame, detections=pose_detections)

    Usage (demo / no-camera mode)::

        analyser = FallAnalyser(demo_mode=True)
        analyser.initialize()
        fall_events = analyser.detect(frame)   # returns simulated events
    """

    name = "fall_analyser"

    def __init__(
        self,
        confirmation_frames: int = 3,
        immobility_seconds: float = 5.0,
        demo_mode: bool = False,
        demo_fall_probability: float = DEMO_FALL_PROBABILITY,
    ):
        self.confirmation_frames = confirmation_frames
        self.immobility_seconds = immobility_seconds
        # Honour the DEMO_MODE env-var as well as the constructor arg
        self.demo_mode = demo_mode or os.getenv("DEMO_MODE", "").lower() in ("1", "true", "yes")
        self.demo_fall_probability = demo_fall_probability
        self._frame_flags: deque = deque(maxlen=confirmation_frames)
        self._floor_level_start: Dict[int, float] = {}
        self._initialised = False

    # ------------------------------------------------------------------
    # BaseDetector interface
    # ------------------------------------------------------------------

    def initialize(self) -> None:
        """Mark the analyser as ready (no model weights needed)."""
        self._initialised = True
        logger.info("FallAnalyser initialised (demo_mode=%s).", self.demo_mode)

    def detect(self, frame, detections: Optional[List[Detection]] = None) -> List[Detection]:
        """Run fall analysis on a single frame.

        Parameters
        ----------
        frame:
            BGR numpy array (may be None in demo/test mode).
        detections:
            Pose detections produced by PoseEstimator for this frame.
            When provided and non-empty, real rule-based analysis is applied.
            When absent or empty *and* demo_mode is True, simulated events
            are returned.  When absent and demo_mode is False, returns [].
        """
        if not self._initialised:
            return []

        # If we have real pose data, always run rule-based analysis
        if detections:
            return self.analyse_pose_detections(detections)

        # No pose data — fall back to demo mode if enabled
        if self.demo_mode:
            return self._demo_detect()

        return []

    def cleanup(self) -> None:
        self._floor_level_start.clear()
        self._frame_flags.clear()
        super().cleanup()

    # ------------------------------------------------------------------
    # Rule-based analysis
    # ------------------------------------------------------------------

    def analyse_pose_detections(self, pose_detections: List[Detection]) -> List[Detection]:
        """Consume pose detections and emit FALL_DETECTED events when rules trigger.

        Two independent rules are evaluated per person:

        Rule 1 — Hip-to-shoulder inversion
            In a standing person hips are *below* shoulders (higher Y value in
            image coordinates).  When hip_y < shoulder_y the person is inverted
            or horizontal, which strongly suggests a fall.

        Rule 2 — Floor-level posture
            If the average shoulder Y > FLOOR_LEVEL_THRESHOLD (default 0.70),
            the torso is near the bottom of the frame, indicating a prone pose.
        """
        results: List[Detection] = []

        for det in pose_detections:
            kps = det.metadata.get("keypoints", {})
            if not kps:
                continue

            shoulder_y = _avg_y(kps, "left_shoulder", "right_shoulder")
            hip_y = _avg_y(kps, "left_hip", "right_hip")

            if shoulder_y is None:
                continue  # Can't apply either rule without shoulder data

            triggered_rules: List[str] = []
            confidence_parts: List[float] = []

            # Rule 1: hip inversion
            if hip_y is not None and hip_y < shoulder_y - HIP_ABOVE_SHOULDER_MARGIN:
                triggered_rules.append("hip_above_shoulder_inversion")
                # How far above: larger gap → higher confidence
                inversion_ratio = (shoulder_y - hip_y) / max(shoulder_y, 1e-6)
                confidence_parts.append(min(0.5 + inversion_ratio * 2, 0.95))

            # Rule 2: floor-level posture (shoulders near bottom of frame)
            if shoulder_y > FLOOR_LEVEL_THRESHOLD:
                triggered_rules.append("floor_level_shoulder_posture")
                # How far below threshold → higher confidence
                excess = (shoulder_y - FLOOR_LEVEL_THRESHOLD) / (1.0 - FLOOR_LEVEL_THRESHOLD + 1e-6)
                confidence_parts.append(min(0.55 + excess * 0.4, 0.95))

            if not triggered_rules:
                # Neither rule triggered — clear any pending timer for this track
                tid = det.track_id or 0
                self._floor_level_start.pop(tid, None)
                continue

            tid = det.track_id or 0
            now = time.time()
            if tid not in self._floor_level_start:
                self._floor_level_start[tid] = now

            duration = now - self._floor_level_start[tid]
            # Require at least a brief confirmation window (1 s) before alerting
            if duration < 1.0:
                continue

            base_confidence = sum(confidence_parts) / len(confidence_parts)
            # Confidence grows slightly the longer the person remains fallen
            final_confidence = round(min(base_confidence + duration * 0.02, 0.98), 3)

            results.append(Detection(
                type=DetectionType.FALL.value,
                confidence=final_confidence,
                bbox=det.bbox,
                metadata={
                    "detection_type": "FALL_DETECTED",
                    "rules_triggered": triggered_rules,
                    "shoulder_y": round(shoulder_y, 4),
                    "hip_y": round(hip_y, 4) if hip_y is not None else None,
                    "duration_seconds": round(duration, 1),
                    "reasoning": (
                        f"Fall rules triggered: {', '.join(triggered_rules)}. "
                        f"Shoulder position: {shoulder_y:.2f}. "
                        f"Duration on floor: {duration:.1f}s."
                    ),
                    "note": "Possible fall detected — verification required",
                },
                is_simulated=det.is_simulated,
                track_id=tid,
            ))

        return results

    # ------------------------------------------------------------------
    # Demo / simulated events
    # ------------------------------------------------------------------

    def _demo_detect(self) -> List[Detection]:
        """Return a randomly generated fall event at ``demo_fall_probability`` rate."""
        if random.random() > self.demo_fall_probability:
            return []

        confidence = round(random.uniform(0.70, 0.92), 3)
        shoulder_y = round(random.uniform(0.72, 0.90), 4)

        return [Detection(
            type=DetectionType.FALL.value,
            confidence=confidence,
            bbox=(
                round(random.uniform(0.1, 0.4), 3),
                round(random.uniform(0.55, 0.70), 3),
                round(random.uniform(0.5, 0.8), 3),
                round(random.uniform(0.85, 0.98), 3),
            ),
            metadata={
                "detection_type": "FALL_DETECTED",
                "rules_triggered": ["floor_level_shoulder_posture"],
                "shoulder_y": shoulder_y,
                "hip_y": None,
                "duration_seconds": round(random.uniform(1.0, 8.0), 1),
                "reasoning": (
                    f"[SIMULATED] Shoulder position {shoulder_y:.2f} exceeds "
                    f"floor-level threshold {FLOOR_LEVEL_THRESHOLD}."
                ),
                "note": "Possible fall detected — verification required",
            },
            is_simulated=True,
        )]
