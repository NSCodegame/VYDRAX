"""VYDRAX Video Worker — APScheduler background job for processing pending videos.

The scheduler is NOT auto-started on import.  ``main.py`` calls
``start_scheduler()`` inside the lifespan context.  ``get_scheduler()``
returns a pre-configured ``AsyncIOScheduler`` instance for callers that
prefer the object-oriented approach.

Job cadence: every 30 seconds.
"""
from __future__ import annotations

import asyncio
import logging
import os
from typing import Optional

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Module-level scheduler singleton
# ---------------------------------------------------------------------------
_scheduler: Optional[AsyncIOScheduler] = None

# Guard against overlapping runs (e.g. slow pipeline + fast interval)
_job_running: bool = False


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def get_scheduler() -> AsyncIOScheduler:
    """Return a configured ``AsyncIOScheduler`` with the video-processing job
    registered.  The scheduler is *not* started — the caller decides when to
    call ``scheduler.start()``.

    Repeated calls return the same singleton instance.
    """
    global _scheduler
    if _scheduler is None:
        _scheduler = AsyncIOScheduler()
        _scheduler.add_job(
            process_pending_videos,
            trigger=IntervalTrigger(seconds=30),
            id="process_pending_videos",
            replace_existing=True,
            max_instances=1,
            coalesce=True,
        )
    return _scheduler


def start_scheduler() -> None:
    """Start the APScheduler instance (called by ``main.py`` lifespan)."""
    scheduler = get_scheduler()
    if not scheduler.running:
        scheduler.start()
        logger.info("Video worker scheduler started — interval 30 s.")


def stop_scheduler() -> None:
    """Shut down the scheduler gracefully (called on app shutdown)."""
    global _scheduler
    if _scheduler is not None and _scheduler.running:
        _scheduler.shutdown(wait=False)
        logger.info("Video worker scheduler stopped.")
    _scheduler = None


# ---------------------------------------------------------------------------
# Job implementation
# ---------------------------------------------------------------------------

async def process_pending_videos() -> None:
    """APScheduler job: query all PENDING videos and run the AI pipeline on each.

    Videos are processed sequentially.  A failure on one video is isolated —
    it sets that video to FAILED but processing continues for the remaining
    pending videos.
    """
    global _job_running
    if _job_running:
        logger.debug("process_pending_videos: previous run still active, skipping.")
        return

    _job_running = True
    try:
        await _run_pending_videos()
    except Exception:
        logger.exception("Unexpected error in process_pending_videos job.")
    finally:
        _job_running = False


async def _run_pending_videos() -> None:
    """Inner implementation — separated for clarity and testability."""
    from sqlalchemy import select

    from app.database.session import AsyncSessionLocal
    from app.models.video import Video, VideoProcessingStatus
    from app.core.config import settings

    async with AsyncSessionLocal() as db:
        rows = await db.execute(
            select(Video)
            .where(Video.processing_status == VideoProcessingStatus.PENDING)
            .order_by(Video.created_at.asc())
        )
        pending_videos = rows.scalars().all()

    if not pending_videos:
        return

    logger.info("Video worker: found %d pending video(s).", len(pending_videos))

    for video in pending_videos:
        await _process_one_video(video.id)


