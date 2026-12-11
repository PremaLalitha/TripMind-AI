"""Conversational Travel Assistant API router (Module 3 / Phase 7)."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from backend.config import Settings, get_settings
from backend.database import get_db
from backend.models import User
from backend.schemas.auth import MessageResponse
from backend.schemas.chat import (
    ChatMessageRequest,
    ChatTurnResponse,
    ConversationDetailResponse,
    ConversationSummaryResponse,
    CreateConversationRequest,
)
from backend.services.auth_service import get_current_user
from backend.services.chat_service import (
    create_conversation,
    delete_conversation,
    get_conversation_detail,
    list_conversations,
    process_chat_turn,
)

router = APIRouter(prefix="/api/chat", tags=["AI Travel Assistant"])


@router.post(
    "/conversations",
    response_model=ConversationSummaryResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Start a new travel assistant conversation",
)
def start_conversation(
    payload: CreateConversationRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ConversationSummaryResponse:
    """Create a stateful travel conversation for the authenticated user."""
    return create_conversation(db, current_user, title=payload.title, trip_id=payload.trip_id)


@router.get(
    "/conversations",
    response_model=list[ConversationSummaryResponse],
    summary="List the user's travel conversations",
)
def get_conversations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ConversationSummaryResponse]:
    """List all conversations owned by the authenticated user."""
    return list_conversations(db, current_user)


@router.get(
    "/conversations/{conversation_id}",
    response_model=ConversationDetailResponse,
    summary="Get conversation history and collected requirements",
)
def read_conversation(
    conversation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ConversationDetailResponse:
    """Retrieve a conversation's messages and current planning state."""
    return get_conversation_detail(db, current_user, conversation_id)


@router.post(
    "/conversations/{conversation_id}/messages",
    response_model=ChatTurnResponse,
    summary="Send a message to the AI Travel Assistant",
)
def send_message(
    conversation_id: int,
    payload: ChatMessageRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ChatTurnResponse:
    """Run domain validation + LangGraph + Llama and persist the conversation turn."""
    return process_chat_turn(db, current_user, conversation_id, payload.message, settings)


@router.delete(
    "/conversations/{conversation_id}",
    response_model=MessageResponse,
    summary="Delete a travel conversation",
)
def remove_conversation(
    conversation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Delete a conversation belonging to the authenticated user."""
    delete_conversation(db, current_user, conversation_id)
    return MessageResponse(message="Conversation deleted.")
