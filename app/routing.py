"""Strategic model routing across cost, latency, and reasoning complexity tiers.

Assigns each agent role to an appropriate Gemini model tier rather than using a
one-size-fits-all model across simple formatting, parallel tool lookups, and
multi-constraint financial/nutrition reasoning.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from .config import CONFIG, ConciergeConfig
from .observability import METRICS


class WorkloadTier(str, Enum):
    """Execution tiers balancing latency/cost against reasoning depth."""

    FAST_UTILITY = "fast_utility"
    TOOL_DISCOVERY = "tool_discovery"
    DEEP_REASONING = "deep_reasoning"


@dataclass(frozen=True)
class RouteDecision:
    """Selected model ID and routing rationale for an agent role."""

    agent_role: str
    tier: WorkloadTier
    model_id: str
    rationale: str


AGENT_TIER_MAP: dict[str, tuple[WorkloadTier, str]] = {
    "packing_prep_specialist": (
        WorkloadTier.FAST_UTILITY,
        "Short checklist and travel-snack generation needs low latency, not heavy reasoning.",
    ),
    "concierge_presenter": (
        WorkloadTier.FAST_UTILITY,
        "Formats already-verified state outputs into markdown with minimal token cost.",
    ),
    "voyage_culinary_concierge": (
        WorkloadTier.TOOL_DISCOVERY,
        "Front-door intent routing, memory lookup, and HITL hold dispatch.",
    ),
    "travel_logistics_researcher": (
        WorkloadTier.TOOL_DISCOVERY,
        "Concurrent flight and kitchenette lodging tool calls inside ParallelAgent.",
    ),
    "culinary_nutrition_researcher": (
        WorkloadTier.TOOL_DISCOVERY,
        "Concurrent vegetarian dining and daily protein macro lookup inside ParallelAgent.",
    ),
    "itinerary_composer": (
        WorkloadTier.DEEP_REASONING,
        "Multi-constraint synthesis balancing flight/hotel tiers, protein targets, and audit notes.",
    ),
    "budget_and_dietary_auditor": (
        WorkloadTier.DEEP_REASONING,
        "Strict financial buffer verification, protein goal auditing, and loop-exit control.",
    ),
}


class ModelRouter:
    """Resolves Gemini model IDs per agent workload tier and tracks routing metrics."""

    def __init__(self, config: ConciergeConfig = CONFIG) -> None:
        self._config = config

    def model_for_tier(self, tier: WorkloadTier) -> str:
        if tier == WorkloadTier.FAST_UTILITY:
            return self._config.fast_model
        if tier == WorkloadTier.DEEP_REASONING:
            return self._config.reasoning_model
        return self._config.standard_model

    def resolve(self, agent_name: str) -> RouteDecision:
        tier, rationale = AGENT_TIER_MAP.get(
            agent_name,
            (WorkloadTier.TOOL_DISCOVERY, "Default balanced tool-calling tier."),
        )
        model_id = self.model_for_tier(tier)
        METRICS.increment(f"routing.tier.{tier.value}")
        return RouteDecision(
            agent_role=agent_name,
            tier=tier,
            model_id=model_id,
            rationale=rationale,
        )

    def routing_table(self) -> dict[str, dict[str, str]]:
        """Export full agent-to-model assignment map for diagnostics and tests."""
        table: dict[str, dict[str, str]] = {}
        for agent_name in AGENT_TIER_MAP:
            decision = self.resolve(agent_name)
            table[agent_name] = {
                "tier": decision.tier.value,
                "model_id": decision.model_id,
                "rationale": decision.rationale,
            }
        return table


ROUTER = ModelRouter(CONFIG)
