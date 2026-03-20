import re
from typing import Any, Dict, List


def _to_float_price(value: Any) -> float:
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        # Parse the first currency-like number only to avoid combining unrelated digits.
        # Example bad case avoided: "$12 (4.8 rating, 2 hrs)" -> should be 12, not 12482.
        match = re.search(r"(?:\$|€|£|₹)?\s*(\d{1,3}(?:,\d{3})*(?:\.\d+)?|\d+(?:\.\d+)?)", value)
        if not match:
            return 0.0
        try:
            return float(match.group(1).replace(",", ""))
        except ValueError:
            return 0.0
    return 0.0


def _food_cost_per_day(budget_range: str) -> float:
    b = (budget_range or "").lower()
    if "budget" in b:
        return 18.0
    if "mid" in b:
        return 40.0
    return 85.0


def _misc_cost_per_day(budget_range: str) -> float:
    b = (budget_range or "").lower()
    if "budget" in b:
        return 12.0
    if "mid" in b:
        return 25.0
    return 55.0


def calculate_cost_breakdown(
    hotel_data: Dict[str, Any],
    attraction_data: Dict[str, Any],
    nights: int,
    travelers: int,
    budget_range: str,
    days: int,
) -> Dict[str, Any]:
    """Calculate deterministic cost breakdown (excluding flights).

    Group Total = (Hotel x Nights) + Attractions + Food + Misc.
    Per-Head   = hotel_total/travelers + per-person attractions + per-person food + per-person misc.
    """
    n = max(1, travelers)
    d = max(1, days)

    hotels = hotel_data.get("hotels", [])
    selected_hotel = hotels[0] if hotels else {}

    # Multi-destination support: use per-destination stay totals when available.
    by_destination_hotels: List[Dict[str, Any]] = hotel_data.get("by_destination", [])
    if by_destination_hotels:
        hotel_total = sum(_to_float_price(item.get("total_stay_cost", 0)) for item in by_destination_hotels)
        if by_destination_hotels[0].get("selected_hotel"):
            selected_hotel = by_destination_hotels[0]["selected_hotel"]
    else:
        hotel_per_night = _to_float_price(selected_hotel.get("price_per_night") or selected_hotel.get("price_value"))
        hotel_total = hotel_per_night * max(0, nights)

    attractions: List[Dict[str, Any]] = attraction_data.get("attractions", [])
    by_destination_attractions: List[Dict[str, Any]] = attraction_data.get("by_destination", [])
    if by_destination_attractions:
        attractions = []
        for bucket in by_destination_attractions:
            attractions.extend(bucket.get("attractions", []))

    # Attraction cost is inherently per-person (each person buys a ticket).
    attraction_total_per_person = sum(
        _to_float_price(item.get("estimated_ticket_price", 0)) for item in attractions
    )
    attractions_total = attraction_total_per_person * n

    # Food and misc are per-person per-day.
    food_per_day = _food_cost_per_day(budget_range)
    food_total = food_per_day * d * n

    misc_per_day = _misc_cost_per_day(budget_range)
    miscellaneous_total = misc_per_day * d * n

    group_total = hotel_total + attractions_total + food_total + miscellaneous_total

    # Per-head: hotel is shared (divided by travelers), rest already per-person rates.
    per_head_hotel = round(hotel_total / n, 2)
    per_head_attractions = round(attraction_total_per_person, 2)
    per_head_food = round(food_per_day * d, 2)
    per_head_misc = round(misc_per_day * d, 2)
    per_head_total = round(per_head_hotel + per_head_attractions + per_head_food + per_head_misc, 2)

    return {
        "hotel_total": round(hotel_total, 2),
        "attractions_total": round(attractions_total, 2),
        "food_total": round(food_total, 2),
        "miscellaneous_total": round(miscellaneous_total, 2),
        "group_total": round(group_total, 2),
        "per_head_hotel": per_head_hotel,
        "per_head_attractions": per_head_attractions,
        "per_head_food": per_head_food,
        "per_head_misc": per_head_misc,
        "per_head_total": per_head_total,
        "travelers": n,
        "selected_hotel": selected_hotel,
    }
