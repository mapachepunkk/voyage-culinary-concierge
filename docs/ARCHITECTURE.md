# Architecture Notes

## 1. Tool & Interface Boundaries (`app/tools.py`, `app/server.py`)

- **Primitive parameter types**: Tool signatures stick to `str`, `int`, `float`, and `list[str]` with Google-style docstrings so ADK's function schema builder produces clean declarations for Gemini.
- **Predictable return shape**: Tools return `{"status": ..., "data": ..., "error_message": ...}` instead of raising uncaught exceptions on bad city names or unapproved budgets, letting the calling agent adjust and retry.
- **Pre-tool checks**: `before_tool_guardrail` rejects negative budgets and out-of-range night counts (`1..30`) before tool functions run.
- **AgentTool reuse**: `packing_prep_specialist` is wrapped in `AgentTool` so both `voyage_culinary_concierge` (for quick packing questions) and `concierge_presenter` (at the end of full trip planning) share the same specialist agent.

## 2. State & Memory (`app/memory.py`, `app/callbacks.py`)

```mermaid
flowchart LR
    subgraph Session ["SessionService (In-Memory or SQLite)"]
        U["user:* keys\ndietary_restrictions\nhome_airport\nmax_trip_budget_usd"]
        S["Session keys (output_key)\ntravel_options\nculinary_plan\ndraft_itinerary\nbudget_audit"]
        T["temp:* keys\ntool_start_ns\nlast_tool_latency_ms"]
    end

    subgraph Memory ["MemoryService"]
        M["InMemoryMemoryService /\nVertexAiMemoryBankService"]
    end

    BeforeAgent["before_agent_hook\nSeeds default keys"] --> Session
    AfterAgent["after_agent_hook\nadd_session_to_memory()"] --> Memory
    Memory -- "load_memory" --> Root["voyage_culinary_concierge"]
```

- **Safe prompt templating**: `ensure_default_session_state` initializes every `{key}` referenced in sub-agent instructions during `before_agent_hook`, avoiding missing-key errors on fresh sessions.
- **Automatic dietary merging**: `curate_meal_and_dining_plan` merges explicit `dietary_restrictions` arguments with `state["user:dietary_restrictions"]`, so saved restrictions still apply even if the user doesn't repeat them every turn.
- **Context window cap**: `before_model_guardrail` trims `llm_request.contents` once history passes `MAX_CONTEXT_MESSAGES`, keeping the initial user prompt plus the most recent turns.

## 3. Orchestration, Strategic Model Routing & HITL (`app/agent.py`, `app/routing.py`)

1. **Strategic 3-tier model routing (`ModelRouter` in `app/routing.py`)**:
   - `fast_utility` (`gemini-2.5-flash-lite`): Assigned to `packing_prep_specialist` and `concierge_presenter`, which turn structured inputs into concise checklists and markdown tables without needing expensive reasoning tokens.
   - `tool_discovery` (`gemini-2.5-flash`): Assigned to `voyage_culinary_concierge`, `travel_logistics_researcher`, and `culinary_nutrition_researcher` for low-latency intent routing and parallel catalog tool calls.
   - `deep_reasoning` (`gemini-2.5-pro`): Assigned to `itinerary_composer` and `budget_and_dietary_auditor` inside `LoopAgent`, where reconciling flight/lodging cost trade-offs against daily protein targets and an 8% buffer benefits from stronger multi-constraint reasoning.
2. **Concurrent research (`parallel_discovery_crew`)**: `ParallelAgent` runs `travel_logistics_researcher` and `culinary_nutrition_researcher` at the same time since flights/hotels and local food options are independent lookups.
3. **Budget audit loop (`itinerary_refinement_loop`)**: `LoopAgent` (`max_iterations=3`) pairs `itinerary_composer` with `budget_and_dietary_auditor`:
   - `estimate_trip_budget` computes `flight + lodging + meals + activities + 8% contingency` in Python and sets `state["budget_compliant"]`.
   - `approve_itinerary` checks `state["budget_compliant"]` in code before setting `tool_context.actions.escalate = True` to exit the loop.
4. **Human-in-the-Loop confirmation (`reserve_itinerary_hold`)**:
   - Wrapped with `FunctionTool(reserve_itinerary_hold, require_confirmation=requires_human_booking_approval)` and paired with `App(..., resumability_config=ResumabilityConfig(is_resumable=True))`.
   - Inside the tool, when `tool_context.tool_confirmation` is absent, `tool_context.request_confirmation(hint=..., payload=...)` pauses execution until the user explicitly confirms or cancels the 24-hour reservation hold.

## 4. Observability (`app/observability.py`)

- `SdkTracerProvider` records spans to an in-memory ring buffer (`RingBufferSpanExporter`) and optionally exports over gRPC OTLP when `OTEL_EXPORTER_OTLP_ENDPOINT` is set.
- `JsonLogFormatter` attaches the active OpenTelemetry `trace_id` and `span_id` to every log line.
- `GET /metrics` returns current counters, per-tool average/max latency, and recent spans.

## 5. Container & Cloud Setup (`Dockerfile`, `deployment/`, `.github/workflows/`)

- `Dockerfile` builds wheels in a builder stage and runs `uvicorn app.server:app` as non-root user `concierge` (UID `10001`).
- `.github/workflows/deploy.yml` authenticates to GCP with Workload Identity Federation rather than static service-account keys.
- `deployment/terraform/main.tf` provisions Artifact Registry, Cloud Run v2, and a dedicated service account limited to Vertex AI, Cloud Trace, Logging, and Monitoring writer roles.
