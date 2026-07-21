"""Loop 19 — Keycloak OIDC profile helpers + public routes."""
from __future__ import annotations

import base64
import json

from auth_gate import is_public_api_route
from oidc_services import (
    build_authorization_redirect,
    claims_from_id_token,
    email_from_token_response,
    make_state,
    oidc_enabled,
    post_login_url,
    public_config,
    resolve_local_user,
    verify_state,
)


def test_oidc_public_routes_allowlisted():
    assert is_public_api_route("GET", "/api/auth/oidc/config") is True
    assert is_public_api_route("GET", "/api/auth/oidc/login") is True
    assert is_public_api_route("GET", "/api/auth/oidc/callback") is True
    assert is_public_api_route("POST", "/api/auth/oidc/callback") is False


def test_oidc_disabled_by_default(monkeypatch):
    monkeypatch.delenv("OTA_OIDC_ENABLED", raising=False)
    assert oidc_enabled() is False
    assert public_config()["oidc_enabled"] is False


def test_oidc_enabled_flag(monkeypatch):
    monkeypatch.setenv("OTA_OIDC_ENABLED", "1")
    monkeypatch.setenv("OTA_OIDC_CLIENT_SECRET", "secret")
    assert oidc_enabled() is True
    cfg = public_config()
    assert cfg["oidc_enabled"] is True
    assert cfg["login_path"] == "/api/auth/oidc/login"
    assert cfg["provider"] == "keycloak"


def test_state_roundtrip(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "unit-test-secret-with-sufficient-length-32chars")
    st = make_state()
    assert verify_state(st) is True
    assert verify_state("bad.state.sig") is False
    assert verify_state("") is False


def test_build_authorization_redirect(monkeypatch):
    monkeypatch.setenv("OTA_OIDC_ENABLED", "1")
    monkeypatch.setenv("OTA_OIDC_ISSUER", "http://localhost:8080/realms/onetouch")
    monkeypatch.setenv("OTA_OIDC_CLIENT_ID", "onetouch-audit")
    monkeypatch.setenv("JWT_SECRET", "unit-test-secret-with-sufficient-length-32chars")
    url = build_authorization_redirect(state="n.1.sig")
    assert "openid-connect/auth" in url
    assert "client_id=onetouch-audit" in url
    assert "response_type=code" in url
    assert "state=n.1.sig" in url


def test_claims_and_email_from_id_token():
    payload = {"email": "cfo@onetouch.audit", "preferred_username": "cfo"}
    body = base64.urlsafe_b64encode(json.dumps(payload).encode()).decode().rstrip("=")
    fake = f"hdr.{body}.sig"
    assert claims_from_id_token(fake)["email"] == "cfo@onetouch.audit"
    assert email_from_token_response({"id_token": fake}) == "cfo@onetouch.audit"


def test_resolve_local_user():
    store = {
        "users": {
            "cfo@onetouch.audit": {"id": "u-cfo", "email": "cfo@onetouch.audit", "role": "CFO"},
        }
    }
    assert resolve_local_user(store, "cfo@onetouch.audit")["role"] == "CFO"
    assert resolve_local_user(store, "CFO@ONETOUCH.AUDIT")["role"] == "CFO"
    assert resolve_local_user(store, "nobody@x.com") is None


def test_post_login_url_uses_fragment(monkeypatch):
    monkeypatch.setenv("OTA_OIDC_POST_LOGIN_REDIRECT", "http://localhost:5180/auth/oidc/complete")
    url = post_login_url("tok.en.value")
    assert url.startswith("http://localhost:5180/auth/oidc/complete#token=")
    assert "tok.en.value" in url


def test_oidc_config_api(session, api_url, require_stack):
    r = session.get(f"{api_url}/auth/oidc/config", timeout=30)
    assert r.status_code == 200
    body = r.json()
    assert "oidc_enabled" in body
    assert isinstance(body["oidc_enabled"], bool)
    if body["oidc_enabled"]:
        assert body.get("login_path") == "/api/auth/oidc/login"
        assert body.get("provider") == "keycloak"


def test_oidc_login_redirect(session, api_url, require_stack):
    r = session.get(f"{api_url}/auth/oidc/login", allow_redirects=False, timeout=30)
    cfg = session.get(f"{api_url}/auth/oidc/config", timeout=30).json()
    if cfg.get("oidc_enabled"):
        assert r.status_code == 302
        loc = r.headers.get("Location") or ""
        assert "openid-connect/auth" in loc
        assert "client_id=" in loc
    else:
        assert r.status_code == 503
        detail = r.json().get("detail") or {}
        if isinstance(detail, dict):
            assert detail.get("code") in (
                "oidc_disabled",
                "oidc_client_secret_missing",
                "oidc_unavailable",
            )
