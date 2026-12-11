"""Persistent Travel Memory and Dashboard API router (Modules 7 & 9)."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models import User
from backend.schemas.auth import MessageResponse
from backend.schemas.memory import (
    MemoryDashboardResponse,
    TravelMemoryCreate,
    TravelMemoryResponse,
    TravelMemoryUpdate,
)
from backend.services.auth_service import get_current_user
from backend.services.memory_service import (
    create_manual_memory,
    delete_memory,
    get_memory_dashboard,
    list_user_memories,
    sync_memories_from_all_completed_feedback,
    update_memory,
)

router = APIRouter(prefix="/api/memories", tags=["Travel Memory"])


@router.get(
    "/dashboard",
    response_model=MemoryDashboardResponse,
    summary="Get the transparent Travel Memory Dashboard summary",
)
def read_memory_dashboard(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MemoryDashboardResponse:
    """Return learned positive/negative memories, feedback history, and trip comparisons."""
    return get_memory_dashboard(db, current_user)


@router.get(
    "",
    response_model=list[TravelMemoryResponse],
    summary="List learned travel preferences",
)
def get_memories(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[TravelMemoryResponse]:
    """Return all travel memories owned by the authenticated user."""
    return list_user_memories(db, current_user)


@router.post(
    "",
    response_model=TravelMemoryResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Manually add a permanent travel preference",
)
def add_memory(
    payload: TravelMemoryCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TravelMemoryResponse:
    """Create a permanent preference record owned by the user."""
    return create_manual_memory(db, current_user, payload)


@router.post(
    "/sync-from-feedback",
    response_model=list[TravelMemoryResponse],
    summary="Extract and sync memories from completed-trip feedback",
)
def sync_memories(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[TravelMemoryResponse]:
    """Process all completed-trip feedback entries into structured travel memories."""
    return sync_memories_from_all_completed_feedback(db, current_user)


@router.patch(
    "/{memory_id}",
    response_model=TravelMemoryResponse,
    summary="Edit or toggle a learned preference",
)
def edit_memory(
    memory_id: int,
    payload: TravelMemoryUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TravelMemoryResponse:
    """Correct or pause/resume an existing travel memory."""
    return update_memory(db, current_user, memory_id, payload)


@router.delete(
    "/{memory_id}",
    response_model=MessageResponse,
    summary="Delete a learned preference",
)
def remove_memory(
    memory_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Permanently remove a learned preference owned by the user."""
    delete_memory(db, current_user, memory_id)
    return MessageResponse(message="Travel memory deleted.")
