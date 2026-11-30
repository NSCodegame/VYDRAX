"""Abandoned / unattended object detector using background subtraction."""

from __future__ import annotations

import logging
import time
from typing import Dict, List, Optional, Tuple

import numpy as np

from app.ai.base import BaseDetector, Detection, DetectionType

logger = logging.getLogger(__name__)

DEFAULT_STATIONARITY_THRESHOLD_SECS = 300  # 5 minutes
DEFAULT_MIN_AREA_RATIO = 0.001  # minimum object area relative to frame


class _StationaryCandidate:
    """Tracks a contour that might be an abandoned object."""

    __slots__ = ("bbox", "first_seen", "last_seen", "centroid")

    def __init__(self, bbox: Tuple[int, int, int, int], centroid: Tuple[int, int]) -> None:
        self.bbox = bbox
        self.centroid = centroid
        self.first_seen = time.time()
        self.last_seen = self.first_seen

    @property
    def duration(self) -> float:
        return self.last_seen - self.first_seen


class AbandonedObjectDetector(BaseDetector):
    """Detect objects that remain stationary beyond a configurable duration.

    Uses background subtraction to identify stationary foreground objects and
    tracks their duration.  Results are labelled as requiring manual assessment.
    """

    name = "abandoned_object"

    def __init__(
        self,
        stationarity_threshold: float = DEFAULT_STATIONARITY_THRESHOLD_SECS,
        min_area_ratio: float = DEFAULT_MIN_AREA_RATIO,
        demo_mode: bool = False,
    ) -> None:
        self.stationarity_threshold = stationarity_threshold
        self.min_area_ratio = min_area_ratio
        self.demo_mode = demo_mode
        self._bg_subtractor = None
        self._candidates: Dict[Tuple[int, int], _StationaryCandidate] = {}
        self._initialised = False

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------
    def initialize(self) -> None:
        try:
            import cv2  # type: ignore[import-untyped]

            self._bg_subtractor = cv2.createBackgroundSubtractorMOG2(
                history=500, varThreshold=50, detectShadows=True
            )
            logger.info("AbandonedObjectDetector initialised.")
        except ImportError:
            logger.warning("OpenCV unavailable — AbandonedObjectDetector disabled.")
            self._bg_subtractor = None

        self._initialised = True

    def cleanup(self) -> None:
        self._bg_subtractor = None
        self._candidates.clear()
        super().cleanup()

    # ------------------------------------------------------------------
    # Detection
    # ------------------------------------------------------------------
    def detect(self, frame: np.ndarray) -> List[Detection]:
        if not self._initialised or self._bg_subtractor is None:
            return []

        try:
            import cv2  # type: ignore[import-untyped]
        except ImportError:
            return []

        detections: List[Detection] = []
        h, w = frame.shape[:2]
        total_area = h * w
        now = time.time()

        try:
            fg_mask = self._bg_subtractor.apply(frame, learningRate=0.001)
        except Exception:
            logger.exception("AbandonedObjectDetector: bg subtraction failed")
            return []

        # Morphological cleanup
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        fg_mask = cv2.morphologyEx(fg_mask, cv2.MORPH_CLOSE, kernel, iterations=2)
        fg_mask = cv2.morphologyEx(fg_mask, cv2.MORPH_OPEN, kernel, iterations=1)

        contours, _ = cv2.findContours(fg_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        seen_centroids: set = set()
        for cnt in contours:
            area = cv2.contourArea(cnt)
            if area / total_area < self.min_area_ratio:
                continue
            x, y, bw, bh = cv2.boundingRect(cnt)
            cx, cy = x + bw // 2, y + bh // 2
            grid_key = (cx // 20, cy // 20)  # quantise to avoid jitter
            seen_centroids.add(grid_key)

            if grid_key in self._candidates:
                self._candidates[grid_key].last_seen = now
                self._candidates[grid_key].bbox = (x, y, bw, bh)
            else:
                self._candidates[grid_key] = _StationaryCandidate(
                    bbox=(x, y, bw, bh), centroid=(cx, cy)
                )

        # Prune candidates not seen recently (> 10 s gap means it moved)
        stale = [k for k, v in self._candidates.items() if now - v.last_seen > 10]
        for k in stale:
            del self._candidates[k]

        # Emit detections for candidates exceeding threshold
        for _key, cand in self._candidates.items():
            if cand.duration >= self.stationarity_threshold:
                x, y, bw, bh = cand.bbox
                bbox = (x / w, y / h, (x + bw) / w, (y + bh) / h)
                confidence = min(cand.duration / (self.stationarity_threshold * 3), 1.0)
                detections.append(
                    Detection(
                        type=DetectionType.ABANDONED_OBJECT.value,
                        confidence=round(confidence, 3),
                        bbox=bbox,
                        metadata={
                            "duration_seconds": round(cand.duration, 1),
                            "note": "Unattended object — manual assessment required",
                        },
                        is_simulated=self.demo_mode,
                    )
                )

        return detections
