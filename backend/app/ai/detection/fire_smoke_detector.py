"""Fire and smoke detector using colour-based heuristics."""

from __future__ import annotations

import logging
from typing import List, Tuple

import numpy as np

from app.ai.base import BaseDetector, Detection, DetectionType

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# HSV ranges (OpenCV uses H: 0-179, S: 0-255, V: 0-255)
# ---------------------------------------------------------------------------
# Flame colour range (orange-red)
FLAME_HSV_LOWER: Tuple[int, int, int] = (0, 120, 200)
FLAME_HSV_UPPER: Tuple[int, int, int] = (25, 255, 255)
# Smoke colour range (greyish)
SMOKE_HSV_LOWER: Tuple[int, int, int] = (0, 0, 60)
SMOKE_HSV_UPPER: Tuple[int, int, int] = (180, 60, 220)

# Minimum fraction of frame area to trigger detection
DEFAULT_FLAME_AREA_THRESHOLD = 0.002
DEFAULT_SMOKE_AREA_THRESHOLD = 0.01
DEFAULT_SENSITIVITY = 1.0  # multiplier for thresholds


class FireSmokeDetector(BaseDetector):
    """Detect fire (flame) and smoke using colour-based analysis.

    All results are labelled as *preliminary* and require confirmation by
    dedicated fire-safety equipment.
    """

    name = "fire_smoke"

    def __init__(
        self,
        flame_area_threshold: float = DEFAULT_FLAME_AREA_THRESHOLD,
        smoke_area_threshold: float = DEFAULT_SMOKE_AREA_THRESHOLD,
        sensitivity: float = DEFAULT_SENSITIVITY,
        demo_mode: bool = False,
    ) -> None:
        self.flame_area_threshold = flame_area_threshold
        self.smoke_area_threshold = smoke_area_threshold
        self.sensitivity = sensitivity
        self.demo_mode = demo_mode
        self._initialised = False
        self._prev_gray: np.ndarray | None = None

    def initialize(self) -> None:
        self._initialised = True
        logger.info("FireSmokeDetector initialised (colour-heuristic mode).")

    def cleanup(self) -> None:
        self._prev_gray = None
        super().cleanup()

    # ------------------------------------------------------------------
    # Detection
    # ------------------------------------------------------------------
    def detect(self, frame: np.ndarray) -> List[Detection]:
        if not self._initialised:
            return []

        try:
            import cv2  # type: ignore[import-untyped]
        except ImportError:
            logger.warning("OpenCV not available — skipping fire/smoke detection.")
            return []

        detections: List[Detection] = []
        h, w = frame.shape[:2]
        total_pixels = h * w

        try:
            hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        except Exception:
            logger.exception("FireSmokeDetector: colour conversion failed")
            return []

        # --- Flame detection ---
        flame_mask = cv2.inRange(hsv, np.array(FLAME_HSV_LOWER), np.array(FLAME_HSV_UPPER))
        flame_pixels = cv2.countNonZero(flame_mask)
        flame_ratio = flame_pixels / total_pixels

        effective_flame_thresh = self.flame_area_threshold / max(self.sensitivity, 0.1)
        if flame_ratio >= effective_flame_thresh:
            bbox = self._mask_bbox(flame_mask, w, h)
            confidence = min(flame_ratio / (effective_flame_thresh * 10), 1.0)
            detections.append(
                Detection(
                    type=DetectionType.FIRE.value,
                    confidence=round(confidence, 3),
                    bbox=bbox,
                    metadata={
                        "area_ratio": round(flame_ratio, 5),
                        "note": "preliminary — requires confirmation by dedicated equipment",
                    },
                    is_simulated=self.demo_mode,
                )
            )

        # --- Smoke detection (colour + motion) ---
        smoke_mask = cv2.inRange(hsv, np.array(SMOKE_HSV_LOWER), np.array(SMOKE_HSV_UPPER))
        smoke_pixels = cv2.countNonZero(smoke_mask)
        smoke_ratio = smoke_pixels / total_pixels

        effective_smoke_thresh = self.smoke_area_threshold / max(self.sensitivity, 0.1)

        motion_score = 0.0
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        if self._prev_gray is not None and self._prev_gray.shape == gray.shape:
            diff = cv2.absdiff(self._prev_gray, gray)
            motion_score = float(np.mean(diff)) / 255.0
        self._prev_gray = gray.copy()

        combined_smoke = smoke_ratio * (1.0 + motion_score * 2.0)
        if combined_smoke >= effective_smoke_thresh:
            bbox = self._mask_bbox(smoke_mask, w, h)
            confidence = min(combined_smoke / (effective_smoke_thresh * 5), 1.0)
            detections.append(
                Detection(
                    type=DetectionType.SMOKE.value,
                    confidence=round(confidence, 3),
                    bbox=bbox,
                    metadata={
                        "area_ratio": round(smoke_ratio, 5),
                        "motion_score": round(motion_score, 4),
                        "note": "preliminary — requires confirmation by dedicated equipment",
                    },
                    is_simulated=self.demo_mode,
                )
            )

        return detections

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _mask_bbox(
        mask: np.ndarray, w: int, h: int
    ) -> Tuple[float, float, float, float]:
        """Return normalised bounding box around the non-zero pixels in *mask*."""
        try:
            import cv2  # type: ignore[import-untyped]

            coords = cv2.findNonZero(mask)
            if coords is not None:
                x, y, bw, bh = cv2.boundingRect(coords)
                return (x / w, y / h, (x + bw) / w, (y + bh) / h)
        except Exception:
            pass
        return (0.0, 0.0, 1.0, 1.0)
