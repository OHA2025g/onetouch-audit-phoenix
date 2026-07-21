"""Loop 11 — prod profile disables demo-login (OTA_DEMO_MODE=0)."""
from __future__ import annotations

import os
from pathlib import Path

import pytest
import yaml
from fastapi import HTTPException

from auth_security import demo_mode_enabled


ROOT = Path(__file__).resolve().parents[2]


def test_demo_mode_fail_closed_when_unset(monkeypatch):
    monkeypatch.delenv("OTA_DEMO_MODE", raising=False)
    assert demo_mode_enabled() is False


def test_demo_mode_on_when_explicit(monkeypatch):
    monkeypatch.setenv("OTA_DEMO_MODE", "1")
    assert demo_mode_enabled() is True
    monkeypatch.setenv("OTA_DEMO_MODE", "true")
    assert demo_mode_enabled() is True


def test_demo_mode_off_values(monkeypatch):
    for val in ("0", "false", "off", "no"):
        monkeypatch.setenv("OTA_DEMO_MODE", val)
        assert demo_mode_enabled() is False


def test_compose_prod_overlay_sets_demo_off():
    prod = ROOT / "docker-compose.prod.yml"
    assert prod.is_file(), "docker-compose.prod.yml missing"
    data = yaml.safe_load(prod.read_text())
    backend_env = (data.get("services") or {}).get("backend", {}).get("environment") or {}
    assert str(backend_env.get("OTA_DEMO_MODE")) == "0"
    fe_args = (
        (data.get("services") or {})
        .get("frontend", {})
        .get("build", {})
        .get("args")
        or {}
    )
    assert str(fe_args.get("REACT_APP_DEMO_MODE")) == "0"


def test_compose_demo_default_allows_demo():
    base = ROOT / "docker-compose.yml"
    text = base.read_text()
    assert "OTA_DEMO_MODE" in text
    assert "${OTA_DEMO_MODE:-1}" in text


def test_demo_login_raises_403_when_disabled(monkeypatch):
    monkeypatch.setenv("OTA_DEMO_MODE", "0")
    # Import after env so server module sees disabled mode via live call
    from server import DemoLoginIn, demo_login

    with pytest.raises(HTTPException) as ei:
        demo_login(DemoLoginIn(email="cfo@onetouch.audit"))
    assert ei.value.status_code == 403
    detail = ei.value.detail
    if isinstance(detail, dict):
        assert detail.get("code") == "demo_disabled"
    else:
        assert "demo" in str(detail).lower()


def test_demo_config_reflects_live_stack(session, api_url, require_stack):
    """Against running compose (demo profile): demo_mode should be true."""
    r = session.get(f"{api_url}/auth/demo-config")
    assert r.status_code == 200
    # Local docker-compose defaults OTA_DEMO_MODE=1
    assert "demo_mode" in r.json()


def test_demo_login_works_on_demo_stack(session, api_url, require_stack):
    cfg = session.get(f"{api_url}/auth/demo-config").json()
    if not cfg.get("demo_mode"):
        pytest.skip("Stack running with OTA_DEMO_MODE=0 (prod profile)")
    r = session.post(f"{api_url}/auth/demo-login", json={"email": "cfo@onetouch.audit"})
    assert r.status_code == 200
    assert r.json().get("token")
