import os
from datetime import date
from typing import Any, Dict, List, Optional

import requests

SERP_API_URL = "https://serpapi.com/search.json"


def _to_float_price(price_value: Any) -> float:
    if isinstance(price_value, (int, float)):
        return float(price_value)
    if isinstance(price_value, str):
        digits = "".join(ch for ch in price_value if ch.isdigit() or ch == ".")
        try:
            return float(digits) if digits else float("inf")
        except ValueError:
            return float("inf")
    return float("inf")


def _extract_flight_rows(payload: Dict[str, Any]) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    candidates = payload.get("best_flights", []) + payload.get("other_flights", [])

    for item in candidates:
        flights = item.get("flights", [])
        if not flights:
            continue

        first_leg = flights[0]
        last_leg = flights[-1]

        airline = first_leg.get("airline") or first_leg.get("airline_name") or "Unknown"
        departure_time = first_leg.get("departure_airport", {}).get("time") or first_leg.get("departure_time") or "N/A"
        arrival_time = last_leg.get("arrival_airport", {}).get("time") or last_leg.get("arrival_time") or "N/A"
        price = item.get("price") or item.get("price_total") or item.get("total_price") or "N/A"
        duration = item.get("total_duration") or item.get("duration") or "N/A"

        rows.append(
            {
                "airline": airline,
                "departure_time": departure_time,
                "arrival_time": arrival_time,
                "price": price,
                "duration": duration,
                "stop_count": max(0, len(flights) - 1),
                "is_indirect": len(flights) > 1,
                "price_value": _to_float_price(price),
            }
        )

    return sorted(rows, key=lambda x: x.get("price_value", float("inf")))


def _search_google_flights(
    departure_id: str,
    arrival_id: str,
    outbound_date: date,
    return_date: Optional[date] = None,
    currency: str = "USD",
) -> List[Dict[str, Any]]:
    api_key = os.getenv("SERP_API_KEY")
    if not api_key:
        return []

    params: Dict[str, Any] = {
        "engine": "google_flights",
        "departure_id": departure_id,
        "arrival_id": arrival_id,
        "outbound_date": outbound_date.isoformat(),
        "currency": currency,
        "hl": "en",
        "api_key": api_key,
    }
    if return_date:
        params["return_date"] = return_date.isoformat()

    try:
        response = requests.get(SERP_API_URL, params=params, timeout=25)
        response.raise_for_status()
        payload = response.json()
        return _extract_flight_rows(payload)
    except Exception:
        return []


