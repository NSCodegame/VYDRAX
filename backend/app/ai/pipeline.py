"""VYDRAX AI Video Pipeline — orchestrates all detectors for a video file.

Importable without triggering model weight loading; detectors are
initialised lazily on the first call to ``process()``.
"""
from __future__ import annotations

import logging
import random
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import List, Optional

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Result type
# ---------------------------------------------------------------------------

@dataclass
class PipelineResult:
    """Summary of a single VideoPipeline.process() run."""

    total_frames_sampled: int = 0
    detections_count: int = 0
    incidents_created: int = 0
    demo_mode: bool = False
    errors: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "total_frames_sampled": self.total_frames_sampled,
            "detections_count": self.detections_count,
            "incidents_created": self.incidents_created,
            "demo_mode": self.demo_mode,
            "errors": self.errors,
        }


# ---------------------------------------------------------------------------
# Pipeline
# ---------------------------------------------------------------------------

class VideoPipeline:
    """Orchestrate frame-by-frame AI analysis of a video file.

    Instantiate once per video processing job.  Detectors are loaded lazily
    on the first call to :meth:`process` so that importing this module never
    triggers weight loading.

    Parameters
    ----------
    confidence_threshold : float
        Minimum detector confidence forwarded to ThreatClassifier.
    frame_sample_rate : int
        Process every N-th frame (default every 5th).
    demo_mode : bool
        When True all sub-detectors run in demo/simulated mode.  Also
        automatically activated when OpenCV is unavailable or the video
        file cannot be opened.
    """

    def __init__(
        self,
        confidence_threshold: float = 0.65,
        frame_sample_rate: int = 5,
        demo_mode: bool = True,
    ) -> None:
        self.confidence_threshold = confidence_threshold
        self.frame_sample_rate = frame_sample_rate
        self.demo_mode = demo_mode
        self._detectors_ready = False

    # ------------------------------------------------------------------
    # Lazy initialisation
    # ------------------------------------------------------------------

    def _init_detectors(self) -> None:
        """Instantiate and initialise every detector/analyser in demo mode."""
        from app.ai.detection.yolo_detector import YOLODetector
        from app.ai.detection.pose_estimator import PoseEstimator
        from app.ai.detection.fire_smoke_detector import FireSmokeDetector
        from app.ai.detection.abandoned_object_detector import AbandonedObjectDetector
        from app.ai.activity.fall_analyser import FallAnalyser
        from app.ai.activity.fight_analyser import FightAnalyser
        from app.ai.activity.loitering_analyser import LoiteringAnalyser
        from app.ai.activity.crowd_analyser import CrowdAnalyser
        from app.ai.tracking.object_tracker import SimpleIOUTracker
        from app.ai.threat_engine.threat_classifier import ThreatClassifier

        self.yolo = YOLODetector(demo_mode=self.demo_mode)
        self.pose = PoseEstimator(demo_mode=self.demo_mode)
        self.fire_smoke = FireSmokeDetector(demo_mode=self.demo_mode)
        self.abandoned = AbandonedObjectDetector(demo_mode=self.demo_mode)
        self.fall_analyser = FallAnalyser(demo_mode=self.demo_mode)
        self.fight_analyser = FightAnalyser(demo_mode=self.demo_mode)
        self.loitering_analyser = LoiteringAnalyser(demo_mode=self.demo_mode)
        self.crowd_analyser = CrowdAnalyser(demo_mode=self.demo_mode)
        self.tracker = SimpleIOUTracker()
        self.classifier = ThreatClassifier(
            confidence_threshold=self.confidence_threshold
        )

        for detector in (
            self.yolo,
            self.pose,
            self.fire_smoke,
            self.abandoned,
            self.fall_analyser,
            self.fight_analyser,
            self.loitering_analyser,
            self.crowd_analyser,
        ):
            detector.initialize()

        self._detectors_ready = True
        logger.info(
            "VideoPipeline detectors initialised (demo_mode=%s).", self.demo_mode
        )

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def process(
        self,
        video_path: str,
        camera_id: str,
        video_id: str,
        location_id: Optional[str] = None,
        db=None,
        progress_callback=None,
    ) -> PipelineResult:
        """Process a video file and persist results to the database.

        Parameters
        ----------
        video_path : str
            Absolute filesystem path to the video.
        camera_id : str
            UUID of the camera this video belongs to.
        video_id : str
            UUID of the ``Video`` record (used only for linking detections).
        location_id : str, optional
            UUID of the camera's location; forwarded to ThreatClassifier.
        db : AsyncSession, optional
            If provided, Detection and Incident records are flushed to it.
        progress_callback : coroutine(float) → None, optional
            Called with percentage progress (0–99) after each sampled frame.

        Returns
        -------
        PipelineResult
        """
        if not self._detectors_ready:
            self._init_detectors()

        result = PipelineResult(demo_mode=self.demo_mode)

        # ----------------------------------------------------------------
        # Try to open the video file with OpenCV
        # ----------------------------------------------------------------
        cv2_available = False
        cap = None
        try:
            import cv2  # type: ignore[import-untyped]

            cv2_available = True
            cap = cv2.VideoCapture(video_path)
            if not cap.isOpened():
                logger.warning(
                    "Cannot open video '%s' — falling back to demo results.",
                    video_path,
                )
                cap = None
        except ImportError:
            logger.warning("OpenCV not available — falling back to demo results.")

        # ----------------------------------------------------------------
        # Demo fallback when no real video can be read
        # ----------------------------------------------------------------
        if not cv2_available or cap is None:
            return await self._run_demo(
                camera_id, location_id, db, result
            )

        # ----------------------------------------------------------------
        # Real video processing
        # ----------------------------------------------------------------
        try:
            import cv2  # type: ignore[import-untyped]  # already imported above

            total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 1
            all_detections: list = []
            all_classification_results: list = []
            frame_idx = 0
            sampled = 0

            while True:
                ret, frame = cap.read()
                if not ret:
                    break
                frame_idx += 1
                if frame_idx % self.frame_sample_rate != 0:
                    continue

                sampled += 1
                frame_dets = []

                # Primary detectors
                frame_dets.extend(self.yolo.detect(frame))
                frame_dets.extend(self.pose.detect(frame))
                frame_dets.extend(self.fire_smoke.detect(frame))
                frame_dets.extend(self.abandoned.detect(frame))

                # Tracking — assign persistent track IDs to persons
                person_dets = [d for d in frame_dets if d.type == "person"]
                self.tracker.update(person_dets)

                # Activity analysers consume the tracked person/pose detections
                pose_dets = [d for d in frame_dets if d.type == "pose"]
                frame_dets.extend(
                    self.fall_analyser.analyse_pose_detections(pose_dets)
                )
                frame_dets.extend(
                    self.fight_analyser.analyse_person_detections(person_dets)
                )
                frame_dets.extend(
                    self.loitering_analyser.analyse_person_detections(person_dets)
                )
                frame_dets.extend(
                    self.crowd_analyser.analyse_person_count(len(person_dets))
                )

                all_detections.extend(frame_dets)

                classification_results = self.classifier.classify(
                    frame_dets, camera_id, location_id
                )
                all_classification_results.extend(classification_results)

                if progress_callback:
                    progress = min(frame_idx / total_frames * 100, 99.0)
                    await progress_callback(progress)

            result.total_frames_sampled = sampled
            result.detections_count = len(all_detections)

        except Exception as exc:
            logger.exception("Error during video processing for '%s'", video_path)
            result.errors.append(str(exc))
        finally:
            if cap is not None:
                cap.release()

        # ----------------------------------------------------------------
        # Persist to database
        # ----------------------------------------------------------------
        if db is not None:
            try:
                incidents_created = await self._persist(
                    all_detections,
                    all_classification_results,
                    camera_id,
                    db,
                )
                result.incidents_created = incidents_created
            except Exception as exc:
                logger.exception("Error persisting pipeline results for video '%s'", video_id)
                result.errors.append(f"DB persist error: {exc}")
        else:
            result.incidents_created = len(all_classification_results)

        return result

    # ------------------------------------------------------------------
    # Demo / fallback path
    # ------------------------------------------------------------------

    async def _run_demo(
        self,
        camera_id: str,
        location_id: Optional[str],
        db,
        result: PipelineResult,
    ) -> PipelineResult:
        """Generate 5–10 simulated detection events and optional DB records."""
        from app.ai.base import Detection as Det, DetectionType

        result.demo_mode = True
        result.total_frames_sampled = 10

        # Simulated event pool
        event_pool = [
            Det(
                type=DetectionType.PERSON.value,
                confidence=round(random.uniform(0.75, 0.95), 3),
                bbox=(
                    round(random.uniform(0.1, 0.4), 3),
                    round(random.uniform(0.1, 0.4), 3),
                    round(random.uniform(0.5, 0.8), 3),
                    round(random.uniform(0.5, 0.9), 3),
                ),
                metadata={"note": "Simulated person detection"},
                is_simulated=True,
            ),
            Det(
                type=DetectionType.FALL.value,
                confidence=round(random.uniform(0.70, 0.90), 3),
                bbox=(0.3, 0.6, 0.6, 0.95),
                metadata={
                    "detection_type": "FALL_DETECTED",
                    "note": "Possible fall detected — verification required",
                },
                is_simulated=True,
            ),
            Det(
                type=DetectionType.FIGHT.value,
                confidence=round(random.uniform(0.65, 0.85), 3),
                bbox=(0.15, 0.15, 0.75, 0.85),
                metadata={
                    "detection_type": "FIGHT_DETECTED",
                    "note": "Possible physical altercation — verification required",
                },
                is_simulated=True,
            ),
            Det(
                type=DetectionType.FIRE.value,
                confidence=round(random.uniform(0.60, 0.88), 3),
                bbox=(0.4, 0.0, 0.8, 0.5),
                metadata={"note": "preliminary — requires confirmation"},
                is_simulated=True,
            ),
            Det(
                type=DetectionType.SMOKE.value,
                confidence=round(random.uniform(0.55, 0.80), 3),
                bbox=(0.3, 0.0, 0.9, 0.4),
                metadata={"note": "preliminary — requires confirmation"},
                is_simulated=True,
            ),
            Det(
                type=DetectionType.LOITERING.value,
                confidence=round(random.uniform(0.60, 0.80), 3),
                bbox=(0.1, 0.1, 0.4, 0.5),
                metadata={
                    "detection_type": "LOITERING_DETECTED",
                    "zone_id": "demo_zone_1",
                    "zone_name": "Demo Restricted Zone",
                    "duration_seconds": round(random.uniform(35.0, 120.0), 1),
                    "note": "Prolonged presence detected — review required",
                },
                is_simulated=True,
            ),
            Det(
                type=DetectionType.ABANDONED_OBJECT.value,
                confidence=round(random.uniform(0.55, 0.75), 3),
                bbox=(0.5, 0.5, 0.7, 0.8),
                metadata={"note": "Unattended object — manual assessment required"},
                is_simulated=True,
            ),
            Det(
                type=DetectionType.CROWD_DENSITY.value,
                confidence=round(random.uniform(0.60, 0.85), 3),
                bbox=(0.0, 0.0, 1.0, 1.0),
                metadata={
                    "detection_type": "CROWD_DENSITY",
                    "person_count": random.randint(10, 30),
                    "note": "High crowd density detected",
                },
                is_simulated=True,
            ),
            Det(
                type=DetectionType.CROWD_MOVEMENT.value,
                confidence=round(random.uniform(0.60, 0.80), 3),
                bbox=(0.0, 0.0, 1.0, 1.0),
                metadata={
                    "detection_type": "CROWD_MOVEMENT",
                    "note": "Sudden crowd movement detected",
                },
                is_simulated=True,
            ),
            Det(
                type=DetectionType.ZONE_VIOLATION.value,
                confidence=round(random.uniform(0.65, 0.88), 3),
                bbox=(0.2, 0.2, 0.6, 0.7),
                metadata={"note": "Restricted zone intrusion detected"},
                is_simulated=True,
            ),
        ]

        # Pick 5–10 unique events
        count = random.randint(5, min(10, len(event_pool)))
        demo_dets = random.sample(event_pool, count)

        result.detections_count = len(demo_dets)

        classification_results = self.classifier.classify(
            demo_dets, camera_id, location_id
        )

        if db is not None:
            try:
                incidents_created = await self._persist(
                    demo_dets, classification_results, camera_id, db
                )
                result.incidents_created = incidents_created
            except Exception as exc:
                logger.exception("Error persisting demo pipeline results")
                result.errors.append(f"DB persist error: {exc}")
        else:
            result.incidents_created = len(classification_results)

        return result

    # ------------------------------------------------------------------
    # Database persistence
    # ------------------------------------------------------------------

    async def _persist(
        self,
        detections: list,
        classification_results: list,
        camera_id: str,
        db,
    ) -> int:
        """Write Detection rows and create Incident records.

        Incidents are written directly via SQLAlchemy to avoid circular
        service imports.  Returns the number of Incident rows created.
        """
        from app.models.detection import (
            Detection as DetModel,
            DetectionType as DBDetType,
        )
        from app.models.incident import (
            Incident,
            IncidentCategory,
            IncidentSeverity,
            VerificationStatus,
            generate_incident_id,
        )
        from app.services.audit_service import log_action

        # ---- Detection records (capped at 50 to avoid flooding) ----
        for det in detections[:50]:
            det_type_upper = det.type.upper()
            try:
                db_type = DBDetType[det_type_upper]
            except KeyError:
                db_type = DBDetType.OTHER

            det_record = DetModel(
                camera_id=camera_id,
                detection_type=db_type,
                model_name="vydrax-pipeline",
                model_version="1.0",
                confidence=det.confidence,
                bounding_box={
                    "x1": det.bbox[0],
                    "y1": det.bbox[1],
                    "x2": det.bbox[2],
                    "y2": det.bbox[3],
                },
                detection_metadata=det.metadata,
                timestamp=datetime.now(timezone.utc),
                is_demo=det.is_simulated,
            )
            db.add(det_record)

        # ---- Incident records from ThreatClassifier results ----
        incidents_created = 0
        for cls_result in classification_results:
            incident = Incident(
                id=generate_incident_id(),
                category=cls_result.category,
                severity=cls_result.severity,
                title=cls_result.title,
                description=cls_result.description,
                camera_id=cls_result.camera_id,
                location_id=cls_result.location_id,
                detection_confidence=cls_result.detection_confidence,
                detection_data=cls_result.detection_data,
                verification_status=VerificationStatus.PENDING,
                is_demo=cls_result.is_demo,
                created_at=datetime.now(timezone.utc),
                updated_at=datetime.now(timezone.utc),
            )
            db.add(incident)
            incidents_created += 1

        await db.flush()

        # Audit log for bulk pipeline incidents (best-effort)
        if incidents_created:
            try:
                await log_action(
                    db,
                    "PIPELINE_CREATE",
                    "incident",
                    user_id=None,
                    details={
                        "incidents_created": incidents_created,
                        "camera_id": camera_id,
                        "demo_mode": self.demo_mode,
                    },
                )
            except Exception:
                logger.warning("Could not write pipeline audit log.", exc_info=True)

        logger.info(
            "Pipeline persisted %d detection(s) and %d incident(s) for camera '%s'.",
            min(len(detections), 50),
            incidents_created,
            camera_id,
        )
        return incidents_created
