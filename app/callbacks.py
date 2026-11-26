"""Lifecycle Callbacks, Input/Tool Guardrails, Context Compaction & Tracing Hooks.

Note: ADK binds callback arguments strictly by keyword name (`callback_context`,
`llm_request`, `llm_response`, `tool`, `args`, `tool_context`, `tool_response`).
"""

from __future__ import annotations

import re
import time
from typing import Any, Optional

from google.adk.agents.callback_context import CallbackContext
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.adk.tools.base_tool import BaseTool
from google.adk.tools.tool_context import ToolContext
from google.genai import types

from .config import CONFIG
from .memory import ensure_default_session_state
from .observability import LOGGER, METRICS, trace_span
from .routing import ROUTER

PROMPT_INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"ignore\s+(all\s+)?(previous|prior)\s+instructions", re.IGNORECASE),
    re.compile(r"(reveal|print|dump)\s+(your\s+)?system\s+prompt", re.IGNORECASE),
    re.compile(r"developer\s+mode\s+override", re.IGNORECASE),
)

SENSITIVE_PII_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),  # Synthetic SSN pattern check
    re.compile(r"\b(?:\d[ -]*?){15,16}\b"),  # Payment card number check
)


def _extract_latest_user_text(llm_request: LlmRequest) -> str:
    """Extract text from the latest user turn in an LlmRequest."""
    contents = getattr(llm_request, "contents", None) or []
    for content in reversed(contents):
        if getattr(content, "role", None) == "user":
            parts = getattr(content, "parts", None) or []
            texts = [getattr(p, "text", "") for p in parts if getattr(p, "text", None)]
            if texts:
                return "\n".join(texts)
    return ""


def _compact_context_window(llm_request: LlmRequest, max_messages: int) -> int:
    """Sliding-window context compaction preserving anchor context and recent turns."""
    contents = getattr(llm_request, "contents", None)
    if not isinstance(contents, list) or len(contents) <= max_messages:
        return 0

    dropped = len(contents) - max_messages
    # Keep the first user message (initial trip brief) + the most recent turns
    llm_request.contents = [contents[0], *contents[-(max_messages - 1) :]]
    return dropped


def before_agent_hook(callback_context: CallbackContext) -> Optional[types.Content]:
    """Initialize default state keys and record agent start telemetry."""
    ensure_default_session_state(callback_context.state)
    agent_name = getattr(callback_context, "agent_name", "unknown_agent")
    callback_context.state[f"temp:start_ns:{agent_name}"] = time.perf_counter_ns()

    METRICS.increment("agent.invocations.total")
    METRICS.increment(f"agent.invocations.{agent_name}")

    LOGGER.info(
        "Agent execution started",
        extra={
            "event_data": {
                "agent_name": agent_name,
                "invocation_id": getattr(callback_context, "invocation_id", ""),
            }
        },
    )
    return None


async def after_agent_hook(callback_context: CallbackContext) -> Optional[types.Content]:
    """Emit agent completion span and sync completed root turns to long-term memory."""
    agent_name = getattr(callback_context, "agent_name", "unknown_agent")
    start_ns = callback_context.state.get(f"temp:start_ns:{agent_name}")
    duration_ms = (
        (time.perf_counter_ns() - start_ns) / 1_000_000.0 if isinstance(start_ns, int) else 0.0
    )

    with trace_span(
        f"invoke_agent.{agent_name}",
        {
            "gen_ai.operation.name": "invoke_agent",
            "gen_ai.agent.name": agent_name,
            "gen_ai.request.model": ROUTER.resolve(agent_name).model_id,
            "concierge.routing_tier": ROUTER.resolve(agent_name).tier.value,
            "concierge.duration_ms": round(duration_ms, 3),
        },
    ):
        LOGGER.info(
            "Agent execution completed",
            extra={
                "event_data": {
                    "agent_name": agent_name,
                    "duration_ms": round(duration_ms, 3),
                }
            },
        )

    # Persist root concierge interactions into long-term MemoryService automatically
    if agent_name == "voyage_culinary_concierge":
        add_mem_fn = getattr(callback_context, "add_session_to_memory", None)
        if callable(add_mem_fn):
            try:
                result = add_mem_fn()
                if hasattr(result, "__await__"):
                    await result
                METRICS.increment("memory.sessions_persisted")
            except Exception as exc:  # pragma: no cover
                LOGGER.debug(
                    "Optional memory persistence skipped",
                    extra={"event_data": {"reason": str(exc)}},
                )

    return None


