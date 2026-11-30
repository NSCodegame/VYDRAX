"""Crowd density and movement analyser.

Tracks a rolling history of person counts and emits two event types:

  CROWD_DENSITY
      Emitted when the current person count meets or exceeds
      ``density_threshold`` (default 10).  Confidence scales linearly with
      how far the count exceeds the threshold.

  CROWD_MOVEMENT
      Emitted when the absolute change in person count between the current
      frame and the previous frame meets or exceeds ``movement_threshold``
      (default 5).  Both sudden influxes and sudden dispersals are detected.

If ``demo_mode=True`` or if no detections are provided to ``detect()``,
simulated events are emitted at ~5 % probability per frame (all marked
``is_simulated=True``).

Requirements: R5.1, R5.6, R5.7
"""
from __future__ import annotations

import logging
import os
import random
from collections import deque
from typing import List, Optional

from app.ai.base import BaseDetector, Detection, DetectionType

logger = logging.getLogger(__name__)

# Default probability of a simulated event per frame in demo mode
DEMO_EVENT_PROBABILITY = 0.05


class CrowdAnalyser(BaseDetector):
    """Detect abnormal crowd density and sudden person-count movements.

    Usage (normal mode — real person detections provided)::

        analyser = CrowdAnalyser()
        analyser.initialize()
        # detections is a list of Detection objects whose type == 'person'
        events = analyser.detect(frame, detections=person_detections)

    Usage (demo / no-camera mode)::

        analyser = CrowdAnalyser(demo_mode=True)
        analyser.initialize()
        events = analyser.detect(frame)   # returns simulated events
    """

    name = "crowd_analyser"

    def __init__(
        self,
        density_threshold: int = 10,
        movement_threshold: int = 5,
        history_frames: int = 30,
        demo_mode: bool = False,
        demo_event_probability: float = DEMO_EVENT_PROBABILITY,
    ):
        self.density_threshold = density_threshold
        # Accept both names for backwards compatibility
        self.movement_threshold = movement_threshold
        self.surge_threshold = movement_threshold  # alias kept for callers
        self.history_frames = history_frames
        # Honour the DEMO_MODE env-var in addition to the constructor argument
        self.demo_mode = demo_mode or os.getenv("DEMO_MODE", "").lower() in ("1", "true", "yes")
        self.demo_event_probability = demo_event_probability
        self._count_history: deque = deque(maxlen=history_frames)
        self._initialised = False

    # ------------------------------------------------------------------
    # BaseDetector interface
    # ------------------------------------------------------------------

    def initialize(self) -> None:
        """Mark the analyser as ready (no model weights needed)."""
        self._initialised = True
        logger.info(
            "CrowdAnalyser initialised (density_threshold=%d, movement_threshold=%d, demo_mode=%s).",
            self.density_threshold,
            self.movement_threshold,
            self.demo_mode,
        )

    def detect(self, frame, detections: Optional[List[Detection]] = None) -> List[Detection]:
        """Run crowd analysis on a single frame.

        Parameters
        ----------
        frame:
            BGR numpy array (may be None in demo/test mode).
        detections:
            Person detections for this frame (produced by a person detector or
            tracker).  The analyser counts detections whose ``type`` equals
            ``DetectionType.PERSON.value``.  When ``detections`` is provided
            and non-empty, real rule-based analysis is applied.  When absent or
            empty *and* ``demo_mode`` is True, simulated events are returned.
            When absent and ``demo_mode`` is False, ``[]`` is returned.
        """
        if not self._initialised:
            return []

        # If we have real person detections, always run rule-based analysis
        if detections:
            person_count = sum(
                1 for d in detections
                if d.type == DetectionType.PERSON.value
            )
            return self._analyse_count(person_count, is_simulated=False)

        # No detections — fall back to demo mode if enabled
        if self.demo_mode:
            return self._demo_detect()

        return []

    def cleanup(self) -> None:
        self._count_history.clear()
        super().cleanup()

    # ------------------------------------------------------------------
    # Rule-based analysis
    # ------------------------------------------------------------------

    def _analyse_count(self, count: int, *, is_simulated: bool) -> List[Detection]:
        """Evaluate crowd rules for the given person count and return events."""
        self._count_history.append(count)
        results: List[Detection] = []

        # --- CROWD_DENSITY ---
        if count >= self.density_threshold:
            # Confidence: 0.60 at threshold, asymptotically approaches 0.95
            excess_ratio = (count - self.density_threshold) / max(self.density_threshold, 1)
            confidence = round(min(0.60 + excess_ratio * 0.35, 0.95), 3)
            results.append(Detection(
                type=DetectionType.CROWD_DENSITY.value,
                confidence=confidence,
                bbox=(0.0, 0.0, 1.0, 1.0),
                metadata={
                    "detection_type": "CROWD_DENSITY",
                    "person_count": count,
                    "density_threshold": self.density_threshold,
                    "note": f"High crowd density: {count} persons detected (threshold {self.density_threshold})",
                    "reasoning": (
                        f"Person count {count} meets or exceeds the configured "
                        f"density threshold of {self.density_threshold}."
                    ),
                },
                is_simulated=is_simulated,
            ))

        # --- CROWD_MOVEMENT ---
        if len(self._count_history) >= 2:
            prev = list(self._count_history)[-2]
            delta = count - prev  # signed: positive = influx, negative = dispersal
            if abs(delta) >= self.movement_threshold:
                movement_type = "influx" if delta > 0 else "dispersal"
                confidence = round(min(0.65 + abs(delta) * 0.03, 0.92), 3)
                results.append(Detection(
                    type=DetectionType.CROWD_MOVEMENT.value,
                    confidence=confidence,
                    bbox=(0.0, 0.0, 1.0, 1.0),
                    metadata={
                        "detection_type": "CROWD_MOVEMENT",
                        "delta_persons": delta,
                        "movement_threshold": self.movement_threshold,
                        "movement_type": movement_type,
                        "previous_count": prev,
                        "current_count": count,
                        "note": (
                            f"Sudden crowd {movement_type}: "
                            f"{abs(delta)} persons {'added' if delta > 0 else 'left'} in one frame"
                        ),
                        "reasoning": (
                            f"Person count changed by {delta:+d} between frames "
                            f"(threshold ±{self.movement_threshold})."
                        ),
                    },
                    is_simulated=is_simulated,
                ))

        return results

    # Backwards-compatible public method (used by pipeline and tests)
    def analyse_person_count(self, count: int) -> List[Detection]:
        """Evaluate crowd rules for ``count`` real persons.

        This is a convenience wrapper for callers that compute the person count
        outside of a full detection list.  Returns real (non-simulated) events.
        """
        return self._analyse_count(count, is_simulated=False)

    # ------------------------------------------------------------------
    # Demo / simulated events
    # ------------------------------------------------------------------

    def _demo_detect(self) -> List[Detection]:
        """Return randomly generated crowd events at ``demo_event_probability`` rate."""
        if random.random() > self.demo_event_probability:
            return []

        # Synthetic count above the density threshold
        count = random.randint(self.density_threshold, self.density_threshold + 20)
        # Inject into history so movement detection works naturally
        return self._analyse_count(count, is_simulated=True)
