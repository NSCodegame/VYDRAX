"""
VYDRAX Video Service
Handles video upload validation, storage, status retrieval, analysis results,
and paginated listing.

Security notes:
  - Files are stored with UUID-generated names; user-supplied filenames are
    never used as filesystem paths (R13.3 path-traversal prevention).
  - MIME type validation checks both the Content-Type header and the file
    extension (R4.1).
  - File size is validated against MAX_UPLOAD_SIZE before writing to disk
    (R4.1).
"""

from __future__ import annotations

import logging
import os
import uuid
from typing import Optional

from fastapi import HTTPException, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.video import Video, VideoProcessingStatus
from app.schemas.video import (
    VideoAnalysisResult,
    VideoListResponse,
    VideoStatusResponse,
    VideoUploadResponse,
)

logger = logging.getLogger("vydrax.video_service")

# ---------------------------------------------------------------------------
# Allowed MIME types and their canonical extensions (R4.1)
# ---------------------------------------------------------------------------

ALLOWED_MIME_TYPES: frozenset[str] = frozenset(
    {
        "video/mp4",
        "video/avi",
        "video/x-msvideo",   # common AVI alias
        "video/webm",
        "video/quicktime",   # .mov (kept for tolerance)
    }
)

ALLOWED_EXTENSIONS: frozenset[str] = frozenset({".mp4", ".avi", ".webm", ".mov"})


# ---------------------------------------------------------------------------
# save_upload
# ---------------------------------------------------------------------------


async def save_upload(
    db: AsyncSession,
    file: UploadFile,
    *,
    camera_id: Optional[str] = None,
    upload_by: Optional[str] = None,
) -> VideoUploadResponse:
    """Validate, store, and register an uploaded video file.

    Validation steps:
    1. File extension must be in ALLOWED_EXTENSIONS.
    2. Content-Type header (if supplied) must be in ALLOWED_MIME_TYPES.
    3. File size must not exceed ``settings.MAX_UPLOAD_SIZE``.

    Storage:
    - The file is written to ``<UPLOAD_DIR>/videos/<uuid>.<ext>``.
    - The UUID is freshly generated for every upload; the original filename is
      only stored in the database ``original_filename`` column.

    Args:
        db: Active async database session.
        file: The ``UploadFile`` instance received from the route.
        camera_id: Optional foreign-key linking the video to a camera.
        upload_by: Optional user-ID of the uploader.

    Returns:
        :class:`VideoUploadResponse` with the new record's ID and initial status.

    Raises:
        :class:`HTTPException` 400 – unsupported file type.
        :class:`HTTPException` 413 – file exceeds the configured size limit.
        :class:`HTTPException` 500 – filesystem write failure.
    """
    original_name: str = file.filename or "upload"

    # -- 1. Extension check --------------------------------------------------
    _, ext = os.path.splitext(original_name)
    ext = ext.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Unsupported file type '{ext}'. "
                f"Allowed extensions: {', '.join(sorted(ALLOWED_EXTENSIONS))}"
            ),
        )

    # -- 2. Content-Type check (best-effort; header may be absent) -----------
    content_type: str = (file.content_type or "").split(";")[0].strip().lower()
    if content_type and content_type not in ALLOWED_MIME_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Unsupported MIME type '{content_type}'. "
                f"Allowed types: {', '.join(sorted(ALLOWED_MIME_TYPES))}"
            ),
        )

    # -- 3. Read & size check ------------------------------------------------
    content: bytes = await file.read()
    if len(content) > settings.MAX_UPLOAD_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=(
                f"File size {len(content):,} bytes exceeds the maximum "
                f"allowed upload size of {settings.MAX_UPLOAD_SIZE:,} bytes."
            ),
        )

    # -- 4. Build UUID-based filename & ensure uploads directory exists ------
    unique_name = f"{uuid.uuid4().hex}{ext}"
    upload_dir = os.path.join(settings.UPLOAD_DIR, "videos")
    try:
        os.makedirs(upload_dir, exist_ok=True)
    except OSError as exc:
        logger.error("Failed to create upload directory %s: %s", upload_dir, exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Upload directory could not be created.",
        ) from exc

    file_path = os.path.join(upload_dir, unique_name)

    # Sanity-check: resolved path must stay inside the uploads directory
    resolved_upload_dir = os.path.realpath(upload_dir)
    resolved_file_path = os.path.realpath(file_path)
    if not resolved_file_path.startswith(resolved_upload_dir + os.sep):
        # This should never trigger given the UUID construction above, but
        # acts as a belt-and-braces guard against future regressions.
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid file path.",
        )

    # -- 5. Write to disk ----------------------------------------------------
    try:
        with open(file_path, "wb") as fh:
            fh.write(content)
    except OSError as exc:
        logger.error("Failed to write uploaded file to %s: %s", file_path, exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not persist the uploaded file.",
        ) from exc

    # -- 6. Persist Video record ---------------------------------------------
    video = Video(
        filename=unique_name,
        original_filename=original_name,
        file_path=file_path,
        file_size=len(content),
        format=ext.lstrip("."),
        camera_id=camera_id,
        upload_by=upload_by,
        processing_status=VideoProcessingStatus.PENDING,
        processing_progress=0.0,
        is_demo=settings.DEMO_MODE,
    )
    db.add(video)
    await db.flush()   # populate video.id before returning
    await db.commit()
    await db.refresh(video)

    logger.info(
        "Video uploaded: id=%s original=%s size=%d bytes camera=%s",
        video.id,
        original_name,
        video.file_size,
        camera_id,
    )

    return VideoUploadResponse(
        id=video.id,
        filename=video.filename,
        file_size=video.file_size,
        status=video.processing_status,
        message="Video uploaded successfully",
    )


