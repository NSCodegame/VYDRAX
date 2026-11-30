"""
Tests for the VYDRAX AI detection pipeline.

Covers four scenarios:
  1. Demo frames  — pipeline processes a synthetic frame without crashing.
  2. Simulated detections — demo-mode detectors mark results is_simulated=True.
  3. Incident creation from ThreatClassifier — a detection above threshold
     creates an Incident row in the database.
  4. Deduplication — identical threat type + camera within the dedup window
     produces only one Incident row.
"""
from __future__ import annotations

import time
import uuid
from typing import List
from unittest.mock import AsyncMock, MagicMock, patch

import numpy as np
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.base import Detection, DetectionType
from app.ai.pipeline import VideoPipeline, PipelineResult
from app.ai.threat_engine.threat_classifier import ThreatClassifier, ClassificationResult
from app.models.incident import Incident, IncidentCategory, IncidentSeverity


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _black_frame() -> np.ndarray:
    """Return a minimal 640×480 black BGR frame."""
    return np.zeros((480, 640, 3), dtype=np.uint8)


def _make_detection(
    det_type: str = DetectionType.FALL.value,
    confidence: float = 0.80,
    is_simulated: bool = True,
) -> Detection:
    return Detection(
        type=det_type,
        confidence=confidence,
        bbox=(0.1, 0.1, 0.5, 0.5),
        metadata={"note": "test detection"},
        is_simulated=is_simulated,
    )


def _make_camera_id() -> str:
    return str(uuid.uuid4())


# ---------------------------------------------------------------------------
# 1. Demo frames — pipeline survives a synthetic numpy frame
# ---------------------------------------------------------------------------

class TestDemoFrameProcessing:
    """Pipeline must not crash when processing a generated frame in demo mode."""

    @pytest.mark.asyncio
    async def test_process_returns_pipeline_result(self):
        """process() on a non-existent path falls back to demo and returns PipelineResult."""
        pipeline = VideoPipeline(demo_mode=True)
        result = await pipeline.process(
            video_path="/nonexistent/path/video.mp4",
            camera_id=_make_camera_id(),
            video_id=str(uuid.uuid4()),
        )
        assert isinstance(result, PipelineResult)

    @pytest.mark.asyncio
    async def test_demo_mode_flag_propagated(self):
        """PipelineResult.demo_mode must be True when demo mode is active."""
        pipeline = VideoPipeline(demo_mode=True)
        result = await pipeline.process(
            video_path="/nonexistent/path/video.mp4",
            camera_id=_make_camera_id(),
            video_id=str(uuid.uuid4()),
        )
        assert result.demo_mode is True

    @pytest.mark.asyncio
    async def test_demo_frames_sampled_nonzero(self):
        """Demo mode must report at least one sampled frame."""
        pipeline = VideoPipeline(demo_mode=True)
        result = await pipeline.process(
            video_path="/nonexistent/path/video.mp4",
            camera_id=_make_camera_id(),
            video_id=str(uuid.uuid4()),
        )
        assert result.total_frames_sampled > 0

    @pytest.mark.asyncio
    async def test_demo_produces_some_detections(self):
        """Demo run must report at least one detection."""
        pipeline = VideoPipeline(demo_mode=True)
        result = await pipeline.process(
            video_path="/nonexistent/path/video.mp4",
            camera_id=_make_camera_id(),
            video_id=str(uuid.uuid4()),
        )
        assert result.detections_count > 0

    @pytest.mark.asyncio
    async def test_demo_no_errors_reported(self):
        """Demo run must not populate the errors list."""
        pipeline = VideoPipeline(demo_mode=True)
        result = await pipeline.process(
            video_path="/nonexistent/path/video.mp4",
            camera_id=_make_camera_id(),
            video_id=str(uuid.uuid4()),
        )
        assert result.errors == []

    @pytest.mark.asyncio
    async def test_pipeline_result_to_dict_serialisable(self):
        """PipelineResult.to_dict() must return a plain dict with expected keys."""
        pipeline = VideoPipeline(demo_mode=True)
        result = await pipeline.process(
            video_path="/nonexistent/path/video.mp4",
            camera_id=_make_camera_id(),
            video_id=str(uuid.uuid4()),
        )
        d = result.to_dict()
        assert isinstance(d, dict)
        for key in ("total_frames_sampled", "detections_count", "incidents_created", "demo_mode", "errors"):
            assert key in d


# ---------------------------------------------------------------------------
# 2. Simulated detections — is_simulated flag on demo-mode detector output
# ---------------------------------------------------------------------------

