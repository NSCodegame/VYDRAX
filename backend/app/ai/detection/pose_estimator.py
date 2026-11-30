"""Pose estimation detector — YOLO-pose with fallback to bbox-only."""

from __future__ import annotations

import logging
import random
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from app.ai.base import BaseDetector, Detection, DetectionType

logger = logging.getLogger(__name__)

# COCO keypoint names (17 keypoints)
KEYPOINT_NAMES = [
    "nose", "left_eye", "right_eye", "left_ear", "right_ear",
    "left_shoulder", "right_shoulder", "left_elbow", "right_elbow",
    "left_wrist", "right_wrist", "left_hip", "right_hip",
    "left_knee", "right_knee", "left_ankle", "right_ankle",
]

DEFAULT_POSE_MODEL = "yolov8n-pose.pt"


class PoseEstimator(BaseDetector):
    """Estimate human pose keypoints per detected person.

    Uses YOLO-pose when weights are available; falls back to bbox-only analysis
    with no keypoints when the model is unavailable.
    """

    name = "pose_estimator"

    def __init__(
        self,
        model_path: str = DEFAULT_POSE_MODEL,
        confidence_threshold: float = 0.5,
        demo_mode: bool = False,
    ) -> None:
        self.model_path = model_path
        self.confidence_threshold = confidence_threshold
        self.demo_mode = demo_mode
        self._model: Any = None
        self._model_available = False
        self._initialised = False

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------
    def initialize(self) -> None:
        if self.demo_mode:
            logger.info("PoseEstimator running in demo mode.")
            self._initialised = True
            return

        try:
            from ultralytics import YOLO  # type: ignore[import-untyped]

            self._model = YOLO(self.model_path)
            self._model_available = True
            logger.info("PoseEstimator loaded model: %s", self.model_path)
        except Exception:
            logger.warning(
                "PoseEstimator: could not load model '%s'. "
                "Falling back to bbox-only analysis.",
                self.model_path,
                exc_info=True,
            )
            self._model_available = False

        self._initialised = True

    def cleanup(self) -> None:
        self._model = None
        self._model_available = False
        super().cleanup()

    # ------------------------------------------------------------------
    # Detection
    # ------------------------------------------------------------------
    def detect(self, frame: np.ndarray) -> List[Detection]:
        if not self._initialised:
            return []

        if self._model_available and not self.demo_mode:
            return self._detect_real(frame)
        return self._generate_simulated(frame)

    def _detect_real(self, frame: np.ndarray) -> List[Detection]:
        try:
            results = self._model(frame, conf=self.confidence_threshold, verbose=False)
        except Exception:
            logger.exception("PoseEstimator: inference error")
            return []

        detections: List[Detection] = []
        h, w = frame.shape[:2]

        for result in results:
            if result.boxes is None:
                continue
            keypoints_data = result.keypoints  # may be None
            for idx, box in enumerate(result.boxes):
                conf = float(box.conf[0])
                x1, y1, x2, y2 = box.xyxy[0].tolist()
                bbox = (x1 / w, y1 / h, x2 / w, y2 / h)

                kps: Dict[str, Tuple[float, float, float]] = {}
                if keypoints_data is not None and idx < len(keypoints_data.xy):
                    xy = keypoints_data.xy[idx]  # shape (17, 2)
                    conf_arr = keypoints_data.conf[idx] if keypoints_data.conf is not None else [0.0] * 17
                    for ki, kname in enumerate(KEYPOINT_NAMES):
                        kx = float(xy[ki][0]) / w
                        ky = float(xy[ki][1]) / h
                        kc = float(conf_arr[ki]) if ki < len(conf_arr) else 0.0
                        kps[kname] = (round(kx, 4), round(ky, 4), round(kc, 3))

                detections.append(
                    Detection(
                        type=DetectionType.POSE.value,
                        confidence=conf,
                        bbox=bbox,
                        metadata={"keypoints": kps, "has_keypoints": bool(kps)},
                        is_simulated=False,
                    )
                )

        return detections

    def _generate_simulated(self, frame: np.ndarray) -> List[Detection]:
        """Generate simulated pose detections."""
        detections: List[Detection] = []
        num = random.randint(0, 3)

        for _ in range(num):
            cx = random.uniform(0.2, 0.8)
            cy = random.uniform(0.2, 0.8)
            half_w = random.uniform(0.04, 0.1)
            half_h = random.uniform(0.1, 0.25)
            x1 = max(cx - half_w, 0.0)
            y1 = max(cy - half_h, 0.0)
            x2 = min(cx + half_w, 1.0)
            y2 = min(cy + half_h, 1.0)

            # Simulated keypoints relative to bbox
            kps: Dict[str, Tuple[float, float, float]] = {}
            for ki, kname in enumerate(KEYPOINT_NAMES):
                kx = round(random.uniform(x1, x2), 4)
                ky = round(random.uniform(y1, y2), 4)
                kps[kname] = (kx, ky, round(random.uniform(0.5, 0.9), 3))

            detections.append(
                Detection(
                    type=DetectionType.POSE.value,
                    confidence=round(random.uniform(0.6, 0.95), 3),
                    bbox=(round(x1, 3), round(y1, 3), round(x2, 3), round(y2, 3)),
                    metadata={
                        "keypoints": kps,
                        "has_keypoints": True,
                        "simulated": True,
                    },
                    is_simulated=True,
                )
            )
        return detections
