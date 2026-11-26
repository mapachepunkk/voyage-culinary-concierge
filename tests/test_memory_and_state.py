"""Unit tests for `user:*` state helpers and Session/Memory service factories."""

from __future__ import annotations

import unittest
from typing import Any

from tests._adk_shim import install_adk_shim_if_needed

install_adk_shim_if_needed()

from app.agent import root_agent  # noqa: E402
from app.config import ConciergeConfig  # noqa: E402
from app.memory import (  # noqa: E402
    USER_DIETARY_KEY,
    USER_HOME_AIRPORT_KEY,
    USER_MAX_BUDGET_KEY,
    USER_PACE_KEY,
    USER_PROTEIN_GOAL_KEY,
    create_concierge_runner,
    create_memory_service,
    create_session_service,
    ensure_default_session_state,
    get_user_profile_snapshot,
    update_user_profile_state,
)


class TestContextAndMemory(unittest.TestCase):
    def test_ensure_default_session_state_preserves_existing_values(self) -> None:
        state: dict[str, Any] = {USER_HOME_AIRPORT_KEY: "BOS", "travel_options": "Custom"}
        ensure_default_session_state(state)
        self.assertEqual(state[USER_HOME_AIRPORT_KEY], "BOS")
        self.assertEqual(state["travel_options"], "Custom")
        self.assertIn("culinary_plan", state)
        self.assertIn("draft_itinerary", state)
        self.assertIn("budget_audit", state)

    def test_scoped_user_state_normalization(self) -> None:
        state: dict[str, Any] = {}
        snapshot = update_user_profile_state(
            state,
            dietary_restrictions=["  Vegetarian ", "HIGH-PROTEIN", "vegetarian"],
            daily_protein_goal_g=120,
            preferred_pace="  PACKED ",
            home_airport=" jfk ",
            max_trip_budget_usd=3150.556,
        )
        self.assertEqual(state[USER_DIETARY_KEY], ["high-protein", "vegetarian"])
        self.assertEqual(state[USER_PROTEIN_GOAL_KEY], 120)
        self.assertEqual(state[USER_PACE_KEY], "packed")
        self.assertEqual(state[USER_HOME_AIRPORT_KEY], "JFK")
        self.assertEqual(state[USER_MAX_BUDGET_KEY], 3150.56)
        self.assertEqual(snapshot, get_user_profile_snapshot(state))

    def test_runner_wires_session_and_memory_services(self) -> None:
        cfg = ConciergeConfig(app_name="test_concierge_app")
        session_svc = create_session_service(cfg)
        memory_svc = create_memory_service(cfg)
        runner = create_concierge_runner(
            agent=root_agent,
            config=cfg,
            session_service=session_svc,
            memory_service=memory_svc,
        )
        self.assertIsNotNone(runner)
        self.assertEqual(runner.app_name, "test_concierge_app")


if __name__ == "__main__":
    unittest.main()
