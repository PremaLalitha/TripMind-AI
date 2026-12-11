"""LangGraph multi-step travel assistant workflow (Phase 7).

Manages domain validation, requirement extraction without repeating answered
questions, local travel info lookup, and Llama response generation.
"""

from __future__ import annotations

import re
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from backend.ai.ollama_client import generate_travel_reply
from backend.ai.prompts import build_travel_system_prompt
from backend.ai.travel_tools import lookup_destination_info
from backend.config import Settings
from backend.services.domain_validator import REDIRECT_MESSAGE, validate_travel_domain

REQUIRED_SLOTS_ORDER = [
    "destination",
    "origin",
    "duration_days",
    "budget_amount",
    "travellers_count",
    "interests",
    "transport_preference",
]

SLOT_LABELS = {
    "destination": "destination they want to visit",
    "origin": "starting city/location they are travelling from",
    "duration_days": "number of days (or travel dates) for the trip",
    "budget_amount": "approximate total budget",
    "travellers_count": "number of travellers",
    "interests": "travel interests or preferred experiences (e.g. nature, heritage, beaches, food)",
    "transport_preference": "preferred mode of transport (e.g. train, flight, bus, car)",
}

WORD_NUMBERS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "twelve": 12,
    "fourteen": 14,
}

KNOWN_INTEREST_KEYWORDS = [
    "nature",
    "backwaters",
    "hills",
    "hill station",
    "beaches",
    "beach",
    "heritage",
    "history",
    "temples",
    "adventure",
    "trekking",
    "wildlife",
    "food",
    "relaxation",
    "shopping",
    "photography",
]

KNOWN_TRANSPORTS = ["train", "flight", "bus", "car", "cab", "bike", "self-drive"]


class TravelWorkflowState(TypedDict, total=False):
    """State passed across LangGraph nodes for a single conversational turn."""

    user_message: str
    conversation_history: list[dict[str, str]]
    collected_requirements: dict[str, Any]
    profile_context: dict[str, Any]
    active_memories: list[dict[str, Any]]
    last_asked_field: str | None
    is_travel_domain: bool
    validation_reason: str
    missing_requirements: list[str]
    next_question_field: str | None
    current_stage: str
    travel_tool_notes: str
    memory_recall_prompt: str | None
    preference_override: str | None
    assistant_reply: str
    model_used: str | None


def _parse_word_or_digit(token: str) -> int | None:
    cleaned = token.strip().lower()
    if cleaned.isdigit():
        return int(cleaned)
    return WORD_NUMBERS.get(cleaned)


def extract_requirements_from_text(
    message: str,
    existing: dict[str, Any],
    last_asked_field: str | None = None,
) -> dict[str, Any]:
    """Deterministically extract trip requirements from natural user replies."""
    updated = dict(existing)
    text = message.strip()
    lowered = text.lower()

    # 1. Destination extraction
    dest_match = re.search(
        r"\b(?:visit|go to|travel to|trip to|plan(?:ning)?(?: a trip)? to)\s+([A-Za-z][A-Za-z\s-]{1,35}?)(?=\s+(?:from|for|with|in|on|by)\b|[.,!?]|$)",
        text,
        flags=re.IGNORECASE,
    )
    if dest_match:
        updated["destination"] = dest_match.group(1).strip().title()
    elif last_asked_field == "destination" and not updated.get("destination"):
        candidate = re.sub(r"[^A-Za-z\s-]", "", text).strip()
        if 2 <= len(candidate) <= 40:
            updated["destination"] = candidate.title()

    # 2. Origin extraction
    origin_match = re.search(
        r"\b(?:from|starting from|departing from|travelling from|traveling from)\s+([A-Za-z][A-Za-z\s-]{1,35}?)(?=\s+(?:to|for|with|in|on|by)\b|[.,!?]|$)",
        text,
        flags=re.IGNORECASE,
    )
    if origin_match:
        updated["origin"] = origin_match.group(1).strip().title()
    elif last_asked_field == "origin" and not updated.get("origin"):
        candidate = re.sub(r"[^A-Za-z\s-]", "", text).strip()
        if 2 <= len(candidate) <= 40:
            updated["origin"] = candidate.title()

    # 3. Duration extraction (supports "4 days", "four days", or short reply when asked)
    days_match = re.search(
        r"\b(\d+|one|two|three|four|five|six|seven|eight|nine|ten|twelve|fourteen)\s*(?:days?|nights?)\b",
        lowered,
    )
    if days_match:
        parsed_days = _parse_word_or_digit(days_match.group(1))
        if parsed_days and 1 <= parsed_days <= 60:
            updated["duration_days"] = parsed_days
    elif last_asked_field == "duration_days" and not updated.get("duration_days"):
        parsed_days = _parse_word_or_digit(lowered.rstrip(".!"))
        if parsed_days and 1 <= parsed_days <= 60:
            updated["duration_days"] = parsed_days

    # 4. Budget extraction
    budget_match = re.search(
        r"(?:budget(?:\s+is|\s+of)?\s*|around\s+|rs\.?\s*|inr\s*|₹\s*|\$\s*)(\d[\d,]{2,7})(?:\s*(?:k|inr|rs|usd))?",
        lowered,
    )
    if budget_match:
        amount = int(budget_match.group(1).replace(",", ""))
        if "k" in budget_match.group(0).lower() and amount < 1000:
            amount *= 1000
        updated["budget_amount"] = float(amount)
    elif last_asked_field == "budget_amount" and not updated.get("budget_amount"):
        plain_num = re.search(r"(\d[\d,]{2,7})", lowered)
        if plain_num:
            updated["budget_amount"] = float(plain_num.group(1).replace(",", ""))

    # 5. Travellers count extraction
    travellers_match = re.search(
        r"\b(\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s*(?:people|persons|travellers|travelers|adults|friends|members)\b",
        lowered,
    )
    if travellers_match:
        count = _parse_word_or_digit(travellers_match.group(1))
        if count and 1 <= count <= 50:
            updated["travellers_count"] = count
    elif "solo" in lowered:
        updated["travellers_count"] = 1
    elif "couple" in lowered:
        updated["travellers_count"] = 2
    elif last_asked_field == "travellers_count" and not updated.get("travellers_count"):
        count = _parse_word_or_digit(lowered.rstrip(".!"))
        if count and 1 <= count <= 50:
            updated["travellers_count"] = count

    # 6. Interests extraction
    found_interests = [kw for kw in KNOWN_INTEREST_KEYWORDS if kw in lowered]
    if found_interests:
        current_interests = list(updated.get("interests") or [])
        for item in found_interests:
            if item not in current_interests:
                current_interests.append(item)
        updated["interests"] = current_interests
    elif last_asked_field == "interests" and not updated.get("interests"):
        parts = [p.strip().lower() for p in re.split(r",|and", text) if p.strip()]
        if parts:
            updated["interests"] = parts[:5]

    # 7. Transport preference extraction
    for transport in KNOWN_TRANSPORTS:
        if re.search(rf"\b{re.escape(transport)}\b", lowered):
            updated["transport_preference"] = transport
            break

    return updated