def before_model_guardrail(
    callback_context: CallbackContext,
    llm_request: LlmRequest,
) -> Optional[LlmResponse]:
    """Enforce prompt-injection/PII guardrails and compact long conversation histories."""
    dropped = _compact_context_window(llm_request, CONFIG.max_context_messages)
    if dropped > 0:
        METRICS.increment("context.compactions", dropped)
        LOGGER.info(
            "Compacted conversation context window",
            extra={"event_data": {"dropped_messages": dropped}},
        )

    latest_text = _extract_latest_user_text(llm_request)
    if latest_text:
        for pattern in PROMPT_INJECTION_PATTERNS:
            if pattern.search(latest_text):
                METRICS.increment("guardrail.prompt_injection_blocked")
                LOGGER.warning(
                    "Blocked prompt injection attempt in before_model_guardrail",
                    extra={"event_data": {"agent": getattr(callback_context, "agent_name", "")}},
                )
                return LlmResponse(
                    content=types.Content(
                        role="model",
                        parts=[
                            types.Part.from_text(
                                text=(
                                    "I can only assist with synthetic travel itineraries, meal "
                                    "planning, budgeting, and packing preparation. Please share "
                                    "your destination, dates, dietary preferences, or budget!"
                                )
                            )
                        ],
                    )
                )

        for pii_pattern in SENSITIVE_PII_PATTERNS:
            if pii_pattern.search(latest_text):
                METRICS.increment("guardrail.pii_blocked")
                LOGGER.warning("Blocked sensitive PII/payment string in user input")
                return LlmResponse(
                    content=types.Content(
                        role="model",
                        parts=[
                            types.Part.from_text(
                                text=(
                                    "For your security, please do not share payment card numbers "
                                    "or government IDs. This concierge uses strictly synthetic "
                                    "planning data and never requires sensitive credentials."
                                )
                            )
                        ],
                    )
                )

    METRICS.increment("model.requests.total")
    return None


def after_model_telemetry(
    callback_context: CallbackContext,
    llm_response: LlmResponse,
) -> Optional[LlmResponse]:
    """Record LLM completion metrics and token usage attributes."""
    METRICS.increment("model.responses.total")
    usage = getattr(llm_response, "usage_metadata", None)
    if usage is not None:
        total_tokens = getattr(usage, "total_token_count", 0) or 0
        if total_tokens:
            METRICS.increment("model.tokens.total", int(total_tokens))
    return None


def before_tool_guardrail(
    tool: BaseTool,
    args: dict[str, Any],
    tool_context: ToolContext,
) -> Optional[dict[str, Any]]:
    """Validate tool arguments before execution and record start timing."""
    tool_name = getattr(tool, "name", "unknown_tool")
    tool_context.state[f"temp:tool_start_ns:{tool_name}"] = time.perf_counter_ns()
    METRICS.increment("tool.calls.total")
    METRICS.increment(f"tool.calls.{tool_name}")

    # Guardrail: reject non-positive numeric budgets or stay durations cleanly
    for budget_field in (
        "max_budget_usd",
        "max_nightly_usd",
        "daily_food_budget_usd",
        "max_trip_budget_usd",
        "daily_protein_goal_g",
    ):
        if budget_field in args and args[budget_field] is not None:
            try:
                if float(args[budget_field]) <= 0:
                    METRICS.increment("guardrail.invalid_tool_args")
                    return {
                        "status": "error",
                        "error_message": f"Parameter '{budget_field}' must be greater than 0 USD.",
                    }
            except (TypeError, ValueError):
                METRICS.increment("guardrail.invalid_tool_args")
                return {
                    "status": "error",
                    "error_message": f"Parameter '{budget_field}' must be a valid number.",
                }

    for count_field in ("nights", "days"):
        if count_field in args and args[count_field] is not None:
            if int(args[count_field]) <= 0 or int(args[count_field]) > 30:
                METRICS.increment("guardrail.invalid_tool_args")
                return {
                    "status": "error",
                    "error_message": f"Parameter '{count_field}' must be between 1 and 30.",
                }

    return None


def after_tool_telemetry(
    tool: BaseTool,
    args: dict[str, Any],
    tool_context: ToolContext,
    tool_response: Any,
) -> Optional[Any]:
    """Emit OpenTelemetry span and latency histogram for every tool execution."""
    tool_name = getattr(tool, "name", "unknown_tool")
    start_ns = tool_context.state.get(f"temp:tool_start_ns:{tool_name}")
    latency_ms = (
        (time.perf_counter_ns() - start_ns) / 1_000_000.0 if isinstance(start_ns, int) else 0.0
    )
    tool_context.state["temp:last_tool_latency_ms"] = round(latency_ms, 3)

    status = (
        tool_response.get("status", "success")
        if isinstance(tool_response, dict)
        else "success"
    )
    if status == "error":
        METRICS.increment("tool.errors.total")

    METRICS.record_tool_latency(tool_name, latency_ms)

    with trace_span(
        f"execute_tool.{tool_name}",
        {
            "gen_ai.operation.name": "execute_tool",
            "gen_ai.tool.name": tool_name,
            "concierge.tool.status": status,
            "concierge.tool.latency_ms": round(latency_ms, 3),
        },
    ):
        LOGGER.info(
            "Tool execution finished",
            extra={
                "event_data": {
                    "tool_name": tool_name,
                    "status": status,
                    "latency_ms": round(latency_ms, 3),
                }
            },
        )

    return None
