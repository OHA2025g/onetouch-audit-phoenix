"""
Smoke & System testing — critical paths end-to-end (Black-Box).
"""
import pytest


class TestSmoke:
    """Quick build verification — must pass for deploy."""

    def test_api_root(self, session, api_url):
        r = session.get(f"{api_url}/")
        assert r.status_code == 200

    def test_frontend_serves_index(self, session, base_url):
        r = session.get(base_url, timeout=10)
        assert r.status_code == 200
        assert "html" in r.headers.get("content-type", "").lower() or "<" in r.text[:200]

    def test_frontend_proxies_api(self, session, base_url):
        r = session.get(f"{base_url}/api/")
        assert r.status_code == 200

    def test_login_and_cfo_dashboard(self, session, auth_headers, api_url):
        r = session.get(f"{api_url}/dashboard/cfo", headers=auth_headers)
        assert r.status_code == 200
        d = r.json()
        assert "kpis" in d and "heatmap" in d
        assert d["kpis"]["open_exceptions"] >= 0


class TestSystemWorkflow:
    """Full integrated application flows."""

    def test_receivables_workflow(self, session, auth_headers, api_url):
        parties = session.get(f"{api_url}/parties?limit=5", headers=auth_headers).json()
        assert parties["total"] > 0
        pid = parties["items"][0]["id"]
        detail = session.get(f"{api_url}/parties/{pid}", headers=auth_headers).json()
        assert "party" in detail
        assert "exceptions" in detail

    def test_controls_to_exceptions_chain(self, session, auth_headers, api_url):
        lib = session.get(f"{api_url}/controls/library", headers=auth_headers).json()
        assert len(lib.get("items", lib)) >= 10
        excs = session.get(f"{api_url}/exceptions?limit=10", headers=auth_headers).json()
        assert excs.get("total", len(excs.get("items", []))) >= 0
        tasks = session.get(f"{api_url}/tasks?limit=10", headers=auth_headers).json()
        assert tasks.get("total", len(tasks.get("items", []))) >= 0

    def test_reports_bundle(self, session, auth_headers, api_url):
        for ep in ["audit-committee", "legal", "fnf", "provision"]:
            r = session.get(f"{api_url}/reports/{ep}", headers=auth_headers)
            assert r.status_code == 200, ep

    def test_config_bundle(self, session, auth_headers, api_url):
        for ep in ["hierarchy", "sla-rules", "escalation-matrix", "risk-rules"]:
            r = session.get(f"{api_url}/config/{ep}", headers=auth_headers)
            assert r.status_code == 200, ep

    def test_heatmap_entity_names(self, session, auth_headers, api_url):
        d = session.get(f"{api_url}/dashboard/cfo", headers=auth_headers).json()
        assert len(d["heatmap"]) >= 1
        row = d["heatmap"][0]
        assert "entity_name" in row or len(row.get("entity", "")) > 2
