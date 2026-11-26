"""Domain tools for travel lookup, vegetarian/high-protein meal planning, budgeting, and HITL holds."""

from __future__ import annotations

from typing import Any

from google.adk.tools.tool_context import ToolContext

from .config import CONFIG
from .memory import (
    USER_DIETARY_KEY,
    USER_PROTEIN_GOAL_KEY,
    get_user_profile_snapshot,
    update_user_profile_state,
)
from .observability import METRICS, trace_span
from .synthetic_data import SYNTHETIC_DESTINATIONS, resolve_city_key


def save_concierge_preferences(
    dietary_restrictions: list[str],
    daily_protein_goal_g: int,
    preferred_pace: str,
    home_airport: str,
    max_trip_budget_usd: float,
    tool_context: ToolContext,
) -> dict[str, Any]:
    """Save persistent user nutrition, protein, and travel preferences across sessions.

    Args:
        dietary_restrictions: Dietary tags such as ['vegetarian', 'high-protein'].
        daily_protein_goal_g: Target daily protein intake in grams (e.g., 100 or 120).
        preferred_pace: Daily itinerary tempo ('relaxed', 'balanced', or 'packed').
        home_airport: 3-letter origin airport code such as 'SFO' or 'JFK'.
        max_trip_budget_usd: Default maximum total trip budget in USD.
        tool_context: ADK ToolContext injected automatically by the runtime.

    Returns:
        Status dictionary with the updated user profile snapshot.
    """
    with trace_span("tool.save_concierge_preferences"):
        if max_trip_budget_usd <= 0:
            return {
                "status": "error",
                "error_message": "max_trip_budget_usd must be greater than 0.",
            }
        if daily_protein_goal_g <= 0:
            return {
                "status": "error",
                "error_message": "daily_protein_goal_g must be greater than 0.",
            }
        snapshot = update_user_profile_state(
            tool_context.state,
            dietary_restrictions=dietary_restrictions,
            daily_protein_goal_g=daily_protein_goal_g,
            preferred_pace=preferred_pace,
            home_airport=home_airport,
            max_trip_budget_usd=max_trip_budget_usd,
        )
        return {
            "status": "success",
            "data": {
                "message": "Saved nutrition and travel preferences to user state.",
                "profile": snapshot,
            },
        }


def get_concierge_preferences(tool_context: ToolContext) -> dict[str, Any]:
    """Read the user's saved diet, daily protein target, budget, and airport preferences.

    Args:
        tool_context: ADK ToolContext injected automatically by the runtime.

    Returns:
        Status dictionary with the current user profile and supported catalog cities.
    """
    with trace_span("tool.get_concierge_preferences"):
        profile = get_user_profile_snapshot(tool_context.state)
        return {
            "status": "success",
            "data": {
                "profile": profile,
                "supported_synthetic_cities": [
                    record["city"] for record in SYNTHETIC_DESTINATIONS.values()
                ],
                "active_itinerary_hold": tool_context.state.get("active_itinerary_hold"),
            },
        }


def search_destinations_and_flights(
    origin: str,
    destination: str,
    departure_date: str,
    max_budget_usd: float,
    tool_context: ToolContext,
) -> dict[str, Any]:
    """Look up roundtrip flights and destination info within budget.

    Args:
        origin: Origin airport code or city name (e.g., 'SFO', 'New York').
        destination: Target destination city ('Kyoto', 'Lisbon', or 'Oaxaca').
        departure_date: Planned ISO departure date (YYYY-MM-DD).
        max_budget_usd: Total trip budget in USD used to filter affordable fares.
        tool_context: ADK ToolContext injected automatically by the runtime.

    Returns:
        Matching synthetic flights, climate summary, and local highlights.
    """
    with trace_span("tool.search_destinations_and_flights", {"destination": destination}):
        city_key = resolve_city_key(destination)
        if city_key is None:
            available = ", ".join(r["city"] for r in SYNTHETIC_DESTINATIONS.values())
            return {
                "status": "not_found",
                "error_message": (
                    f"Destination '{destination}' is not in the local catalog. "
                    f"Available destinations: {available}."
                ),
                "data": {"available_destinations": list(SYNTHETIC_DESTINATIONS.keys())},
            }

        city_data = SYNTHETIC_DESTINATIONS[city_key]
        fare_ceiling = max(
            max_budget_usd * 0.65,
            min(f["roundtrip_usd"] for f in city_data["flights"]),
        )
        matching_flights = [
            flight for flight in city_data["flights"] if flight["roundtrip_usd"] <= fare_ceiling
        ] or list(city_data["flights"])

        tool_context.state["selected_city"] = city_data["city"]
        return {
            "status": "success",
            "data": {
                "origin": origin.strip().upper(),
                "destination": city_data["city"],
                "country": city_data["country"],
                "airport_code": city_data["airport_code"],
                "departure_date": departure_date,
                "climate_summary": city_data["climate_summary"],
                "local_highlights": city_data["local_highlights"],
                "flights": sorted(matching_flights, key=lambda x: x["roundtrip_usd"]),
            },
        }


