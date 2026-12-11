"""ORM models for post-trip `feedback` and persistent `travel_memories`."""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.database import Base
from backend.models.user import utc_now


class Feedback(Base):
    """Post-trip evaluation submitted after a trip is completed."""

    __tablename__ = "feedback"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    trip_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("trips.id", ondelete="CASCADE"), nullable=False, index=True
    )
    overall_rating: Mapped[int] = mapped_column(Integer, nullable=False)
    enjoyed_places: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    disliked_activities: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    journey_tiring: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    itinerary_too_busy: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    budget_realistic: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    accommodation_satisfactory: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    preferred_changes: Mapped[str | None] = mapped_column(Text, nullable=True)
    free_text_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_completed_trip_evidence: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    user: Mapped["User"] = relationship(back_populates="feedback_entries")
    trip: Mapped["Trip"] = relationship(back_populates="feedback_entries")
    derived_memories: Mapped[list["TravelMemory"]] = relationship(back_populates="source_feedback")


class TravelMemory(Base):
    """Structured long-term travel preference learned from completed-trip feedback."""

    __tablename__ = "travel_memories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_feedback_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("feedback.id", ondelete="SET NULL"), nullable=True, index=True
    )
    preference_category: Mapped[str] = mapped_column(String(100), nullable=False)
    preference_value: Mapped[str] = mapped_column(String(255), nullable=False)
    polarity: Mapped[str] = mapped_column(String(20), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=0.8, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    user: Mapped["User"] = relationship(back_populates="travel_memories")
    source_feedback: Mapped["Feedback | None"] = relationship(back_populates="derived_memories")
