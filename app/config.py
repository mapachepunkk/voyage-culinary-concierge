"""Runtime configuration loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class ConciergeConfig:
    """Immutable configuration settings for the Concierge service."""

    app_name: str = "voyage_culinary_concierge"
    app_version: str = "1.1.0"
    environment: str = "development"
    fast_model: str = "gemini-2.5-flash-lite"
    standard_model: str = "gemini-2.5-flash"
    reasoning_model: str = "gemini-2.5-pro"
    hitl_budget_threshold_usd: float = 1200.0
    log_level: str = "INFO"
    session_service_uri: str = ""
    agent_engine_id: str = ""
    otel_service_name: str = "voyage-culinary-concierge"
    otel_exporter_endpoint: str = ""
    enable_console_traces: bool = False
    max_loop_iterations: int = 3
    max_context_messages: int = 24

    @property
    def model_name(self) -> str:
        """Default standard-tier model alias."""
        return self.standard_model

    @classmethod
    def from_env(cls) -> ConciergeConfig:
        """Build configuration from current process environment."""
        return cls(
            app_name=os.getenv("APP_NAME", "voyage_culinary_concierge"),
            app_version=os.getenv("APP_VERSION", "1.1.0"),
            environment=os.getenv("APP_ENV", "development"),
            fast_model=os.getenv("CONCIERGE_FAST_MODEL", "gemini-2.5-flash-lite"),
            standard_model=os.getenv("CONCIERGE_MODEL", "gemini-2.5-flash"),
            reasoning_model=os.getenv("CONCIERGE_REASONING_MODEL", "gemini-2.5-pro"),
            hitl_budget_threshold_usd=float(os.getenv("HITL_BUDGET_THRESHOLD_USD", "1200.0")),
            log_level=os.getenv("LOG_LEVEL", "INFO").upper(),
            session_service_uri=os.getenv("SESSION_SERVICE_URI", "").strip(),
            agent_engine_id=os.getenv("AGENT_ENGINE_ID", "").strip(),
            otel_service_name=os.getenv("OTEL_SERVICE_NAME", "voyage-culinary-concierge"),
            otel_exporter_endpoint=os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "").strip(),
            enable_console_traces=os.getenv("ENABLE_CONSOLE_TRACES", "false").lower()
            in {"1", "true", "yes"},
            max_loop_iterations=int(os.getenv("MAX_LOOP_ITERATIONS", "3")),
            max_context_messages=int(os.getenv("MAX_CONTEXT_MESSAGES", "24")),
        )


CONFIG = ConciergeConfig.from_env()
