"""
Backend API regression tests for One Touch Audit.
Covers: auth, CFO dashboard, parties, entities, ageing, exceptions, tasks,
controls, SLA, evidence, AI endpoints, reports, config.
"""
import pytest


# --- Auth ---
class TestAuth:
    def test_login_success(self, session, api_url):
        r = session.post(f"{api_url}/auth/login", json={"email": "cfo@onetouch.audit", "password": "demo123"})
        assert r.status_code == 200
        d = r.json()
        assert d["user"]["role"] == "CFO"
        assert isinstance(d["token"], str) and len(d["token"]) > 20

    def test_login_invalid(self, session, api_url):
        r = session.post(f"{api_url}/auth/login", json={"email": "cfo@onetouch.audit", "password": "wrong"})
        assert r.status_code in (400, 401, 403)

    def test_auth_me(self, session, auth_headers, api_url):
        r = session.get(f"{api_url}/auth/me", headers=auth_headers)
        assert r.status_code == 200
        d = r.json()
        user = d.get("user", d)
        assert user["email"] == "cfo@onetouch.audit"

    def test_users_list(self, session, auth_headers, api_url):
        r = session.get(f"{api_url}/auth/users", headers=auth_headers)
        assert r.status_code == 200
        d = r.json()
        users = d.get("users", d) if isinstance(d, dict) else d
        assert isinstance(users, list)
        assert len(users) == 13, f"Expected 13 demo users, got {len(users)}"
        for u in users:
            assert "password" not in u

    def test_users_list_requires_auth(self, session, api_url):
        r = session.get(f"{api_url}/auth/users")
        assert r.status_code in (401, 403)

    def test_demo_login(self, session, api_url):
        r = session.post(f"{api_url}/auth/demo-login", json={"email": "cfo@onetouch.audit"})
        assert r.status_code == 200
        assert r.json().get("token")


# --- CFO Dashboard ---
class TestDashboard:
    def test_cfo_dashboard(self, session, auth_headers, api_url):
        r = session.get(f"{api_url}/dashboard/cfo", headers=auth_headers)
        assert r.status_code == 200
        d = r.json()
        kpis = d.get("kpis", d)
        for k in ["total_debtor_ageing", "net_exposure", "provision", "exposure_360", "open_exceptions", "sla_breached"]:
            assert k in kpis, f"missing KPI {k}; got {list(kpis.keys())}"
        assert isinstance(d.get("heatmap"), list) and len(d["heatmap"]) >= 1


# --- Parties ---
class TestParties:
    def test_list_parties(self, session, auth_headers, api_url):
        r = session.get(f"{api_url}/parties", headers=auth_headers)
        assert r.status_code == 200
        d = r.json()
        parties = d if isinstance(d, list) else d.get("items", d.get("parties", []))
        total = d.get("total", len(parties)) if isinstance(d, dict) else len(parties)
        assert total >= 300, f"Expected >=300 parties, got {total}"

    def test_party_detail(self, session, auth_headers, api_url):
        r = session.get(f"{api_url}/parties", headers=auth_headers)
        d = r.json()
        parties = d if isinstance(d, list) else d.get("items", d.get("parties", []))
        pid = parties[0].get("id") or parties[0].get("party_id") or parties[0].get("_id")
        assert pid
        r2 = session.get(f"{api_url}/parties/{pid}", headers=auth_headers)
        assert r2.status_code == 200

    def test_entities(self, session, auth_headers, api_url):
        r = session.get(f"{api_url}/entities", headers=auth_headers)
        assert r.status_code == 200
        d = r.json()
        entities = d.get("items", d) if isinstance(d, dict) else d
        assert isinstance(entities, list) and len(entities) >= 10

    def test_ageing_summary(self, session, auth_headers, api_url):
        r = session.get(f"{api_url}/ageing/summary", headers=auth_headers)
        assert r.status_code == 200


# --- Controls ---
class TestControls:
    def test_control_library(self, session, auth_headers, api_url):
        r = session.get(f"{api_url}/controls/library", headers=auth_headers)
        assert r.status_code == 200
        d = r.json()
        controls = d.get("items", d) if isinstance(d, dict) else d
        assert len(controls) >= 40, f"Expected ~47 controls, got {len(controls)}"

    def test_run_controls(self, session, auth_headers, api_url):
        r = session.post(f"{api_url}/controls/run", headers=auth_headers, json={})
        assert r.status_code in (200, 201), f"{r.status_code} {r.text}"

    def test_control_runs(self, session, auth_headers, api_url):
        r = session.get(f"{api_url}/controls/runs", headers=auth_headers)
        assert r.status_code == 200

    def test_failed_controls(self, session, auth_headers, api_url):
        r = session.get(f"{api_url}/controls/failed", headers=auth_headers)
        assert r.status_code == 200


