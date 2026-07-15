"""Phase 2 unit + API acceptance tests (NBA golden, PTP monitor, comms reject)."""
import os
import sys
from datetime import date, timedelta

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from phase2_services import (  # noqa: E402
    monitor_promises,
    recommend_nba,
    run_golden_nba_checks,
    extract_ptp_from_comments,
    get_feature_flags,
    can_write_phase2,
)


class TestPhase2Unit:
    def test_golden_nba_policy(self):
        result = run_golden_nba_checks()
        assert result["ok"], result["failed"]

    def test_monitor_marks_past_due_broken(self):
        store = {"promises": [{
            "id": "PTP-T1",
            "status": "open",
            "promised_date": (date.today() - timedelta(days=2)).isoformat(),
            "party": "Acme",
            "party_id": "P1",
            "task_id": "TSK-1",
        }]}
        out = monitor_promises(store)
        assert out["newly_broken"] == 1
        assert store["promises"][0]["status"] == "broken"
        assert store["promises"][0].get("broken_at")

    def test_extract_ptp_from_comment(self):
        comments = [{
            "id": "CMT-1",
            "task_id": "TSK-1",
            "body": "Customer promised to pay ₹2.5 Lakh by 2026-08-01 via email",
        }]
        cands = extract_ptp_from_comments(comments, {"id": "TSK-1"})
        assert cands
        assert cands[0]["promised_date"] == "2026-08-01"
        assert cands[0]["promised_amount"] == 250000.0

    def test_feature_flags_default_on(self):
        flags = get_feature_flags()
        assert flags["domain.ptp"] is True
        assert flags["integrations.email_send"] is False

    def test_sod_blocks_external_auditor(self):
        assert can_write_phase2({"role": "CFO"}) is True
        assert can_write_phase2({"role": "External Auditor"}) is False
        assert can_write_phase2({"role": "Audit Committee"}) is False


class TestPhase2API:
    def test_templates_and_flags(self, session, auth_headers, api_url):
        r = session.get(f"{api_url}/comms/templates", headers=auth_headers)
        assert r.status_code == 200
        assert len(r.json()["templates"]) >= 6
        r2 = session.get(f"{api_url}/config/feature-flags", headers=auth_headers)
        assert r2.status_code == 200
        assert "domain.ptp" in r2.json()["flags"]

    def test_golden_endpoint(self, session, auth_headers, api_url):
        r = session.get(f"{api_url}/nba/golden-check", headers=auth_headers)
        assert r.status_code == 200
        assert r.json()["ok"] is True

    def test_ptp_fulfil_and_monitor_alias(self, session, auth_headers, api_url):
        tasks = session.get(f"{api_url}/tasks", headers=auth_headers).json()
        items = tasks.get("tasks") or tasks.get("items") or []
        open_t = next((t for t in items if t.get("status") != "Closed"), None)
        assert open_t
        future = (date.today() + timedelta(days=30)).isoformat()
        c = session.post(f"{api_url}/promises", headers=auth_headers, json={
            "task_id": open_t["id"],
            "promised_date": future,
            "promised_amount": 12345,
            "channel": "verbal",
        })
        assert c.status_code == 200, c.text
        pid = c.json()["promise"]["id"]
        f = session.post(f"{api_url}/promises/{pid}/fulfil", headers=auth_headers, json={
            "actual_amount": 12345,
            "actual_date": date.today().isoformat(),
        })
        assert f.status_code == 200
        assert f.json()["promise"]["status"] == "fulfilled"
        # alias route
        m = session.post(f"{api_url}/promises/monitor/run", headers=auth_headers)
        assert m.status_code == 200

    def test_comms_reject_leaves_undelivered(self, session, auth_headers, api_url):
        tasks = session.get(f"{api_url}/tasks", headers=auth_headers).json()
        items = tasks.get("tasks") or tasks.get("items") or []
        open_t = next((t for t in items if t.get("status") != "Closed"), None)
        d = session.post(f"{api_url}/comms/draft", headers=auth_headers, json={
            "template_key": "reminder_soft",
            "task_id": open_t["id"],
        })
        assert d.status_code == 200, d.text
        cid = d.json()["communication"]["id"]
        rej = session.post(f"{api_url}/comms/{cid}/reject", headers=auth_headers, json={"note": "test"})
        assert rej.status_code == 200
        assert rej.json()["communication"]["status"] == "rejected"
        bad = session.post(f"{api_url}/comms/{cid}/deliver", headers=auth_headers)
        assert bad.status_code == 409

    def test_nba_approve_alias(self, session, auth_headers, api_url):
        r = session.post(f"{api_url}/nba/recommend", headers=auth_headers, json={"limit": 1})
        assert r.status_code == 200
        items = r.json().get("items") or []
        assert items
        nid = items[0]["id"]
        a = session.post(f"{api_url}/nba/{nid}/approve", headers=auth_headers)
        assert a.status_code == 200
        assert a.json()["recommendation"]["status"] == "executed"

    def test_sod_external_auditor_blocked(self, session, api_url):
        login = session.post(f"{api_url}/auth/login", json={
            "email": "ext.audit@onetouch.audit", "password": "demo123",
        })
        assert login.status_code == 200
        headers = {"Authorization": f"Bearer {login.json()['token']}", "Content-Type": "application/json"}
        r = session.post(f"{api_url}/promises/monitor", headers=headers)
        assert r.status_code == 403
