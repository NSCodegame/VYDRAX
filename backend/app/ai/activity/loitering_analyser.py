"""Loitering analyser — tracks person presence duration in configured zones.

Each zone is a dict with:
    zone_id                   : str  — unique identifier
    name                      : str  — human-readable label
    polygon                   : list of (x, y) tuples (normalised 0-1)
    loitering_threshold_seconds: float — seconds before an alert is emitted

Requirements: R5.1, R5.6, R5.7
"""
from __future__ import annotations

import logging
import random
import time
from typing import Any, Dict, List, Optional, Tuple

from app.ai.base import BaseDetector, Detection, DetectionType

logger = logging.getLogger(__name__)

# Default threshold when zone dict doesn't specify one
DEFAULT_THRESHOLD_SECONDS: float = 30.0
# Minimum interval between repeat alerts for the same (track_id, zone_id) pair
DEFAULT_REPEAT_INTERVAL_SECONDS: float = 30.0
# Demo-mode simulated event probability per detect() call
DEMO_EVENT_PROBABILITY: float = 0.05


def _point_in_polygon(px: float, py: float, polygon: List[Tuple[float, float]]) -> bool:
    """Ray-casting point-in-polygon test.

    Parameters
    ----------
    px, py  : point coordinates (normalised 0–1)
    polygon : closed polygon as a list of (x, y) vertex tuples

    Returns True when the point lies inside the polygon.
    """
    n = len(polygon)
    if n < 3:
        return False
    inside = False
    j = n - 1
    for i in range(n):
        xi, yi = polygon[i]
        xj, yj = polygon[j]
        if ((yi > py) != (yj > py)) and (
            px < (xj - xi) * (py - yi) / (yj - yi + 1e-9) + xi
        ):
            inside = not inside
        j = i
    return inside


def _normalise_polygon(raw: Any) -> List[Tuple[float, float]]:
    """Accept polygon in various formats and return a list of (x, y) tuples."""
    if not raw:
        return []
    result: List[Tuple[float, float]] = []
    for pt in raw:
        if isinstance(pt, (list, tuple)) and len(pt) >= 2:
            result.append((float(pt[0]), float(pt[1])))
        elif isinstance(pt, dict):
            result.append((float(pt.get("x", 0)), float(pt.get("y", 0))))
    return result


