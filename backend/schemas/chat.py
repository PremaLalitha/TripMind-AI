"""Pydantic schemas for stateful travel assistant conversations (Module 3)."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class CreateConversationRequest(BaseModel):
    """Payload to start a new travel planning conversation."""

    title: str = Field(default="New Travel Chat", min_length=1, max_length=200)
    trip_id: int | None = None


class ChatMessageRequest(BaseModel):
    """Payload to send a user message inside an existing conversation."""

    message: str = Field(..., min_length=1, max_length=3000)


class MessageItemResponse(BaseModel):
    """Serialized conversation message."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    conversation_id: int
    role: str
    content: str
    is_travel_domain: bool
    metadata_json: dict[str, Any]
    created_at: datetime


class ConversationSummaryResponse(BaseModel):
    """Summary of a conversation and its collected requirement state."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    trip_id: int | None
    title: str
    current_stage: str
    collected_requirements: dict[str, Any]
    missing_requirements: list[str]
    is_active: bool
    created_at: datetime
    updated_at: datetime


class ConversationDetailResponse(ConversationSummaryResponse):
    """Full conversation including ordered message history."""

    messages: list[MessageItemResponse]


class ChatTurnResponse(BaseModel):
    """Result of processing a single user message through LangGraph + Llama."""

    conversation: ConversationSummaryResponse
    user_message: MessageItemResponse
    assistant_message: MessageItemResponse
    is_travel_domain: bool
    validation_reason: str
    model: str | None = None
