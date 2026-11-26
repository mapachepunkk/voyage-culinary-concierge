"""Unit tests for domain tools, protein/dietary filtering, and loop escalation."""

from __future__ import annotations

import unittest
from dataclasses import dataclass, field
from typing import Any

from tests._adk_shim import install_adk_shim_if_needed

install_adk_shim_if_needed()

from app.tools import (  # noqa: E402
    approve_itinerary,
    curate_meal_and_dining_plan,
    estimate_trip_budget,
    get_concierge_preferences,
    requires_human_booking_approval,
    reserve_itinerary_hold,
    save_concierge_preferences,
    search_accommodations,
    search_destinations_and_flights,
)


@dataclass
class DummyConfirmation:
    confirmed: bool


@dataclass
class DummyActions:
    escalate: bool = False


@dataclass
class DummyToolContext:
    state: dict[str, Any] = field(default_factory=dict)
    actions: DummyActions = field(default_factory=DummyActions)
    tool_confirmation: DummyConfirmation | None = None
    confirmation_requests: list[dict[str, Any]] = field(default_factory=list)

    def request_confirmation(
        self,
        *,
        hint: str = "",
        payload: dict[str, Any] | None = None,
    ) -> None:
        self.confirmation_requests.append({"hint": hint, "payload": payload})


