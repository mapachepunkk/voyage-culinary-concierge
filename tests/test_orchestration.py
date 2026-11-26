"""Unit tests verifying Multi-Agent Orchestration, Strategic Model Routing & HITL Gates."""

from __future__ import annotations

import unittest

from tests._adk_shim import install_adk_shim_if_needed

install_adk_shim_if_needed()

from app.agent import (  # noqa: E402
    budget_and_dietary_auditor,
    concierge_planning_pipeline,
    concierge_presenter,
    confirmable_hold_tool,
    culinary_nutrition_researcher,
    itinerary_composer,
    itinerary_refinement_loop,
    packing_prep_specialist,
    parallel_discovery_crew,
    root_agent,
    travel_logistics_researcher,
)
from app.routing import ROUTER, WorkloadTier  # noqa: E402


class TestMultiAgentOrchestration(unittest.TestCase):
    def test_root_coordinator_topology_and_hitl_tool(self) -> None:
        self.assertEqual(root_agent.name, "voyage_culinary_concierge")
        sub_names = [a.name for a in root_agent.sub_agents]
        self.assertEqual(sub_names, ["concierge_planning_pipeline"])
        self.assertIn(confirmable_hold_tool, root_agent.tools)

    def test_sequential_parallel_and_loop_pipeline_structure(self) -> None:
        stages = concierge_planning_pipeline.sub_agents
        self.assertEqual(
            [s.name for s in stages],
            [
                "parallel_discovery_crew",
                "itinerary_refinement_loop",
                "concierge_presenter",
            ],
        )

        parallel_names = [a.name for a in parallel_discovery_crew.sub_agents]
        self.assertEqual(
            parallel_names,
            ["travel_logistics_researcher", "culinary_nutrition_researcher"],
        )
        self.assertEqual(travel_logistics_researcher.output_key, "travel_options")
        self.assertEqual(culinary_nutrition_researcher.output_key, "culinary_plan")

        self.assertEqual(itinerary_refinement_loop.max_iterations, 3)
        loop_names = [a.name for a in itinerary_refinement_loop.sub_agents]
        self.assertEqual(loop_names, ["itinerary_composer", "budget_and_dietary_auditor"])
        self.assertEqual(itinerary_composer.output_key, "draft_itinerary")
        self.assertEqual(budget_and_dietary_auditor.output_key, "budget_audit")

        self.assertEqual(concierge_presenter.output_key, "final_concierge_plan")
        self.assertEqual(packing_prep_specialist.name, "packing_prep_specialist")

    def test_strategic_model_routing_assigns_distinct_tiers(self) -> None:
        # Fast utility tier (gemini-2.5-flash-lite)
        self.assertEqual(packing_prep_specialist.model, "gemini-2.5-flash-lite")
        self.assertEqual(concierge_presenter.model, "gemini-2.5-flash-lite")

        # Balanced tool-calling tier (gemini-2.5-flash)
        self.assertEqual(root_agent.model, "gemini-2.5-flash")
        self.assertEqual(travel_logistics_researcher.model, "gemini-2.5-flash")
        self.assertEqual(culinary_nutrition_researcher.model, "gemini-2.5-flash")

        # Deep reasoning & constraint audit tier (gemini-2.5-pro)
        self.assertEqual(itinerary_composer.model, "gemini-2.5-pro")
        self.assertEqual(budget_and_dietary_auditor.model, "gemini-2.5-pro")

        table = ROUTER.routing_table()
        tiers_used = {entry["tier"] for entry in table.values()}
        self.assertEqual(
            tiers_used,
            {
                WorkloadTier.FAST_UTILITY.value,
                WorkloadTier.TOOL_DISCOVERY.value,
                WorkloadTier.DEEP_REASONING.value,
            },
        )


if __name__ == "__main__":
    unittest.main()
