import os
from datetime import date
from typing import Any, Dict, List

import requests

SERP_API_URL = "https://serpapi.com/search.json"


def _budget_bucket(budget_range: str) -> str:
    value = (budget_range or "").lower()
    if "budget" in value:
        return "low"
    if "mid" in value:
        return "medium"
    return "high"


def _to_price_value(raw: Any) -> float:
    if isinstance(raw, (int, float)):
        return float(raw)
    if isinstance(raw, str):
        digits = "".join(ch for ch in raw if ch.isdigit() or ch == ".")
        try:
            return float(digits) if digits else float("inf")
        except ValueError:
            return float("inf")
    return float("inf")


def _within_budget(price_value: float, budget: str) -> bool:
    if price_value == float("inf"):
        return False
    if budget == "low":
        return price_value <= 120
    if budget == "medium":
        return 120 < price_value <= 280
    return price_value > 280


def fetch_hotels(
    location: str,
    check_in_date: date,
    check_out_date: date,
    budget_range: str,
    accommodation_type: List[str],
    top_k: int = 3,
) -> Dict[str, Any]:
    """Fetch hotels sorted by cheapest and filtered by budget/accommodation preferences."""
    api_key = os.getenv("SERP_API_KEY")
    response_data: Dict[str, Any] = {
        "location": location,
        "check_in_date": check_in_date.isoformat(),
        "check_out_date": check_out_date.isoformat(),
        "hotels": [],
        "notes": [],
    }

    if not api_key:
        response_data["notes"].append("SERP_API_KEY missing; hotel search skipped.")
        return response_data

    params = {
        "engine": "google_hotels",
        "q": location,
        "check_in_date": check_in_date.isoformat(),
        "check_out_date": check_out_date.isoformat(),
        "hl": "en",
        "gl": "us",
        "currency": "USD",
        "api_key": api_key,
    }

    try:
        response = requests.get(SERP_API_URL, params=params, timeout=25)
        response.raise_for_status()
        payload = response.json()
    except Exception:
        response_data["notes"].append("Hotel lookup failed via SERP API.")
        return response_data

    budget_bucket = _budget_bucket(budget_range)
    requested_types = [item.lower() for item in (accommodation_type or [])]

    candidates = payload.get("properties", [])
    normalized: List[Dict[str, Any]] = []
    for hotel in candidates:
        hotel_name = hotel.get("name") or hotel.get("title") or "Unknown Hotel"
        nightly_price = hotel.get("rate_per_night", {}).get("lowest") or hotel.get("price") or "N/A"
        rating = hotel.get("overall_rating") or hotel.get("rating") or "N/A"
        hotel_type = (hotel.get("type") or hotel.get("property_type") or "hotel").lower()
        location_name = hotel.get("gps_coordinates") or hotel.get("address") or location

        price_value = _to_price_value(nightly_price)
        if requested_types:
            matches_type = any(item.split()[0].lower() in hotel_type for item in requested_types)
            if not matches_type and "hotels" not in requested_types:
                continue

        if not _within_budget(price_value, budget_bucket):
            continue

        normalized.append(
            {
                "hotel_name": hotel_name,
                "price_per_night": nightly_price,
                "price_value": price_value,
                "rating": rating,
                "location": location_name,
                "accommodation_type": hotel_type,
            }
        )

    normalized = sorted(normalized, key=lambda x: x.get("price_value", float("inf")))[:top_k]
    response_data["hotels"] = normalized

    if not normalized:
        response_data["notes"].append("No hotels matched the selected budget/accommodation filters.")

    return response_data
