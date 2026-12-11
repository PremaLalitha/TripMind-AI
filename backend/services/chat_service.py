"""Conversation service coordinating SQLite state and the LangGraph travel workflow."""

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from backend.ai.ollama_client import OllamaServiceError
from backend.ai.travel_graph import (
    compute_missing_requirements,
    run_travel_workflow,
)
from backend.config import Settings
from backend.models import Conversation, Message, TravellerProfile, User
from backend.schemas.chat import (
    ChatTurnResponse,
    ConversationDetailResponse,
    ConversationSummaryResponse,
    MessageItemResponse,
)
from backend.services.memory_service import get_active_memory_context


def _serialize_conversation_summary(conv: Conversation) -> ConversationSummaryResponse:
    reqs = conv.collected_requirements or {}
    return ConversationSummaryResponse(
        id=conv.id,
        user_id=conv.user_id,
        trip_id=conv.trip_id,
        title=conv.title,
        current_stage=conv.current_stage,
        collected_requirements=reqs,
        missing_requirements=compute_missing_requirements(reqs),
        is_active=conv.is_active,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
    )


def _build_initial_requirements_from_profile(profile: TravellerProfile | None) -> dict:
    """Seed only explicit profile facts; never invent unknown preferences."""
    if profile is None:
        return {}
    initial: dict = {}
    if profile.starting_location:
        initial["origin"] = profile.starting_location
    if profile.preferred_interests:
        initial["interests"] = list(profile.preferred_interests)
    if profile.transport_preference:
        initial["transport_preference"] = profile.transport_preference
    return initial


def create_conversation(
    db: Session,
    user: User,
    title: str = "New Travel Chat",
    trip_id: int | None = None,
) -> ConversationSummaryResponse:
    """Create a new stateful conversation scoped to the authenticated user."""
    profile = db.query(TravellerProfile).filter(TravellerProfile.user_id == user.id).first()
    initial_reqs = _build_initial_requirements_from_profile(profile)
    conv = Conversation(
        user_id=user.id,
        trip_id=trip_id,
        title=title.strip() or "New Travel Chat",
        current_stage="requirement_collection",
        collected_requirements=initial_reqs,
    )
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return _serialize_conversation_summary(conv)


def list_conversations(db: Session, user: User) -> list[ConversationSummaryResponse]:
    """Return all conversations owned by the authenticated user (newest first)."""
    rows = (
        db.query(Conversation)
        .filter(Conversation.user_id == user.id)
        .order_by(Conversation.updated_at.desc(), Conversation.id.desc())
        .all()
    )
    return [_serialize_conversation_summary(row) for row in rows]


def _get_owned_conversation(db: Session, user: User, conversation_id: int) -> Conversation:
    conv = (
        db.query(Conversation)
        .filter(Conversation.id == conversation_id, Conversation.user_id == user.id)
        .first()
    )
    if conv is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found.",
        )
    return conv


def get_conversation_detail(
    db: Session,
    user: User,
    conversation_id: int,
) -> ConversationDetailResponse:
    """Return a conversation with its full ordered message history."""
    conv = _get_owned_conversation(db, user, conversation_id)
    summary = _serialize_conversation_summary(conv)
    messages = [MessageItemResponse.model_validate(m) for m in conv.messages]
    return ConversationDetailResponse(**summary.model_dump(), messages=messages)


def delete_conversation(db: Session, user: User, conversation_id: int) -> None:
    """Delete a conversation belonging to the authenticated user."""
    conv = _get_owned_conversation(db, user, conversation_id)
    db.delete(conv)
    db.commit()


def process_chat_turn(
    db: Session,
    user: User,
    conversation_id: int,
    user_text: str,
    settings: Settings,
) -> ChatTurnResponse:
    """Save the user message, run the LangGraph workflow, and persist assistant reply."""
    conv = _get_owned_conversation(db, user, conversation_id)

    prior_messages = [
        {"role": m.role, "content": m.content}
        for m in conv.messages[-12:]
    ]
    last_asked_field = None
    for msg in reversed(conv.messages):
        if msg.role == "assistant" and isinstance(msg.metadata_json, dict):
            last_asked_field = msg.metadata_json.get("next_question_field")
            break

    profile = db.query(TravellerProfile).filter(TravellerProfile.user_id == user.id).first()
    profile_context = (
        {
            "full_name": profile.full_name,
            "starting_location": profile.starting_location,
            "preferred_interests": profile.preferred_interests,
            "preferred_pace": profile.preferred_pace,
            "budget_preference": profile.budget_preference,
            "accommodation_preference": profile.accommodation_preference,
            "transport_preference": profile.transport_preference,
        }
        if profile
        else {}
    )

    active_memories = get_active_memory_context(db, user)
    if (conv.collected_requirements or {}).get("preference_override"):
        active_memories = []

    try:
        workflow_result = run_travel_workflow(
            {
                "user_message": user_text.strip(),
                "conversation_history": prior_messages,
                "collected_requirements": dict(conv.collected_requirements or {}),
                "profile_context": profile_context,
                "active_memories": active_memories,
                "last_asked_field": last_asked_field,
                "current_stage": conv.current_stage,
            },
            settings=settings,
        )
    except OllamaServiceError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    is_travel = bool(workflow_result.get("is_travel_domain", True))
    validation_reason = workflow_result.get("validation_reason", "")
    updated_reqs = workflow_result.get(
        "collected_requirements", dict(conv.collected_requirements or {})
    )
    next_stage = workflow_result.get("current_stage", conv.current_stage)
    next_question_field = workflow_result.get("next_question_field")
    reply_text = workflow_result.get("assistant_reply", "")
    model_used = workflow_result.get("model_used")

    user_msg = Message(
        conversation_id=conv.id,
        role="user",
        content=user_text.strip(),
        is_travel_domain=is_travel,
        metadata_json={"validation_reason": validation_reason},
    )
    assistant_msg = Message(
        conversation_id=conv.id,
        role="assistant",
        content=reply_text,
        is_travel_domain=is_travel,
        metadata_json={
            "model": model_used,
            "next_question_field": next_question_field,
            "current_stage": next_stage,
        },
    )
    db.add_all([user_msg, assistant_msg])

    conv.collected_requirements = updated_reqs
    conv.current_stage = next_stage
    if conv.title == "New Travel Chat" and updated_reqs.get("destination"):
        conv.title = f"Trip to {updated_reqs['destination']}"

    db.commit()
    db.refresh(conv)
    db.refresh(user_msg)
    db.refresh(assistant_msg)

    return ChatTurnResponse(
        conversation=_serialize_conversation_summary(conv),
        user_message=MessageItemResponse.model_validate(user_msg),
        assistant_message=MessageItemResponse.model_validate(assistant_msg),
        is_travel_domain=is_travel,
        validation_reason=validation_reason,
        model=model_used,
    )