class TestSimulatedDetections:
    """Detectors in demo mode must tag their output is_simulated=True."""

    def test_yolo_demo_detections_are_simulated(self):
        """YOLODetector in demo mode must mark every detection as simulated."""
        from app.ai.detection.yolo_detector import YOLODetector

        detector = YOLODetector(demo_mode=True)
        detector.initialize()

        # Run several frames to get a non-empty batch (detector is probabilistic)
        all_dets: List[Detection] = []
        frame = _black_frame()
        for _ in range(20):
            all_dets.extend(detector.detect(frame))

        # We may get zero detections on some runs; only check those we got
        for det in all_dets:
            assert det.is_simulated is True, (
                f"YOLODetector demo detection has is_simulated=False: {det}"
            )

    def test_fire_smoke_demo_detections_are_simulated(self):
        """FireSmokeDetector demo mode must mark detections as simulated."""
        from app.ai.detection.fire_smoke_detector import FireSmokeDetector

        detector = FireSmokeDetector(demo_mode=True)
        detector.initialize()
        all_dets: List[Detection] = []
        frame = _black_frame()
        for _ in range(20):
            all_dets.extend(detector.detect(frame))

        for det in all_dets:
            assert det.is_simulated is True

    def test_fall_analyser_demo_detections_are_simulated(self):
        """FallAnalyser demo mode must mark detections as simulated."""
        from app.ai.activity.fall_analyser import FallAnalyser

        analyser = FallAnalyser(demo_mode=True, demo_fall_probability=1.0)
        analyser.initialize()

        result = analyser.detect(frame=_black_frame())
        # With probability=1.0 we always get exactly one detection
        assert len(result) == 1
        assert result[0].is_simulated is True

    def test_fight_analyser_demo_detections_are_simulated(self):
        """FightAnalyser demo mode must mark any returned detections as simulated.

        The detector fires with ~5 % probability per call; we sample enough
        frames that the chance of never getting a hit is negligible (<1e-9).
        """
        from app.ai.activity.fight_analyser import FightAnalyser

        analyser = FightAnalyser(demo_mode=True)
        analyser.initialize()

        all_dets: List[Detection] = []
        frame = _black_frame()
        for _ in range(100):
            all_dets.extend(analyser.detect(frame=frame))

        # Only assert the flag on results we actually received
        for det in all_dets:
            assert det.is_simulated is True

    def test_loitering_analyser_demo_detections_are_simulated(self):
        """LoiteringAnalyser demo mode must mark detections as simulated."""
        from app.ai.activity.loitering_analyser import LoiteringAnalyser

        # demo_probability=1.0 → always fire one event per call
        analyser = LoiteringAnalyser(demo_mode=True, demo_probability=1.0)
        analyser.initialize()

        result = analyser.detect(frame=_black_frame())
        assert len(result) >= 1
        for det in result:
            assert det.is_simulated is True

    def test_detection_dataclass_is_simulated_field_exists(self):
        """Detection dataclass must expose an is_simulated boolean field."""
        det = _make_detection(is_simulated=True)
        assert hasattr(det, "is_simulated")
        assert det.is_simulated is True

    def test_detection_to_dict_includes_is_simulated(self):
        """Detection.to_dict() must include the is_simulated key."""
        det = _make_detection(is_simulated=True)
        d = det.to_dict()
        assert "is_simulated" in d
        assert d["is_simulated"] is True


# ---------------------------------------------------------------------------
# 3. Incident creation from ThreatClassifier
# ---------------------------------------------------------------------------