def search_accommodations(
    city: str,
    nights: int,
    max_nightly_usd: float,
    preferred_amenity: str,
    tool_context: ToolContext,
) -> dict[str, Any]:
    """Search stays in a destination city, prioritizing kitchenette access for meal prep.

    Args:
        city: Destination city ('Kyoto', 'Lisbon', or 'Oaxaca').
        nights: Number of nights (1 to 30).
        max_nightly_usd: Maximum nightly lodging rate in USD.
        preferred_amenity: Desired amenity such as 'kitchenette', 'breakfast', or 'wifi'.
        tool_context: ADK ToolContext injected automatically by the runtime.

    Returns:
        Matching properties with total stay cost calculations.
    """
    with trace_span("tool.search_accommodations", {"city": city, "nights": nights}):
        if nights <= 0:
            return {"status": "error", "error_message": "nights must be at least 1."}

        city_key = resolve_city_key(city)
        if city_key is None:
            return {
                "status": "not_found",
                "error_message": f"No stays found for '{city}'.",
            }

        stays = SYNTHETIC_DESTINATIONS[city_key]["accommodations"]
        amenity_norm = preferred_amenity.strip().lower()
        filtered = [
            {
                **stay,
                "nights": nights,
                "total_stay_usd": round(stay["nightly_usd"] * nights, 2),
                "matches_preferred_amenity": (
                    amenity_norm in stay["amenities"] if amenity_norm else True
                ),
            }
            for stay in stays
            if stay["nightly_usd"] <= max_nightly_usd
        ]

        if not filtered:
            cheapest = min(stays, key=lambda s: s["nightly_usd"])
            filtered = [
                {
                    **cheapest,
                    "nights": nights,
                    "total_stay_usd": round(cheapest["nightly_usd"] * nights, 2),
                    "note": "Lowest-rate property available above requested nightly cap.",
                }
            ]

        return {
            "status": "success",
            "data": {
                "city": SYNTHETIC_DESTINATIONS[city_key]["city"],
                "accommodations": sorted(filtered, key=lambda s: s["nightly_usd"]),
            },
        }


