import os
import re
from datetime import date
from typing import Any, Dict, List

import requests

SERP_API_URL = "https://serpapi.com/search.json"


_DURATION_BY_CATEGORY = {
    "museum": "2-3 hours",
    "park": "1-2 hours",
    "landmark": "1-2 hours",
    "theme": "4-6 hours",
    "shopping": "2-4 hours",
}


def _extract_price_from_text(text: str) -> str:
    if not text:
        return "Estimated price unavailable"
    pattern = r"(?:\$|€|£|₹)\s?\d+[\d,]*(?:\.\d+)?"
    matches = re.findall(pattern, text)
    return matches[0] if matches else "Estimated price unavailable"


def _estimate_ticket_price(place_name: str, location: str, api_key: str) -> str:
    q = f"{place_name} {location} ticket price"
    params = {
        "engine": "google",
        "q": q,
        "hl": "en",
        "api_key": api_key,
    }
    try:
        response = requests.get(SERP_API_URL, params=params, timeout=20)
        response.raise_for_status()
        payload = response.json()

        answer_box = payload.get("answer_box", {})
        snippet = answer_box.get("snippet") or answer_box.get("answer") or ""
        price = _extract_price_from_text(snippet)
        if price != "Estimated price unavailable":
            return price

        for result in payload.get("organic_results", [])[:5]:
            price = _extract_price_from_text(result.get("snippet", ""))
            if price != "Estimated price unavailable":
                return price
    except Exception:
        pass

    return "Estimated price unavailable"


def fetch_attractions(
    location: str,
    interests: List[str],
    travel_date: date,
    top_k: int = 6,
) -> Dict[str, Any]:
    """Fetch attractions with ratings, estimated ticket price, and time required."""
    api_key = os.getenv("SERP_API_KEY")
    output: Dict[str, Any] = {
        "location": location,
        "travel_date": travel_date.isoformat(),
        "attractions": [],
        "notes": [],
    }

    if not api_key:
        output["notes"].append("SERP_API_KEY missing; attraction search skipped.")
        return output

    query_focus = ", ".join(interests) if interests else "top attractions"
    params = {
        "engine": "google_local",
        "q": f"{query_focus} in {location}",
        "hl": "en",
        "api_key": api_key,
    }

    try:
        response = requests.get(SERP_API_URL, params=params, timeout=25)
        response.raise_for_status()
        payload = response.json()
    except Exception:
        output["notes"].append("Attraction lookup failed via SERP API.")
        return output

    places = payload.get("local_results", [])[:top_k]
    normalized: List[Dict[str, Any]] = []

    for place in places:
        name = place.get("title") or place.get("name") or "Unknown Attraction"
        rating = place.get("rating") or "N/A"
        category = (place.get("type") or "landmark").lower()
        time_required = "1-2 hours"

        for key, val in _DURATION_BY_CATEGORY.items():
            if key in category:
                time_required = val
                break

        ticket_price = _estimate_ticket_price(name, location, api_key)
        normalized.append(
            {
                "name": name,
                "rating": rating,
                "estimated_ticket_price": ticket_price,
                "time_required": time_required,
                "category": category,
            }
        )

    output["attractions"] = normalized
    if not normalized:
        output["notes"].append("No attractions returned for the selected location/interests.")

    return output
