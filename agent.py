import os
import re
from dataclasses import dataclass
from datetime import date
from html import escape
from typing import Any, Dict, List, Optional

import requests

from tools.attractions import fetch_attractions
from tools.cost import calculate_cost_breakdown
from tools.hotels import fetch_hotels


@dataclass
class PlanningInput:
    destination: str
    destinations: List[str]
    start_date: date
    end_date: date
    travelers: int
    budget_range: str
    accommodation_type: List[str]
    interests: List[str]
    special_requirements: str


def build_structured_prompt_section(
    hotel_data: Dict[str, Any],
    attraction_data: Dict[str, Any],
    cost_data: Dict[str, Any],
) -> str:
    return f"""

Hotels:
{hotel_data}

Attractions:
{attraction_data}

Cost:
{cost_data}

INSTRUCTIONS TO LLM:
- Keep existing itinerary style unchanged.
- Do NOT include specific flight prices in the itinerary. Instead, include a note stating:
  "Flight prices are dynamic and vary significantly by season, airline, and booking window.
   It is highly recommended to compare and book flights early through platforms like
   Google Flights, Skyscanner, MakeMyTrip, or Kayak to secure the best available fares."
- Add hotel recommendation per destination with hotel name, per-night rate, and total stay cost.
- Add attractions with ticket prices and estimated time required for each.
- Add lunch, dinner, and daily miscellaneous costs clearly in the cost breakdown.
- Ensure the day-wise plan remains natural, high quality, and fully aligned with special requirements.
- Ensure budget alignment and prioritize options within the stated budget range.
- Use structured data provided above for realistic cost estimates without fabricating prices.
- End the response with these sections in order:
  1. Day-wise Plan
  2. Hotel Summary (per destination)
  3. Attractions with Ticket Prices
  4. Food & Dining Costs
  5. Miscellaneous Costs
  6. Cost Breakdown — Group Total ({cost_data.get('travelers', 1)} travelers) and Per Person
  7. Final Total Cost (Group) and Final Per-Person Cost
"""


def send_itinerary_email(itinerary_text: str, recipient_email: str) -> Dict[str, Any]:
    """Send itinerary via Brevo after generation when env vars are configured."""
    def _format_inline(text: str) -> str:
        """Apply a tiny subset of markdown-like inline formatting safely."""
        safe = escape(text)
        safe = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", safe)
        safe = re.sub(r"`(.+?)`", r"<code style='background:#f3f4f6;padding:2px 6px;border-radius:6px;'>\1</code>", safe)
        return safe

    def _render_itinerary_html(content: str) -> str:
        """Render itinerary text as readable, email-safe HTML."""
        lines = (content or "").splitlines()
        body_parts: List[str] = []
        in_ul = False

        for raw_line in lines:
            line = raw_line.strip()

            if not line:
                if in_ul:
                    body_parts.append("</ul>")
                    in_ul = False
                body_parts.append("<div style='height:10px;'></div>")
                continue

            if line.startswith("### ") or line.startswith("## ") or line.startswith("# "):
                if in_ul:
                    body_parts.append("</ul>")
                    in_ul = False
                heading_text = line.lstrip("# ").strip()
                body_parts.append(
                    f"<h3 style='margin:16px 0 8px;color:#111827;font-size:18px;line-height:1.35;'>{_format_inline(heading_text)}</h3>"
                )
                continue

            if re.match(r"^(?:-|\u2022)\s+", line):
                if not in_ul:
                    body_parts.append("<ul style='margin:8px 0 12px 20px;padding:0;color:#374151;'>")
                    in_ul = True
                item_text = re.sub(r"^(?:-|\u2022)\s+", "", line)
                body_parts.append(f"<li style='margin:6px 0;line-height:1.6;'>{_format_inline(item_text)}</li>")
                continue

            if in_ul:
                body_parts.append("</ul>")
                in_ul = False

            if re.match(r"^Day\s+\d+", line, flags=re.IGNORECASE):
                body_parts.append(
                    "<div style='margin:14px 0 8px;padding:10px 12px;border-left:4px solid #2563eb;"
                    "background:#eff6ff;border-radius:8px;'>"
                    f"<strong style='color:#1e3a8a;'>{_format_inline(line)}</strong></div>"
                )
            else:
                body_parts.append(
                    f"<p style='margin:8px 0;color:#1f2937;line-height:1.65;font-size:15px;'>{_format_inline(line)}</p>"
                )

        if in_ul:
            body_parts.append("</ul>")

        rendered_body = "\n".join(body_parts) if body_parts else "<p>No itinerary content available.</p>"

        return f"""
        <html>
          <body style="margin:0;padding:0;background:#f3f4f6;font-family:Segoe UI, Arial, sans-serif;">
            <div style="max-width:760px;margin:24px auto;padding:0 14px;">
              <div style="background:linear-gradient(135deg,#1d4ed8,#0284c7);color:#ffffff;padding:22px;border-radius:14px 14px 0 0;">
                <h1 style="margin:0;font-size:24px;line-height:1.25;">Your AI Travel Itinerary</h1>
                <p style="margin:8px 0 0;font-size:14px;opacity:0.95;">Planned with care for a smoother and more enjoyable trip.</p>
              </div>

              <div style="background:#ffffff;padding:22px;border:1px solid #e5e7eb;border-top:0;border-radius:0 0 14px 14px;">
                {rendered_body}
              </div>

              <p style="text-align:center;color:#6b7280;font-size:12px;margin:14px 0 0;">
                Sent by AI Travel Planner
              </p>
            </div>
          </body>
        </html>
        """

    api_key = os.getenv("BREVO_API_KEY")
    sender_email = os.getenv("BREVO_SENDER_EMAIL", "dev18.kapadiaa@gmail.com")
    sender_name = os.getenv("BREVO_SENDER_NAME", "AI Travel Planner")

    if not recipient_email:
        return {"sent": False, "message": "Recipient email not provided."}

    if not api_key:
        return {"sent": False, "message": "BREVO_API_KEY missing; email not sent."}

    payload = {
        "sender": {"name": sender_name, "email": sender_email},
        "to": [{"email": recipient_email}],
        "subject": "Your AI Travel Itinerary",
        "htmlContent": _render_itinerary_html(itinerary_text),
    }

    headers = {
        "accept": "application/json",
        "api-key": api_key,
        "content-type": "application/json",
    }

    try:
        response = requests.post(
            "https://api.brevo.com/v3/smtp/email",
            json=payload,
            headers=headers,
            timeout=20,
        )
        if response.status_code in (200, 201, 202):
            return {"sent": True, "message": "Itinerary emailed successfully via Brevo."}
        return {
            "sent": False,
            "message": f"Brevo email failed with status {response.status_code}: {response.text}",
        }
    except Exception as ex:
        return {"sent": False, "message": f"Brevo email error: {str(ex)}"}