async def _process_one_video(video_id: str) -> None:
    """Process a single video by ID with full error isolation."""
    from sqlalchemy import select

    from app.database.session import AsyncSessionLocal
    from app.models.video import Video, VideoProcessingStatus
    from app.ai.pipeline import VideoPipeline
    from app.core.config import settings

    async with AsyncSessionLocal() as db:
        # Re-fetch inside a fresh session to get a clean, session-bound object
        result_row = await db.execute(select(Video).where(Video.id == video_id))
        video: Optional[Video] = result_row.scalar_one_or_none()

        if video is None:
            logger.warning("Video %s not found — skipping.", video_id)
            return

        # Another worker run may have already claimed this video
        if video.processing_status != VideoProcessingStatus.PENDING:
            logger.debug(
                "Video %s is no longer PENDING (status=%s) — skipping.",
                video_id,
                video.processing_status,
            )
            return

        # --- Check the file exists before marking PROCESSING ----------------
        if not os.path.exists(video.file_path):
            logger.warning(
                "Video file not found on disk: %s — marking FAILED.", video.file_path
            )
            video.processing_status = VideoProcessingStatus.FAILED
            video.analysis_results = {
                "error": f"File not found: {video.file_path}"
            }
            await db.commit()
            return

        # --- Mark PROCESSING -------------------------------------------------
        video.processing_status = VideoProcessingStatus.PROCESSING
        video.processing_progress = 0.0
        await db.commit()
        logger.info("Video worker: processing video %s (%s).", video.id, video.filename)

        # --- Build pipeline --------------------------------------------------
        pipeline = VideoPipeline(
            confidence_threshold=settings.DETECTION_CONFIDENCE_THRESHOLD,
            frame_sample_rate=settings.FRAME_SAMPLE_RATE,
            demo_mode=settings.DEMO_MODE,
        )

        # --- Progress callback (async) ---------------------------------------
        async def progress_callback(pct: float) -> None:
            # Use a separate short-lived session to avoid holding the outer
            # session open across multiple awaits during a potentially long run
            async with AsyncSessionLocal() as progress_db:
                prog_row = await progress_db.execute(
                    select(Video).where(Video.id == video_id)
                )
                v = prog_row.scalar_one_or_none()
                if v is not None:
                    v.processing_progress = round(pct, 1)
                    await progress_db.commit()

        # --- Run pipeline ----------------------------------------------------
        try:
            pipeline_result = await pipeline.process(
                video_path=video.file_path,
                camera_id=video.camera_id or "unknown",
                video_id=video.id,
                db=db,
                progress_callback=progress_callback,
            )

            # Success --------------------------------------------------------
            video.processing_status = VideoProcessingStatus.COMPLETED
            video.processing_progress = 100.0
            video.analysis_results = pipeline_result.to_dict()
            await db.commit()

            logger.info(
                "Video worker: completed video %s — detections=%d incidents=%d.",
                video.id,
                pipeline_result.detections_count,
                pipeline_result.incidents_created,
            )

            # --- WebSocket notification on completion -----------------------
            await _dispatch_completion_notification(video, pipeline_result)

        except Exception as exc:
            logger.error(
                "Video worker: pipeline failed for video %s: %s",
                video_id,
                exc,
                exc_info=True,
            )
            # Re-fetch in case the session is in a dirty/rolled-back state
            try:
                await db.rollback()
                fail_row = await db.execute(select(Video).where(Video.id == video_id))
                fail_video = fail_row.scalar_one_or_none()
                if fail_video is not None:
                    fail_video.processing_status = VideoProcessingStatus.FAILED
                    fail_video.processing_progress = 0.0
                    fail_video.analysis_results = {"error": str(exc)}
                    await db.commit()
            except Exception as db_exc:
                logger.error(
                    "Video worker: could not persist FAILED status for video %s: %s",
                    video_id,
                    db_exc,
                )


async def _dispatch_completion_notification(video, pipeline_result) -> None:
    """Send a WebSocket broadcast when a video finishes processing."""
    try:
        from app.api.routes.websocket import manager

        await manager.broadcast_event(
            "video_analysis_complete",
            {
                "video_id": video.id,
                "filename": video.filename,
                "camera_id": video.camera_id,
                "status": "COMPLETED",
                "progress": 100.0,
                "analysis_summary": pipeline_result.to_dict(),
            },
        )
        logger.debug("WebSocket notification dispatched for video %s.", video.id)
    except Exception as exc:
        # Non-fatal — log and continue
        logger.warning(
            "Could not dispatch WebSocket notification for video %s: %s",
            video.id,
            exc,
        )