def curate_meal_and_dining_plan(
    city: str,
    days: int,
    dietary_restrictions: list[str],
    daily_food_budget_usd: float,
    tool_context: ToolContext,
) -> dict[str, Any]:
    """Build a healthy daily dining and grocery plan that hits vegetarian protein goals.

    Args:
        city: Destination city ('Kyoto', 'Lisbon', or 'Oaxaca').
        days: Number of trip days to plan meals for.
        dietary_restrictions: Dietary tags such as ['vegetarian', 'high-protein'].
        daily_food_budget_usd: Target daily food and grocery budget in USD.
        tool_context: ADK ToolContext injected automatically by the runtime.

    Returns:
        Compliant dining venues, daily protein totals, and grocery staples.
    """
    with trace_span("tool.curate_meal_and_dining_plan", {"city": city, "days": days}):
        city_key = resolve_city_key(city)
        if city_key is None:
            return {
                "status": "not_found",
                "error_message": f"No culinary catalog entries available for '{city}'.",
            }

        saved_dietary = tool_context.state.get(USER_DIETARY_KEY, []) or []
        protein_goal_g = int(tool_context.state.get(USER_PROTEIN_GOAL_KEY, 100) or 100)
        combined_restrictions = sorted(
            {
                tag.strip().lower()
                for tag in [*dietary_restrictions, *saved_dietary]
                if tag and tag.strip() and tag.strip().lower() != "none"
            }
        )

        city_record = SYNTHETIC_DESTINATIONS[city_key]
        all_spots = city_record["culinary_spots"]

        if combined_restrictions:
            compliant_spots = [
                spot
                for spot in all_spots
                if all(req in spot["dietary_tags"] for req in combined_restrictions)
            ]
        else:
            compliant_spots = list(all_spots)

        strict_match = True
        if not compliant_spots:
            strict_match = False
            compliant_spots = [
                spot
                for spot in all_spots
                if any(req in spot["dietary_tags"] for req in combined_restrictions)
            ] or list(all_spots)

        daily_plan: list[dict[str, Any]] = []
        for day_num in range(1, max(1, days) + 1):
            primary_spot = compliant_spots[(day_num - 1) % len(compliant_spots)]
            secondary_spot = compliant_spots[day_num % len(compliant_spots)]
            grocery = city_record["quick_prep_groceries"][
                (day_num - 1) % len(city_record["quick_prep_groceries"])
            ]
            est_daily_protein = (
                int(primary_spot["protein_g"])
                + int(secondary_spot["protein_g"])
                + int(grocery["protein_g"])
            )
            est_daily_usd = round(
                primary_spot["avg_cost_usd"] * 0.8 + secondary_spot["avg_cost_usd"] * 0.5 + 7.0,
                2,
            )
            daily_plan.append(
                {
                    "day": day_num,
                    "featured_dining": primary_spot["name"],
                    "secondary_meal": secondary_spot["name"],
                    "signature_dish": primary_spot["signature_dish"],
                    "dietary_tags": primary_spot["dietary_tags"],
                    "quick_prep_supplement": grocery["item"],
                    "estimated_daily_protein_g": est_daily_protein,
                    "meets_protein_goal": est_daily_protein >= protein_goal_g,
                    "estimated_daily_food_usd": est_daily_usd,
                    "within_daily_target": est_daily_usd <= daily_food_budget_usd,
                }
            )

        avg_daily_spend = round(
            sum(d["estimated_daily_food_usd"] for d in daily_plan) / len(daily_plan), 2
        )
        avg_daily_protein = round(
            sum(d["estimated_daily_protein_g"] for d in daily_plan) / len(daily_plan), 1
        )
        return {
            "status": "success",
            "data": {
                "city": city_record["city"],
                "applied_dietary_restrictions": combined_restrictions,
                "daily_protein_goal_g": protein_goal_g,
                "average_daily_protein_g": avg_daily_protein,
                "strict_dietary_compliance": strict_match,
                "average_daily_food_usd": avg_daily_spend,
                "daily_meal_schedule": daily_plan,
                "grocery_prep_staples": [g["item"] for g in city_record["quick_prep_groceries"]],
            },
        }


def estimate_trip_budget(
    flight_cost_usd: float,
    hotel_nightly_usd: float,
    nights: int,
    daily_meal_usd: float,
    activities_usd: float,
    max_budget_usd: float,
    tool_context: ToolContext,
) -> dict[str, Any]:
    """Compute itemized trip cost with an 8% contingency buffer against `max_budget_usd`.

    Args:
        flight_cost_usd: Roundtrip airfare in USD.
        hotel_nightly_usd: Nightly lodging rate in USD.
        nights: Number of lodging nights.
        daily_meal_usd: Estimated daily food and grocery spend in USD.
        activities_usd: Total local transit and sightseeing estimate in USD.
        max_budget_usd: Maximum total trip budget in USD.
        tool_context: ADK ToolContext injected automatically by the runtime.

    Returns:
        Itemized breakdown, contingency buffer, remaining margin, and compliance flag.
    """
    with trace_span("tool.estimate_trip_budget", {"max_budget_usd": max_budget_usd}):
        lodging_total = round(hotel_nightly_usd * nights, 2)
        meals_total = round(daily_meal_usd * max(1, nights), 2)
        subtotal = round(flight_cost_usd + lodging_total + meals_total + activities_usd, 2)
        contingency_usd = round(subtotal * 0.08, 2)
        grand_total = round(subtotal + contingency_usd, 2)
        remaining_usd = round(max_budget_usd - grand_total, 2)
        is_compliant = grand_total <= max_budget_usd

        audit_payload = {
            "flight_cost_usd": round(flight_cost_usd, 2),
            "lodging_total_usd": lodging_total,
            "meals_total_usd": meals_total,
            "activities_usd": round(activities_usd, 2),
            "contingency_8pct_usd": contingency_usd,
            "grand_total_usd": grand_total,
            "max_budget_usd": round(max_budget_usd, 2),
            "remaining_budget_usd": remaining_usd,
            "within_budget": is_compliant,
        }
        tool_context.state["budget_compliant"] = is_compliant
        tool_context.state["latest_budget_breakdown"] = audit_payload

        return {
            "status": "success",
            "data": audit_payload,
        }


