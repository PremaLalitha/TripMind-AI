"""Lightweight local travel information tools for the LangGraph workflow.

Provides structured destination reference notes and map coordinates without
claiming real-time booking availability, live ticket prices, or live weather.
"""

from typing import Any

DESTINATION_KNOWLEDGE_BASE: dict[str, dict[str, Any]] = {
    "kerala": {
        "name": "Kerala",
        "region": "South India",
        "lat": 10.0889,
        "lng": 77.0595,
        "highlights": ["Kochi (Fort Kochi)", "Munnar tea gardens", "Alleppey backwaters", "Thekkady", "Varkala"],
        "typical_pace_note": "Covering multiple regions (hills + backwaters + coast) involves 3-5 hour road transfers.",
        "best_season": "October to March (pleasant weather); June to September for monsoon greenery.",
        "tags": ["nature", "backwaters", "hills", "relaxed"],
    },
    "ooty": {
        "name": "Ooty",
        "region": "Nilgiri Hills, Tamil Nadu",
        "lat": 11.4102,
        "lng": 76.6950,
        "highlights": ["Botanical Gardens", "Ooty Lake", "Doddabetta Peak", "Nilgiri Mountain Railway", "Coonoor"],
        "typical_pace_note": "Compact hill station well suited for a relaxed 2-4 day trip with short local drives.",
        "best_season": "October to June (cool hill climate); avoid heavy peak weekend traffic if preferring quiet.",
        "tags": ["nature", "hill station", "relaxed", "scenic"],
    },
    "goa": {
        "name": "Goa",
        "region": "West Coast, India",
        "lat": 15.2993,
        "lng": 74.1240,
        "highlights": ["North Goa forts & beaches", "Old Goa heritage churches", "South Goa quiet beaches", "Dudhsagar area"],
        "typical_pace_note": "Choosing either North or South Goa as a base reduces cross-state travel fatigue.",
        "best_season": "November to February for dry beach weather.",
        "tags": ["beach", "heritage", "food", "relaxation"],
    },
    "munnar": {
        "name": "Munnar",
        "region": "Western Ghats, Kerala",
        "lat": 10.0889,
        "lng": 77.0595,
        "highlights": ["Eravikulam National Park", "Tea Museum", "Mattupetty Dam", "Top Station"],
        "typical_pace_note": "Winding hill roads; spacing 2-3 nearby viewpoints per day keeps the pace comfortable.",
        "best_season": "September to March.",
        "tags": ["nature", "hills", "photography", "relaxed"],
    },
    "jaipur": {
        "name": "Jaipur",
        "region": "Rajasthan, India",
        "lat": 26.9124,
        "lng": 75.7873,
        "highlights": ["Amber Fort", "City Palace", "Hawa Mahal", "Jantar Mantar", "Nahargarh Fort"],
        "typical_pace_note": "Major heritage forts are clustered within 30-45 minutes of the city center.",
        "best_season": "October to March (warm daytime temperatures in summer).",
        "tags": ["heritage", "history", "photography", "food"],
    },
    "coorg": {
        "name": "Coorg (Kodagu)",
        "region": "Karnataka, India",
        "lat": 12.4244,
        "lng": 75.7382,
        "highlights": ["Abbey Falls", "Raja's Seat", "Coffee plantations", "Dubare Elephant Camp", "Talacauvery"],
        "typical_pace_note": "Ideal for quiet nature stays and plantation walks with short local drives.",
        "best_season": "October to March.",
        "tags": ["nature", "hills", "relaxed", "wildlife"],
    },
}


def lookup_destination_info(destination: str | None) -> str:
    """Return reference notes for a destination with an explicit estimate disclaimer."""
    if not destination:
        return (
            "No destination selected yet. Ask the traveller where they would like to go "
            "before offering destination-specific suggestions."
        )

    key = destination.strip().lower()
    for known_key, info in DESTINATION_KNOWLEDGE_BASE.items():
        if known_key in key:
            highlights = ", ".join(info["highlights"])
            return (
                f"Reference notes for {destination} ({info['region']}): "
                f"Key areas: {highlights}. "
                f"Pace guidance: {info['typical_pace_note']} "
                f"Typical season: {info['best_season']} "
                "(Note: General reference info only, not live weather or live pricing.)"
            )

    return (
        f"Destination noted: {destination}. Provide general travel guidance and label all "
        "costs, travel times, and seasonal notes as approximate estimates rather than live data."
    )


def get_destination_coordinates(destination: str | None) -> dict[str, Any] | None:
    """Return known latitude/longitude for optional Leaflet/OpenStreetMap display."""
    if not destination:
        return None
    key = destination.strip().lower()
    for known_key, info in DESTINATION_KNOWLEDGE_BASE.items():
        if known_key in key:
            return {"name": info["name"], "lat": info["lat"], "lng": info["lng"]}
    return None


def get_discovery_catalog() -> list[dict[str, Any]]:
    """Return destination catalog items for the Destination Discovery page."""
    return [
        {
            "key": k,
            "name": v["name"],
            "region": v["region"],
            "lat": v["lat"],
            "lng": v["lng"],
            "highlights": v["highlights"],
            "typical_pace_note": v["typical_pace_note"],
            "best_season": v["best_season"],
            "tags": v["tags"],
        }
        for k, v in DESTINATION_KNOWLEDGE_BASE.items()
    ]
