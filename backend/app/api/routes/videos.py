"""VYDRAX Video Upload & Analysis Routes.

Endpoints:
  POST   /api/videos/upload            — upload a video file (multipart)
  POST   /api/videos/{id}/analyse      — queue a video for AI analysis
  GET    /api/videos/{id}/status       — poll processing status
  GET    /api/videos                   — paginated list with optional filters
  DELETE /api/videos/{id}              — delete record and file from disk

RBAC (R4.1–R4.5):
  Upload / View / Analyse  — Surveillance Operator, Emergency Response Operator,
                             Security Administrator, Organisation Manager,
                             Read-only Analyst, Super Administrator
  Delete                   — Security Administrator, Organisation Manager,
                             Super Administrator
"""

import logging
import os
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user, get_db, require_role
from app.models.user import User
from app.models.video import Video, VideoProcessingStatus
from app.schemas.video import (
    VideoListResponse,
    VideoStatusResponse,
    VideoUploadResponse,
)
from app.services import video_service
from app.services.audit_service import extract_request_meta, log_action

router = APIRouter()
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Role sets (R1.4 role names as seeded)
# ---------------------------------------------------------------------------

_OPERATOR_ROLES = [
    "Super Administrator",
    "Security Administrator",
    "Surveillance Operator",
    "Emergency Response Operator",
    "Organisation Manager",
    "Read-only Analyst",
]

_ADMIN_ROLES = [
    "Super Administrator",
    "Security Administrator",
    "Organisation Manager",
]


# ---------------------------------------------------------------------------
# POST /api/videos/upload
# ---------------------------------------------------------------------------