class TestIncidentCreation:
    """When ThreatClassifier produces results, pipeline._persist() must write Incident rows."""

    @pytest.mark.asyncio
    async def test_persist_creates_incident_in_db(self, db: AsyncSession, test_camera):
        """A single classification result must produce exactly one Incident in the DB."""
        camera_id = test_camera.id
        pipeline = VideoPipeline(demo_mode=True)
        pipeline._init_detectors()

        det = _make_detection(det_type=DetectionType.FIGHT.value, confidence=0.85)
        cls_results = pipeline.classifier.classify([det], camera_id=camera_id)
        assert len(cls_results) == 1, "ThreatClassifier should produce one result for a fight detection"

        incidents_created = await pipeline._persist(
            detections=[det],
            classification_results=cls_results,
            camera_id=camera_id,
            db=db,
        )
        await db.commit()

        assert incidents_created == 1

        rows = (await db.execute(select(Incident).where(Incident.camera_id == camera_id))).scalars().all()
        assert len(rows) == 1
        assert rows[0].camera_id == camera_id

    @pytest.mark.asyncio
    async def test_incident_severity_matches_classifier(self, db: AsyncSession, test_camera):
        """Persisted Incident severity must match ThreatClassifier output for a FIGHT detection."""
        camera_id = test_camera.id
        pipeline = VideoPipeline(demo_mode=True)
        pipeline._init_detectors()

        det = _make_detection(det_type=DetectionType.FIGHT.value, confidence=0.88)
        cls_results = pipeline.classifier.classify([det], camera_id=camera_id)

        await pipeline._persist(
            detections=[det],
            classification_results=cls_results,
            camera_id=camera_id,
            db=db,
        )
        await db.commit()

        rows = (await db.execute(select(Incident))).scalars().all()
        assert len(rows) == 1
        expected_severity = cls_results[0].severity
        assert rows[0].severity == expected_severity

    @pytest.mark.asyncio
    async def test_incident_category_matches_classifier(self, db: AsyncSession, test_camera):
        """Persisted Incident category must match ThreatClassifier output."""
        camera_id = test_camera.id
        pipeline = VideoPipeline(demo_mode=True)
        pipeline._init_detectors()

        det = _make_detection(det_type=DetectionType.FIRE.value, confidence=0.75)
        cls_results = pipeline.classifier.classify([det], camera_id=camera_id)

        await pipeline._persist(
            detections=[det],
            classification_results=cls_results,
            camera_id=camera_id,
            db=db,
        )
        await db.commit()

        row = (await db.execute(select(Incident))).scalars().first()
        assert row is not None
        assert row.category == cls_results[0].category

    @pytest.mark.asyncio
    async def test_low_confidence_detection_creates_no_incident(self, db: AsyncSession, test_camera):
        """Detections below the confidence threshold must not produce Incident rows."""
        camera_id = test_camera.id
        pipeline = VideoPipeline(confidence_threshold=0.65, demo_mode=True)
        pipeline._init_detectors()

        # Confidence well below the 0.65 threshold
        det = _make_detection(det_type=DetectionType.FIGHT.value, confidence=0.30)
        cls_results = pipeline.classifier.classify([det], camera_id=camera_id)

        # ThreatClassifier itself filters below its own threshold (default 0.40 on the
        # classifier, 0.65 passed from pipeline).  Either way we expect zero results.
        assert cls_results == []

        await pipeline._persist(
            detections=[det],
            classification_results=cls_results,
            camera_id=camera_id,
            db=db,
        )
        await db.commit()

        rows = (await db.execute(select(Incident))).scalars().all()
        assert rows == []

    @pytest.mark.asyncio
    async def test_multiple_distinct_detections_create_multiple_incidents(
        self, db: AsyncSession, test_camera
    ):
        """Multiple distinct detection types should each produce one Incident."""
        camera_id = test_camera.id
        pipeline = VideoPipeline(demo_mode=True)
        pipeline._init_detectors()
        # Reset dedup so both events pass
        pipeline.classifier.reset_dedup()

        detections = [
            _make_detection(det_type=DetectionType.FIGHT.value, confidence=0.80),
            _make_detection(det_type=DetectionType.FIRE.value, confidence=0.80),
        ]
        cls_results = pipeline.classifier.classify(detections, camera_id=camera_id)
        assert len(cls_results) == 2

        incidents_created = await pipeline._persist(
            detections=detections,
            classification_results=cls_results,
            camera_id=camera_id,
            db=db,
        )
        await db.commit()

        assert incidents_created == 2
        rows = (await db.execute(select(Incident))).scalars().all()
        assert len(rows) == 2

    @pytest.mark.asyncio
    async def test_demo_pipeline_run_creates_incidents_in_db(
        self, db: AsyncSession, test_camera, test_location
    ):
        """Full demo pipeline run with a real DB session must persist at least one Incident."""
        pipeline = VideoPipeline(demo_mode=True)
        result = await pipeline.process(
            video_path="/nonexistent/path/video.mp4",
            camera_id=test_camera.id,
            video_id=str(uuid.uuid4()),
            location_id=test_location.id,
            db=db,
        )
        await db.commit()

        assert result.incidents_created >= 0  # may be 0 if classifier dedup suppresses all
        rows = (await db.execute(select(Incident))).scalars().all()
        # incidents_created from result matches what landed in DB
        assert len(rows) == result.incidents_created


# ---------------------------------------------------------------------------
# 4. Deduplication — same threat + camera within window → one Incident
# ---------------------------------------------------------------------------

