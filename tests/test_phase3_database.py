"""Automated tests for Phase 3: SQLite schema, foreign keys, and ORM relationships."""

from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from backend.database import Base, init_db
from backend.main import app
from backend.models import (
    Conversation,
    Feedback,
    Itinerary,
    Message,
    TravelMemory,
    TravellerProfile,
    Trip,
    User,
)

EXPECTED_TABLES = {
    "users",
    "traveller_profiles",
    "trips",
    "conversations",
    "messages",
    "itineraries",
    "feedback",
    "travel_memories",
}


@pytest.fixture()
def db_session(tmp_path: Path):
    """Provide an isolated temporary SQLite database session for each test."""
    db_file = tmp_path / "test_travel.db"
    test_engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
    )
    init_db(target_engine=test_engine)
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    session = TestingSession()
    try:
        yield session, test_engine
    finally:
        session.close()
        test_engine.dispose()


def test_all_eight_tables_created(db_session) -> None:
    """Verify all 8 relational tables exist in the initialized SQLite database."""
    _session, test_engine = db_session
    inspector = inspect(test_engine)
    actual_tables = set(inspector.get_table_names())
    assert EXPECTED_TABLES.issubset(actual_tables)


def test_sqlite_foreign_keys_enforced(db_session) -> None:
    """Verify PRAGMA foreign_keys is enabled and invalid FKs are rejected."""
    session, _engine = db_session
    fk_status = session.execute(text("PRAGMA foreign_keys")).scalar()
    assert fk_status == 1

    orphan_trip = Trip(user_id=99999, title="Invalid Trip", destination="Ooty")
    session.add(orphan_trip)
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()


def test_full_relational_workflow_and_cascade(db_session) -> None:
    """Verify creating linked records across all 8 tables and cascading deletes."""
    session, _engine = db_session

    user = User(
        email="arun@example.com",
        username="arun_travels",
        password_hash="hashed_secret",
    )
    session.add(user)
    session.flush()

    profile = TravellerProfile(
        user_id=user.id,
        full_name="Arun Kumar",
        starting_location="Chennai",
        preferred_interests=["nature", "hill_stations"],
        preferred_pace="relaxed",
        budget_preference="budget",
        accommodation_preference="homestay",
        transport_preference="train",
    )
    trip = Trip(
        user_id=user.id,
        title="Kerala Backwaters & Hills",
        destination="Kerala",
        origin="Chennai",
        start_date=date(2026, 12, 20),
        end_date=date(2026, 12, 23),
        duration_days=4,
        travellers_count=2,
        budget_amount=20000.0,
        interests=["nature", "backwaters"],
        status="completed",
    )
    session.add_all([profile, trip])
    session.flush()

    conversation = Conversation(
        user_id=user.id,
        trip_id=trip.id,
        title="Kerala Trip Planning",
        current_stage="final_approval",
        collected_requirements={"destination": "Kerala", "origin": "Chennai", "days": 4},
    )
    session.add(conversation)
    session.flush()

    msg_user = Message(conversation_id=conversation.id, role="user", content="I want to visit Kerala.")
    msg_ai = Message(
        conversation_id=conversation.id,
        role="assistant",
        content="Great! Where will you be travelling from?",
    )
    itinerary = Itinerary(
        trip_id=trip.id,
        version=1,
        title="4-Day Relaxed Kerala Plan",
        total_estimated_cost=18500.0,
        cost_notes="Estimated budget only; live booking prices may vary.",
        day_plans=[
            {
                "day_number": 1,
                "destination": "Kochi",
                "places_to_visit": ["Fort Kochi"],
                "activities": ["Sunset walk"],
                "approx_travel_time": "1 hr",
                "estimated_expenses": 4000.0,
                "rest_periods": "Afternoon rest",
            }
        ],
        is_approved=True,
    )
    feedback = Feedback(
        user_id=user.id,
        trip_id=trip.id,
        overall_rating=4,
        enjoyed_places=["Munnar tea gardens"],
        disliked_activities=["Long bus transfer"],
        journey_tiring=True,
        itinerary_too_busy=False,
        budget_realistic=True,
        accommodation_satisfactory=True,
        preferred_changes="Shorter travel legs next time",
        is_completed_trip_evidence=True,
    )
    session.add_all([msg_user, msg_ai, itinerary, feedback])
    session.flush()

    memory = TravelMemory(
        user_id=user.id,
        source_feedback_id=feedback.id,
        preference_category="journey_duration",
        preference_value="prefers shorter journeys",
        polarity="negative",
        confidence=0.9,
    )
    session.add(memory)
    session.commit()

    # Verify ORM relationships navigate cleanly
    session.refresh(user)
    assert user.profile is not None
    assert user.profile.starting_location == "Chennai"
    assert len(user.trips) == 1
    assert len(user.trips[0].itineraries) == 1
    assert len(user.conversations) == 1
    assert len(user.conversations[0].messages) == 2
    assert len(user.feedback_entries) == 1
    assert len(user.feedback_entries[0].derived_memories) == 1
    assert user.travel_memories[0].preference_value == "prefers shorter journeys"

    # Verify deleting the user cascades cleanly across dependent tables
    session.delete(user)
    session.commit()

    assert session.query(User).count() == 0
    assert session.query(TravellerProfile).count() == 0
    assert session.query(Trip).count() == 0
    assert session.query(Itinerary).count() == 0
    assert session.query(Conversation).count() == 0
    assert session.query(Message).count() == 0
    assert session.query(Feedback).count() == 0
    assert session.query(TravelMemory).count() == 0


def test_app_startup_initializes_database_and_health_reports_db() -> None:
    """Verify FastAPI lifespan runs init_db() and /api/health checks DB."""
    with TestClient(app) as client:
        response = client.get("/api/health")
        assert response.status_code == 200
        payload = response.json()
        assert payload["status"] == "healthy"
        assert payload["database"] == "connected"