def approve_itinerary(
    approval_summary: str,
    total_estimated_usd: float,
    tool_context: ToolContext,
) -> dict[str, Any]:
    """Mark a verified itinerary approved and exit the enclosing `LoopAgent`.

    Args:
        approval_summary: Short summary confirming budget, vegetarian, and protein checks.
        total_estimated_usd: Verified grand total cost in USD.
        tool_context: ADK ToolContext injected automatically by the runtime.

    Returns:
        Approval status and escalation flag.
    """
    with trace_span("tool.approve_itinerary", {"total_estimated_usd": total_estimated_usd}):
        if not tool_context.state.get("budget_compliant", False):
            return {
                "status": "rejected",
                "error_message": (
                    "Cannot approve itinerary before `estimate_trip_budget` confirms "
                    "`within_budget == True`. Switch to saver flight or lodging first."
                ),
            }

        tool_context.actions.escalate = True
        tool_context.state["approved_total_usd"] = round(total_estimated_usd, 2)
        return {
            "status": "approved",
            "data": {
                "escalated": True,
                "total_estimated_usd": round(total_estimated_usd, 2),
                "approval_summary": approval_summary,
            },
        }


def requires_human_booking_approval(
    destination: str,
    flight_id: str,
    hotel_id: str,
    nights: int,
    total_estimated_usd: float,
) -> bool:
    """Predicate for ADK `FunctionTool(require_confirmation=...)` HITL gate.

    Always pauses for human confirmation before placing a reservation hold when total
    spend reaches the configured HITL threshold or spans 3+ nights.
    """
    return total_estimated_usd >= CONFIG.hitl_budget_threshold_usd or nights >= 3


def reserve_itinerary_hold(
    destination: str,
    flight_id: str,
    hotel_id: str,
    nights: int,
    total_estimated_usd: float,
    tool_context: ToolContext,
) -> dict[str, Any]:
    """Place a synthetic 24-hour reservation hold after explicit Human-in-the-Loop approval.

    Uses ADK's runtime confirmation hook (`tool_context.request_confirmation` /
    `tool_context.tool_confirmation`) so no flight or lodging hold is committed
    without human sign-off.

    Args:
        destination: Destination city ('Kyoto', 'Lisbon', or 'Oaxaca').
        flight_id: Selected synthetic flight identifier (e.g. 'SYN-LS-219').
        hotel_id: Selected synthetic hotel identifier (e.g. 'STAY-LS-02').
        nights: Number of nights to hold.
        total_estimated_usd: Total estimated trip spend in USD.
        tool_context: ADK ToolContext injected automatically by the runtime.

    Returns:
        Pending confirmation prompt, confirmed hold record, or user cancellation status.
    """
    with trace_span(
        "tool.reserve_itinerary_hold",
        {"destination": destination, "total_estimated_usd": total_estimated_usd},
    ):
        confirmation = getattr(tool_context, "tool_confirmation", None)

        if confirmation is None:
            request_fn = getattr(tool_context, "request_confirmation", None)
            hint = (
                f"Please confirm placing a 24h synthetic hold for {nights} nights in "
                f"{destination} (flight {flight_id}, stay {hotel_id}) totaling "
                f"${total_estimated_usd:.2f} USD."
            )
            if callable(request_fn):
                request_fn(
                    hint=hint,
                    payload={
                        "destination": destination,
                        "flight_id": flight_id,
                        "hotel_id": hotel_id,
                        "nights": nights,
                        "total_estimated_usd": round(total_estimated_usd, 2),
                    },
                )
            METRICS.increment("hitl.confirmations_requested")
            tool_context.state["pending_itinerary_hold"] = {
                "destination": destination,
                "flight_id": flight_id,
                "hotel_id": hotel_id,
                "nights": nights,
                "total_estimated_usd": round(total_estimated_usd, 2),
            }
            return {
                "status": "pending_confirmation",
                "data": {"message": hint},
            }

        if not getattr(confirmation, "confirmed", False):
            METRICS.increment("hitl.confirmations_rejected")
            tool_context.state.pop("pending_itinerary_hold", None)
            return {
                "status": "cancelled_by_user",
                "data": {
                    "message": "Reservation hold cancelled per user decision; no hold placed."
                },
            }

        METRICS.increment("hitl.confirmations_approved")
        hold_record = {
            "hold_id": f"HOLD-{destination[:3].upper()}-{nights}N",
            "destination": destination,
            "flight_id": flight_id,
            "hotel_id": hotel_id,
            "nights": nights,
            "total_estimated_usd": round(total_estimated_usd, 2),
            "expires_in_hours": 24,
        }
        tool_context.state.pop("pending_itinerary_hold", None)
        tool_context.state["active_itinerary_hold"] = hold_record
        return {
            "status": "confirmed",
            "data": hold_record,
        }
