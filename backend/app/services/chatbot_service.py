"""
VYDRAX Chatbot Service — Tactical Intelligence Assistant
Handles natural-language queries, RBAC-scoped DB lookups, LLM API calls
(OpenAI-compatible) with rule-based fallback, and conversation persistence.

Public API
----------
handle_message(db, user, request) -> ChatResponse
get_conversations(db, user_id, page, page_size) -> ConversationListResponse
get_conversation(db, conversation_id, user_id) -> ConversationDetailResponse
delete_conversation(db, conversation_id, user_id) -> None
"""

import logging
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from fastapi import HTTPException, status
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.models.camera import Camera, CameraStatus
from app.models.chatbot import ChatConversation, ChatMessage, ChatRole
from app.models.incident import Incident, IncidentCategory, IncidentSeverity, VerificationStatus
from app.models.notification import Notification, NotificationStatus
from app.models.organisation import Location
from app.models.user import User
from app.schemas.chatbot import (
    ChatRequest,
    ChatResponse,
    ConversationDetailResponse,
    ConversationListResponse,
    ConversationResponse,
    MessageResponse,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# RBAC helpers
# ---------------------------------------------------------------------------

_ADMIN_ROLES = {"Super Administrator", "Administrator"}


def _is_admin(user: User) -> bool:
    """True when the user has unrestricted cross-organisation access."""
    if user.is_superuser:
        return True
    if user.role and user.role.name in _ADMIN_ROLES:
        return True
    return False


def _build_incident_base_query(user: User):
    """
    Return a base SELECT for Incident rows scoped to the user's organisation.
    Admins see all incidents; other roles only see incidents whose camera is
    in a location belonging to the same organisation as the user.
    """
    query = select(Incident)
    if not _is_admin(user) and user.organisation_id:
        # Join through cameras → locations to filter by organisation
        query = (
            query
            .outerjoin(Camera, Incident.camera_id == Camera.id)
            .outerjoin(Location, Camera.location_id == Location.id)
            .where(Location.organisation_id == user.organisation_id)
        )
    return query


def _build_camera_base_query(user: User):
    """
    Return a base SELECT for Camera rows scoped to the user's organisation.
    """
    query = select(Camera)
    if not _is_admin(user) and user.organisation_id:
        query = (
            query
            .join(Location, Camera.location_id == Location.id)
            .where(Location.organisation_id == user.organisation_id)
        )
    return query


# ---------------------------------------------------------------------------
# Intent detection
# ---------------------------------------------------------------------------

class _Intent:
    CRITICAL_INCIDENTS = "critical_incidents"
    HIGH_INCIDENTS = "high_incidents"
    UNRESOLVED_COUNT = "unresolved_count"
    TODAY_SUMMARY = "today_summary"
    CAMERA_STATUS = "camera_status"
    INCIDENT_LOOKUP = "incident_lookup"
    NOTIFICATIONS = "notifications"
    INCIDENT_BY_REF = "incident_by_ref"   # explicit refs in ChatRequest
    HELP = "help"
    UNKNOWN = "unknown"


_PATTERNS: List[Tuple[str, List[str]]] = [
    (_Intent.CRITICAL_INCIDENTS,  ["critical incident", "critical threat", "severity critical"]),
    (_Intent.HIGH_INCIDENTS,      ["high severity", "high incident", "high threat", "severity high"]),
    (_Intent.UNRESOLVED_COUNT,    ["unresolved", "open incident", "active incident", "pending incident"]),
    (_Intent.TODAY_SUMMARY,       ["today", "this morning", "so far today", "summary", "summarise", "summarize"]),
    (_Intent.CAMERA_STATUS,       ["camera", "cameras", "surveillance node", "sensor"]),
    (_Intent.NOTIFICATIONS,       ["notification", "alert", "unread", "alert count"]),
    (_Intent.INCIDENT_LOOKUP,     ["vydrax-inc-"]),
]


def _detect_intent(message: str) -> str:
    """Return the best-matching intent label for the user message."""
    lower = message.lower()
    for intent, keywords in _PATTERNS:
        if any(kw in lower for kw in keywords):
            return intent
    return _Intent.UNKNOWN


def _extract_incident_id(message: str) -> Optional[str]:
    """Extract a VYDRAX incident ID from free text, e.g. VYDRAX-INC-AB12CD34."""
    match = re.search(r"vydrax-inc-([a-z0-9]+)", message, re.IGNORECASE)
    if match:
        return f"VYDRAX-INC-{match.group(1).upper()}"
    return None


# ---------------------------------------------------------------------------
# DB data fetchers (all RBAC-scoped)
# ---------------------------------------------------------------------------

async def _fetch_critical_incidents(db: AsyncSession, user: User) -> List[Incident]:
    base = _build_incident_base_query(user)
    rows = (
        await db.execute(
            base.where(
                Incident.severity == IncidentSeverity.CRITICAL,
                Incident.resolved_at.is_(None),
            ).order_by(desc(Incident.created_at)).limit(10)
        )
    ).scalars().all()
    return rows


async def _fetch_high_incidents(db: AsyncSession, user: User) -> List[Incident]:
    base = _build_incident_base_query(user)
    rows = (
        await db.execute(
            base.where(
                Incident.severity == IncidentSeverity.HIGH,
                Incident.resolved_at.is_(None),
            ).order_by(desc(Incident.created_at)).limit(10)
        )
    ).scalars().all()
    return rows


async def _fetch_unresolved_count(db: AsyncSession, user: User) -> int:
    if _is_admin(user) or not user.organisation_id:
        total = (
            await db.execute(
                select(func.count()).select_from(Incident)
                .where(Incident.resolved_at.is_(None))
            )
        ).scalar_one()
    else:
        total = (
            await db.execute(
                select(func.count())
                .select_from(Incident)
                .outerjoin(Camera, Incident.camera_id == Camera.id)
                .outerjoin(Location, Camera.location_id == Location.id)
                .where(
                    Location.organisation_id == user.organisation_id,
                    Incident.resolved_at.is_(None),
                )
            )
        ).scalar_one()
    return total


async def _fetch_today_count(db: AsyncSession, user: User) -> int:
    today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    if _is_admin(user) or not user.organisation_id:
        total = (
            await db.execute(
                select(func.count()).select_from(Incident)
                .where(Incident.created_at >= today)
            )
        ).scalar_one()
    else:
        total = (
            await db.execute(
                select(func.count())
                .select_from(Incident)
                .outerjoin(Camera, Incident.camera_id == Camera.id)
                .outerjoin(Location, Camera.location_id == Location.id)
                .where(
                    Location.organisation_id == user.organisation_id,
                    Incident.created_at >= today,
                )
            )
        ).scalar_one()
    return total


async def _fetch_camera_stats(db: AsyncSession, user: User) -> Tuple[int, int]:
    base_count = _build_camera_base_query(user)
    total = (
        await db.execute(select(func.count()).select_from(base_count.subquery()))
    ).scalar_one()
    base_online = _build_camera_base_query(user)
    online = (
        await db.execute(
            select(func.count()).select_from(
                base_online.where(Camera.status == CameraStatus.ONLINE).subquery()
            )
        )
    ).scalar_one()
    return total, online


async def _fetch_incident_by_id(
    db: AsyncSession, user: User, incident_id: str
) -> Optional[Incident]:
    base = _build_incident_base_query(user)
    inc = (
        await db.execute(base.where(Incident.id == incident_id))
    ).scalar_one_or_none()
    return inc


async def _fetch_notification_stats(db: AsyncSession, user: User) -> Tuple[int, int]:
    """Return (total_unread, total_last_24h) for notifications visible to the user."""
    unread = (
        await db.execute(
            select(func.count()).select_from(Notification)
            .where(
                Notification.user_id == user.id,
                Notification.status != NotificationStatus.ACKNOWLEDGED,
            )
        )
    ).scalar_one()
    cutoff = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    today_notifs = (
        await db.execute(
            select(func.count()).select_from(Notification)
            .where(
                Notification.user_id == user.id,
                Notification.created_at >= cutoff,
            )
        )
    ).scalar_one()
    return unread, today_notifs


async def _fetch_incidents_by_refs(
    db: AsyncSession, user: User, refs: List[str]
) -> List[Incident]:
    base = _build_incident_base_query(user)
    rows = (
        await db.execute(base.where(Incident.id.in_(refs)))
    ).scalars().all()
    return rows


# ---------------------------------------------------------------------------
# Response formatters
# ---------------------------------------------------------------------------

def _format_incident_list(incidents: List[Incident], label: str) -> Tuple[str, List[Dict[str, Any]]]:
    if not incidents:
        return f"No {label} incidents found.", []
    lines = []
    sources = []
    for inc in incidents:
        ts = inc.created_at.strftime("%Y-%m-%d %H:%M UTC")
        status_str = inc.verification_status.value if hasattr(inc.verification_status, "value") else str(inc.verification_status)
        confidence = f"{inc.detection_confidence:.0%}" if inc.detection_confidence else "N/A"
        lines.append(
            f"• [{inc.id}] {inc.title} | Severity: {inc.severity.value} | "
            f"Status: {status_str} | Confidence: {confidence} | {ts}"
        )
        sources.append({
            "type": "incident",
            "id": inc.id,
            "title": inc.title,
            "severity": inc.severity.value,
            "category": inc.category.value,
            "verification_status": status_str,
            "detection_confidence": inc.detection_confidence,
            "created_at": ts,
        })
    text = f"**{label.title()} Incidents** ({len(incidents)}):\n" + "\n".join(lines)
    return text, sources


def _format_incident_detail(inc: Incident) -> Tuple[str, List[Dict[str, Any]]]:
    sev = inc.severity.value if hasattr(inc.severity, "value") else str(inc.severity)
    cat = inc.category.value if hasattr(inc.category, "value") else str(inc.category)
    ver = inc.verification_status.value if hasattr(inc.verification_status, "value") else str(inc.verification_status)
    ts = inc.created_at.strftime("%Y-%m-%d %H:%M UTC")
    resolved = inc.resolved_at.strftime("%Y-%m-%d %H:%M UTC") if inc.resolved_at else "Not resolved"
    confidence = f"{inc.detection_confidence:.0%}" if inc.detection_confidence else "N/A"

    text = (
        f"**Incident {inc.id}**\n"
        f"Title: {inc.title}\n"
        f"Severity: {sev} | Category: {cat}\n"
        f"Verification: {ver} | Confidence: {confidence}\n"
        f"Detected: {ts} | Resolved: {resolved}"
    )
    if inc.description:
        text += f"\nDescription: {inc.description}"

    source = {
        "type": "incident",
        "id": inc.id,
        "title": inc.title,
        "severity": sev,
        "category": cat,
        "verification_status": ver,
        "detection_confidence": inc.detection_confidence,
        "created_at": ts,
        "resolved_at": resolved,
    }
    return text, [source]


# ---------------------------------------------------------------------------
# Rule-based response engine
# ---------------------------------------------------------------------------

async def _rule_based_response(
    db: AsyncSession, user: User, message: str, incident_refs: Optional[List[str]] = None
) -> Tuple[str, List[Dict[str, Any]]]:
    """
    Parse intent, query the DB (RBAC-scoped), and return (text, sources).
    Never fabricates data — all facts come from actual DB rows.
    """
    # Explicit incident refs take priority
    if incident_refs:
        incidents = await _fetch_incidents_by_refs(db, user, incident_refs)
        if incidents:
            text, sources = _format_incident_list(incidents, "referenced")
            return text, sources
        return "None of the referenced incident IDs were found or you lack access to them.", []

    intent = _detect_intent(message)

    if intent == _Intent.INCIDENT_LOOKUP:
        inc_id = _extract_incident_id(message)
        if inc_id:
            inc = await _fetch_incident_by_id(db, user, inc_id)
            if inc:
                return _format_incident_detail(inc)
            return f"Incident **{inc_id}** was not found in the database or you lack access to it.", []

    if intent == _Intent.CRITICAL_INCIDENTS:
        incidents = await _fetch_critical_incidents(db, user)
        return _format_incident_list(incidents, "active critical")

    if intent == _Intent.HIGH_INCIDENTS:
        incidents = await _fetch_high_incidents(db, user)
        return _format_incident_list(incidents, "active high severity")

    if intent == _Intent.UNRESOLVED_COUNT:
        total = await _fetch_unresolved_count(db, user)
        scope = "your organisation" if not _is_admin(user) and user.organisation_id else "the system"
        return f"There are currently **{total}** unresolved incidents in {scope}.", []

    if intent == _Intent.TODAY_SUMMARY:
        today_count = await _fetch_today_count(db, user)
        unresolved = await _fetch_unresolved_count(db, user)
        scope = "your organisation" if not _is_admin(user) and user.organisation_id else "the system"
        return (
            f"**Today's Summary** for {scope}:\n"
            f"• Incidents detected today: {today_count}\n"
            f"• Currently unresolved: {unresolved}"
        ), []

    if intent == _Intent.CAMERA_STATUS:
        total, online = await _fetch_camera_stats(db, user)
        offline = total - online
        return (
            f"**Camera Status**: {total} cameras registered.\n"
            f"• Online: {online}\n"
            f"• Offline/Other: {offline}"
        ), []

    if intent == _Intent.NOTIFICATIONS:
        unread, today_notifs = await _fetch_notification_stats(db, user)
        return (
            f"**Notifications**: You have **{unread}** unread alerts. "
            f"{today_notifs} notifications were dispatched today."
        ), []

    # Default help message
    return (
        "I'm **VYDRAX Intelligence** — your tactical surveillance assistant.\n\n"
        "I can answer questions like:\n"
        "• *Show active critical incidents*\n"
        "• *How many cameras are online?*\n"
        "• *Get incident VYDRAX-INC-XXXXXXXX*\n"
        "• *Summarise today's incidents*\n"
        "• *How many unresolved incidents are there?*\n"
        "• *Show high severity incidents*\n"
        "• *How many unread notifications do I have?*\n\n"
        "All answers are grounded in live database records. "
        "Set `LLM_API_KEY` in your environment for free-form natural-language queries."
    ), []


# ---------------------------------------------------------------------------
# LLM call with DB context injection
# ---------------------------------------------------------------------------

async def _build_grounding_context(
    db: AsyncSession, user: User, message: str, incident_refs: Optional[List[str]]
) -> str:
    """
    Query the DB for data relevant to the user's message and return a
    plain-text context block to inject into the LLM system prompt.
    This prevents the LLM from inventing data not in the DB (R9.8).
    """
    lines: List[str] = ["=== VYDRAX LIVE DATABASE CONTEXT ==="]
    lines.append(f"Operator: {user.full_name or user.username} | Role: {user.role.name if user.role else 'unknown'}")

    # Always include unresolved count
    unresolved = await _fetch_unresolved_count(db, user)
    today_count = await _fetch_today_count(db, user)
    total_cams, online_cams = await _fetch_camera_stats(db, user)
    lines.append(f"Unresolved incidents: {unresolved} | Today's incidents: {today_count}")
    lines.append(f"Cameras: {total_cams} total, {online_cams} online")

    # Explicit refs
    if incident_refs:
        ref_incidents = await _fetch_incidents_by_refs(db, user, incident_refs)
        if ref_incidents:
            lines.append("\nReferenced incidents:")
            for inc in ref_incidents:
                sev = inc.severity.value if hasattr(inc.severity, "value") else str(inc.severity)
                cat = inc.category.value if hasattr(inc.category, "value") else str(inc.category)
                lines.append(
                    f"  [{inc.id}] {inc.title} | {sev} | {cat} | "
                    f"confidence={inc.detection_confidence or 'N/A'} | "
                    f"created={inc.created_at.strftime('%Y-%m-%d %H:%M UTC')}"
                )

    # Include top 5 critical incidents if relevant
    intent = _detect_intent(message)
    if intent in (_Intent.CRITICAL_INCIDENTS, _Intent.TODAY_SUMMARY, _Intent.UNKNOWN):
        critical = await _fetch_critical_incidents(db, user)
        if critical:
            lines.append(f"\nActive CRITICAL incidents ({len(critical)}):")
            for inc in critical[:5]:
                lines.append(f"  [{inc.id}] {inc.title} | {inc.created_at.strftime('%Y-%m-%d %H:%M UTC')}")

    # Specific incident lookup
    inc_id = _extract_incident_id(message)
    if inc_id:
        inc = await _fetch_incident_by_id(db, user, inc_id)
        if inc:
            sev = inc.severity.value if hasattr(inc.severity, "value") else str(inc.severity)
            cat = inc.category.value if hasattr(inc.category, "value") else str(inc.category)
            ver = inc.verification_status.value if hasattr(inc.verification_status, "value") else str(inc.verification_status)
            lines.append(
                f"\nIncident detail [{inc.id}]:\n"
                f"  Title: {inc.title}\n"
                f"  Severity: {sev} | Category: {cat} | Verification: {ver}\n"
                f"  Confidence: {inc.detection_confidence or 'N/A'}\n"
                f"  Description: {inc.description or 'None'}"
            )
        else:
            lines.append(f"\nIncident {inc_id}: NOT FOUND in database.")

    lines.append("\n=== END CONTEXT ===")
    lines.append(
        "IMPORTANT: Answer ONLY using facts from the context above. "
        "Do not invent incident IDs, camera names, or threat data not listed here."
    )
    return "\n".join(lines)


async def _llm_response(
    db: AsyncSession,
    user: User,
    message: str,
    history: List[ChatMessage],
    incident_refs: Optional[List[str]],
) -> Optional[str]:
    """
    Call the configured OpenAI-compatible LLM API.
    Returns the response text, or None if the call fails.
    """
    if not settings.LLM_API_KEY:
        return None

    try:
        import httpx

        grounding = await _build_grounding_context(db, user, message, incident_refs)

        system_prompt = (
            "You are VYDRAX Intelligence, a tactical surveillance assistant for security operators. "
            "Your job is to answer questions about surveillance incidents, cameras, and security data. "
            "CRITICAL RULES:\n"
            "1. Only state facts present in the DATABASE CONTEXT provided.\n"
            "2. Never invent incident IDs, camera names, severity levels, or detection data.\n"
            "3. If a fact is not in the context, say so explicitly.\n"
            "4. Be concise and tactical in tone.\n\n"
            + grounding
        )

        messages_payload = [{"role": "system", "content": system_prompt}]

        # Inject recent conversation history (oldest first, up to last 10 turns)
        for m in reversed(history[-10:]):
            role_str = m.role.value.lower() if hasattr(m.role, "value") else str(m.role).lower()
            # Map ASSISTANT → assistant, USER → user; skip SYSTEM (already in system prompt)
            if role_str == "system":
                continue
            messages_payload.append({"role": role_str, "content": m.content})

        messages_payload.append({"role": "user", "content": message})

        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(
                f"{settings.LLM_API_URL.rstrip('/')}/chat/completions",
                headers={
                    "Authorization": f"Bearer {settings.LLM_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": settings.LLM_MODEL_NAME,
                    "messages": messages_payload,
                    "max_tokens": 600,
                    "temperature": 0.2,  # Low temperature = more factual, less creative
                },
            )
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"]

    except Exception as exc:
        logger.warning("LLM API call failed (%s): %s — using rule-based fallback", type(exc).__name__, exc)
        return None


# ---------------------------------------------------------------------------
# Conversation persistence helpers
# ---------------------------------------------------------------------------

async def _get_or_create_conversation(
    db: AsyncSession, user_id: str, conversation_id: Optional[str], first_message: str
) -> ChatConversation:
    """
    Return an existing conversation owned by the user, or create a new one.
    Auto-generates a title from the first message (truncated to 60 chars).
    """
    if conversation_id:
        conv = (
            await db.execute(
                select(ChatConversation).where(
                    ChatConversation.id == conversation_id,
                    ChatConversation.user_id == user_id,
                    ChatConversation.is_active.is_(True),
                )
            )
        ).scalar_one_or_none()
        if conv:
            return conv
        # Caller supplied an ID that doesn't belong to them or doesn't exist
        logger.warning(
            "Conversation %s not found for user %s — creating new session.",
            conversation_id, user_id,
        )

    # Auto-title: capitalise and truncate the first message
    title = first_message.strip().rstrip("?").capitalize()
    if len(title) > 60:
        title = title[:57] + "..."

    conv = ChatConversation(user_id=user_id, title=title, is_active=True)
    db.add(conv)
    await db.flush()  # Assign PK without committing
    return conv


async def _get_conversation_history(
    db: AsyncSession, conversation_id: str
) -> List[ChatMessage]:
    """Return all messages for a conversation ordered oldest-first."""
    msgs = (
        await db.execute(
            select(ChatMessage)
            .where(ChatMessage.conversation_id == conversation_id)
            .order_by(ChatMessage.created_at)
        )
    ).scalars().all()
    return list(msgs)


async def _persist_messages(
    db: AsyncSession,
    conversation_id: str,
    user_message: str,
    assistant_reply: str,
    incident_refs: Optional[List[str]],
) -> None:
    """Persist the user message and the assistant reply to the DB."""
    db.add(ChatMessage(
        conversation_id=conversation_id,
        role=ChatRole.USER,
        content=user_message,
        incident_refs=incident_refs,
    ))
    db.add(ChatMessage(
        conversation_id=conversation_id,
        role=ChatRole.ASSISTANT,
        content=assistant_reply,
        incident_refs=incident_refs,
    ))


# ---------------------------------------------------------------------------
# Public API — handle_message
# ---------------------------------------------------------------------------

async def handle_message(
    db: AsyncSession,
    user: User,
    request: ChatRequest,
) -> ChatResponse:
    """
    Process an incoming chat message and return an assistant response.

    Flow:
      1. Resolve or create a conversation thread.
      2. Load conversation history for context.
      3. Attempt LLM call (OpenAI-compatible) with DB-grounded system prompt.
      4. Fall back to rule-based engine if no LLM key or LLM call fails.
      5. Persist user message + assistant reply.
      6. Return ChatResponse with grounding sources.

    RBAC: all DB queries are filtered to the user's organisation unless the
    user holds an Admin or Super Administrator role (R9.5).
    Data policy: never returns data not in the DB (R9.8).
    """
    message = request.message.strip()
    incident_refs = request.incident_refs or []

    # 1. Conversation thread
    conv = await _get_or_create_conversation(
        db, user.id, request.conversation_id, message
    )

    # 2. History (for LLM context)
    history = await _get_conversation_history(db, conv.id)

    # 3. Try LLM
    response_text = await _llm_response(db, user, message, history, incident_refs or None)
    sources: List[Dict[str, Any]] = []

    # 4. Rule-based fallback
    if not response_text:
        response_text, sources = await _rule_based_response(
            db, user, message, incident_refs or None
        )

    # 5. Persist
    await _persist_messages(db, conv.id, message, response_text, incident_refs or None)

    # 6. Build suggested actions based on intent
    intent = _detect_intent(message)
    suggested: List[str] = []
    if intent in (_Intent.CRITICAL_INCIDENTS, _Intent.HIGH_INCIDENTS):
        suggested = ["View incident details", "Assign responder", "Escalate incident"]
    elif intent == _Intent.CAMERA_STATUS:
        suggested = ["View camera dashboard", "Check offline cameras"]
    elif intent == _Intent.INCIDENT_LOOKUP:
        suggested = ["View full incident detail", "Add note", "Verify incident"]

    return ChatResponse(
        message=response_text,
        conversation_id=conv.id,
        sources=sources,
        suggested_actions=suggested,
    )


# ---------------------------------------------------------------------------
# Public API — conversation management
# ---------------------------------------------------------------------------

async def get_conversations(
    db: AsyncSession,
    user_id: str,
    page: int = 1,
    page_size: int = 20,
) -> ConversationListResponse:
    """
    Return a paginated list of conversation threads owned by the user.
    Each item includes a message count.
    """
    offset = (page - 1) * page_size

    total = (
        await db.execute(
            select(func.count())
            .select_from(ChatConversation)
            .where(ChatConversation.user_id == user_id)
        )
    ).scalar_one()

    rows = (
        await db.execute(
            select(ChatConversation)
            .where(ChatConversation.user_id == user_id)
            .order_by(desc(ChatConversation.updated_at))
            .offset(offset)
            .limit(page_size)
        )
    ).scalars().all()

    # Fetch message counts for each conversation in one query
    conv_ids = [r.id for r in rows]
    count_rows = (
        await db.execute(
            select(ChatMessage.conversation_id, func.count().label("cnt"))
            .where(ChatMessage.conversation_id.in_(conv_ids))
            .group_by(ChatMessage.conversation_id)
        )
    ).all()
    msg_counts: Dict[str, int] = {r.conversation_id: r.cnt for r in count_rows}

    conversations = [
        ConversationResponse(
            id=conv.id,
            title=conv.title,
            is_active=conv.is_active,
            message_count=msg_counts.get(conv.id, 0),
            created_at=conv.created_at,
            updated_at=conv.updated_at,
        )
        for conv in rows
    ]

    return ConversationListResponse(
        conversations=conversations,
        total=total,
        page=page,
        page_size=page_size,
    )


async def get_conversation(
    db: AsyncSession,
    conversation_id: str,
    user_id: str,
) -> ConversationDetailResponse:
    """
    Return a conversation with its full ordered message list.
    Raises HTTP 404 if not found or not owned by the requesting user.
    """
    conv = (
        await db.execute(
            select(ChatConversation)
            .options(selectinload(ChatConversation.messages))
            .where(
                ChatConversation.id == conversation_id,
                ChatConversation.user_id == user_id,
            )
        )
    ).scalar_one_or_none()

    if not conv:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Conversation {conversation_id} not found.",
        )

    messages = sorted(conv.messages, key=lambda m: m.created_at)

    message_responses = [
        MessageResponse(
            id=msg.id,
            conversation_id=msg.conversation_id,
            role=msg.role.value if hasattr(msg.role, "value") else str(msg.role),
            content=msg.content,
            incident_refs=msg.incident_refs,
            created_at=msg.created_at,
        )
        for msg in messages
    ]

    msg_count = len(message_responses)

    return ConversationDetailResponse(
        id=conv.id,
        title=conv.title,
        is_active=conv.is_active,
        message_count=msg_count,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
        messages=message_responses,
    )


async def delete_conversation(
    db: AsyncSession,
    conversation_id: str,
    user_id: str,
) -> None:
    """
    Permanently delete a conversation and all its messages.
    Raises HTTP 404 if not found or not owned by the requesting user.
    """
    conv = (
        await db.execute(
            select(ChatConversation).where(
                ChatConversation.id == conversation_id,
                ChatConversation.user_id == user_id,
            )
        )
    ).scalar_one_or_none()

    if not conv:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Conversation {conversation_id} not found.",
        )

    await db.delete(conv)
    # Caller is responsible for committing the session
