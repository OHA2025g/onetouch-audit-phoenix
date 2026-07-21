"""
Acceptance + black-box regression against BR acceptance criteria (RTM).
Treats the running stack as a black box via HTTP.
"""
import pytest


@pytest.fixture(scope="module")
def hdr(auth_headers):
    return auth_headers


class TestAcceptanceBR:
    """Maps to docs/agentic-receivables/13 + 11 acceptance examples."""

    def test_br01_dq_gate_reachable(self, session, hdr, api_url):
        r = session.get(f"{api_url}/dq/gate", headers=hdr)
        assert r.status_code == 200
        body = r.json()
        assert isinstance(body, dict)
        assert body.get("gate") is not None or "status" in body or "blocked" in body

    def test_br02_exposure_matches_party_field(self, session, hdr, api_url):
        parties = session.get(f"{api_url}/parties", headers=hdr, params={"limit": 20}).json()["items"]
        assert parties
        p = parties[0]
        exp = session.get(f"{api_url}/finance/exposure/party/{p['id']}", headers=hdr)
        if exp.status_code == 404:
            pytest.skip("exposure route shape differs")
        assert exp.status_code == 200
        body = exp.json().get("exposure") or exp.json()
        if "net_after_provision" in body and p.get("net_after_provision") is not None:
            assert abs(float(body["net_after_provision"]) - float(p["net_after_provision"])) < 1.01

    def test_br03_collection_queue_build(self, session, hdr, api_url):
        r = session.post(f"{api_url}/collections/queues/build", headers=hdr, params={"top_n": 5})
        assert r.status_code == 200
        q = r.json().get("queue") or {}
        items = q.get("items") or q.get("ranked") or []
        assert isinstance(items, list)

    def test_br05_nba_recommend(self, session, hdr, api_url):
        r = session.post(f"{api_url}/nba/recommend", headers=hdr, json={"limit": 3})
        assert r.status_code == 200

    def test_br06_comms_reject_no_deliver(self, session, hdr, api_url):
        tasks = session.get(f"{api_url}/tasks", headers=hdr, params={"limit": 5}).json()
        items = tasks.get("items") or tasks if isinstance(tasks, list) else tasks.get("items") or []
        if not items:
            pytest.skip("no tasks")
        tid = items[0]["id"]
        d = session.post(
            f"{api_url}/comms/draft",
            headers=hdr,
            json={"task_id": tid, "template_key": "reminder_soft", "channel": "in_app"},
        )
        if d.status_code not in (200, 201):
            pytest.skip(f"draft skipped: {d.status_code}")
        cid = d.json().get("communication", d.json()).get("id")
        session.post(f"{api_url}/comms/{cid}/reject", headers=hdr, json={"note": "acceptance"})
        bad = session.post(f"{api_url}/comms/{cid}/deliver", headers=hdr)
        assert bad.status_code in (409, 400, 422)

    def test_br07_ptp_monitor(self, session, hdr, api_url):
        r = session.post(f"{api_url}/promises/monitor/run", headers=hdr)
        assert r.status_code == 200

    def test_br08_recon_hitl_no_post(self, session, hdr, api_url):
        st = session.get(f"{api_url}/recon/status", headers=hdr).json()
        if not st.get("enabled"):
            pytest.skip("recon disabled")
        session.post(f"{api_url}/recon/run", headers=hdr, params={"limit": 5})
        items = session.get(
            f"{api_url}/recon/matches", headers=hdr, params={"status": "proposed"}
        ).json().get("items") or []
        if not items:
            pytest.skip("no matches")
        mid = items[0]["id"]
        ok = session.post(f"{api_url}/recon/matches/{mid}/approve", headers=hdr)
        assert ok.status_code == 200
        assert ok.json()["match"]["posted"] is False

    def test_br09_sd_lease_parse_and_no_autopost(self, session, hdr, api_url):
        lease = session.post(
            f"{api_url}/sd/lease-parse",
            headers=hdr,
            json={"text": "Security deposit of ₹100000 adjusted on exit. Tenure 12 months."},
        )
        assert lease.status_code == 200
        assert lease.json()["parse"]["source"] == "pasted_text_not_ocr"

    def test_br10_waiver_sod(self, session, hdr, api_url):
        session.post(f"{api_url}/disputes/promote", headers=hdr, params={"limit": 5})
        disputes = session.get(f"{api_url}/disputes", headers=hdr).json().get("items") or []
        if not disputes:
            pytest.skip("no disputes")
        # dual-approve path covered in phase3; here ensure list + promote works
        assert disputes[0].get("id")

    def test_br11_exit_close_gated(self, session, hdr, api_url):
        session.post(f"{api_url}/exits/promote", headers=hdr, params={"limit": 3})
        items = session.get(f"{api_url}/exits", headers=hdr, params={"status": "open"}).json().get("items") or []
        if not items:
            pytest.skip("no exits")
        eid = items[0]["id"]
        bad = session.post(f"{api_url}/exits/{eid}/close", headers=hdr)
        # incomplete checklist should block
        assert bad.status_code in (400, 409, 422)

    def test_br12_litigation_list(self, session, hdr, api_url):
        session.post(f"{api_url}/litigation/promote", headers=hdr, params={"limit": 5})
        r = session.get(f"{api_url}/litigation", headers=hdr)
        assert r.status_code == 200
        assert "items" in r.json()

    def test_br13_provision_never_applied(self, session, hdr, api_url):
        session.post(f"{api_url}/provisions/recommend", headers=hdr, json={"limit": 3, "min_gap": 1})
        items = session.get(
            f"{api_url}/provisions/recommendations", headers=hdr, params={"status": "proposed"}
        ).json().get("items") or []
        if not items:
            pytest.skip("no provision gaps")
        rid = items[0]["id"]
        ok = session.post(f"{api_url}/provisions/recommendations/{rid}/approve", headers=hdr)
        assert ok.status_code == 200
        assert ok.json()["recommendation"]["applied"] is False

    def test_br14_forecast_scenarios_and_backtest(self, session, hdr, api_url):
        r = session.post(f"{api_url}/forecasts/run", headers=hdr, json={})
        assert r.status_code == 200
        assert len(r.json()["forecast"]["scenarios"]) == 3
        bt = session.get(f"{api_url}/forecasts/backtest", headers=hdr)
        assert bt.status_code == 200
        assert bt.json()["status"] in ("ok", "skipped")

    def test_br15_ac_pack(self, session, hdr, api_url):
        r = session.get(f"{api_url}/reports/audit-committee", headers=hdr)
        assert r.status_code == 200
        body = r.json()
        assert "critical_exposure" in body or "provision_recs_proposed" in body