class LoiteringAnalyser(BaseDetector):
    """Detect prolonged presence of tracked persons in configured restricted zones.

    For each person detection (identified by ``track_id``) the analyser:
    - computes the bounding-box centre
    - tests whether that centre falls inside any configured zone polygon
    - accumulates per-person-per-zone presence using wall-clock time
    - emits a LOITERING Detection once duration exceeds the zone's
      ``loitering_threshold_seconds``
    - emits repeat alerts every ``repeat_alert_interval_seconds`` while the
      person remains in the zone

    When ``demo_mode=True`` or when no detections are provided, the method
    returns simulated events at ~5 % probability per call.

    Zone dict format
    ----------------
    Each zone must supply at minimum:
        zone_id                    : str
        name                       : str
        polygon                    : list of (x, y) normalised tuples
        loitering_threshold_seconds: float  (optional; falls back to constructor default)
    """

    name = "loitering_analyser"

    def __init__(
        self,
        zones: Optional[List[Dict[str, Any]]] = None,
        default_threshold_seconds: float = DEFAULT_THRESHOLD_SECONDS,
        repeat_alert_interval_seconds: float = DEFAULT_REPEAT_INTERVAL_SECONDS,
        demo_mode: bool = False,
        demo_probability: float = DEMO_EVENT_PROBABILITY,
    ) -> None:
        """
        Parameters
        ----------
        zones
            List of zone configuration dicts.  Each must include:
            ``zone_id``, ``name``, ``polygon`` (list of (x,y) normalised tuples),
            and optionally ``loitering_threshold_seconds``.
        default_threshold_seconds
            Fallback loitering threshold when a zone doesn't specify one.
        repeat_alert_interval_seconds
            Minimum interval between consecutive alerts for the same
            (track_id, zone_id) pair while the person stays in the zone.
        demo_mode
            When True, bypass real detections and emit simulated events.
        demo_probability
            Per-call probability of emitting a simulated event (default 5 %).
        """
        self.zones: List[Dict[str, Any]] = zones or []
        self.default_threshold = default_threshold_seconds
        self.repeat_alert_interval = repeat_alert_interval_seconds
        self.demo_mode = demo_mode
        self.demo_probability = demo_probability

        # Presence tracking: {track_id: {zone_id: first_seen_timestamp}}
        self._presence: Dict[int, Dict[str, float]] = {}
        # Last alert time: {track_id: {zone_id: last_alert_timestamp}}
        self._last_alert: Dict[int, Dict[str, float]] = {}

        self._initialised = False

    # ------------------------------------------------------------------
    # BaseDetector interface
    # ------------------------------------------------------------------

    def initialize(self) -> None:
        """Mark the analyser as ready."""
        self._initialised = True
        logger.info(
            "LoiteringAnalyser initialised — %d zone(s), default_threshold=%.0fs, "
            "repeat_interval=%.0fs, demo=%s",
            len(self.zones),
            self.default_threshold,
            self.repeat_alert_interval,
            self.demo_mode,
        )

    def detect(
        self,
        frame,
        detections: Optional[List[Detection]] = None,
    ) -> List[Detection]:
        """Run loitering analysis.

        Parameters
        ----------
        frame
            BGR numpy ndarray or None (not used by this analyser).
        detections
            Pre-computed person ``Detection`` objects with ``track_id`` set.
            When absent or empty and ``demo_mode`` is False, returns [].
            When absent or empty and ``demo_mode`` is True, returns simulated events.

        Returns
        -------
        List of LOITERING Detection instances.
        """
        if not self._initialised:
            return []

        # Explicit detections list provided (even if empty) → run real analysis
        if detections is not None:
            if self.demo_mode:
                return self._demo_detect()
            return self._analyse(detections, self.zones)

        # No detections at all → fall back to demo if enabled, else empty
        if self.demo_mode:
            return self._demo_detect()
        return []

    # ------------------------------------------------------------------
    # Core analysis
    # ------------------------------------------------------------------

    def _analyse(
        self,
        person_detections: List[Detection],
        zones: List[Dict[str, Any]],
    ) -> List[Detection]:
        """Analyse a list of person detections for loitering in zones.

        Parameters
        ----------
        person_detections
            Detections of type "person" with ``track_id`` populated.
        zones
            Zone configuration list.
        """
        results: List[Detection] = []
        now = time.time()
        active_track_ids: set = set()

        for det in person_detections:
            tid = det.track_id
            if tid is None:
                continue

            active_track_ids.add(tid)

            # Bounding-box centre (normalised)
            cx = (det.bbox[0] + det.bbox[2]) / 2.0
            cy = (det.bbox[1] + det.bbox[3]) / 2.0

            if not zones:
                # No zones configured — treat the entire frame as a single zone
                # using the default threshold.
                matched_zones = [
                    {
                        "zone_id": "frame",
                        "name": "Full Frame",
                        "polygon": [],
                        "loitering_threshold_seconds": self.default_threshold,
                    }
                ]
            else:
                # Collect all zones the person is currently inside
                matched_zones = []
                for zone in zones:
                    polygon = _normalise_polygon(zone.get("polygon", []))
                    # Empty polygon means no geometric constraint — always inside
                    if not polygon or _point_in_polygon(cx, cy, polygon):
                        matched_zones.append(zone)

            for zone in matched_zones:
                zone_id: str = zone.get("zone_id", "unknown")
                threshold: float = float(
                    zone.get("loitering_threshold_seconds", self.default_threshold)
                )

                # Initialise presence tracking for this person/zone
                if tid not in self._presence:
                    self._presence[tid] = {}
                if zone_id not in self._presence[tid]:
                    self._presence[tid][zone_id] = now

                duration = now - self._presence[tid][zone_id]

                if duration < threshold:
                    continue  # Threshold not yet exceeded

                # Determine whether we should fire (initial or repeat) alert
                if tid not in self._last_alert:
                    self._last_alert[tid] = {}

                last_alert_time = self._last_alert[tid].get(zone_id, 0.0)
                time_since_last = now - last_alert_time

                if last_alert_time != 0.0 and time_since_last < self.repeat_alert_interval:
                    continue  # Too soon for a repeat alert

                # Record alert time
                self._last_alert[tid][zone_id] = now

                # Confidence scales with extra time beyond threshold, saturating at 0.95
                extra_ratio = (duration - threshold) / (threshold * 4 + 1e-6)
                confidence = min(0.60 + 0.35 * extra_ratio, 0.95)

                results.append(
                    Detection(
                        type=DetectionType.LOITERING.value,
                        confidence=round(confidence, 3),
                        bbox=det.bbox,
                        metadata={
                            "detection_type": "LOITERING_DETECTED",
                            "zone_id": zone_id,
                            "zone_name": zone.get("name", zone_id),
                            "duration_seconds": round(duration, 1),
                            "threshold_seconds": threshold,
                            "is_repeat_alert": last_alert_time != 0.0,
                            "note": "Prolonged presence detected — review required",
                        },
                        is_simulated=False,
                        track_id=tid,
                    )
                )

        # Prune presence/alert records for track IDs no longer active
        stale_ids = set(self._presence.keys()) - active_track_ids
        for stale_id in stale_ids:
            self._presence.pop(stale_id, None)
            self._last_alert.pop(stale_id, None)

        return results

    # Backwards-compatible public alias used by pipeline and tests
    def analyse_person_detections(
        self,
        person_detections: List[Detection],
        zones: Optional[List[Dict[str, Any]]] = None,
    ) -> List[Detection]:
        """Public helper: analyse a batch of person detections.

        Equivalent to calling ``detect(None, detections=...)``, but accepts an
        ad-hoc ``zones`` override for one-off calls from the pipeline or tests.
        """
        effective_zones = zones if zones is not None else self.zones
        return self._analyse(person_detections, effective_zones)

    # ------------------------------------------------------------------
    # Demo / fallback
    # ------------------------------------------------------------------

    def _demo_detect(self) -> List[Detection]:
        """Return a simulated loitering event at ``demo_probability`` rate (~5%)."""
        if random.random() > self.demo_probability:
            return []
        threshold = self.default_threshold
        duration = round(random.uniform(threshold, threshold * 5), 1)
        confidence = round(random.uniform(0.65, 0.85), 3)
        return [
            Detection(
                type=DetectionType.LOITERING.value,
                confidence=confidence,
                bbox=(0.1, 0.1, 0.4, 0.5),
                metadata={
                    "detection_type": "LOITERING_DETECTED",
                    "zone_id": "demo_zone_1",
                    "zone_name": "Demo Restricted Zone",
                    "duration_seconds": duration,
                    "threshold_seconds": threshold,
                    "is_repeat_alert": False,
                    "note": "Prolonged presence detected — review required",
                },
                is_simulated=True,
            )
        ]

    # ------------------------------------------------------------------
    # Lifecycle helpers
    # ------------------------------------------------------------------

    def reset(self) -> None:
        """Clear all presence and alert history (e.g. between videos)."""
        self._presence.clear()
        self._last_alert.clear()

    def cleanup(self) -> None:
        """Release resources."""
        self.reset()
        super().cleanup()
