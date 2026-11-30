"""Unit tests for SimpleIOUTracker."""
from __future__ import annotations

import pytest
from dataclasses import dataclass, field
from typing import Any, Dict, Optional, Tuple

from app.ai.tracking.object_tracker import SimpleIOUTracker, _Track


# ---------------------------------------------------------------------------
# Minimal Detection stub (mirrors app.ai.base.Detection fields we need)
# ---------------------------------------------------------------------------

@dataclass
class _Det:
    bbox: Tuple[float, float, float, float]
    track_id: Optional[int] = None
    type: str = "person"
    confidence: float = 0.9


# ---------------------------------------------------------------------------
# compute_iou
# ---------------------------------------------------------------------------

class TestComputeIou:
    def setup_method(self):
        self.tracker = SimpleIOUTracker()

    def test_identical_boxes_give_one(self):
        box = (0.0, 0.0, 0.5, 0.5)
        assert self.tracker.compute_iou(box, box) == pytest.approx(1.0, abs=1e-4)

    def test_non_overlapping_boxes_give_zero(self):
        assert self.tracker.compute_iou((0.0, 0.0, 0.2, 0.2), (0.5, 0.5, 0.8, 0.8)) == pytest.approx(0.0, abs=1e-6)

    def test_partial_overlap(self):
        # box1: (0,0,0.4,0.4)  box2: (0.2,0.2,0.6,0.6)
        # intersection: (0.2,0.2,0.4,0.4) = 0.2*0.2 = 0.04
        # union: 0.16 + 0.16 - 0.04 = 0.28
        iou = self.tracker.compute_iou((0.0, 0.0, 0.4, 0.4), (0.2, 0.2, 0.6, 0.6))
        expected = 0.04 / 0.28
        assert iou == pytest.approx(expected, abs=1e-4)

    def test_symmetry(self):
        b1, b2 = (0.1, 0.1, 0.4, 0.5), (0.3, 0.3, 0.7, 0.8)
        assert self.tracker.compute_iou(b1, b2) == pytest.approx(
            self.tracker.compute_iou(b2, b1), abs=1e-9
        )

    def test_touching_edges_give_zero(self):
        # boxes share only an edge — intersection area is 0
        assert self.tracker.compute_iou((0.0, 0.0, 0.5, 0.5), (0.5, 0.0, 1.0, 0.5)) == pytest.approx(0.0, abs=1e-6)


# ---------------------------------------------------------------------------
# update — basic tracking behaviour
# ---------------------------------------------------------------------------

class TestUpdate:
    def setup_method(self):
        self.tracker = SimpleIOUTracker(iou_threshold=0.3, max_age=3)

    def test_empty_detections_returns_empty(self):
        result = self.tracker.update([])
        assert result == []

    def test_first_frame_assigns_new_track_ids(self):
        dets = [_Det((0.0, 0.0, 0.3, 0.3)), _Det((0.5, 0.5, 0.8, 0.8))]
        result = self.tracker.update(dets)
        ids = {d.track_id for d in result}
        assert None not in ids
        assert len(ids) == 2

    def test_same_box_next_frame_reuses_id(self):
        d1 = _Det((0.1, 0.1, 0.4, 0.4))
        self.tracker.update([d1])
        first_id = d1.track_id

        d2 = _Det((0.1, 0.1, 0.4, 0.4))
        self.tracker.update([d2])
        assert d2.track_id == first_id

    def test_slightly_moved_box_reuses_id(self):
        d1 = _Det((0.1, 0.1, 0.4, 0.4))
        self.tracker.update([d1])
        first_id = d1.track_id

        # Shift by 0.02 — still high IoU overlap
        d2 = _Det((0.12, 0.12, 0.42, 0.42))
        self.tracker.update([d2])
        assert d2.track_id == first_id

    def test_far_apart_box_gets_new_id(self):
        d1 = _Det((0.0, 0.0, 0.2, 0.2))
        self.tracker.update([d1])
        first_id = d1.track_id

        d2 = _Det((0.8, 0.8, 1.0, 1.0))
        self.tracker.update([d2])
        assert d2.track_id != first_id
        assert d2.track_id is not None

    def test_track_ids_monotonically_increase(self):
        ids = []
        for x in [0.0, 0.3, 0.6]:
            d = _Det((x, 0.0, x + 0.2, 0.2))
            self.tracker.update([d])
            ids.append(d.track_id)
        assert ids == sorted(ids)
        assert ids[0] == 1