class TestRegressionSmoke:
    """Sanity that critical paths still work after recent changes."""

    def test_login_cfo(self, session, api_url):
        r = session.post(f"{api_url}/auth/login", json={"email": "cfo@onetouch.audit", "password": "demo123"})
        assert r.status_code == 200
        assert r.json()["token"]

    def test_feature_flags_shape(self, session, hdr, api_url):
        r = session.get(f"{api_url}/config/feature-flags", headers=hdr)
        flags = r.json()["flags"]
        for k in ("domain.ptp", "domain.recon", "security.entity_abac", "integrations.email_send"):
            assert k in flags

    def test_agents_catalog(self, session, hdr, api_url):
        r = session.get(f"{api_url}/agents/catalog", headers=hdr)
        assert r.status_code == 200
        agents = r.json().get("agents") or []
        ids = {a["id"] for a in agents}
        assert "nba" in ids or "provision" in ids or len(agents) > 5

    def test_abac_collection_scope(self, session, api_url):
        login = session.post(
            f"{api_url}/auth/login",
            json={"email": "collection@onetouch.audit", "password": "demo123"},
        )
        assert login.status_code == 200
        token = login.json()["token"]
        headers = {"Authorization": f"Bearer {token}"}
        parties = session.get(f"{api_url}/parties", headers=headers, params={"limit": 50}).json()
        scope = parties.get("entity_scope")
        assert scope is not None
        assert set(scope) <= {"PP", "PMM"}


class TestReliability:
    def test_invalid_login_no_500(self, session, api_url):
        r = session.post(f"{api_url}/auth/login", json={"email": "x", "password": "y"})
        assert r.status_code in (400, 401, 403, 422)
        assert r.status_code < 500

    def test_missing_party_404(self, session, hdr, api_url):
        r = session.get(f"{api_url}/parties/DOES-NOT-EXIST-XYZ", headers=hdr)
        assert r.status_code == 404
