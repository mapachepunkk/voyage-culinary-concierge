"""Production FastAPI Server wrapping Google ADK API Server + Operational Endpoints.

Exposes:
- Standard ADK execution & developer web routes via `get_fast_api_app`
- `GET /healthz`: Liveness probe for Cloud Run / Kubernetes
- `GET /readyz`: Readiness probe verifying root_agent topology
- `GET /metrics`: Live telemetry counters, tool latency stats, and recent OTel spans
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import uvicorn
from fastapi import FastAPI
from google.adk.cli.fast_api import get_fast_api_app
from pydantic import BaseModel

from .agent import root_agent
from .config import CONFIG
from .observability import METRICS, SPAN_BUFFER, setup_observability
from .routing import ROUTER

setup_observability()

AGENTS_PARENT_DIR = str(Path(__file__).resolve().parent.parent)
SERVE_WEB_UI = os.getenv("SERVE_WEB_INTERFACE", "true").lower() in {"1", "true", "yes"}

fastapi_kwargs: dict[str, Any] = {
    "agents_dir": AGENTS_PARENT_DIR,
    "allow_origins": ["*"],
    "web": SERVE_WEB_UI,
}
if CONFIG.session_service_uri:
    fastapi_kwargs["session_service_uri"] = CONFIG.session_service_uri

app: FastAPI = get_fast_api_app(**fastapi_kwargs)
app.title = "Voyage & Culinary Concierge (ADK)"
app.version = CONFIG.app_version


class HealthResponse(BaseModel):
    """Schema for container liveness and readiness probes."""

    status: str
    service: str
    version: str
    root_agent: str
    sub_agents: list[str]


@app.get("/healthz", response_model=HealthResponse, tags=["ops"])
async def healthz() -> HealthResponse:
    """Container liveness probe."""
    return HealthResponse(
        status="ok",
        service=CONFIG.otel_service_name,
        version=CONFIG.app_version,
        root_agent=root_agent.name,
        sub_agents=[sa.name for sa in root_agent.sub_agents],
    )


@app.get("/readyz", response_model=HealthResponse, tags=["ops"])
async def readyz() -> HealthResponse:
    """Container readiness probe validating agent graph initialization."""
    return await healthz()


@app.get("/metrics", tags=["observability"])
async def metrics_snapshot() -> dict[str, Any]:
    """Return in-process telemetry counters, tool latencies, and recent trace spans."""
    return {
        "service": CONFIG.otel_service_name,
        "version": CONFIG.app_version,
        "model_routing": ROUTER.routing_table(),
        "metrics": METRICS.snapshot(),
        "recent_spans": SPAN_BUFFER.get_recent_spans()[-25:],
    }


if __name__ == "__main__":  # pragma: no cover
    port = int(os.getenv("PORT", "8080"))
    uvicorn.run("app.server:app", host="0.0.0.0", port=port)
