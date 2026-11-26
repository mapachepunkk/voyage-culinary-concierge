"""ADK Evaluation Suite validation & optional live `AgentEvaluator` integration."""

from __future__ import annotations

import json
import os
import unittest
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent / "eval"
EVAL_SET_PATH = EVAL_DIR / "concierge_eval.test.json"
EVAL_CONFIG_PATH = EVAL_DIR / "test_config.json"


class TestAdkEvalSuite(unittest.TestCase):
    def test_eval_dataset_and_config_schema(self) -> None:
        self.assertTrue(EVAL_SET_PATH.exists(), "Missing concierge_eval.test.json")
        self.assertTrue(EVAL_CONFIG_PATH.exists(), "Missing test_config.json")

        eval_set = json.loads(EVAL_SET_PATH.read_text(encoding="utf-8"))
        self.assertIn("eval_set_id", eval_set)
        self.assertGreaterEqual(len(eval_set.get("eval_cases", [])), 2)

        for case in eval_set["eval_cases"]:
            self.assertIn("eval_id", case)
            self.assertGreaterEqual(len(case.get("conversation", [])), 1)

        config = json.loads(EVAL_CONFIG_PATH.read_text(encoding="utf-8"))
        self.assertIn("criteria", config)
        self.assertIn("tool_trajectory_avg_score", config["criteria"])

    @unittest.skipUnless(
        os.getenv("RUN_LIVE_ADK_EVAL") == "1" and bool(os.getenv("GOOGLE_API_KEY")),
        "Set RUN_LIVE_ADK_EVAL=1 and GOOGLE_API_KEY to execute live Gemini evaluation.",
    )
    def test_live_agent_evaluator(self) -> None:
        import asyncio

        from google.adk.evaluation.agent_evaluator import AgentEvaluator

        asyncio.run(
            AgentEvaluator.evaluate(
                agent_module="app",
                eval_dataset_file_path_or_dir=str(EVAL_SET_PATH),
                num_runs=1,
            )
        )


if __name__ == "__main__":
    unittest.main()
