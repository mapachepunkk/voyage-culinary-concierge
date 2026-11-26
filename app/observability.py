"""Observability, OpenTelemetry Distributed Tracing, Structured Logging & Metrics.

Implements OpenTelemetry GenAI semantic conventions, trace-correlated JSON logs,
and an in-process MetricsCollector exposed via `/metrics` and inspectable in tests.
"""

from __future__ import annotations

import json
import logging
import sys
import threading
import time
from collections import defaultdict
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Iterator

from .config import CONFIG

try:
    from opentelemetry import trace
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import ReadableSpan, SdkTracerProvider
    from opentelemetry.sdk.trace.export import (
        BatchSpanProcessor,
        ConsoleSpanExporter,
        SimpleSpanProcessor,
        SpanExporter,
        SpanExportResult,
    )

    OTEL_AVAILABLE = True
except ImportError:  # pragma: no cover - fallback for bare stdlib environments
    OTEL_AVAILABLE = False
    trace = None  # type: ignore[assignment]


class RingBufferSpanExporter(SpanExporter if OTEL_AVAILABLE else object):  # type: ignore[misc]
    """Bounded in-memory span exporter for diagnostics, health checks, and tests."""

    def __init__(self, max_spans: int = 250) -> None:
        self._max_spans = max_spans
        self._spans: list[dict[str, Any]] = []
        self._lock = threading.Lock()

    def export(self, spans: Any) -> Any:
        with self._lock:
            for span in spans:
                ctx = span.get_span_context()
                self._spans.append(
                    {
                        "name": span.name,
                        "trace_id": f"{ctx.trace_id:032x}",
                        "span_id": f"{ctx.span_id:016x}",
                        "attributes": dict(span.attributes or {}),
                        "start_time_ns": span.start_time,
                        "end_time_ns": span.end_time,
                        "status": span.status.status_code.name if span.status else "UNSET",
                    }
                )
            if len(self._spans) > self._max_spans:
                self._spans = self._spans[-self._max_spans :]
        return SpanExportResult.SUCCESS if OTEL_AVAILABLE else None

    def record_fallback_span(
        self,
        name: str,
        attributes: dict[str, Any],
        duration_ms: float,
        status: str = "OK",
    ) -> None:
        """Record span metadata even when opentelemetry-sdk is not installed."""
        with self._lock:
            self._spans.append(
                {
                    "name": name,
                    "trace_id": "0" * 32,
                    "span_id": f"{len(self._spans) + 1:016x}",
                    "attributes": dict(attributes),
                    "duration_ms": round(duration_ms, 3),
                    "status": status,
                }
            )
            if len(self._spans) > self._max_spans:
                self._spans = self._spans[-self._max_spans :]

    def get_recent_spans(self) -> list[dict[str, Any]]:
        with self._lock:
            return list(self._spans)

    def clear(self) -> None:
        with self._lock:
            self._spans.clear()


class MetricsCollector:
    """Thread-safe telemetry aggregator for agent runs, tools, guardrails, and latency."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._counters: dict[str, int] = defaultdict(int)
        self._tool_latencies_ms: dict[str, list[float]] = defaultdict(list)

    def increment(self, metric_name: str, value: int = 1) -> None:
        with self._lock:
            self._counters[metric_name] += value

    def record_tool_latency(self, tool_name: str, latency_ms: float) -> None:
        with self._lock:
            bucket = self._tool_latencies_ms[tool_name]
            bucket.append(round(latency_ms, 3))
            if len(bucket) > 200:
                del bucket[:-200]

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            latency_summary = {
                tool: {
                    "count": len(vals),
                    "avg_ms": round(sum(vals) / len(vals), 3) if vals else 0.0,
                    "max_ms": round(max(vals), 3) if vals else 0.0,
                }
                for tool, vals in self._tool_latencies_ms.items()
            }
            return {
                "counters": dict(self._counters),
                "tool_latency_ms": latency_summary,
            }

    def reset(self) -> None:
        with self._lock:
            self._counters.clear()
            self._tool_latencies_ms.clear()


class JsonLogFormatter(logging.Formatter):
    """Structured JSON formatter that injects active OpenTelemetry trace/span IDs."""

    def format(self, record: logging.LogRecord) -> str:
        trace_id = "0" * 32
        span_id = "0" * 16
        if OTEL_AVAILABLE and trace is not None:
            current_span = trace.get_current_span()
            span_ctx = current_span.get_span_context() if current_span else None
            if span_ctx and span_ctx.is_valid:
                trace_id = f"{span_ctx.trace_id:032x}"
                span_id = f"{span_ctx.span_id:016x}"

        payload: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "severity": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "service": CONFIG.otel_service_name,
            "trace_id": trace_id,
            "span_id": span_id,
        }
        event_data = getattr(record, "event_data", None)
        if isinstance(event_data, dict):
            payload["event_data"] = event_data
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


SPAN_BUFFER = RingBufferSpanExporter()
METRICS = MetricsCollector()
_INITIALIZED = False


def setup_observability() -> logging.Logger:
    """Configure structured JSON logging and OpenTelemetry TracerProvider idempotently."""
    global _INITIALIZED
    logger = logging.getLogger("concierge")
    logger.setLevel(getattr(logging, CONFIG.log_level, logging.INFO))

    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(JsonLogFormatter())
        logger.addHandler(handler)
        logger.propagate = False

    if not _INITIALIZED and OTEL_AVAILABLE and trace is not None:
        resource = Resource.create(
            {
                "service.name": CONFIG.otel_service_name,
                "service.version": CONFIG.app_version,
                "deployment.environment": CONFIG.environment,
            }
        )
        provider = SdkTracerProvider(resource=resource)
        provider.add_span_processor(SimpleSpanProcessor(SPAN_BUFFER))

        if CONFIG.enable_console_traces:
            provider.add_span_processor(SimpleSpanProcessor(ConsoleSpanExporter()))

        if CONFIG.otel_exporter_endpoint:
            try:
                from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import (
                    OTLPSpanExporter,
                )

                otlp_exporter = OTLPSpanExporter(endpoint=CONFIG.otel_exporter_endpoint)
                provider.add_span_processor(BatchSpanProcessor(otlp_exporter))
            except Exception as exc:  # pragma: no cover
                logger.warning(
                    "Failed to initialize OTLP exporter; continuing with local span buffer",
                    extra={"event_data": {"error": str(exc)}},
                )

        trace.set_tracer_provider(provider)
        _INITIALIZED = True
    else:
        _INITIALIZED = True

    return logger


LOGGER = setup_observability()


@contextmanager
def trace_span(span_name: str, attributes: dict[str, Any] | None = None) -> Iterator[Any]:
    """Create an OpenTelemetry span (or fallback span record) with GenAI attributes."""
    attrs = {"gen_ai.system": "google_adk", **(attributes or {})}
    start = time.perf_counter()

    if OTEL_AVAILABLE and trace is not None:
        tracer = trace.get_tracer(CONFIG.otel_service_name, CONFIG.app_version)
        with tracer.start_as_current_span(span_name) as span:
            for key, val in attrs.items():
                if val is not None:
                    span.set_attribute(key, str(val) if isinstance(val, (list, dict)) else val)
            yield span
    else:
        status = "OK"
        try:
            yield None
        except Exception:
            status = "ERROR"
            raise
        finally:
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            SPAN_BUFFER.record_fallback_span(span_name, attrs, elapsed_ms, status=status)
