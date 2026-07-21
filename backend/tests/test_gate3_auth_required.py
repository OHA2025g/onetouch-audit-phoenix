"""Loop 9 — default-deny auth on business APIs; public allowlist only."""
from __future__ import annotations

import pytest

from auth_gate import PUBLIC_API_ROUTES, is_public_api_route


def test_public_allowlist_shapes():
    assert is_public_api_route("OPTIONS", "/api/dashboard/cfo") is True
    assert is_public_api_route("GET", "/api/") is True
    assert is_public_api_route("GET", "/api") is True
    assert is_public_api_route("POST", "/api/auth/login") is True
    assert is_public_api_route("POST", "/api/auth/demo-login") is True
    assert is_public_api_route("GET", "/api/auth/demo-config") is True
    assert is_public_api_route("GET", "/api/auth/oidc/config") is True
    assert is_public_api_route("GET", "/api/dashboard/cfo") is False
    assert is_public_api_route("GET", "/api/auth/me") is False
    assert ("POST", "/api/auth/login") in PUBLIC_API_ROUTES


# Representative business routes that were previously open (must 401 without token)
_PROBE_GET = [
    "/dashboard/cfo",
    "/dashboard/kpi/total_debtor_ageing",
    "/parties",
    "/tasks",
    "/exceptions",
    "/controls/library",
    "/controls/runs",
    "/sla/status",
    "/notifications",
    "/audit-trail",
    "/reports/audit-committee",
    "/agents/catalog",
    "/dq/gate",
    "/dq/exceptions",
    "/reasons",
    "/config/feature-flags",
    "/config/hierarchy",
    "/config/sla-rules",
    "/promises",
    "/comms",
    "/nba",
    "/ingestion/schema",
    "/ageing/summary",
    "/phase3/flags",
    "/phase4/flags",
    "/provisions/recommendations",
    "/forecasts/latest",
    "/auth/me",
    "/auth/users",
]

_PROBE_POST = [
    "/agents/run",
    "/controls/run",
    "/ingestion/session",
    "/sla/run-monitor",
]


class TestAuthGatePublicAllowlist:
    def test_health_public(self, session, api_url):
        r = session.get(f"{api_url}/")
        assert r.status_code == 200
        assert r.json().get("status") == "live"

    def test_demo_config_public(self, session, api_url):
        r = session.get(f"{api_url}/auth/demo-config")
        assert r.status_code == 200
        assert "demo_mode" in r.json()

    def test_login_still_public(self, session, api_url):
        r = session.post(f"{api_url}/auth/login", json={"email": "nobody", "password": "x"})
        assert r.status_code in (400, 401, 403)


class TestAuthGateUnauthProbe:
    @pytest.mark.parametrize("path", _PROBE_GET)
    def test_get_requires_auth(self, session, api_url, path):
        r = session.get(f"{api_url}{path}")
        assert r.status_code == 401, f"GET {path} → {r.status_code} {r.text[:120]}"

    @pytest.mark.parametrize("path", _PROBE_POST)
    def test_post_requires_auth(self, session, api_url, path):
        r = session.post(f"{api_url}{path}", json={})
        assert r.status_code == 401, f"POST {path} → {r.status_code} {r.text[:120]}"

    def test_invalid_token_rejected(self, session, api_url):
        r = session.get(
            f"{api_url}/dashboard/cfo",
            headers={"Authorization": "Bearer not.a.valid.jwt"},
        )
        assert r.status_code == 401

    def test_authed_cfo_dashboard_ok(self, session, api_url, auth_headers):
        r = session.get(f"{api_url}/dashboard/cfo", headers=auth_headers)
        assert r.status_code == 200
        assert "kpis" in r.json()