def compute_missing_requirements(requirements: dict[str, Any]) -> list[str]:
    """Return ordered list of unanswered trip requirement slots."""
    missing: list[str] = []
    for slot in REQUIRED_SLOTS_ORDER:
        val = requirements.get(slot)
        if val is None or (isinstance(val, (list, str)) and len(val) == 0):
            missing.append(slot)
    return missing


def _validate_domain_node(state: TravelWorkflowState) -> TravelWorkflowState:
    has_context = bool(state.get("collected_requirements")) or len(
        state.get("conversation_history") or []
    ) > 0
    result = validate_travel_domain(
        state["user_message"],
        has_active_travel_context=has_context,
    )
    return {
        "is_travel_domain": result.is_travel_domain,
        "validation_reason": result.reason,
    }


def _route_after_validation(state: TravelWorkflowState) -> str:
    return "extract_requirements" if state.get("is_travel_domain") else "domain_redirect"


def _domain_redirect_node(state: TravelWorkflowState) -> TravelWorkflowState:
    return {
        "assistant_reply": REDIRECT_MESSAGE,
        "model_used": None,
        "missing_requirements": compute_missing_requirements(
            state.get("collected_requirements") or {}
        ),
        "next_question_field": None,
    }


def _detect_preference_override(message: str) -> str | None:
    """Detect when the user explicitly overrides a learned past-trip preference."""
    lowered = message.lower()
    override_patterns = (
        r"\boverride\b",
        r"\bignore\s+(?:old|previous|past)\s+preference",
        r"\bthis\s+time\s+(?:i\s+want|make\s+it|prefer)\s+(?:fast|packed|more\s+destinations|long\s+drive|luxury)",
        r"\bno,?\s+(?:i\s+want|make\s+it)\s+(?:fast-?paced|packed|busy|more\s+places)",
        r"\bdon'?t\s+use\s+(?:old|previous)\s+preferences",
    )
    for pat in override_patterns:
        if re.search(pat, lowered):
            return message.strip()
    return None


def _extract_requirements_node(state: TravelWorkflowState) -> TravelWorkflowState:
    updated = extract_requirements_from_text(
        message=state["user_message"],
        existing=state.get("collected_requirements") or {},
        last_asked_field=state.get("last_asked_field"),
    )
    override_note = _detect_preference_override(state["user_message"])
    if override_note:
        updated["preference_override"] = override_note

    missing = compute_missing_requirements(updated)
    next_field = missing[0] if missing else None
    stage = "requirement_collection" if missing else "destination_understanding"
    return {
        "collected_requirements": updated,
        "missing_requirements": missing,
        "next_question_field": next_field,
        "current_stage": stage,
        "preference_override": override_note or updated.get("preference_override"),
    }


