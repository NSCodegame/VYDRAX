"""
VYDRAX Audit Service
Provides a lightweight helper to write immutable audit log entries.
All service layer functions that mutate data should call log_action().
"""

import logging
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit import AuditLog

logger = logging.getLogger(__name__)


async def log_action(
    db: AsyncSession,
    action: str,
    resource_type: str,
    *,
    user_id: Optional[str] = None,
    resource_id: Optional[str] = None,
    details: Optional[Dict[str, Any]] = None,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
) -> AuditLog:
    """
    Write an immutable audit log entry to the database.

    Parameters
    ----------
    db : AsyncSession
        Open database session. The caller handles commit/rollback.
    action : str
        Short verb describing the action (e.g. "LOGIN", "CREATE", "UPDATE",
        "DELETE", "VERIFY", "RESOLVE", "ASSIGN", "ESCALATE").
    resource_type : str
        Entity type being acted on (e.g. "user", "camera", "incident").
    user_id : str, optional
        ID of the authenticated user performing the action.
    resource_id : str, optional
        Primary key of the affected resource.
    details : dict, optional
        Additional context — keep small; avoid storing sensitive data.
    ip_address : str, optional
        Client IP address (supports both IPv4 and IPv6).
    user_agent : str, optional
        HTTP User-Agent header value from the request.

    Returns
    -------
    AuditLog
        The newly created (unflushed) audit log record.
    """
    entry = AuditLog(
        user_id=user_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        details=details,
        ip_address=ip_address,
        user_agent=user_agent,
        created_at=datetime.now(timezone.utc),
    )
    db.add(entry)
    logger.debug(
        "Audit: %s %s/%s by user=%s",
        action,
        resource_type,
        resource_id or "-",
        user_id or "anonymous",
    )
    return entry


def extract_request_meta(request) -> Dict[str, Optional[str]]:
    """
    Extract IP address and User-Agent from a FastAPI Request object.

    Parameters
    ----------
    request : fastapi.Request
        The incoming HTTP request.

    Returns
    -------
    dict with keys 'ip_address' and 'user_agent'.
    """
    ip: Optional[str] = None
    if request.client:
        ip = request.client.host
    # Honour X-Forwarded-For when behind a proxy
    forwarded_for = request.headers.get("X-Forwarded-For")
    if forwarded_for:
        ip = forwarded_for.split(",")[0].strip()

    ua: Optional[str] = request.headers.get("User-Agent")
    return {"ip_address": ip, "user_agent": ua}