# ---------------------------------------------------------------------------
# Track lifecycle — aging and pruning
# ---------------------------------------------------------------------------

class TestTrackLifecycle:
    def test_stale_track_is_pruned_after_max_age(self):
        tracker = SimpleIOUTracker(iou_threshold=0.3, max_age=2)
        d = _Det((0.1, 0.1, 0.4, 0.4))
        tracker.update([d])
        tid = d.track_id

        # Send empty frames to age out the track
        tracker.update([])  # time_since_update = 1
        tracker.update([])  # time_since_update = 2  (== max_age, not yet pruned)
        tracker.update([])  # time_since_update = 3  (> max_age, pruned)

        assert tid not in tracker._tracks

    def test_matched_track_resets_time_since_update(self):
        tracker = SimpleIOUTracker(iou_threshold=0.3, max_age=2)
        d = _Det((0.1, 0.1, 0.4, 0.4))
        tracker.update([d])
        tid = d.track_id

        # Age by one frame
        tracker.update([])
        assert tracker._tracks[tid].time_since_update == 1

        # Match again
        d2 = _Det((0.1, 0.1, 0.4, 0.4))
        tracker.update([d2])
        assert tracker._tracks[tid].time_since_update == 0

    def test_track_hits_increments_on_match(self):
        tracker = SimpleIOUTracker(iou_threshold=0.3, max_age=5)
        d = _Det((0.1, 0.1, 0.4, 0.4))
        tracker.update([d])
        tid = d.track_id
        assert tracker._tracks[tid].hits == 1

        tracker.update([_Det((0.1, 0.1, 0.4, 0.4))])
        assert tracker._tracks[tid].hits == 2

    def test_track_age_increments_every_frame(self):
        tracker = SimpleIOUTracker(iou_threshold=0.3, max_age=5)
        d = _Det((0.1, 0.1, 0.4, 0.4))
        tracker.update([d])
        tid = d.track_id
        assert tracker._tracks[tid].age == 1

        tracker.update([_Det((0.1, 0.1, 0.4, 0.4))])
        assert tracker._tracks[tid].age == 2

        tracker.update([])  # no match
        assert tracker._tracks[tid].age == 3


# ---------------------------------------------------------------------------
# reset()
# ---------------------------------------------------------------------------

class TestReset:
    def test_reset_clears_tracks_and_restarts_id_counter(self):
        tracker = SimpleIOUTracker()
        tracker.update([_Det((0.0, 0.0, 0.3, 0.3))])
        tracker.reset()

        assert tracker._tracks == {}
        assert tracker._next_id == 1

        d = _Det((0.0, 0.0, 0.3, 0.3))
        tracker.update([d])
        assert d.track_id == 1


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

class TestConfiguration:
    def test_default_parameters(self):
        tracker = SimpleIOUTracker()
        assert tracker.iou_threshold == 0.3
        assert tracker.max_age == 5
        assert tracker.min_hits == 1

    def test_custom_iou_threshold_respected(self):
        tracker = SimpleIOUTracker(iou_threshold=0.9)
        d1 = _Det((0.0, 0.0, 0.5, 0.5))
        tracker.update([d1])
        first_id = d1.track_id

        # Partial overlap — IoU well below 0.9 → new track
        d2 = _Det((0.4, 0.4, 0.9, 0.9))
        tracker.update([d2])
        assert d2.track_id != first_id

    def test_custom_max_age_respected(self):
        tracker = SimpleIOUTracker(max_age=1)
        d = _Det((0.1, 0.1, 0.4, 0.4))
        tracker.update([d])
        tid = d.track_id

        tracker.update([])  # time_since_update = 1  (== max_age, still alive)
        assert tid in tracker._tracks

        tracker.update([])  # time_since_update = 2  (> max_age, pruned)
        assert tid not in tracker._tracks
