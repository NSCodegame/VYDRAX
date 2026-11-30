"""Fight/aggression analyser — bounding-box velocity and overlap heuristics."""
from __future__ import annotations

import logging
import random
from collections import deque
from typing import Dict, List, Optional, Tuple

from app.ai.base import BaseDetector, Detection, DetectionType

logger = logging.getLogger(__name__)

# Type alias: bbox is (x1, y1, x2, y2) normalised 0-1
BBox = Tuple[float, float, float, float]


def _iou(a: BBox, b: BBox) -> float:
    """Return Intersection-over-Union for two bounding boxes."""
    ix1 = max(a[0], b[0])
    iy1 = max(a[1], b[1])
    ix2 = min(a[2], b[2])
    iy2 = min(a[3], b[3])
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    if inter == 0.0:
        return 0.0
    area_a = (a[2] - a[0]) * (a[3] - a[1])
    area_b = (b[2] - b[0]) * (b[3] - b[1])
    union = area_a + area_b - inter
    return inter / (union + 1e-6)


def _center(bbox: BBox) -> Tuple[float, float]:
    return ((bbox[0] + bbox[2]) / 2.0, (bbox[1] + bbox[3]) / 2.0)


class FightAnalyser(BaseDetector):
    """Detect possible physical altercations from person detection history.

    Algorithm:
    - Maintains a rolling frame history (deque) of per-track bounding boxes.
    - For each frame pair of persons:
        * IoU > overlap_threshold  → spatial proximity / physical contact
        * Center displacement > velocity_threshold (normalised units/frame)
          for either participant → aggressive / rapid movement
    - Both conditions must hold for ``confirmation_frames`` consecutive frames
      before a FIGHT detection is emitted.
    - In demo mode (or when no detections are supplied) a simulated event is
      returned with ~5 % probability per frame.
    """

    name = "fight_analyser"

    def __init__(
        self,
        overlap_threshold: float = 0.15,
        velocity_threshold: float = 0.05,
        confirmation_frames: int = 4,
        history_len: int = 10,
        demo_mode: bool = False,
    ):
        self.overlap_threshold = overlap_threshold
        self.velocity_threshold = velocity_threshold
        self.confirmation_frames = confirmation_frames
        self.demo_mode = demo_mode

        # Rolling frame history: each entry is {track_id: bbox}
        self._frame_history: deque = deque(maxlen=history_len)

        # How many consecutive frames each pair has met both criteria
        self._overlap_counts: Dict[Tuple[int, int], int] = {}

        self._initialised = False

    # ------------------------------------------------------------------
    # BaseDetector interface
    # ------------------------------------------------------------------

    def initialize(self) -> None:
        self._frame_history.clear()
        self._overlap_counts.clear()
        self._initialised = True
        logger.info("FightAnalyser initialised.")

    def detect(self, frame, detections: Optional[List[Detection]] = None) -> List[Detection]:
        """Run fight analysis on *frame*.

        Parameters
        ----------
        frame:
            BGR numpy array (may be None in demo/test mode).
        detections:
            Pre-computed person ``Detection`` objects for this frame.
            When *None* or empty the demo fallback is used.
        """
        if not self._initialised:
            return []

        # Demo fallback: no real detections available or demo mode forced
        if self.demo_mode or not detections:
            return self._demo_detect()

        # Filter to person detections that have track IDs
        person_dets = [
            d for d in detections
            if d.type == DetectionType.PERSON.value and d.track_id is not None
        ]
        return self.analyse_person_detections(person_dets)

    def cleanup(self) -> None:
        self._frame_history.clear()
        self._overlap_counts.clear()
        super().cleanup()

    # ------------------------------------------------------------------
    # Core analysis
    # ------------------------------------------------------------------

    def analyse_person_detections(self, person_detections: List[Detection]) -> List[Detection]:
        """Analyse a list of tracked person detections for fight indicators.

        Updates internal frame history and returns any fight ``Detection``
        objects triggered this frame.
        """
        results: List[Detection] = []

        # Build current-frame snapshot: {track_id: bbox}
        current: Dict[int, BBox] = {
            det.track_id: det.bbox  # type: ignore[index]
            for det in person_detections
            if det.track_id is not None
        }

        # Retrieve previous frame snapshot for velocity calculation
        prev: Dict[int, BBox] = self._frame_history[-1] if self._frame_history else {}

        # Push current snapshot into history
        self._frame_history.append(current)

        ids = list(current.keys())
        for i in range(len(ids)):
            for j in range(i + 1, len(ids)):
                tid_a, tid_b = ids[i], ids[j]
                ba: BBox = current[tid_a]
                bb: BBox = current[tid_b]

                # --- Overlap criterion (true IoU) ---
                overlap = _iou(ba, bb)

                # --- Velocity criterion ---
                high_velocity = False
                for tid, bbox in ((tid_a, ba), (tid_b, bb)):
                    if tid in prev:
                        cx_prev, cy_prev = _center(prev[tid])
                        cx_cur, cy_cur = _center(bbox)
                        displacement = (
                            (cx_cur - cx_prev) ** 2 + (cy_cur - cy_prev) ** 2
                        ) ** 0.5
                        if displacement > self.velocity_threshold:
                            high_velocity = True
                            break

                pair = (min(tid_a, tid_b), max(tid_a, tid_b))

                if overlap >= self.overlap_threshold and high_velocity:
                    self._overlap_counts[pair] = self._overlap_counts.get(pair, 0) + 1
                else:
                    # Decay counter — reset to zero quickly when criteria no longer met
                    self._overlap_counts[pair] = max(
                        0, self._overlap_counts.get(pair, 0) - 1
                    )

                if self._overlap_counts.get(pair, 0) >= self.confirmation_frames:
                    # Bounding box covering both persons
                    merged: BBox = (
                        min(ba[0], bb[0]),
                        min(ba[1], bb[1]),
                        max(ba[2], bb[2]),
                        max(ba[3], bb[3]),
                    )
                    # Confidence grows with consecutive confirming frames, capped at 0.92
                    conf = min(
                        0.60 + self._overlap_counts[pair] * 0.03,
                        0.92,
                    )
                    results.append(
                        Detection(
                            type=DetectionType.FIGHT.value,
                            confidence=round(conf, 3),
                            bbox=merged,
                            metadata={
                                "detection_type": "FIGHT_DETECTED",
                                "track_ids": list(pair),
                                "iou": round(overlap, 3),
                                "note": "Possible physical altercation — verification required",
                            },
                            is_simulated=False,
                        )
                    )

        return results

    # ------------------------------------------------------------------
    # Demo / fallback
    # ------------------------------------------------------------------

    def _demo_detect(self) -> List[Detection]:
        """Return a simulated fight event with ~5 % probability."""
        if random.random() > 0.05:
            return []
        return [
            Detection(
                type=DetectionType.FIGHT.value,
                confidence=round(random.uniform(0.65, 0.88), 3),
                bbox=(0.15, 0.15, 0.75, 0.85),
                metadata={
                    "detection_type": "FIGHT_DETECTED",
                    "note": "Possible physical altercation — verification required",
                    "simulated": True,
                },
                is_simulated=True,
            )
        ]