class TestConciergeTools(unittest.TestCase):
    def setUp(self) -> None:
        self.ctx = DummyToolContext()

    def test_save_and_get_preferences_roundtrip(self) -> None:
        res = save_concierge_preferences(
            dietary_restrictions=["Vegetarian", "High-Protein", "vegetarian"],
            daily_protein_goal_g=115,
            preferred_pace="Relaxed",
            home_airport="lax",
            max_trip_budget_usd=2400.0,
            tool_context=self.ctx,  # type: ignore[arg-type]
        )
        self.assertEqual(res["status"], "success")
        profile = res["data"]["profile"]
        self.assertEqual(profile["dietary_restrictions"], ["high-protein", "vegetarian"])
        self.assertEqual(profile["daily_protein_goal_g"], 115)
        self.assertEqual(profile["preferred_pace"], "relaxed")
        self.assertEqual(profile["home_airport"], "LAX")
        self.assertEqual(profile["max_trip_budget_usd"], 2400.0)

        fetched = get_concierge_preferences(self.ctx)  # type: ignore[arg-type]
        self.assertEqual(fetched["data"]["profile"]["daily_protein_goal_g"], 115)
        self.assertIn("Kyoto", fetched["data"]["supported_synthetic_cities"])

    def test_search_destinations_and_flights_known_and_unknown(self) -> None:
        found = search_destinations_and_flights(
            origin="SFO",
            destination="Kyoto, Japan",
            departure_date="2027-04-10",
            max_budget_usd=2200.0,
            tool_context=self.ctx,  # type: ignore[arg-type]
        )
        self.assertEqual(found["status"], "success")
        self.assertEqual(found["data"]["destination"], "Kyoto")
        self.assertGreaterEqual(len(found["data"]["flights"]), 1)
        self.assertEqual(self.ctx.state["selected_city"], "Kyoto")

        missing = search_destinations_and_flights(
            origin="SFO",
            destination="Atlantis",
            departure_date="2027-04-10",
            max_budget_usd=2200.0,
            tool_context=self.ctx,  # type: ignore[arg-type]
        )
        self.assertEqual(missing["status"], "not_found")
        self.assertIn("Available destinations", missing["error_message"])

    def test_search_accommodations_computes_totals(self) -> None:
        res = search_accommodations(
            city="Lisbon",
            nights=4,
            max_nightly_usd=150.0,
            preferred_amenity="kitchenette",
            tool_context=self.ctx,  # type: ignore[arg-type]
        )
        self.assertEqual(res["status"], "success")
        stays = res["data"]["accommodations"]
        self.assertGreaterEqual(len(stays), 1)
        self.assertEqual(stays[0]["total_stay_usd"], round(stays[0]["nightly_usd"] * 4, 2))
        self.assertTrue(stays[0]["matches_preferred_amenity"])

    def test_curate_meal_plan_hits_vegetarian_protein_goal(self) -> None:
        self.ctx.state["user:dietary_restrictions"] = ["vegetarian"]
        self.ctx.state["user:daily_protein_goal_g"] = 100
        res = curate_meal_and_dining_plan(
            city="Oaxaca",
            days=3,
            dietary_restrictions=["high-protein"],
            daily_food_budget_usd=50.0,
            tool_context=self.ctx,  # type: ignore[arg-type]
        )
        self.assertEqual(res["status"], "success")
        self.assertEqual(
            res["data"]["applied_dietary_restrictions"], ["high-protein", "vegetarian"]
        )
        self.assertTrue(res["data"]["strict_dietary_compliance"])
        self.assertGreaterEqual(res["data"]["average_daily_protein_g"], 100)
        for day_entry in res["data"]["daily_meal_schedule"]:
            self.assertIn("vegetarian", day_entry["dietary_tags"])
            self.assertIn("high-protein", day_entry["dietary_tags"])
            self.assertTrue(day_entry["meets_protein_goal"])

    def test_budget_audit_and_loop_escalation_gate(self) -> None:
        premature = approve_itinerary(
            approval_summary="Unchecked draft",
            total_estimated_usd=999.0,
            tool_context=self.ctx,  # type: ignore[arg-type]
        )
        self.assertEqual(premature["status"], "rejected")
        self.assertFalse(self.ctx.actions.escalate)

        over = estimate_trip_budget(
            flight_cost_usd=780.0,
            hotel_nightly_usd=165.0,
            nights=5,
            daily_meal_usd=55.0,
            activities_usd=200.0,
            max_budget_usd=1500.0,
            tool_context=self.ctx,  # type: ignore[arg-type]
        )
        self.assertFalse(over["data"]["within_budget"])
        self.assertFalse(self.ctx.state["budget_compliant"])

        compliant = estimate_trip_budget(
            flight_cost_usd=470.0,
            hotel_nightly_usd=88.0,
            nights=4,
            daily_meal_usd=32.0,
            activities_usd=90.0,
            max_budget_usd=1400.0,
            tool_context=self.ctx,  # type: ignore[arg-type]
        )
        self.assertTrue(compliant["data"]["within_budget"])
        self.assertTrue(self.ctx.state["budget_compliant"])

        approved = approve_itinerary(
            approval_summary="Lisbon 4-night vegetarian high-protein saver plan verified.",
            total_estimated_usd=compliant["data"]["grand_total_usd"],
            tool_context=self.ctx,  # type: ignore[arg-type]
        )
        self.assertEqual(approved["status"], "approved")
        self.assertTrue(self.ctx.actions.escalate)

    def test_human_in_the_loop_reservation_hold_lifecycle(self) -> None:
        # 1. Predicate triggers confirmation on multi-night or high-spend holds
        self.assertTrue(
            requires_human_booking_approval("Lisbon", "SYN-LS-219", "STAY-LS-02", 4, 1120.0)
        )
        self.assertFalse(
            requires_human_booking_approval("Oaxaca", "SYN-OX-208", "STAY-OX-02", 1, 450.0)
        )

        # 2. First call without confirmation pauses and emits request_confirmation
        pending = reserve_itinerary_hold(
            destination="Lisbon",
            flight_id="SYN-LS-219",
            hotel_id="STAY-LS-02",
            nights=4,
            total_estimated_usd=1120.0,
            tool_context=self.ctx,  # type: ignore[arg-type]
        )
        self.assertEqual(pending["status"], "pending_confirmation")
        self.assertEqual(len(self.ctx.confirmation_requests), 1)
        self.assertIn("pending_itinerary_hold", self.ctx.state)
        self.assertNotIn("active_itinerary_hold", self.ctx.state)

        # 3. User rejects confirmation -> hold is cancelled cleanly
        self.ctx.tool_confirmation = DummyConfirmation(confirmed=False)
        rejected = reserve_itinerary_hold(
            destination="Lisbon",
            flight_id="SYN-LS-219",
            hotel_id="STAY-LS-02",
            nights=4,
            total_estimated_usd=1120.0,
            tool_context=self.ctx,  # type: ignore[arg-type]
        )
        self.assertEqual(rejected["status"], "cancelled_by_user")
        self.assertNotIn("active_itinerary_hold", self.ctx.state)

        # 4. User approves confirmation -> 24h hold is recorded in state
        self.ctx.tool_confirmation = DummyConfirmation(confirmed=True)
        confirmed = reserve_itinerary_hold(
            destination="Lisbon",
            flight_id="SYN-LS-219",
            hotel_id="STAY-LS-02",
            nights=4,
            total_estimated_usd=1120.0,
            tool_context=self.ctx,  # type: ignore[arg-type]
        )
        self.assertEqual(confirmed["status"], "confirmed")
        self.assertEqual(confirmed["data"]["hold_id"], "HOLD-LIS-4N")
        self.assertIn("active_itinerary_hold", self.ctx.state)


if __name__ == "__main__":
    unittest.main()
