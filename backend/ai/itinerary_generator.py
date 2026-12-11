"""Llama-powered day-wise itinerary generation and single-day regeneration (Phase 8)."""

from __future__ import annotations

import json
from typing import Any

from pydantic import ValidationError

from backend.ai.ollama_client import (
    OllamaServiceError,
    extract_json_object,
    generate_travel_reply,
)
from backend.ai.prompts import build_travel_system_prompt
from backend.ai.travel_tools import lookup_destination_info
from backend.config import Settings
from backend.schemas.trip import DayPlanItem, GeneratedItineraryPayload

ESTIMATED_COST_DISCLAIMER = (
    "Estimated costs only for planning guidance; verify live transport fares, "
    "accommodation availability, and entry fees before booking."
)


def _normalize_day_plans(
    raw_days: list[Any],
    expected_days: int,
    fallback_destination: str,
) -> list[dict[str, Any]]:
    """Validate and normalize Llama-generated day plans against DayPlanItem schema."""
    normalized: list[dict[str, Any]] = []
    for idx, item in enumerate(raw_days[:expected_days], start=1):
        if not isinstance(item, dict):
            continue
        candidate = {
            "day_number": int(item.get("day_number") or idx),
            "destination": str(item.get("destination") or fallback_destination).strip(),
            "places_to_visit": [str(p).strip() for p in (item.get("places_to_visit") or []) if str(p).strip()],
            "activities": [str(a).strip() for a in (item.get("activities") or []) if str(a).strip()],
            "approx_travel_time": str(item.get("approx_travel_time") or "Approx. 1-2 hours local travel").strip(),
            "estimated_expenses": float(item.get("estimated_expenses") or 0.0),
            "rest_periods": str(item.get("rest_periods") or "Evening rest period").strip(),
        }
        validated = DayPlanItem.model_validate(candidate)
        normalized.append(validated.model_dump())

    if not normalized:
        raise OllamaServiceError("Llama returned an itinerary without valid day_plans.")
    return normalized


def generate_itinerary_with_llama(
    trip_context: dict[str, Any],
    profile_context: dict[str, Any],
    active_memories: list[dict[str, Any]],
    feedback_note: str | None = None,
    settings: Settings | None = None,
) -> dict[str, Any]:
    """Generate a structured day-wise itinerary using local Llama via Ollama."""
    destination = trip_context.get("destination", "Destination")
    duration_days = int(trip_context.get("duration_days") or 3)
    tool_notes = lookup_destination_info(destination)

    memory_lines = (
        "\n".join(
            f"- [{m['polarity']}] ({m['category']}): {m['preference_value']}"
            + (f" (learned from {m['source_trip']})" if m.get("source_trip") else "")
            for m in active_memories
        )
        if active_memories
        else "None yet (first trip / no prior completed-trip memories)."
    )

    adaptation_instruction = (
        "CRITICAL ADAPTATION REQUIREMENT: Adapt day pacing, number of stops per day, "
        "travel duration, and stay/activity choices to respect the learned travel memories above. "
        "In 'rationale', explicitly cite which learned preferences and past trip feedback shaped "
        "each recommendation (and why)."
        if active_memories
        else "In 'rationale', explain clearly why these destinations, pace, and activities fit the stated requirements."
    )

    prompt = f"""Generate a concise, realistic day-wise travel itinerary in VALID JSON ONLY.

Trip details:
- Destination: {destination}
- Starting location (origin): {trip_context.get('origin') or 'Not specified'}
- Duration (days): {duration_days}
- Travellers: {trip_context.get('travellers_count', 1)}
- Total Budget ({trip_context.get('currency', 'INR')}): {trip_context.get('budget_amount') or 'Flexible / estimate modestly'}
- Interests: {trip_context.get('interests') or []}
- Transport preference: {trip_context.get('transport_preference') or 'Not specified'}
- Accommodation preference: {trip_context.get('accommodation_preference') or 'Not specified'}

Traveller profile:
{json.dumps(profile_context, default=str)}

Learned Travel Memories from past completed trips:
{memory_lines}

Reference destination notes:
{tool_notes}

{adaptation_instruction}

{f'User modification / alternative / override note: {feedback_note}' if feedback_note else ''}

Output ONLY a single JSON object matching this exact structure:
{{
  "title": "Short trip itinerary title",
  "summary": "2 concise sentences tailored to the traveller",
  "rationale": "Explain clearly why these destinations, pace, and activities were chosen (explicitly referencing learned preferences/past feedback if present)",
  "day_plans": [
    {{
      "day_number": 1,
      "destination": "City or area for this day",
      "places_to_visit": ["Place A", "Place B"],
      "activities": ["Activity 1", "Activity 2"],
      "approx_travel_time": "e.g. 2 hours local drive",
      "estimated_expenses": 3500,
      "rest_periods": "e.g. Afternoon check-in & 2-hour break"
    }}
  ]
}}

Create exactly {duration_days} items in day_plans (day_number 1 through {duration_days}). Keep place/activity names concise.
Remember: all expenses are approximate estimates in {trip_context.get('currency', 'INR')}, never live prices.
"""

    system_prompt = build_travel_system_prompt(
        "You are generating structured JSON travel itineraries. Output valid JSON only."
    )

    raw_reply = generate_travel_reply(
        messages=[{"role": "user", "content": prompt}],
        system_prompt=system_prompt,
        settings=settings,
        temperature=0.2,
        json_mode=True,
    )

    parsed = extract_json_object(raw_reply["content"])
    if parsed is None or "day_plans" not in parsed:
        # One concise repair attempt if Llama added extra prose or missed JSON formatting
        repair_reply = generate_travel_reply(
            messages=[
                {"role": "user", "content": prompt},
                {"role": "assistant", "content": raw_reply["content"]},
                {
                    "role": "user",
                    "content": "Convert your previous answer into ONLY a valid JSON object with keys: title, summary, rationale, day_plans. Do not include any commentary.",
                },
            ],
            system_prompt=system_prompt,
            settings=settings,
            temperature=0.1,
        )
        parsed = extract_json_object(repair_reply["content"])

    if parsed is None:
        raise OllamaServiceError(
            "Llama did not return valid JSON for the itinerary. Please retry generation."
        )

    try:
        day_plans = _normalize_day_plans(
            parsed.get("day_plans") or [],
            expected_days=duration_days,
            fallback_destination=destination,
        )
        validated_payload = GeneratedItineraryPayload(
            title=str(parsed.get("title") or f"{duration_days}-Day {destination} Itinerary").strip(),
            summary=str(parsed.get("summary") or f"Personalized {duration_days}-day plan for {destination}.").strip(),
            rationale=str(
                parsed.get("rationale")
                or "Planned around the stated trip requirements and travel pace."
            ).strip(),
            day_plans=[DayPlanItem(**d) for d in day_plans],
        )
    except (ValidationError, ValueError, TypeError) as exc:
        raise OllamaServiceError(f"Generated itinerary failed validation: {exc}") from exc

    total_cost = round(sum(d.estimated_expenses for d in validated_payload.day_plans), 2)
    return {
        "title": validated_payload.title,
        "summary": validated_payload.summary,
        "rationale": validated_payload.rationale,
        "day_plans": [d.model_dump() for d in validated_payload.day_plans],
        "total_estimated_cost": total_cost,
        "cost_notes": ESTIMATED_COST_DISCLAIMER,
        "model": raw_reply["model"],
    }