@router.post(
    "/upload",
    response_model=VideoUploadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a video file for analysis (multipart)",
    dependencies=[Depends(require_role(*_OPERATOR_ROLES))],
)
async def upload_video(
    request: Request,
    file: UploadFile = File(..., description="Video file to upload (MP4, AVI, WebM, MOV)"),
    camera_id: Optional[str] = Query(None, description="Optional camera UUID to associate with this video"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> VideoUploadResponse:
    """Accept a multipart-uploaded video file, validate type/size, persist to disk,
    and create a Video DB record in PENDING status.

    Supported formats: MP4, AVI, WebM, MOV.
    Maximum file size is governed by ``settings.MAX_UPLOAD_SIZE``.

    Returns the new video's ID, stored filename, file size, and initial status.
    """
    result = await video_service.save_upload(
        db,
        file,
        camera_id=camera_id,
        upload_by=current_user.id,
    )

    meta = extract_request_meta(request)
    await log_action(
        db,
        "UPLOAD",
        "video",
        user_id=current_user.id,
        resource_id=result.id,
        details={
            "original_filename": file.filename,
            "file_size_bytes": result.file_size,
            "camera_id": camera_id,
        },
        **meta,
    )
    # save_upload already committed; commit the audit log entry.
    await db.commit()

    return result


# ---------------------------------------------------------------------------
# POST /api/videos/{video_id}/analyse
# ---------------------------------------------------------------------------


@router.post(
    "/{video_id}/analyse",
    summary="Queue a video for AI analysis",
    dependencies=[Depends(require_role(*_OPERATOR_ROLES))],
)
async def analyse_video(
    video_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Trigger AI analysis for the specified video.

    The video is (re-)queued by setting its status to PENDING only when it is
    currently PENDING or FAILED.  An already-PROCESSING video is not
    re-queued — the existing run continues.  A COMPLETED video can be
    re-analysed by using this endpoint (status transitions back to PENDING).

    Returns the updated video ID and status.
    """
    result = await db.execute(select(Video).where(Video.id == video_id))
    video = result.scalar_one_or_none()
    if video is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Video '{video_id}' not found.",
        )

    if video.processing_status == VideoProcessingStatus.PROCESSING:
        return {
            "message": "Analysis is already in progress for this video.",
            "video_id": video_id,
            "status": video.processing_status,
        }

    # (Re-)queue the video — covers PENDING, FAILED, and COMPLETED states.
    video.processing_status = VideoProcessingStatus.PENDING
    video.processing_progress = 0.0
    db.add(video)

    await log_action(
        db,
        "ANALYSE",
        "video",
        user_id=current_user.id,
        resource_id=video_id,
        details={"previous_status": video.processing_status},
    )
    await db.commit()

    logger.info("Video %s queued for analysis by user %s", video_id, current_user.id)
    return {
        "message": "Video queued for analysis.",
        "video_id": video_id,
        "status": VideoProcessingStatus.PENDING,
    }


# ---------------------------------------------------------------------------
# GET /api/videos/{video_id}/status
# ---------------------------------------------------------------------------


@router.get(
    "/{video_id}/status",
    response_model=VideoStatusResponse,
    summary="Get video processing status",
    dependencies=[Depends(require_role(*_OPERATOR_ROLES))],
)
async def get_video_status(
    video_id: str,
    db: AsyncSession = Depends(get_db),
) -> VideoStatusResponse:
    """Return the current processing status and progress for a video.

    Poll this endpoint while a video is being analysed to track progress.
    Returns 404 if the video does not exist.
    """
    return await video_service.get_video_status(db, video_id)


# ---------------------------------------------------------------------------
# GET /api/videos
# ---------------------------------------------------------------------------


@router.get(
    "",
    response_model=VideoListResponse,
    summary="List uploaded videos (paginated)",
    dependencies=[Depends(require_role(*_OPERATOR_ROLES))],
)
async def list_videos(
    page: int = Query(1, ge=1, description="Page number (1-indexed)"),
    page_size: int = Query(20, ge=1, le=100, description="Results per page (max 100)"),
    camera_id: Optional[str] = Query(None, description="Filter by camera UUID"),
    status_filter: Optional[VideoProcessingStatus] = Query(
        None,
        alias="status",
        description="Filter by processing status (PENDING/PROCESSING/COMPLETED/FAILED)",
    ),
    db: AsyncSession = Depends(get_db),
) -> VideoListResponse:
    """Return a paginated list of videos with optional filters.

    Supports filtering by associated camera and/or processing status.
    Results are ordered by upload time (newest first).
    """
    return await video_service.list_videos(
        db,
        page=page,
        page_size=page_size,
        camera_id=camera_id,
        status_filter=status_filter,
    )


# ---------------------------------------------------------------------------
# DELETE /api/videos/{video_id}
# ---------------------------------------------------------------------------


@router.delete(
    "/{video_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a video record and its file from disk (admin roles)",
    dependencies=[Depends(require_role(*_ADMIN_ROLES))],
)
async def delete_video(
    video_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Permanently delete a video's database record and its file from disk.

    If the file has already been removed from the filesystem the deletion
    proceeds without error (best-effort file removal).

    Restricted to Security Administrator, Organisation Manager, and
    Super Administrator.
    """
    result = await db.execute(select(Video).where(Video.id == video_id))
    video = result.scalar_one_or_none()
    if video is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Video '{video_id}' not found.",
        )

    # Remove the file from disk (best-effort).
    file_path: str = video.file_path
    try:
        if os.path.exists(file_path):
            os.remove(file_path)
            logger.info("Deleted video file: %s", file_path)
    except OSError as exc:
        # Log but do not abort — the DB record should still be purged.
        logger.warning("Could not delete video file %s: %s", file_path, exc)

    # Write audit entry before deleting the row.
    meta = extract_request_meta(request)
    await log_action(
        db,
        "DELETE",
        "video",
        user_id=current_user.id,
        resource_id=video_id,
        details={
            "original_filename": video.original_filename,
            "file_size_bytes": video.file_size,
        },
        **meta,
    )

    await db.delete(video)
    await db.commit()
    logger.info("Video record %s deleted by user %s", video_id, current_user.id)
