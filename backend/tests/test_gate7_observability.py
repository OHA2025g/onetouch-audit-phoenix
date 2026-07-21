"""Loop 16 — OpenTelemetry traces + Prometheus /metrics."""
from __future__ import annotations

import os

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient


def test_setup_observability_exposes_metrics(monkeypatch):
    monkeypatch.setenv("OTA_METRICS_ENABLED", "1")
    monkeypatch.setenv("OTA_OTEL_ENABLED", "1")
    monkeypatch.setenv("OTA_OTEL_EXPORTER", "none")
    monkeypatch.setenv("OTA_OTEL_SERVICE_NAME", "ota-test")

    from observability import observability_status, setup_observability

    app = FastAPI()

    @app.get("/hello")
    def hello():
        return {"ok": True}

    info = setup_observability(app)
    assert info["metrics_enabled"] is True
    assert info["otel_enabled"] is True
    assert info["service_name"] == "ota-test"

    client = TestClient(app)
    assert client.get("/hello").status_code == 200
    r = client.get("/metrics")
    assert r.status_code == 200
    body = r.text
    assert "http_request" in body or "python_info" in body
    status = observability_status()
    assert status["metrics_enabled"] is True


def test_observability_can_disable(monkeypatch):
    monkeypatch.setenv("OTA_METRICS_ENABLED", "0")
    monkeypatch.setenv("OTA_OTEL_ENABLED", "0")

    # Fresh module status via instrument path
    import observability as obs

    app = FastAPI()
    info = obs.setup_observability(app)
    assert info.get("metrics_enabled") is False
    assert info.get("otel_enabled") is False


def test_current_trace_context_shape():
    from observability import current_trace_context

    ctx = current_trace_context()
    assert "trace_id" in ctx and "span_id" in ctx


def test_metrics_endpoint_live(session, base_url, require_stack):
    """Scrapable via nginx proxy or direct — no JWT."""
    r = session.get(f"{base_url}/metrics", timeout=15)
    assert r.status_code == 200, r.text
    body = r.text
    assert "http_request" in body or "# HELP" in body


def test_metrics_ready_live(session, base_url, require_stack):
    r = session.get(f"{base_url}/metrics-ready", timeout=10)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data.get("ok") is True
    assert "metrics_enabled" in data
    assert "otel_enabled" in data


def test_api_observability_requires_auth(session, api_url, require_stack):
    unauth = session.get(f"{api_url}/observability", timeout=10)
    assert unauth.status_code == 401


def test_api_observability_authed(session, api_url, auth_headers, require_stack):
    r = session.get(f"{api_url}/observability", headers=auth_headers, timeout=10)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data.get("ok") is True
    assert data.get("metrics_enabled") is True
    assert data.get("otel_enabled") is True
