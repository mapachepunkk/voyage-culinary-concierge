"""Voyage & Culinary Concierge ADK Package.

Exposes `agent` and `root_agent` at package root so `adk web`, `adk run app`,
and `AgentEvaluator` discover the multi-agent hierarchy automatically.
"""

from . import agent
from .agent import root_agent

__all__ = ["agent", "root_agent"]