def _build_memory_recall_prompt(
    memories: list[dict[str, Any]],
    collected: dict[str, Any],
) -> str | None:
    """Build a personalized Module 8 recall prompt citing the previous completed trip."""
    if not memories or collected.get("_memory_acknowledged"):
        return None
    if not collected.get("destination"):
        return None

    source_trips = [m["source_trip"] for m in memories if m.get("source_trip")]
    trip_ref = f"your previous {source_trips[0]} trip" if source_trips else "your previous trips"

    positives = [m["preference_value"] for m in memories if m.get("polarity") == "positive"]
    negatives = [m["preference_value"] for m in memories if m.get("polarity") == "negative"]

    highlights = []
    if positives:
        highlights.append(positives[0])
    if negatives:
        highlights.append(negatives[0])
    summary_text = " and ".join(highlights) if highlights else "your past travel preferences"

    return (
        f"Based on {trip_ref}, I remember you {summary_text}. "
        f"Would you prefer a relaxed itinerary with fewer destinations this time (you can override this anytime)?"
    )


def _retrieve_memories_node(state: TravelWorkflowState) -> TravelWorkflowState:
    memories = state.get("active_memories") or []
    collected = dict(state.get("collected_requirements") or {})
    recall_prompt = _build_memory_recall_prompt(memories, collected)
    if recall_prompt:
        collected["_memory_acknowledged"] = True
    return {
        "collected_requirements": collected,
        "memory_recall_prompt": recall_prompt,
    }


def _travel_info_tool_node(state: TravelWorkflowState) -> TravelWorkflowState:
    destination = (state.get("collected_requirements") or {}).get("destination")
    return {"travel_tool_notes": lookup_destination_info(destination)}


def _build_generate_node(settings: Settings | None):
    def _generate_response_node(state: TravelWorkflowState) -> TravelWorkflowState:
        collected = state.get("collected_requirements") or {}
        missing = state.get("missing_requirements") or []
        next_field = state.get("next_question_field")
        memories = state.get("active_memories") or []
        profile = state.get("profile_context") or {}

        context_lines = [
            f"Current planning stage: {state.get('current_stage', 'requirement_collection')}",
            f"Already collected requirements (DO NOT re-ask these): {collected}",
            f"Still unanswered requirements: {missing}",
            f"Traveller profile summary: {profile}",
            f"Travel tool reference: {state.get('travel_tool_notes', '')}",
        ]
        if memories:
            memory_summary = "; ".join(
                f"[{m.get('polarity')}] {m.get('preference_value')}"
                + (f" (from {m['source_trip']})" if m.get("source_trip") else "")
                for m in memories
            )
            context_lines.append(
                f"Learned preferences from past completed trips: {memory_summary}"
            )
        if state.get("preference_override"):
            context_lines.append(
                f"User explicitly OVERRODE past preferences for this trip: {state['preference_override']}. Follow their new preference."
            )
        if state.get("memory_recall_prompt"):
            context_lines.append(
                f"IMPORTANT — Include this memory recall check at the start of your reply: \"{state['memory_recall_prompt']}\""
            )

        if next_field:
            context_lines.append(
                f"Instruction: Acknowledge the user's latest message naturally in 1 sentence, "
                f"and ask ONLY ONE clear follow-up question for: {SLOT_LABELS[next_field]}."
            )
        else:
            context_lines.append(
                "Instruction: All core trip requirements are collected! Summarize the trip "
                "requirements concisely, highlight any relevant destination notes (or past trip "
                "preferences if present), and invite the user to proceed to Step-by-Step "
                "Itinerary Generation or modify any detail."
            )

        system_prompt = build_travel_system_prompt("\n".join(context_lines))
        history = list(state.get("conversation_history") or [])
        history.append({"role": "user", "content": state["user_message"]})

        reply = generate_travel_reply(
            messages=history,
            system_prompt=system_prompt,
            settings=settings,
            temperature=0.25,
        )
        return {
            "assistant_reply": reply["content"],
            "model_used": reply["model"],
        }

    return _generate_response_node


def build_travel_workflow(settings: Settings | None = None):
    """Compile the LangGraph StateGraph for travel conversations."""
    graph = StateGraph(TravelWorkflowState)
    graph.add_node("validate_domain", _validate_domain_node)
    graph.add_node("domain_redirect", _domain_redirect_node)
    graph.add_node("extract_requirements", _extract_requirements_node)
    graph.add_node("retrieve_memories", _retrieve_memories_node)
    graph.add_node("travel_info_tool", _travel_info_tool_node)
    graph.add_node("generate_response", _build_generate_node(settings))

    graph.add_edge(START, "validate_domain")
    graph.add_conditional_edges(
        "validate_domain",
        _route_after_validation,
        {
            "extract_requirements": "extract_requirements",
            "domain_redirect": "domain_redirect",
        },
    )
    graph.add_edge("domain_redirect", END)
    graph.add_edge("extract_requirements", "retrieve_memories")
    graph.add_edge("retrieve_memories", "travel_info_tool")
    graph.add_edge("travel_info_tool", "generate_response")
    graph.add_edge("generate_response", END)

    return graph.compile()


def run_travel_workflow(
    initial_state: TravelWorkflowState,
    settings: Settings | None = None,
) -> TravelWorkflowState:
    """Execute one conversational turn through the compiled LangGraph workflow."""
    compiled = build_travel_workflow(settings=settings)
    return compiled.invoke(initial_state)
