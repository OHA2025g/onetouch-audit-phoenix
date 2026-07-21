"""Gate 2 / Loop 7 — period snapshot store."""
from __future__ import annotations

from period_snapshots import (
    AVAILABLE_PERIODS,
    LIVE_PERIOD,
    build_snapshot_doc,
    list_period_status,
    resolve_period_population,
    scale_party,
)


def test_scale_party_preserves_identity_ratio():
    p = {
        "id": "P1",
        "total": 1000,
        "prepayment": 100,
        "security_deposit": 50,
        "net_os": 850,
        "provision": 50,
        "net_after_provision": 800,
        "b_0_30": 1000,
        "b_31_60": 0,
        "b_61_90": 0,
        "b_91_180": 0,
        "b_181_360": 0,
        "b_361_730": 0,
        "b_above_730": 0,
    }
    out = scale_party(p, 0.5)
    assert out["total"] == 500.0
    assert out["net_os"] == 425.0
    assert abs(out["total"] - out["prepayment"] - out["security_deposit"] - out["net_os"]) < 0.02


def test_resolve_live_period():
    parties = [{"id": "A", "total": 1}]
    tasks = [{"id": "T1"}]
    excs = [{"id": "E1"}]
    p, t, e, meta = resolve_period_population(
        LIVE_PERIOD, parties, tasks, excs, {},
    )
    assert len(p) == 1 and len(t) == 1 and len(e) == 1
    assert meta["snapshot_missing"] is False
    assert meta["snapshot_id"].startswith("LIVE-")
    assert meta["lineage"]["live"] is True


def test_resolve_missing_period_explicit():
    p, t, e, meta = resolve_period_population(
        "2020-01", [{"id": "A"}], [], [], {},
    )
    assert p == [] and t == [] and e == []
    assert meta["snapshot_missing"] is True
    assert meta["snapshot_id"] is None
    assert meta["lineage"]["snapshot_missing"] is True


def test_resolve_available_snapshot():
    snap = build_snapshot_doc(
        "2026-01",
        [{"id": "P1", "total": 100, "entity": "PP"}],
        source="seed",
        scale=1.0,
    )
    p, t, e, meta = resolve_period_population(
        "2026-01",
        [{"id": "LIVE", "total": 999}],
        [{"id": "T-LIVE"}],
        [],
        {"2026-01": snap},
    )
    assert len(p) == 1
    assert p[0]["id"] == "P1"
    assert t == []
    assert meta["snapshot_missing"] is False
    assert meta["snapshot_id"] == snap["snapshot_id"]
    # Must NOT silently reuse live parties
    assert p[0]["id"] != "LIVE"


def test_list_period_status_shapes():
    snap = build_snapshot_doc("2026-01", [{"id": "P1"}], source="seed")
    rows = list_period_status({"2026-01": snap})
    by = {r["period"]: r for r in rows}
    assert by[LIVE_PERIOD]["status"] == "live"
    assert by["2026-01"]["status"] == "available"
    assert by["2025-12"]["status"] == "missing"
    assert set(by) == set(AVAILABLE_PERIODS)


def test_cfo_prior_period_returns_snapshot_or_missing(session, api_url, auth_headers):
    # Prior period with seed should return KPIs + lineage (not empty missing)
    r = session.get(
        f"{api_url}/dashboard/cfo",
        headers=auth_headers,
        params={"period": "2026-01"},
    )
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["filters"]["period"] == "2026-01"
    assert data["filters"]["snapshot_missing"] is False
    assert data["filters"].get("snapshot_id")
    assert data.get("lineage", {}).get("snapshot_id")
    assert data["kpis"]["parties_total"] > 0
    # Distinct from live: live total should differ after seed scale
    live = session.get(
        f"{api_url}/dashboard/cfo",
        headers=auth_headers,
        params={"period": LIVE_PERIOD},
    )
    assert live.status_code == 200
    live_data = live.json()
    assert live_data["filters"]["snapshot_missing"] is False
    assert live_data["lineage"]["live"] is True
    # Seeded prior is scaled → totals should differ when both have parties
    if live_data["kpis"]["parties_total"] > 0 and data["kpis"]["parties_total"] > 0:
        assert data["kpis"]["total_debtor_ageing"] != live_data["kpis"]["total_debtor_ageing"]


def test_cfo_unknown_period_explicit_missing(session, api_url, auth_headers):
    r = session.get(
        f"{api_url}/dashboard/cfo",
        headers=auth_headers,
        params={"period": "2019-06"},
    )
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["filters"]["snapshot_missing"] is True
    assert data["kpis"]["parties_total"] == 0
    assert data["lineage"]["snapshot_missing"] is True
    assert data["lineage"]["snapshot_id"] is None


def test_periods_list_api(session, api_url, auth_headers):
    r = session.get(f"{api_url}/periods", headers=auth_headers)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["live_period"] == LIVE_PERIOD
    statuses = {p["period"]: p["status"] for p in data["periods"]}
    assert statuses[LIVE_PERIOD] == "live"
    assert statuses.get("2026-01") == "available"
    assert statuses.get("2025-12") == "available"
