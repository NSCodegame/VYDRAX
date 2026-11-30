"""Simple IoU-based multi-object tracker."""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


@dataclass
class _Track:
    """Internal state for a single tracked object."""

    track_id: int
    bbox: Tuple[float, float, float, float]
    age: int = 1                  # total frames this track has existed
    hits: int = 1                 # number of times this track was matched
    time_since_update: int = 0    # frames since the last successful match


class SimpleIOUTracker:
    """Assign persistent track IDs to detections across frames using IoU matching.

    Parameters
    ----------
    iou_threshold : float
        Minimum IoU score required to match a detection to an existing track.
        Detections below this threshold start a new track. Default 0.3.
    max_age : int
        Number of consecutive frames a track may go unmatched before it is
        discarded. Default 5.
    min_hits : int
        Minimum number of matched frames before a track ID is emitted.
        Currently informational; all matched tracks emit IDs. Default 1.
    """

    def __init__(
        self,
        iou_threshold: float = 0.3,
        max_age: int = 5,
        min_hits: int = 1,
    ) -> None:
        self.iou_threshold = iou_threshold
        self.max_age = max_age
        self.min_hits = min_hits
        self._tracks: Dict[int, _Track] = {}
        self._next_id: int = 1

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def compute_iou(
        self,
        box1: Tuple[float, float, float, float],
        box2: Tuple[float, float, float, float],
    ) -> float:
        """Compute Intersection-over-Union between two ``(x1, y1, x2, y2)`` bboxes.

        Coordinates are assumed to be normalised to ``[0, 1]``.

        Parameters
        ----------
        box1, box2 : tuple of four floats
            Bounding boxes in ``(x1, y1, x2, y2)`` format.

        Returns
        -------
        float
            IoU score in ``[0.0, 1.0]``.
        """
        ix1 = max(box1[0], box2[0])
        iy1 = max(box1[1], box2[1])
        ix2 = min(box1[2], box2[2])
        iy2 = min(box1[3], box2[3])

        inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
        if inter == 0.0:
            return 0.0

        area1 = (box1[2] - box1[0]) * (box1[3] - box1[1])
        area2 = (box2[2] - box2[0]) * (box2[3] - box2[1])
        union = area1 + area2 - inter
        return inter / (union + 1e-6)

    def update(self, detections: List) -> List:
        """Match detections to existing tracks and assign track IDs.

        Parameters
        ----------
        detections : list of :class:`app.ai.base.Detection`
            Detections from the current frame. Each must expose a ``bbox``
            attribute containing ``(x1, y1, x2, y2)`` normalised to ``[0, 1]``.

        Returns
        -------
        list
            The same list with the ``track_id`` field populated on every
            detection.
        """
        # Age every existing track; matched ones will be reset below.
        for track in self._tracks.values():
            track.age += 1
            track.time_since_update += 1

        if not detections:
            self._prune()
            return detections

        matched_track_ids: set = set()
        unmatched_indices: List[int] = []

        for i, det in enumerate(detections):
            best_iou = 0.0
            best_tid: Optional[int] = None

            for tid, track in self._tracks.items():
                if tid in matched_track_ids:
                    continue
                score = self.compute_iou(det.bbox, track.bbox)
                if score > best_iou:
                    best_iou = score
                    best_tid = tid

            if best_tid is not None and best_iou >= self.iou_threshold:
                # Matched — assign existing track ID and refresh state.
                track = self._tracks[best_tid]
                det.track_id = best_tid
                track.bbox = det.bbox
                track.hits += 1
                track.time_since_update = 0
                matched_track_ids.add(best_tid)
            else:
                unmatched_indices.append(i)

        # Create new tracks for detections that could not be matched.
        for i in unmatched_indices:
            new_id = self._next_id
            self._next_id += 1
            detections[i].track_id = new_id
            self._tracks[new_id] = _Track(track_id=new_id, bbox=detections[i].bbox)
            matched_track_ids.add(new_id)

        self._prune()
        return detections

    def reset(self) -> None:
        """Clear all tracks and reset the ID counter."""
        self._tracks.clear()
        self._next_id = 1

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _prune(self) -> None:
        """Remove tracks whose ``time_since_update`` exceeds ``max_age``."""
        stale = [
            tid
            for tid, track in self._tracks.items()
            if track.time_since_update > self.max_age
        ]
        for tid in stale:
            del self._tracks[tid]
            logger.debug("Pruned stale track %d", tid)
