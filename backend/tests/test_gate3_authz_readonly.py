"""Loop 10 — AuthZ matrix; External Auditor / Audit Committee read-only."""
from __future__ import annotations

import pytest

from authz import (
    READ_ONLY_ROLES,
    ROLE_MATRIX,
    can_write,
    capabilities_for,
    is_read_only_role,
)


def test_matrix_marks_ea_ac_read_only():
    assert "External Auditor" in READ_ONLY_ROLES
    assert "Audit Committee" in READ_ONLY_ROLES
    assert ROLE_MATRIX["External Auditor"]["write"] is False
    assert ROLE_MATRIX["Audit Committee"]["write"] is False
    assert ROLE_MATRIX["CFO"]["write"] is True
    assert is_read_only_role("External Auditor")
    assert can_write({"role": "CFO"}) is True
    assert can_write({"role": "External Auditor"}) is False
    caps = capabilities_for({"role": "Audit Committee"})
    assert caps["read"] is True
    assert caps["write"] is False
    assert caps["read_only"] is True


def _login(session, api_url, demo_password, email):
    r = session.post(
        f"{api_url}/auth/login",
        json={"email": email, "password": demo_password},
    )
    assert r.status_code == 200, r.text
    token = r.json()["token"]
    return {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}


@pytest.fixture(scope="module")
def ea_headers(session, api_url, demo_password):
    return _login(session, api_url, demo_password, "ext.audit@onetouch.audit")


@pytest.fixture(scope="module")
def ac_headers(session, api_url, demo_password):
    return _login(session, api_url, demo_password, "audit.committee@onetouch.audit")


_WRITE_PROBES = [
    ("POST", "/controls/run", {}),
    ("POST", "/tasks/TSK-DOES-NOT-MATTER/assign", {"delegate": "x"}),
    ("POST", "/agents/run", {"agent": "portfolio_qa", "goal": "x", "params": {"force": True}}),
    ("POST", "/ingestion/session", None),
    ("POST", "/sla/run-monitor", {}),
    ("POST", "/promises/monitor", {}),
]


class TestReadOnlyNegative:
    @pytest.mark.parametrize("headers_fixture", ["ea_headers", "ac_headers"])
    @pytest.mark.parametrize("method,path,body", _WRITE_PROBES)
    def test_writes_forbidden(self, request, session, api_url, headers_fixture, method, path, body):
        headers = request.getfixturevalue(headers_fixture)
        kwargs = {"headers": headers}
        if body is not None:
            kwargs["json"] = body
        r = session.request(method, f"{api_url}{path}", **kwargs)
        assert r.status_code == 403, f"{headers_fixture} {method} {path} → {r.status_code} {r.text[:160]}"
        detail = r.json().get("detail") or ""
        assert "read-only" in str(detail).lower() or r.json().get("code") == "authz_read_only"

    @pytest.mark.parametrize("headers_fixture", ["ea_headers", "ac_headers"])
    def test_reads_allowed(self, request, session, api_url, headers_fixture):
        headers = request.getfixturevalue(headers_fixture)
        for path in ("/dashboard/cfo", "/tasks", "/parties", "/controls/library", "/reports/audit-committee"):
            r = session.get(f"{api_url}{path}", headers=headers)
            assert r.status_code == 200, f"{headers_fixture} GET {path} → {r.status_code}"

    @pytest.mark.parametrize("headers_fixture,role", [
        ("ea_headers", "External Auditor"),
        ("ac_headers", "Audit Committee"),
    ])
    def test_me_capabilities_read_only(self, request, session, api_url, headers_fixture, role):
        headers = request.getfixturevalue(headers_fixture)
        r = session.get(f"{api_url}/auth/me", headers=headers)
        assert r.status_code == 200
        caps = r.json().get("capabilities") or {}
        assert caps.get("role") == role
        assert caps.get("write") is False
        assert caps.get("read_only") is True
        assert caps.get("read") is True


class TestWriterStillAllowed:
    def test_cfo_can_run_controls(self, session, api_url, auth_headers):
        r = session.post(f"{api_url}/controls/run", headers=auth_headers, json={})
        assert r.status_code == 200
        caps = session.get(f"{api_url}/auth/capabilities", headers=auth_headers)
        assert caps.status_code == 200
        assert caps.json()["capabilities"]["write"] is True