def run_planning_pipeline(planning_input: PlanningInput) -> Dict[str, Any]:
    """Deterministic execution flow:
    1) Parse user input
    2) Hotels (per destination)
    3) Attractions (per destination)
    4) Calculate cost — group total + per-head
    5) Return structured data for LLM prompt injection
    """
    # Step 1: parse user input
    nights = max(0, (planning_input.end_date - planning_input.start_date).days)
    days = nights + 1
    all_destinations = planning_input.destinations or [planning_input.destination]

    # Step 2: fetch hotels for each destination
    destination_count = max(1, len(all_destinations))
    base_nights_per_destination = nights // destination_count if nights > 0 else 0
    remainder_nights = nights % destination_count if nights > 0 else 0

    hotel_by_destination: List[Dict[str, Any]] = []
    attraction_by_destination: List[Dict[str, Any]] = []

    for idx, city in enumerate(all_destinations):
        nights_for_city = base_nights_per_destination + (1 if idx < remainder_nights else 0)
        city_hotel = fetch_hotels(
            location=city,
            check_in_date=planning_input.start_date,
            check_out_date=planning_input.end_date,
            budget_range=planning_input.budget_range,
            accommodation_type=planning_input.accommodation_type,
            top_k=3,
        )
        selected_hotel = (city_hotel.get("hotels") or [{}])[0]
        hotel_price = selected_hotel.get("price_per_night") or selected_hotel.get("price_value") or 0
        hotel_total_city = float(calculate_cost_breakdown(
            hotel_data={"hotels": [{"price_per_night": hotel_price}]},
            attraction_data={"attractions": []},
            nights=nights_for_city,
            travelers=1,
            budget_range=planning_input.budget_range,
            days=1,
        ).get("hotel_total", 0))

        hotel_by_destination.append(
            {
                "destination": city,
                "nights": nights_for_city,
                "selected_hotel": selected_hotel,
                "total_stay_cost": hotel_total_city,
                "options": city_hotel.get("hotels", []),
                "notes": city_hotel.get("notes", []),
            }
        )

        # Step 4: fetch attractions for each destination
        city_attractions = fetch_attractions(
            location=city,
            interests=planning_input.interests,
            travel_date=planning_input.start_date,
            top_k=4,
        )
        attraction_by_destination.append(
            {
                "destination": city,
                "attractions": city_attractions.get("attractions", []),
                "notes": city_attractions.get("notes", []),
            }
        )

    hotel_data = {
        "hotels": [item.get("selected_hotel", {}) for item in hotel_by_destination if item.get("selected_hotel")],
        "by_destination": hotel_by_destination,
        "notes": [],
    }
    attraction_data = {
        "attractions": [
            attraction
            for bucket in attraction_by_destination
            for attraction in bucket.get("attractions", [])
        ],
        "by_destination": attraction_by_destination,
        "notes": [],
    }

    # Step 4: calculate costs (group + per-head)
    cost_data = calculate_cost_breakdown(
        hotel_data=hotel_data,
        attraction_data=attraction_data,
        nights=nights,
        travelers=planning_input.travelers,
        budget_range=planning_input.budget_range,
        days=days,
    )

    # Step 5: structured data prepared for LLM prompt
    prompt_section = build_structured_prompt_section(
        hotel_data=hotel_data,
        attraction_data=attraction_data,
        cost_data=cost_data,
    )

    return {
        "hotel_data": hotel_data,
        "attraction_data": attraction_data,
        "cost_data": cost_data,
        "prompt_section": prompt_section,
    }
