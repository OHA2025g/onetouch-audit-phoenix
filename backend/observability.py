"""
Observability bootstrap (Loop 16 / Gate 7).

- Prometheus metrics at GET /metrics (scrapable, outside /api auth gate)
- OpenTelemetry traces via FastAPI instrumentation
  Exporters: none (default) | console | otlp
"""
from __future__ import annotations

import logging
import os
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)

_SERVICE_NAME_DEFAULT = "onetouch-audit-backend"
_configured = False
_status: Dict[str, Any] = {
    "metrics_enabled": False,
    "otel_enabled": False,
    "otel_exporter": "none",
    "service_name": _SERVICE_NAME_DEFAULT,
}


def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return str(raw).strip().lower() in ("1", "true", "yes", "on")


def observability_status() -> Dict[str, Any]:
    return dict(_status)


def setup_tracing(service_name: str) -> Dict[str, Any]:
    """Configure TracerProvider + optional exporter. Idempotent-ish per process."""
    from opentelemetry import trace
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter

    exporter_name = (os.environ.get("OTA_OTEL_EXPORTER") or "none").strip().lower()
    resource = Resource.create({
        "service.name": service_name,
        "service.namespace": "onetouch-audit",
    })
    provider = TracerProvider(resource=resource)

    if exporter_name == "console":
        provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))
    elif exporter_name == "otlp":
        endpoint = (
            os.environ.get("OTA_OTEL_ENDPOINT")
            or os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT")
            or "http://127.0.0.1:4318/v1/traces"
        ).strip()
        try:
            from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter

            provider.add_span_processor(
                BatchSpanProcessor(OTLPSpanExporter(endpoint=endpoint))
            )
        except Exception:
            logger.exception("OTLP exporter setup failed — continuing with no export")
            exporter_name = "none"
    else:
        exporter_name = "none"

    trace.set_tracer_provider(provider)
    return {"exporter": exporter_name, "service_name": service_name}


def instrument_fastapi(app, *, metrics: bool = True, tracing: bool = True) -> Dict[str, Any]:
    """Attach Prometheus instrumentator and/or OTel FastAPI instrumentation."""
    global _configured, _status
    service_name = (
        os.environ.get("OTA_OTEL_SERVICE_NAME")
        or os.environ.get("OTEL_SERVICE_NAME")
        or _SERVICE_NAME_DEFAULT
    ).strip() or _SERVICE_NAME_DEFAULT

    result: Dict[str, Any] = {
        "metrics_enabled": False,
        "otel_enabled": False,
        "otel_exporter": "none",
        "service_name": service_name,
    }

    if metrics:
        from prometheus_fastapi_instrumentator import Instrumentator

        # Exclude metrics scrape itself from latency histograms
        Instrumentator(
            should_group_status_codes=True,
            should_ignore_untemplated=True,
            excluded_handlers=["/metrics"],
        ).instrument(app).expose(app, endpoint="/metrics", include_in_schema=True)
        result["metrics_enabled"] = True
        logger.info("Prometheus metrics exposed at /metrics")

    if tracing:
        trace_info = setup_tracing(service_name)
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

        FastAPIInstrumentor.instrument_app(
            app,
            excluded_urls="metrics,health",
        )
        result["otel_enabled"] = True
        result["otel_exporter"] = trace_info["exporter"]
        logger.info(
            "OpenTelemetry FastAPI instrumentation on (exporter=%s service=%s)",
            result["otel_exporter"],
            service_name,
        )

    _status = result
    _configured = True
    return result


def setup_observability(app) -> Dict[str, Any]:
    """
    Wire metrics + traces based on env flags.

    OTA_METRICS_ENABLED (default 1)
    OTA_OTEL_ENABLED (default 1)
    OTA_OTEL_EXPORTER=none|console|otlp (default none)
    OTA_OTEL_SERVICE_NAME / OTEL_SERVICE_NAME
    OTA_OTEL_ENDPOINT / OTEL_EXPORTER_OTLP_ENDPOINT
    """
    global _status, _configured
    metrics = _env_bool("OTA_METRICS_ENABLED", True)
    tracing = _env_bool("OTA_OTEL_ENABLED", True)
    if not metrics and not tracing:
        _status = {
            "metrics_enabled": False,
            "otel_enabled": False,
            "otel_exporter": "none",
            "service_name": (
                os.environ.get("OTA_OTEL_SERVICE_NAME")
                or os.environ.get("OTEL_SERVICE_NAME")
                or _SERVICE_NAME_DEFAULT
            ),
        }
        _configured = False
        logger.info("Observability disabled (metrics=0 otel=0)")
        return observability_status()
    return instrument_fastapi(app, metrics=metrics, tracing=tracing)


def current_trace_context() -> Dict[str, Optional[str]]:
    """Return active trace/span ids for debugging / AI provenance hooks."""
    try:
        from opentelemetry import trace

        span = trace.get_current_span()
        ctx = span.get_span_context() if span else None
        if not ctx or not ctx.is_valid:
            return {"trace_id": None, "span_id": None}
        return {
            "trace_id": format(ctx.trace_id, "032x"),
            "span_id": format(ctx.span_id, "016x"),
        }
    except Exception:
        return {"trace_id": None, "span_id": None}
