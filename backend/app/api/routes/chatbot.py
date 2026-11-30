"""VYDRAX AI Assistant Routes — /api/assistant/..."""
import logging

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user, get_db
from app.models.user import User
from app.schemas.chatbot import (
    ChatRequest,
    ChatResponse,
    ConversationDetailResponse,
    ConversationListResponse,
)
from app.services.chatbot_service import (
    delete_conversation as svc_delete_conversation,
    get_conversation as svc_get_conversation,
    get_conversations as svc_get_conversations,
    handle_message,
)

router = APIRouter()
logger = logging.getLogger(__name__)


@router.post(
    "/chat",
    response_model=ChatResponse,
    summary="Send a message to VYDRAX Intelligence",
    description=(
        "Process a natural-language tactical query. Returns an assistant reply "
        "grounded in live database records. Supply `conversation_id` to continue "
        "an existing thread, or omit it to start a new one."
    ),
)
async def chat(
    request: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ChatResponse:
    result = await handle_message(db, current_user, request)
    await db.commit()
    return result


@router.get(
    "/conversations",
    response_model=ConversationListResponse,
    summary="List conversations",
    description="Return a paginated list of the authenticated user's conversation threads.",
)
async def list_conversations(
    page: int = Query(1, ge=1, description="Page number (1-indexed)"),
    page_size: int = Query(20, ge=1, le=50, description="Items per page"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ConversationListResponse:
    return await svc_get_conversations(db, current_user.id, page, page_size)


@router.get(
    "/conversations/{conversation_id}",
    response_model=ConversationDetailResponse,
    summary="Get a conversation with messages",
    description=(
        "Return a single conversation thread including all messages in "
        "chronological order. Returns 404 if the conversation does not exist "
        "or belongs to another user."
    ),
)
async def get_conversation(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ConversationDetailResponse:
    return await svc_get_conversation(db, conversation_id, current_user.id)


@router.delete(
    "/conversations/{conversation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a conversation",
    description=(
        "Permanently delete a conversation and all its messages. "
        "Returns 204 No Content on success, 404 if not found or not owned by the caller."
    ),
)
async def delete_conversation(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    await svc_delete_conversation(db, conversation_id, current_user.id)
    await db.commit()
