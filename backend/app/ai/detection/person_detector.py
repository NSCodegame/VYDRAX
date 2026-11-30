"""Person-focused detector wrapper around YOLO."""

from __future__ import annotations

import logging
from typing import List, Optional

import numpy as np

from app.ai.base import BaseDetector, Detection, DetectionType
from app.ai.detection.yolo_detector import YOLODetector

logger = logging.getLogger(__name__)

PERSON_CLASS_ID = 0


class PersonDetector(BaseDetector):
    """Wraps YOLODetector to focus exclusively on person detection & counting."""

    name = "person_detector"

    def __init__(
        self,
        model_path: str = "yolov8n.pt",
        confidence_threshold: float = 0.5,
        demo_mode: bool = False,
    ) -> None:
        self._yolo = YOLODetector(
            model_path=model_path,
            confidence_threshold=confidence_threshold,
            classes=[PERSON_CLASS_ID],
            demo_mode=demo_mode,
        )
        self._initialised = False
        self._last_count: int = 0

    def initialize(self) -> None:
        self._yolo.initialize()
        self._initialised = self._yolo.is_ready

    def detect(self, frame: np.ndarray) -> List[Detection]:
        all_dets = self._yolo.detect(frame)
        persons = [d for d in all_dets if d.type == DetectionType.PERSON.value]
        self._last_count = len(persons)

        # Annotate each detection with the current count
        for d in persons:
            d.metadata["person_count"] = self._last_count

        return persons

    @property
    def person_count(self) -> int:
        """Number of persons found in the last ``detect`` call."""
        return self._last_count

    def cleanup(self) -> None:
        self._yolo.cleanup()
        super().cleanup()
