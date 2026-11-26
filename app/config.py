"""Centralized runtime configuration loaded from environment variables.

All defaults are strictly synthetic and safe for public open-source repositories.
"""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class ConciergeConfig:
    """Immutable configuration settings for the Concierge Agent service."""

    app_name: str = "voyage_culinary_concierge"
    app_version: str = "1.0.0"
    environment: str = "development"
    model_name: str = "gemini-2.5-flash"
    log_level: str = "INFO"
    session_service_uri: str = ""
    agent_engine_id: str = ""
    otel_service_name: str = "voyage-culinary-concierge"
    otel_exporter_endpoint: str = ""
    enable_console_traces: bool = False
    max_loop_iterations: int = 3
    max_context_messages: int = 24

    @classmethod
    def from_env(cls) -> ConciergeConfig:
        """Build configuration from current process environment."""
        return cls(
            app_name=os.getenv("APP_NAME", "voyage_culinary_concierge"),
            app_version=os.getenv("APP_VERSION", "1.0.0"),
            environment=os.getenv("APP_ENV", "development"),
            model_name=os.getenv("CONCIERGE_MODEL", "gemini-2.5-flash"),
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