def fetch_flights(
    flight_type: str,
    origin: str,
    destination: str,
    departure_date: date,
    return_date: Optional[date] = None,
    multi_arrival_city: Optional[str] = None,
    multi_departure_city: Optional[str] = None,
    currency: str = "USD",
) -> Dict[str, Any]:
    """Fetch cheapest flights for the selected flight mode.

    Returns a deterministic payload sorted by cheapest options first.
    """
    normalized_type = (flight_type or "Round Trip").strip()
    result: Dict[str, Any] = {
        "flight_type": normalized_type,
        "currency": currency,
        "options": [],
        "cheapest": None,
        "notes": [],
        "inference": "",
        "route_summary": "",
    }

    if normalized_type == "One Way":
        rows = _search_google_flights(origin, destination, departure_date, None, currency)
        result["options"] = rows
        result["cheapest"] = rows[0] if rows else None
        result["route_summary"] = f"{origin} -> {destination}"
        if result["cheapest"]:
            stops = int(result["cheapest"].get("stop_count", 0))
            result["inference"] = (
                f"Cheapest one-way includes {stops} stop(s). Indirect flights are included to minimize cost."
            )
        if not rows:
            result["notes"].append("No one-way flights returned by SERP API for the selected date.")
        return result

    if normalized_type == "Multi-City":
        if not (multi_arrival_city and multi_departure_city and return_date):
            result["notes"].append("Multi-city requires arrival city, departure city, and return date.")
            result["route_summary"] = "Incomplete multi-city route"
            return result

        leg1 = _search_google_flights(origin, multi_arrival_city, departure_date, None, currency)
        leg2 = _search_google_flights(multi_departure_city, origin, return_date, None, currency)

        leg1_cheapest = leg1[0] if leg1 else None
        leg2_cheapest = leg2[0] if leg2 else None
        total_price = (
            (leg1_cheapest.get("price_value", 0) if leg1_cheapest else 0)
            + (leg2_cheapest.get("price_value", 0) if leg2_cheapest else 0)
        )

        result["options"] = [
            {
                "airline": " + ".join(
                    [
                        leg1_cheapest.get("airline", "N/A") if leg1_cheapest else "N/A",
                        leg2_cheapest.get("airline", "N/A") if leg2_cheapest else "N/A",
                    ]
                ),
                "departure_time": f"{leg1_cheapest.get('departure_time', 'N/A')} / {leg2_cheapest.get('departure_time', 'N/A')}"
                if leg1_cheapest or leg2_cheapest
                else "N/A",
                "arrival_time": f"{leg1_cheapest.get('arrival_time', 'N/A')} / {leg2_cheapest.get('arrival_time', 'N/A')}"
                if leg1_cheapest or leg2_cheapest
                else "N/A",
                "price": total_price if total_price else "N/A",
                "duration": "Combined multi-city",
                "price_value": total_price if total_price else float("inf"),
                "legs": [leg1_cheapest, leg2_cheapest],
            }
        ]
        result["cheapest"] = result["options"][0] if total_price else None
        result["route_summary"] = f"{origin} -> {multi_arrival_city} and {multi_departure_city} -> {origin}"
        if leg1_cheapest or leg2_cheapest:
            leg1_stops = int((leg1_cheapest or {}).get("stop_count", 0))
            leg2_stops = int((leg2_cheapest or {}).get("stop_count", 0))
            result["inference"] = (
                f"Cheapest multi-city uses stops: outbound={leg1_stops}, inbound={leg2_stops}. "
                "Indirect flights are considered for lowest fare."
            )

        if not leg1_cheapest or not leg2_cheapest:
            result["notes"].append("One or more multi-city legs were unavailable from SERP API.")
        return result

    # Round Trip default
    rows = _search_google_flights(origin, destination, departure_date, return_date, currency)
    result["options"] = rows
    result["cheapest"] = rows[0] if rows else None
    result["route_summary"] = f"{origin} <-> {destination}"
    if result["cheapest"]:
        stops = int(result["cheapest"].get("stop_count", 0))
        result["inference"] = (
            f"Cheapest round-trip includes {stops} stop(s). Indirect flights are included to minimize cost."
        )
    if not rows:
        result["notes"].append("No round-trip flights returned by SERP API for selected dates.")

    return result


def compare_roundtrip_vs_multicity(
    origin: str,
    destination: str,
    departure_date: date,
    return_date: Optional[date],
    multi_arrival_city: Optional[str],
    multi_departure_city: Optional[str],
    currency: str = "USD",
) -> Dict[str, Any]:
    """Compute potential savings by comparing round-trip vs multi-city routes."""
    roundtrip = fetch_flights(
        flight_type="Round Trip",
        origin=origin,
        destination=destination,
        departure_date=departure_date,
        return_date=return_date,
        currency=currency,
    )

    multicity = fetch_flights(
        flight_type="Multi-City",
        origin=origin,
        destination=destination,
        departure_date=departure_date,
        return_date=return_date,
        multi_arrival_city=multi_arrival_city,
        multi_departure_city=multi_departure_city,
        currency=currency,
    )

    roundtrip_price = (roundtrip.get("cheapest") or {}).get("price_value", float("inf"))
    multicity_price = (multicity.get("cheapest") or {}).get("price_value", float("inf"))

    better_option = "roundtrip"
    savings = 0.0
    if multicity_price < roundtrip_price:
        better_option = "multicity"
        savings = roundtrip_price - multicity_price
    elif roundtrip_price < multicity_price:
        better_option = "roundtrip"
        savings = multicity_price - roundtrip_price

    return {
        "roundtrip": roundtrip,
        "multicity": multicity,
        "better_option": better_option,
        "savings": 0 if savings == float("inf") else max(0.0, savings),
    }