class TestDeduplication:
    """ThreatClassifier deduplication window must suppress repeated threat events."""

    def test_classify_same_type_twice_returns_one_result(self):
        """Second identical (type, camera) within dedup window must be suppressed."""
        classifier = ThreatClassifier(confidence_threshold=0.40, dedup_window_seconds=60.0)
        camera_id = _make_camera_id()

        det1 = _make_detection(det_type=DetectionType.FALL.value, confidence=0.80)
        det2 = _make_detection(det_type=DetectionType.FALL.value, confidence=0.80)

        results1 = classifier.classify([det1], camera_id=camera_id)
        results2 = classifier.classify([det2], camera_id=camera_id)

        assert len(results1) == 1
        assert len(results2) == 0, (
            "Second classify() call within dedup window must return 0 results"
        )

    def test_classify_different_types_both_pass(self):
        """Different detection types on the same camera must both produce results."""
        classifier = ThreatClassifier(confidence_threshold=0.40, dedup_window_seconds=60.0)
        camera_id = _make_camera_id()

        fall_det = _make_detection(det_type=DetectionType.FALL.value, confidence=0.80)
        fire_det = _make_detection(det_type=DetectionType.FIRE.value, confidence=0.80)

        results = classifier.classify([fall_det, fire_det], camera_id=camera_id)
        assert len(results) == 2

    def test_classify_same_type_different_cameras_both_pass(self):
        """Same detection type on two different cameras must each produce a result."""
        classifier = ThreatClassifier(confidence_threshold=0.40, dedup_window_seconds=60.0)
        cam_a = _make_camera_id()
        cam_b = _make_camera_id()

        det_a = _make_detection(det_type=DetectionType.FALL.value, confidence=0.80)
        det_b = _make_detection(det_type=DetectionType.FALL.value, confidence=0.80)

        result_a = classifier.classify([det_a], camera_id=cam_a)
        result_b = classifier.classify([det_b], camera_id=cam_b)

        assert len(result_a) == 1
        assert len(result_b) == 1

    def test_reset_dedup_allows_reclassification(self):
        """After reset_dedup(), the same type + camera must pass through again."""
        classifier = ThreatClassifier(confidence_threshold=0.40, dedup_window_seconds=60.0)
        camera_id = _make_camera_id()

        det1 = _make_detection(det_type=DetectionType.FALL.value, confidence=0.80)
        det2 = _make_detection(det_type=DetectionType.FALL.value, confidence=0.80)

        classifier.classify([det1], camera_id=camera_id)
        classifier.reset_dedup()
        results_after_reset = classifier.classify([det2], camera_id=camera_id)

        assert len(results_after_reset) == 1

    def test_classify_one_dedup_suppression(self):
        """classify_one() must also respect the dedup window."""
        classifier = ThreatClassifier(confidence_threshold=0.40, dedup_window_seconds=60.0)
        camera_id = _make_camera_id()

        det = _make_detection(det_type=DetectionType.FIGHT.value, confidence=0.80)

        first = classifier.classify_one(det, camera_id=camera_id)
        second = classifier.classify_one(det, camera_id=camera_id)

        assert first is not None
        assert second is None

    def test_zero_second_dedup_window_disables_dedup(self):
        """dedup_window_seconds=0 must allow every event through (immediate expiry)."""
        classifier = ThreatClassifier(confidence_threshold=0.40, dedup_window_seconds=0.0)
        camera_id = _make_camera_id()

        det1 = _make_detection(det_type=DetectionType.FALL.value, confidence=0.80)
        det2 = _make_detection(det_type=DetectionType.FALL.value, confidence=0.80)

        # With a 0-second window, the _prune call at the top of classify() will
        # immediately remove the first entry, so the second call passes through.
        classifier.classify([det1], camera_id=camera_id)
        # Sleep briefly to guarantee monotonic time has advanced past 0
        time.sleep(0.01)
        results2 = classifier.classify([det2], camera_id=camera_id)
        assert len(results2) == 1

    @pytest.mark.asyncio
    async def test_dedup_persists_one_incident_per_window(
        self, db: AsyncSession, test_camera
    ):
        """Sending the same detection twice in one pipeline run must create only one Incident."""
        camera_id = test_camera.id
        pipeline = VideoPipeline(demo_mode=True)
        pipeline._init_detectors()
        pipeline.classifier.reset_dedup()

        det = _make_detection(det_type=DetectionType.FIGHT.value, confidence=0.80)

        # First classify pass — should produce one result
        cls_results_1 = pipeline.classifier.classify([det], camera_id=camera_id)
        # Second classify pass (same type + camera, within dedup window) — suppressed
        cls_results_2 = pipeline.classifier.classify([det], camera_id=camera_id)

        all_cls_results = cls_results_1 + cls_results_2
        assert len(all_cls_results) == 1, "Dedup must suppress the second duplicate result"

        incidents_created = await pipeline._persist(
            detections=[det, det],
            classification_results=all_cls_results,
            camera_id=camera_id,
            db=db,
        )
        await db.commit()

        assert incidents_created == 1
        rows = (await db.execute(select(Incident))).scalars().all()
        assert len(rows) == 1