def regenerate_day_with_llama(
    trip_context: dict[str, Any],
    existing_day_plans: list[dict[str, Any]],
    target_day_number: int,
    instruction: str,
    active_memories: list[dict[str, Any]],
    settings: Settings | None = None,
) -> dict[str, Any]:
    """Regenerate a single day inside an existing itinerary using local Llama."""
    destination = trip_context.get("destination", "Destination")
    memory_lines = (
        ", ".join(m["preference_value"] for m in active_memories)
        if active_memories
        else "None"
    )

    prompt = f"""Regenerate ONLY Day {target_day_number} of this {destination} itinerary in VALID JSON ONLY.

Current full itinerary:
{json.dumps(existing_day_plans, indent=2)}

User request for Day {target_day_number}:
"{instruction}"

Learned traveller preferences: {memory_lines}
Currency: {trip_context.get('currency', 'INR')}

Return ONLY a single JSON object for Day {target_day_number}:
{{
  "day_number": {target_day_number},
  "destination": "City or area",
  "places_to_visit": ["Place 1", "Place 2"],
  "activities": ["Activity 1", "Activity 2"],
  "approx_travel_time": "e.g. 1.5 hours",
  "estimated_expenses": 3000,
  "rest_periods": "e.g. Unhurried afternoon break"
}}
"""
    system_prompt = build_travel_system_prompt(
        "Output valid JSON for a single itinerary day only."
    )
    raw_reply = generate_travel_reply(
        messages=[{"role": "user", "content": prompt}],
        system_prompt=system_prompt,
        settings=settings,
        temperature=0.25,
        json_mode=True,
    )
    parsed = extract_json_object(raw_reply["content"])
    if parsed is None:
        raise OllamaServiceError("Llama did not return valid JSON for day regeneration.")

    parsed["day_number"] = target_day_number
    normalized = _normalize_day_plans([parsed], expected_days=1, fallback_destination=destination)
    return {
        "day_plan": normalized[0],
        "model": raw_reply["model"],
    }