# --- Exceptions ---
class TestExceptions:
    def test_list_exceptions(self, session, auth_headers, api_url):
        r = session.get(f"{api_url}/exceptions", headers=auth_headers)
        assert r.status_code == 200
        d = r.json()
        items = d if isinstance(d, list) else d.get("items", [])
        assert isinstance(items, list)

    def test_exception_detail(self, session, auth_headers, api_url):
        r = session.get(f"{api_url}/exceptions", headers=auth_headers)
        d = r.json()
        items = d if isinstance(d, list) else d.get("items", [])
        if not items:
            pytest.skip("No exceptions available")
        eid = items[0].get("id") or items[0].get("exception_id")
        r2 = session.get(f"{api_url}/exceptions/{eid}", headers=auth_headers)
        assert r2.status_code == 200


# --- Tasks ---
class TestTasks:
    def test_list_tasks(self, session, auth_headers, api_url):
        r = session.get(f"{api_url}/tasks", headers=auth_headers)
        assert r.status_code == 200

    def test_task_detail_and_comment(self, session, auth_headers, api_url):
        r = session.get(f"{api_url}/tasks", headers=auth_headers)
        d = r.json()
        tasks = d if isinstance(d, list) else d.get("items", [])
        if not tasks:
            pytest.skip("No tasks")
        tid = tasks[0].get("id") or tasks[0].get("task_id") or "TSK-00001"
        r2 = session.get(f"{api_url}/tasks/{tid}", headers=auth_headers)
        assert r2.status_code == 200
        rc = session.post(f"{api_url}/tasks/{tid}/comments", headers=auth_headers,
                          json={"body": "TEST_comment from pytest"})
        assert rc.status_code in (200, 201)


# --- SLA ---
class TestSla:
    def test_sla_status(self, session, auth_headers, api_url):
        r = session.get(f"{api_url}/sla/status", headers=auth_headers)
        assert r.status_code == 200

    def test_sla_run_monitor(self, session, auth_headers, api_url):
        r = session.post(f"{api_url}/sla/run-monitor", headers=auth_headers, json={})
        assert r.status_code in (200, 201)


# --- AI ---
class TestAI:
    def test_ai_narrative(self, session, auth_headers, api_url):
        r = session.post(f"{api_url}/ai/narrative", headers=auth_headers, json={"context": "test"}, timeout=45)
        assert r.status_code == 200
        d = r.json()
        narrative = d.get("narrative") or d.get("text") or ""
        insights = d.get("insights") or {}
        assert (isinstance(narrative, str) and len(narrative) > 0) or bool(insights), f"empty response: {list(d.keys())}"

    def test_ai_risk_summary(self, session, auth_headers, api_url):
        r = session.get(f"{api_url}/parties", headers=auth_headers)
        d = r.json()
        parties = d if isinstance(d, list) else d.get("items", [])
        party = parties[0] if parties else {}
        r2 = session.post(f"{api_url}/ai/risk-summary", headers=auth_headers, json={"party": party}, timeout=45)
        assert r2.status_code == 200
        d2 = r2.json()
        txt = d2.get("summary") or d2.get("text") or d2.get("narrative") or ""
        assert len(txt) > 0

    def test_ai_cfo_memo(self, session, auth_headers, api_url):
        r = session.post(f"{api_url}/ai/cfo-memo", headers=auth_headers, json={}, timeout=45)
        assert r.status_code == 200
        d = r.json()
        txt = d.get("memo") or d.get("text") or d.get("narrative") or ""
        assert len(txt) > 0


# --- Reports ---
class TestReports:
    @pytest.mark.parametrize("endpoint", [
        "audit-committee", "legal", "fnf", "missing-evidence",
        "provision", "department-performance",
    ])
    def test_report(self, session, auth_headers, api_url, endpoint):
        r = session.get(f"{api_url}/reports/{endpoint}", headers=auth_headers)
        assert r.status_code == 200, f"{endpoint}: {r.status_code}"


# --- Config ---
class TestConfig:
    @pytest.mark.parametrize("endpoint", ["hierarchy", "sla-rules", "escalation-matrix", "risk-rules"])
    def test_config(self, session, auth_headers, api_url, endpoint):
        r = session.get(f"{api_url}/config/{endpoint}", headers=auth_headers)
        assert r.status_code == 200


# --- Misc ---
class TestMisc:
    def test_notifications(self, session, auth_headers, api_url):
        r = session.get(f"{api_url}/notifications", headers=auth_headers)
        assert r.status_code == 200

    def test_audit_trail(self, session, auth_headers, api_url):
        r = session.get(f"{api_url}/audit-trail", headers=auth_headers)
        assert r.status_code == 200
