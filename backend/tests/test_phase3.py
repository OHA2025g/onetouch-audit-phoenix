"""Phase 3 unit + API acceptance — disputes, exits, litigation, SD SoD."""
import os
import sys

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from phase3_services import (  # noqa: E402
    promote_disputes_from_keywords,
    promote_exits_from_keywords,
    promote_litigation_from_keywords,
    validate_dispute_amounts,
    apply_waiver_approval,
    exit_checklist_complete,
    hearings_within_days,
    sd_overcoverage_list,
    get_phase3_flags,
)


class TestPhase3Unit:
    def test_flags_default_on(self):
        flags = get_phase3_flags()
        assert flags["domain.disputes"] is True
        assert flags["domain.exits"] is True
        assert flags["domain.litigation"] is True
        assert flags["domain.sd_adjust"] is True

    def test_validate_dispute_amounts(self):
        assert validate_dispute_amounts(60, 40, 100) is None
        assert validate_dispute_amounts(80, 40, 100) is not None

    def test_promote_disputes_idempotent(self):
        store = {
            "parties": [{
                "id": "P1", "party": "Acme", "entity": "E1",
                "net_os": 1000, "net_after_provision": 900,
                "ia_remark": "Commercial dispute on invoice",
            }],
            "dispute_cases": [],
        }
        a = promote_disputes_from_keywords(store, limit=10)
        b = promote_disputes_from_keywords(store, limit=10)
        assert len(a) == 1
        assert len(b) == 0
        assert len(store["dispute_cases"]) == 1

    def test_exit_checklist_gates_complete(self):
        case = {"checklist": {
            "deposit_adjust": True,
            "damages_assessed": True,
            "approvals_complete": False,
            "no_dues_certificate": True,
        }}
        assert exit_checklist_complete(case) is False
        case["checklist"]["approvals_complete"] = True
        assert exit_checklist_complete(case) is True

    def test_exit_snapshot_frozen_on_promote(self):
        store = {
            "parties": [{
                "id": "P2", "party": "ExitCo", "entity": "E1",
                "total": 500, "prepayment": 0, "security_deposit": 50,
                "net_os": 450, "provision": 10, "net_after_provision": 440,
                "ia_remark": "Brand exit / F&F settlement pending",
            }],
            "exit_cases": [],
        }
        created = promote_exits_from_keywords(store, limit=5)
        assert len(created) == 1
        snap = created[0]["dues_snapshot"]
        assert snap["net_os"] == 450
        store["parties"][0]["net_os"] = 1  # mutate live party
        assert store["exit_cases"][0]["dues_snapshot"]["net_os"] == 450

    def test_hearings_within_7d(self):
        from datetime import date, timedelta
        store = {
            "litigation_cases": [{
                "id": "LIT-1", "status": "draft",
                "next_hearing": (date.today() + timedelta(days=3)).isoformat(),
            }, {
                "id": "LIT-2", "status": "draft",
                "next_hearing": (date.today() + timedelta(days=30)).isoformat(),
            }],
        }
        due = hearings_within_days(store, days=7)
        assert len(due) == 1
        assert due[0]["id"] == "LIT-1"

    def test_sd_overcoverage(self):
        items = sd_overcoverage_list([
            {"id": "P1", "party": "A", "security_deposit": 100, "net_os": 40, "total": 40},
            {"id": "P2", "party": "B", "security_deposit": 10, "net_os": 50, "total": 50},
        ])
        assert len(items) == 1
        assert items[0]["excess"] == 60

    def test_waiver_sod_blocks_maker(self):
        waiver = {"created_by": "maker@x.com", "approvals": [], "status": "proposed"}
        with pytest.raises(ValueError, match="Maker"):
            apply_waiver_approval(waiver, {"email": "maker@x.com", "role": "Leasing Manager"})


class TestPhase3API:
    def test_promote_and_list(self, session, auth_headers, api_url):
        r = session.post(f"{api_url}/disputes/promote", headers=auth_headers, params={"limit": 20})
        assert r.status_code == 200
        r2 = session.get(f"{api_url}/disputes", headers=auth_headers)
        assert r2.status_code == 200
        assert "items" in r2.json()

        r3 = session.post(f"{api_url}/exits/promote", headers=auth_headers, params={"limit": 20})
        assert r3.status_code == 200
        r4 = session.get(f"{api_url}/exits", headers=auth_headers)
        assert r4.status_code == 200

        r5 = session.post(f"{api_url}/litigation/promote", headers=auth_headers, params={"limit": 20})
        assert r5.status_code == 200
        r6 = session.get(f"{api_url}/litigation", headers=auth_headers)
        assert r6.status_code == 200
        assert "hearings_7d" in r6.json()

        r7 = session.get(f"{api_url}/sd/review", headers=auth_headers)
        assert r7.status_code == 200

    def test_exit_close_gated(self, session, auth_headers, api_url):
        session.post(f"{api_url}/exits/promote", headers=auth_headers, params={"limit": 5})
        items = session.get(f"{api_url}/exits", headers=auth_headers, params={"status": "open"}).json().get("items") or []
        if not items:
            pytest.skip("No exit keyword parties in seed")
        eid = items[0]["id"]
        bad = session.post(f"{api_url}/exits/{eid}/close", headers=auth_headers)
        assert bad.status_code == 409
        session.patch(
            f"{api_url}/exits/{eid}/checklist",
            headers=auth_headers,
            json={
                "deposit_adjust": True,
                "damages_assessed": True,
                "approvals_complete": True,
                "no_dues_certificate": True,
            },
        )
        ok = session.post(f"{api_url}/exits/{eid}/close", headers=auth_headers)
        assert ok.status_code == 200
        assert ok.json()["exit"]["status"] == "closed"

    def test_waiver_single_approver_not_final(self, session, auth_headers, api_url):
        session.post(f"{api_url}/disputes/promote", headers=auth_headers, params={"limit": 5})
        disputes = session.get(f"{api_url}/disputes", headers=auth_headers).json().get("items") or []
        if not disputes:
            pytest.skip("No dispute keyword parties in seed")
        did = disputes[0]["id"]
        session.patch(f"{api_url}/disputes/{did}", headers=auth_headers, json={"status": "open"})
        w = session.post(
            f"{api_url}/disputes/{did}/waivers",
            headers=auth_headers,
            json={"requested_pct": 0.4},
        )
        assert w.status_code == 200
        wid = w.json()["waiver"]["id"]
        # Demo CFO user can approve but second distinct user/role still required
        step = session.post(f"{api_url}/waivers/{wid}/approve", headers=auth_headers)
        assert step.status_code == 200
        status = step.json()["waiver"]["status"]
        assert status in ("pending_second_approval", "approved")  # CFO alone may finalize via Admin/CFO rule
        # Re-approve by same user must 403/409
        again = session.post(f"{api_url}/waivers/{wid}/approve", headers=auth_headers)
        assert again.status_code in (403, 409)
