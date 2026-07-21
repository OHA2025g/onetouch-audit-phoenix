"""Phase 4 unit + API smoke — provision bands, forecast, recon 501."""
import os
import sys

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from phase4_services import (  # noqa: E402
    recommend_provision_for_party,
    generate_recommendations,
    approve_provision,
    run_forecast_rules,
    golden_provision_checks,
    get_phase4_flags,
)


class TestPhase4Unit:
    def test_flags(self):
        flags = get_phase4_flags()
        assert flags["domain.provisions"] is True
        assert flags["domain.forecast"] is True
        assert flags["domain.recon"] is True
        assert flags["domain.invoice_extract"] is True
        assert flags["agents.invoice_extract"] is True

    def test_golden_provision_bands(self):
        result = golden_provision_checks()
        assert result["ok"], result["failed"]

    def test_recommend_gap_math(self):
        p = {
            "id": "P1", "party": "X",
            "net_os": 200_000, "provision": 10_000, "security_deposit": 0,
            "b_above_730": 200_000, "b_0_30": 0, "b_31_60": 0, "b_61_90": 0,
            "b_91_180": 0, "b_181_360": 0, "b_361_730": 0,
            "ia_remark": "", "reason": "",
        }
        r = recommend_provision_for_party(p)
        assert r["recommended_pct"] >= 0.75
        assert abs(r["gap"] - (r["recommended_amt"] - r["actual_provision"])) < 0.02

    def test_maker_sod_blocks_self_approve(self):
        store = {"parties": [], "provision_recommendations": []}
        rec = {
            "id": "PRV-1", "status": "proposed", "created_by": "fin@x.com", "gap": 100,
        }
        with pytest.raises(ValueError, match="Maker"):
            approve_provision(rec, {"email": "fin@x.com", "role": "Finance Controller"})

    def test_generate_and_forecast(self):
        store = {
            "parties": [{
                "id": "P1", "party": "Acme", "entity": "E1",
                "net_os": 500_000, "provision": 0, "security_deposit": 0,
                "net_after_provision": 500_000,
                "b_361_730": 500_000, "b_0_30": 0, "b_31_60": 0, "b_61_90": 0,
                "b_91_180": 0, "b_181_360": 0, "b_above_730": 0,
                "ia_remark": "", "reason": "",
            }],
            "provision_recommendations": [],
            "forecasts": [],
        }
        recs = generate_recommendations(store, limit=5, min_gap=1, created_by="fin@x.com")
        assert len(recs) == 1
        assert recs[0]["created_by"] == "fin@x.com"
        assert recs[0]["applied"] is False
        fc = run_forecast_rules(store)
        assert len(fc["scenarios"]) == 3
        names = {s["name"] for s in fc["scenarios"]}
        assert names == {"best", "base", "downside"}
        assert fc["backtest"] is None


class TestPhase4API:
    def test_golden_and_recommend(self, session, auth_headers, api_url):
        r = session.get(f"{api_url}/provisions/golden-check", headers=auth_headers)
        assert r.status_code == 200
        assert r.json()["ok"] is True

        r2 = session.post(
            f"{api_url}/provisions/recommend",
            headers=auth_headers,
            json={"limit": 10, "min_gap": 1000},
        )
        assert r2.status_code == 200
        assert "items" in r2.json()

    def test_forecast_three_scenarios(self, session, auth_headers, api_url):
        r = session.post(f"{api_url}/forecasts/run", headers=auth_headers, json={})
        assert r.status_code == 200
        scenarios = r.json()["forecast"]["scenarios"]
        assert len(scenarios) == 3

    def test_forecast_backtest_skipped(self, session, auth_headers, api_url):
        r = session.get(f"{api_url}/forecasts/backtest", headers=auth_headers)
        assert r.status_code == 200
        body = r.json()
        # Demo seed provides ≥12 months; production without seed would be skipped
        assert body["status"] in ("ok", "skipped")
        assert body["months_required"] == 12
        if body["status"] == "ok":
            assert body["metrics"] is not None
            assert "mape" in body["metrics"]

    def test_ac_pack_phase4_fields(self, session, auth_headers, api_url):
        session.post(f"{api_url}/forecasts/run", headers=auth_headers, json={})
        r = session.get(f"{api_url}/reports/audit-committee", headers=auth_headers)
        assert r.status_code == 200
        body = r.json()
        assert "provision_recs_proposed" in body
        assert "forecast_base" in body

    def test_recon_501(self, session, auth_headers, api_url):
        st = session.get(f"{api_url}/recon/status", headers=auth_headers)
        assert st.status_code == 200
        body = st.json()
        if not body.get("enabled"):
            r = session.get(f"{api_url}/recon/invoices", headers=auth_headers)
            assert r.status_code == 501
            assert body["status"] == "blocked"
            return
        assert body["status"] == "demo"
        run = session.post(f"{api_url}/recon/run", headers=auth_headers, params={"limit": 20})
        assert run.status_code == 200
        items = session.get(f"{api_url}/recon/matches", headers=auth_headers, params={"status": "proposed"}).json().get("items") or []
        if not items:
            pytest.skip("No recon matches proposed")
        mid = items[0]["id"]
        ok = session.post(f"{api_url}/recon/matches/{mid}/approve", headers=auth_headers)
        assert ok.status_code == 200
        assert ok.json()["match"]["posted"] is False

    def test_provision_approve_never_applied(self, session, auth_headers, api_url):
        session.post(
            f"{api_url}/provisions/recommend",
            headers=auth_headers,
            json={"limit": 5, "min_gap": 1},
        )
        items = session.get(
            f"{api_url}/provisions/recommendations",
            headers=auth_headers,
            params={"status": "proposed"},
        ).json().get("items") or []
        if not items:
            pytest.skip("No provision gaps in seed")
        rid = items[0]["id"]
        # CFO can approve
        ok = session.post(f"{api_url}/provisions/recommendations/{rid}/approve", headers=auth_headers)
        assert ok.status_code == 200
        rec = ok.json()["recommendation"]
        assert rec["status"] == "approved"
        assert rec["applied"] is False
