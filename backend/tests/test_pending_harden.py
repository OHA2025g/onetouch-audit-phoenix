"""Entity ABAC + forecast backtest + pending-item regression tests."""
import os
import sys

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from abac_services import (  # noqa: E402
    allowed_entities,
    filter_by_entity,
    get_abac_flags,
)
from phase4_services import (  # noqa: E402
    ensure_demo_recovery_actuals,
    run_forecast_backtest,
)


class TestAbacUnit:
    def test_flag_on(self):
        assert get_abac_flags()["security.entity_abac"] is True

    def test_scoped_role_filters(self):
        user = {"role": "Collection Manager", "entities": ["PP"]}
        assert allowed_entities(user) == {"PP"}
        items = [
            {"id": "1", "entity": "PP"},
            {"id": "2", "entity": "PMM"},
        ]
        out = filter_by_entity(items, user)
        assert [i["id"] for i in out] == ["1"]

    def test_cfo_unscoped(self):
        user = {"role": "CFO", "entities": []}
        assert allowed_entities(user) is None

    def test_empty_assignment_fail_closed(self):
        user = {"role": "Delegate", "entities": []}
        assert allowed_entities(user) == set()


class TestBacktestUnit:
    def test_demo_seed_mape(self):
        store = {"parties": [{"net_os": 1_000_000}], "recovery_actuals": [], "forecasts": []}
        ensure_demo_recovery_actuals(store)
        assert len(store["recovery_actuals"]) == 12
        result = run_forecast_backtest(store)
        assert result["status"] == "ok"
        assert result["metrics"]["mape"] is not None
        assert result["metrics"]["demo_synthetic"] is True


class TestPendingAPI:
    def test_collection_manager_scoped_parties(self, session, api_url):
        login = session.post(
            f"{api_url}/auth/login",
            json={"email": "collection@onetouch.audit", "password": "demo123"},
        )
        assert login.status_code == 200
        token = login.json()["token"]
        headers = {"Authorization": f"Bearer {token}"}
        user = login.json()["user"]
        assert set(user.get("entities") or []) == {"PP", "PMM"}

        r = session.get(f"{api_url}/parties", headers=headers, params={"limit": 500})
        assert r.status_code == 200
        body = r.json()
        assert body.get("entity_scope") == ["PP", "PMM"] or set(body.get("entity_scope") or []) == {"PP", "PMM"}
        ents = {p.get("entity") for p in body["items"]}
        # May be codes or names depending on seed; codes preferred
        assert ents.issubset({"PP", "PMM", "Phoenix Palladium", "PMC Mumbai"}) or all(
            (p.get("entity") in ("PP", "PMM") or (p.get("entity_name") or "") in ("Phoenix Palladium", "PMC Mumbai"))
            for p in body["items"]
        )

    def test_forecast_backtest_ok(self, session, auth_headers, api_url):
        r = session.get(f"{api_url}/forecasts/backtest", headers=auth_headers)
        assert r.status_code == 200
        body = r.json()
        assert body["status"] == "ok"
        assert body["metrics"]["mape_pct"] is not None
        assert body["months_available"] >= 12

    def test_feature_flag_abac(self, session, auth_headers, api_url):
        r = session.get(f"{api_url}/config/feature-flags", headers=auth_headers)
        assert r.status_code == 200
        assert r.json()["flags"]["security.entity_abac"] is True
