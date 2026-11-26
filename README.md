# Voyage & Culinary Concierge

A multi-agent travel and meal-planning concierge built with [Google ADK for Python](https://google.github.io/adk-docs/).

> **Note:** All flights, stays, dining spots, and prices come from a local synthetic dataset (`app/synthetic_data.py` covering Kyoto, Lisbon, and Oaxaca). No external booking APIs, personal data, or credentials are included.

## Problem & Motivation

Traveling as a vegetarian while sticking to a healthy, high-protein diet is surprisingly tedious to plan. In a lot of cities, the default vegetarian options you find on the fly end up being pastries, plain pasta, or fried sides, which makes hitting daily protein targets hard unless you plan ahead for whole-food restaurants (tofu, tempeh, legumes, soba, eggs/skyr, seeds) and book a place with a kitchenette for quick breakfasts and snacks. Doing that alongside flight and hotel budget math usually means bouncing between half a dozen tabs and spreadsheets.

Single-prompt chat responses often drop nutrition constraints after a few turns or miscalculate total trip costs. This project breaks the workflow into focused ADK agents:

1. Store user nutrition and travel rules (`user:*` session state + cross-session `MemoryService`), including dietary tags and daily protein target in grams.
2. Research flights + kitchenette stays and high-protein vegetarian meal/grocery plans in parallel (`ParallelAgent`).
3. Draft an itinerary and verify the total cost in Python with an 8% contingency buffer, looping up to 3 times to switch to saver flights/stays if over budget without sacrificing daily protein goals (`LoopAgent` + `actions.escalate`).
4. Present the verified schedule, daily protein estimates, budget breakdown, and a short packing + portable protein snack list (`AgentTool`).
5. Gate any 24-hour itinerary hold behind an explicit **Human-in-the-Loop (HITL)** confirmation hook (`FunctionTool(require_confirmation=...)` + `tool_context.request_confirmation()` + `ResumabilityConfig(is_resumable=True)`).

## Architecture

```mermaid
flowchart TD
    User(["User message"]) --> Guard["before_model_guardrail\nPrompt injection, PII check & context trim"]
    Guard --> Root["voyage_culinary_concierge (LlmAgent)\nPreference tools + load_memory"]

    Root -- "Packing / snack prep" --> PackTool["AgentTool: packing_prep_specialist\n(gemini-2.5-flash-lite)"]
    Root -- "Place 24h hold" --> HITL["FunctionTool: reserve_itinerary_hold\nHITL require_confirmation + request_confirmation"]
    Root -- "Plan a trip" --> Seq["concierge_planning_pipeline (SequentialAgent)"]

    subgraph Stage1 ["1. parallel_discovery_crew (ParallelAgent)"]
        Travel["travel_logistics_researcher\nKitchenette stays & flights -> state['travel_options']"]
        Culinary["culinary_nutrition_researcher\nVegetarian + protein plan -> state['culinary_plan']"]
    end

    subgraph Stage2 ["2. itinerary_refinement_loop (LoopAgent, max 3)"]
        Composer["itinerary_composer\n-> state['draft_itinerary']"]
        Auditor["budget_and_dietary_auditor\nestimate_trip_budget + approve_itinerary"]
        Composer --> Auditor
        Auditor -- "Over budget: switch to saver tier" --> Composer
    end

    subgraph Stage3 ["3. Final output"]
        Presenter["concierge_presenter (LlmAgent)\nCalls packing_prep_specialist\n-> state['final_concierge_plan']"]
    end

    Seq --> Stage1 --> Stage2 --> Stage3
    Stage3 --> Memory["after_agent_hook\nOTel span + add_session_to_memory"]
```

## Key Components

- **Tools & HTTP Interface** (`app/tools.py`, `app/server.py`): 7 typed Python function tools returning `{status, data, error_message}` dicts (including daily protein gram calculations across local meals and kitchenette groceries), `packing_prep_specialist` wrapped via `AgentTool`, and a FastAPI server (`get_fast_api_app`) exposing `/healthz`, `/readyz`, and `/metrics`.
- **State & Memory** (`app/memory.py`, `app/callbacks.py`): Tracks `user:dietary_restrictions`, `user:daily_protein_goal_g`, `user:home_airport`, and `user:max_trip_budget_usd`, `temp:*` timing state, `output_key` handoffs between sub-agents, `load_memory`, and automatic `add_session_to_memory()` persistence. Supports `InMemorySessionService` by default or SQLite/DB via `SESSION_SERVICE_URI`.
- **Orchestration, Model Routing & HITL** (`app/agent.py`, `app/routing.py`, `app/callbacks.py`):
  - **Multi-agent workflow**: Combines `LlmAgent`, `SequentialAgent`, `ParallelAgent`, and `LoopAgent` (exiting early via `tool_context.actions.escalate = True` once `estimate_trip_budget` passes).
  - **Strategic 3-tier model routing** (`app/routing.py`): Routes checklist/markdown formatting (`packing_prep_specialist`, `concierge_presenter`) to `gemini-2.5-flash-lite`, front-door routing and parallel tool calls (`voyage_culinary_concierge`, `travel_logistics_researcher`, `culinary_nutrition_researcher`) to `gemini-2.5-flash`, and multi-constraint synthesis + budget/macro auditing (`itinerary_composer`, `budget_and_dietary_auditor`) to `gemini-2.5-pro`.
  - **Human-in-the-Loop confirmation**: `reserve_itinerary_hold` is wrapped with `FunctionTool(..., require_confirmation=requires_human_booking_approval)`, calls `tool_context.request_confirmation()`, and runs inside an ADK `App` configured with `ResumabilityConfig(is_resumable=True)`.
  - **Guardrails**: Pre-model and pre-tool callbacks block prompt-injection phrases, card/SSN patterns, and invalid negative budgets.
- **Observability** (`app/observability.py`): OpenTelemetry `SdkTracerProvider` (with optional OTLP gRPC export), JSON logs correlated with `trace_id` and `span_id`, ADK `LoggingPlugin`, and live latency/counter snapshots on `GET /metrics`.
- **Deployment & CI/CD** (`Dockerfile`, `.github/workflows/`, `deployment/`): Two-stage non-root `Dockerfile`, GitHub Actions CI (Ruff, credential hygiene check, pytest, eval schema validation, Docker build), keyless Workload Identity Federation CD workflow, Cloud Build config, and Terraform for Cloud Run v2 + Artifact Registry.

## Repository Layout

```text
voyage-culinary-concierge/
  .github/workflows/
    ci.yml
    deploy.yml
  app/
    __init__.py          # Exports root_agent for ADK CLI & evaluator
    agent.py             # Multi-agent pipeline definition
    callbacks.py         # Guardrails, context window trimming & OTel hooks
    config.py            # Environment settings
    memory.py            # SessionService / MemoryService setup & state helpers
    observability.py     # OpenTelemetry tracer, JSON log formatter & metrics
    server.py            # FastAPI entrypoint (/healthz, /readyz, /metrics)
    synthetic_data.py    # Synthetic Kyoto, Lisbon & Oaxaca catalog + protein macros
    tools.py             # Domain tools, protein/budget math & loop escalation
  deployment/
    cloudbuild.yaml
    terraform/           # Cloud Run v2 + IAM + Artifact Registry
  docs/
    ARCHITECTURE.md
  notebooks/
    concierge_walkthrough.ipynb
  tests/
    eval/                # ADK AgentEvaluator dataset & threshold config
    test_*.py            # Unit tests for tools, memory, callbacks & graph
  Dockerfile
  Makefile
  pyproject.toml
```

## Getting Started

```bash
git clone https://github.com/mapachepunkk/voyage-culinary-concierge.git
cd voyage-culinary-concierge

python3 -m venv .venv
source .venv/bin/activate
make install

cp .env.example .env
# Add GOOGLE_API_KEY to .env
```

### Running Locally

```bash
# ADK Developer Web UI
make web

# CLI chat
make run

# FastAPI server on http://localhost:8080
make server
```

Sample prompts:
- `"Save my preferences: I'm vegetarian on a high-protein diet aiming for 110g of protein a day, flying from SFO, relaxed pace, max budget $1,600."`
- `"Plan a 4-night trip to Lisbon departing 2027-05-12 under $1,450 total with healthy high-protein vegetarian meals and kitchenette grocery prep."`
- `"What portable vegetarian protein snacks and gear should I pack for 5 autumn days in Kyoto?"`

## Testing & Evaluation

```bash
# Unit tests (tools, state/memory, guardrails, telemetry, orchestration)
make test

# Live ADK trajectory evaluation (requires GOOGLE_API_KEY)
make eval

# Linter & credential hygiene check
make lint
make secret-check
```

## License

Apache-2.0
