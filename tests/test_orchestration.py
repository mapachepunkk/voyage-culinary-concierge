"""Unit tests verifying Multi-Agent Orchestration Graph & State Handoffs."""

from __future__ import annotations

import unittest

from tests._adk_shim import install_adk_shim_if_needed

install_adk_shim_if_needed()

from app.agent import (  # noqa: E402
    budget_and_dietary_auditor,
    concierge_planning_pipeline,
    concierge_presenter,
    culinary_nutrition_researcher,
    itinerary_composer,
    itinerary_refinement_loop,
    packing_prep_specialist,
    parallel_discovery_crew,
    root_agent,
    travel_logistics_researcher,
)


class TestMultiAgentOrchestration(unittest.TestCase):
    def test_root_coordinator_topology(self) -> None:
        self.assertEqual(root_agent.name, "voyage_culinary_concierge")
        sub_names = [a.name for a in root_agent.sub_agents]
        self.assertEqual(sub_names, ["concierge_planning_pipeline"])
        self.assertGreaterEqual(len(root_agent.tools), 4)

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

        # Stage 1: Parallel Discovery Crew
        parallel_names = [a.name for a in parallel_discovery_crew.sub_agents]
        self.assertEqual(
            parallel_names,
            ["travel_logistics_researcher", "culinary_nutrition_researcher"],
        )
        self.assertEqual(travel_logistics_researcher.output_key, "travel_options")
        self.assertEqual(culinary_nutrition_researcher.output_key, "culinary_plan")

        # Stage 2: Iterative Refinement Loop
        self.assertEqual(itinerary_refinement_loop.max_iterations, 3)
        loop_names = [a.name for a in itinerary_refinement_loop.sub_agents]
        self.assertEqual(loop_names, ["itinerary_composer", "budget_and_dietary_auditor"])
        self.assertEqual(itinerary_composer.output_key, "draft_itinerary")
        self.assertEqual(budget_and_dietary_auditor.output_key, "budget_audit")

        # Stage 3: Final Presenter + AgentTool specialist
        self.assertEqual(concierge_presenter.output_key, "final_concierge_plan")
        self.assertEqual(packing_prep_specialist.name, "packing_prep_specialist")


if __name__ == "__main__":
    unittest.main()
