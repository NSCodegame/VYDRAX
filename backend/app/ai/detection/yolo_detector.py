"""YOLO-based object detector with graceful fallback."""

from __future__ import annotations

import logging
import random
import time
from typing import Any, Dict, List, Optional

import numpy as np

from app.ai.base import BaseDetector, Detection, DetectionType

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Configuration defaults
# ---------------------------------------------------------------------------
DEFAULT_MODEL_PATH = "yolov8n.pt"
DEFAULT_CONFIDENCE_THRESHOLD = 0.5
DEFAULT_CLASSES = None  # None = all classes

# COCO class names for the first 80 classes
COCO_NAMES = [
    "person", "bicycle", "car", "motorcycle", "airplane", "bus", "train",
    "truck", "boat", "traffic light", "fire hydrant", "stop sign",
    "parking meter", "bench", "bird", "cat", "dog", "horse", "sheep", "cow",
    "elephant", "bear", "zebra", "giraffe", "backpack", "umbrella", "handbag",
    "tie", "suitcase", "frisbee", "skis", "snowboard", "sports ball", "kite",
    "baseball bat", "baseball glove", "skateboard", "surfboard",
    "tennis racket", "bottle", "wine glass", "cup", "fork", "knife", "spoon",
    "bowl", "banana", "apple", "sandwich", "orange", "broccoli", "carrot",
    "hot dog", "pizza", "donut", "cake", "chair", "couch", "potted plant",
    "bed", "dining table", "toilet", "tv", "laptop", "mouse", "remote",
    "keyboard", "cell phone", "microwave", "oven", "toaster", "sink",
    "refrigerator", "book", "clock", "vase", "scissors", "teddy bear",
    "hair drier", "toothbrush",
]

PERSON_CLASS_ID = 0
VEHICLE_CLASS_IDS = {2, 3, 5, 6, 7}  # car, motorcycle, bus, train, truck


class YOLODetector(BaseDetector):
    """Object detector backed by Ultralytics YOLOv8.

    Falls back to demo / simulated detections when model weights are not
    available, clearly marking them with ``is_simulated=True``.
    """

    name = "yolo"

    def __init__(
        self,
        model_path: str = DEFAULT_MODEL_PATH,
        confidence_threshold: float = DEFAULT_CONFIDENCE_THRESHOLD,
        classes: Optional[List[int]] = DEFAULT_CLASSES,
        demo_mode: bool = False,
    ) -> None:
        self.model_path = model_path
        self.confidence_threshold = confidence_threshold
        self.classes = classes
        self.demo_mode = demo_mode
        self._model: Any = None
        self._initialised = False
        self._model_available = False

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------
    def initialize(self) -> None:
        if self.demo_mode:
            logger.info("YOLODetector running in demo mode — no model loaded.")
            self._initialised = True
            return

        try:
            from ultralytics import YOLO  # type: ignore[import-untyped]

            self._model = YOLO(self.model_path)
            self._model_available = True
            logger.info("YOLODetector loaded model: %s", self.model_path)
        except Exception:
            logger.warning(
                "YOLODetector: could not load model '%s'. "
                "Falling back to simulated detections.",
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
            results = self._model(frame, conf=self.confidence_threshold, classes=self.classes, verbose=False)
        except Exception:
            logger.exception("YOLODetector: inference error")
            return []

        detections: List[Detection] = []
        h, w = frame.shape[:2]

        for result in results:
            if result.boxes is None:
                continue
            for box in result.boxes:
                cls_id = int(box.cls[0])
                conf = float(box.conf[0])
                x1, y1, x2, y2 = box.xyxy[0].tolist()

                # Normalise coordinates to 0-1
                bbox = (x1 / w, y1 / h, x2 / w, y2 / h)
                label = COCO_NAMES[cls_id] if cls_id < len(COCO_NAMES) else f"class_{cls_id}"

                det_type = DetectionType.PERSON.value if cls_id == PERSON_CLASS_ID else (
                    DetectionType.VEHICLE.value if cls_id in VEHICLE_CLASS_IDS else DetectionType.OBJECT.value
                )

                detections.append(
                    Detection(
                        type=det_type,
                        confidence=conf,
                        bbox=bbox,
                        metadata={"class_id": cls_id, "label": label},
                        is_simulated=False,
                    )
                )

        return detections

    def _generate_simulated(self, frame: np.ndarray) -> List[Detection]:
        """Generate plausible but clearly-labelled simulated detections."""
        detections: List[Detection] = []
        num = random.randint(0, 4)
        for _ in range(num):
            x1 = random.uniform(0.05, 0.7)
            y1 = random.uniform(0.05, 0.7)
            x2 = x1 + random.uniform(0.05, 0.25)
            y2 = y1 + random.uniform(0.1, 0.3)
            x2 = min(x2, 1.0)
            y2 = min(y2, 1.0)

            det_type = random.choice([DetectionType.PERSON.value, DetectionType.VEHICLE.value])
            label = "person" if det_type == DetectionType.PERSON.value else random.choice(["car", "truck", "bus"])
            conf = random.uniform(0.55, 0.95)

            detections.append(
                Detection(
                    type=det_type,
                    confidence=round(conf, 3),
                    bbox=(round(x1, 3), round(y1, 3), round(x2, 3), round(y2, 3)),
                    metadata={"label": label, "simulated": True},
                    is_simulated=True,
                )
            )
        return detections
