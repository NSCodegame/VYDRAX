"""
VYDRAX AI Assistant Chatbot Schemas
Pydantic v2 request/response models for the conversational intelligence API.

All ID fields are ``str`` (UUID) to match the ORM models in app.models.chatbot.
ChatRole is re-exported here so route/service layers can import from one place.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field

# Re-export so callers can do: from app.schemas.chatbot import ChatRole
from app.models.chatbot import ChatRole  # noqa: F401


# ---------------------------------------------------------------------------
# Request schemas
# ---------------------------------------------------------------------------


class ChatRequest(BaseModel):
    """Request body for a conversational query to VYDRAX Intelligence."""

    message: str = Field(
        ...,
        min_length=1,
        max_length=4000,
        description="User prompt or tactical query text",
    )
    conversation_id: Optional[str] = Field(
        default=None,
        description="UUID of an existing conversation thread to continue",
    )
    incident_refs: Optional[List[str]] = Field(
        default=None,
        description="Optional list of incident IDs to scope the query",
    )

    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------------------
# Individual message schema
# ---------------------------------------------------------------------------


class MessageResponse(BaseModel):
    """
    Schema for a single message record inside a conversation thread.

    Maps directly to the ChatMessage ORM model. ``role`` is the string value
    of the ChatRole enum (USER | ASSISTANT | SYSTEM).
    """

    id: str = Field(description="UUID of this message")
    conversation_id: str = Field(description="UUID of the parent conversation")
    role: str = Field(description="Actor role: USER, ASSISTANT or SYSTEM")
    content: str = Field(description="Message body text")
    incident_refs: Optional[List[str]] = Field(
        default=None,
        description="Incident IDs referenced by this message, if any",
    )
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------------------
# Chat (send message) response
# ---------------------------------------------------------------------------


class ChatResponse(BaseModel):
    """
    Response envelope returned by POST /api/assistant/chat.

    ``conversation_id`` is always present so the client can thread follow-up
    messages into the same conversation.
    ``sources`` carries any grounded DB records (incidents, cameras, etc.)
    that informed the answer.  ``suggested_actions`` surfaces follow-up
    operations the operator may want to take.
    """

    message: str = Field(description="Assistant reply text")
    conversation_id: str = Field(description="UUID of the active conversation thread")
    sources: Optional[List[Dict[str, Any]]] = Field(
        default_factory=list,
        description="Grounded DB records referenced in the response",
    )
    suggested_actions: Optional[List[str]] = Field(
        default_factory=list,
        description="Suggested follow-up operations or command actions",
    )

    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------------------
# Conversation summary / detail schemas
# ---------------------------------------------------------------------------


class ConversationResponse(BaseModel):
    """
    Summary of a single conversation thread.

    Used in both the list endpoint (without messages) and as the base for
    ``ConversationDetailResponse``.
    """

    id: str = Field(description="UUID of the conversation")
    title: str = Field(
        default="New Tactical Query",
        max_length=255,
        description="Auto-generated or operator-set conversation title",
    )
    is_active: bool = Field(
        default=True,
        description="Whether the conversation is still active",
    )
    message_count: int = Field(
        default=0,
        ge=0,
        description="Number of messages in this thread",
    )
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ConversationDetailResponse(ConversationResponse):
    """
    Full conversation including the ordered message list.

    Returned by GET /api/assistant/conversations/{id}.
    """

    messages: List[MessageResponse] = Field(
        default_factory=list,
        description="Ordered list of messages in this conversation",
    )

    model_config = ConfigDict(from_attributes=True)


class ConversationListResponse(BaseModel):
    """
    Paginated list of conversation threads belonging to the requesting user.

    Returned by GET /api/assistant/conversations.
    """

    conversations: List[ConversationResponse] = Field(default_factory=list)
    total: int = Field(..., ge=0, description="Total matching conversations")
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=50)

    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------------------
# Backwards-compatible alias (the old skeleton used ChatMessageResponse)
# ---------------------------------------------------------------------------

ChatMessageResponse = MessageResponse