# ---------------------------------------------------------------------------
# get_video_status
# ---------------------------------------------------------------------------


async def get_video_status(
    db: AsyncSession,
    video_id: str,
) -> VideoStatusResponse:
    """Return current processing status and progress for a video.

    Args:
        db: Active async database session.
        video_id: UUID string of the target video.

    Returns:
        :class:`VideoStatusResponse` with status, progress, and metadata.

    Raises:
        :class:`HTTPException` 404 – video not found.
    """
    video = await _get_video_or_404(db, video_id)
    return VideoStatusResponse(
        id=video.id,
        filename=video.filename,
        status=video.processing_status,
        progress=int(video.processing_progress),
        camera_id=video.camera_id,
        error_message=_extract_error_message(video),
        created_at=video.created_at,
        updated_at=video.updated_at,
    )


# ---------------------------------------------------------------------------
# get_analysis_results
# ---------------------------------------------------------------------------


async def get_analysis_results(
    db: AsyncSession,
    video_id: str,
) -> VideoAnalysisResult:
    """Return AI analysis results for a completed video.

    When the video has not yet completed processing the function still returns
    a result object (with zero counts) so the caller can determine state from
    ``VideoAnalysisResult`` without special-casing HTTP status codes.

    Args:
        db: Active async database session.
        video_id: UUID string of the target video.

    Returns:
        :class:`VideoAnalysisResult` populated from stored analysis data.

    Raises:
        :class:`HTTPException` 404 – video not found.
    """
    video = await _get_video_or_404(db, video_id)

    analysis: dict = video.analysis_results or {}

    detections_count: int = analysis.get("detections_count", 0)
    incidents_created: int = analysis.get("incidents_created", 0)
    processing_time: float = float(analysis.get("processing_time_seconds", 0.0))
    is_simulated: bool = bool(analysis.get("is_simulated", video.is_demo))
    summary: str = analysis.get(
        "summary",
        _default_summary(video.processing_status, detections_count),
    )

    return VideoAnalysisResult(
        video_id=video_id,
        detections_count=detections_count,
        incidents_created=incidents_created,
        processing_time_seconds=processing_time,
        is_simulated=is_simulated,
        summary=summary,
        analysis_data=analysis if analysis else None,
    )


# ---------------------------------------------------------------------------
# list_videos
# ---------------------------------------------------------------------------


async def list_videos(
    db: AsyncSession,
    *,
    page: int = 1,
    page_size: int = 20,
    camera_id: Optional[str] = None,
    status_filter: Optional[VideoProcessingStatus] = None,
) -> VideoListResponse:
    """Return a paginated list of videos with optional filters.

    Args:
        db: Active async database session.
        page: 1-based page number.
        page_size: Maximum records per page (capped at 100).
        camera_id: When set, only videos linked to this camera are returned.
        status_filter: When set, only videos with this processing status are
            returned.

    Returns:
        :class:`VideoListResponse` with the requested page of records and
        total count.
    """
    page = max(1, page)
    page_size = max(1, min(page_size, 100))

    base_query = select(Video)
    count_query = select(func.count()).select_from(Video)

    if camera_id is not None:
        base_query = base_query.where(Video.camera_id == camera_id)
        count_query = count_query.where(Video.camera_id == camera_id)

    if status_filter is not None:
        base_query = base_query.where(Video.processing_status == status_filter)
        count_query = count_query.where(Video.processing_status == status_filter)

    total: int = (await db.execute(count_query)).scalar_one()

    rows = (
        await db.execute(
            base_query.order_by(Video.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()

    video_responses = [
        VideoStatusResponse(
            id=v.id,
            filename=v.filename,
            status=v.processing_status,
            progress=int(v.processing_progress),
            camera_id=v.camera_id,
            error_message=_extract_error_message(v),
            created_at=v.created_at,
            updated_at=v.updated_at,
        )
        for v in rows
    ]

    return VideoListResponse(
        videos=video_responses,
        total=total,
        page=page,
        page_size=page_size,
    )


# ---------------------------------------------------------------------------
# Private helpers
# ---------------------------------------------------------------------------


async def _get_video_or_404(db: AsyncSession, video_id: str) -> Video:
    """Fetch a Video by ID or raise HTTP 404."""
    result = await db.execute(select(Video).where(Video.id == video_id))
    video = result.scalar_one_or_none()
    if video is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Video '{video_id}' not found.",
        )
    return video


def _extract_error_message(video: Video) -> Optional[str]:
    """Pull an error message out of analysis_results, if present."""
    if video.processing_status != VideoProcessingStatus.FAILED:
        return None
    analysis = video.analysis_results or {}
    return analysis.get("error_message") or "Analysis failed."


def _default_summary(processing_status: VideoProcessingStatus, detections_count: int) -> str:
    """Produce a human-readable summary when none is stored."""
    if processing_status == VideoProcessingStatus.PENDING:
        return "Video is queued and awaiting analysis."
    if processing_status == VideoProcessingStatus.PROCESSING:
        return "Video analysis is in progress."
    if processing_status == VideoProcessingStatus.FAILED:
        return "Video analysis failed."
    # COMPLETED
    if detections_count == 0:
        return "Analysis complete. No threats or anomalies detected."
    return f"Analysis complete. {detections_count} detection(s) found."
