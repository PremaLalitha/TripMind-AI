"""Backend travel-domain validation (Section 6).

Enforces travel-only assistance in Python before invoking the LLM.
"""

from dataclasses import dataclass
import re

TRAVEL_KEYWORDS = {
    "trip",
    "travel",
    "tour",
    "visit",
    "vacation",
    "holiday",
    "itinerary",
    "destination",
    "destinations",
    "place",
    "places",
    "sightseeing",
    "attraction",
    "attractions",
    "hotel",
    "homestay",
    "hostel",
    "resort",
    "stay",
    "accommodation",
    "flight",
    "train",
    "bus",
    "cab",
    "taxi",
    "car",
    "route",
    "routes",
    "transport",
    "budget",
    "cost",
    "expense",
    "expenses",
    "packing",
    "pack",
    "luggage",
    "weather",
    "climate",
    "season",
    "beach",
    "mountain",
    "hill",
    "hills",
    "backwater",
    "backwaters",
    "temple",
    "museum",
    "trek",
    "nature",
    "relax",
    "relaxed",
    "days",
    "day",
    "nights",
    "week",
    "weekend",
    "solo",
    "family",
    "friends",
    "honeymoon",
    "visa",
    "passport",
    "airport",
    "station",
    "plan",
    "planning",
    "recommend",
    "recommendation",
    "kerala",
    "ooty",
    "goa",
    "munnar",
    "alleppey",
    "kochi",
    "chennai",
    "bangalore",
    "bengaluru",
    "jaipur",
    "manali",
    "shimla",
    "ladakh",
    "paris",
    "tokyo",
    "bali",
}

NON_TRAVEL_STRONG_PATTERNS = (
    r"\b(python|javascript|java|c\+\+|html|css|sql|react|fastapi|code|program|script|algorithm|debug|bug)\b",
    r"\b(solve|equation|derivative|integral|matrix|calculus|algebra|theorem)\b",
    r"\b(stock market|crypto|bitcoin|trading|mutual fund|tax return)\b",
    r"\b(diagnose|prescription|medication|symptom|chest pain)\b",
    r"\b(essay|homework|assignment|resume|cover letter|interview question)\b",
)

SHORT_CONTEXT_ANSWER_PATTERN = re.compile(
    r"^(\d+\s*(days?|nights?|weeks?|people|travellers?|travelers?|inr|rs|usd|\$)?|yes|no|sure|okay|ok|"
    r"relaxed|moderate|fast|budget|mid-range|luxury|train|bus|flight|car|homestay|hotel|hostel|"
    r"[a-zA-Z\s,.-]{2,40})$",
    flags=re.IGNORECASE,
)

REDIRECT_MESSAGE = (
    "I am AI Travel Sidekick, so I can only help with travel-related requests such as "
    "trip planning, destinations, routes, accommodation, attractions, travel budgets, "
    "packing, and travel weather. Please ask a travel question or share where you'd like to go!"
)


@dataclass(frozen=True)
class DomainValidationResult:
    """Outcome of backend travel-domain validation."""

    is_travel_domain: bool
    reason: str
    redirect_message: str | None = None


def validate_travel_domain(
    user_message: str,
    has_active_travel_context: bool = False,
) -> DomainValidationResult:
    """Validate in Python whether a user message belongs to the travel domain."""
    cleaned = user_message.strip()
    if not cleaned:
        return DomainValidationResult(
            is_travel_domain=False,
            reason="empty_message",
            redirect_message=REDIRECT_MESSAGE,
        )

    lowered = cleaned.lower()

    # Reject explicit non-travel technical/homework/medical/finance queries first
    for pattern in NON_TRAVEL_STRONG_PATTERNS:
        if re.search(pattern, lowered):
            # Allow if the user explicitly mentions travel context (e.g. "travel budget")
            tokens = set(re.findall(r"[a-z]+", lowered))
            if not (tokens & {"trip", "travel", "itinerary", "vacation", "holiday", "destination"}):
                return DomainValidationResult(
                    is_travel_domain=False,
                    reason="non_travel_topic_detected",
                    redirect_message=REDIRECT_MESSAGE,
                )

    tokens = set(re.findall(r"[a-z]+", lowered))
    if tokens & TRAVEL_KEYWORDS:
        return DomainValidationResult(is_travel_domain=True, reason="travel_keyword_matched")

    # Allow concise conversational answers (e.g. "Chennai", "4 days", "20000") inside an active trip chat
    if has_active_travel_context and SHORT_CONTEXT_ANSWER_PATTERN.match(cleaned):
        return DomainValidationResult(
            is_travel_domain=True,
            reason="active_travel_conversation_followup",
        )

    return DomainValidationResult(
        is_travel_domain=False,
        reason="no_travel_intent_detected",
        redirect_message=REDIRECT_MESSAGE,
    )
