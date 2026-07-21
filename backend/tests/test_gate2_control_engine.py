"""Gate 2 / Loops 5–6 — versioned control execution engine."""
from __future__ import annotations

from control_engine import (
    CONTROL_DEFINITIONS,
    execute_control,
    execute_library,
    get_control_definition,
    list_blocked_definitions,
    list_executable_definitions,
)


def _party(**kwargs):
    base = {
        "id": "PARTY-TEST",
        "party": "Test Co",
        "entity": "PP",
        "tcode": "T001",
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
        "reason": "ok",
        "ia_remark": "ok",
        "consider": "Consider",
        "status": "Open",
    }
    base.update(kwargs)
    return base


def test_definitions_cover_loop5_ids():
    ids = {d["id"] for d in CONTROL_DEFINITIONS}
    for cid in (
        "AR-ACC-001", "AR-ACC-002", "AR-ACC-003",
        "AR-COMP-004", "AR-COMP-005", "AR-COMP-006",
        "AR-EVD-001", "AR-EVD-002",
        "AR-AGE-002", "AR-AGE-003", "AR-AGE-004",
        "AR-PROV-001",
    ):
        assert cid in ids
        assert get_control_definition(cid)["executable"] is True


def test_loop6_executable_coverage_at_least_20():
    """Gate 2 v1.2.0: all previously blocked controls now executable."""
    executable = list_executable_definitions()
    assert len(executable) >= 40
    blocked = list_blocked_definitions()
    assert len(blocked) == 0
    exec_ids = {d["id"] for d in executable}
    assert {
        "AR-COMP-007",
        "AR-AGE-008",
        "AR-PROV-002",
        "AR-PROV-006",
        "AR-PROV-007",
        "AR-WF-001",
        "AR-WF-007",
    } <= exec_ids


def test_acc_001_detects_bucket_mismatch():
    defn = get_control_definition("AR-ACC-001")
    bad = _party(total=1000, b_0_30=500)
    result = execute_control(defn, [bad])
    assert result["status"] == "executed"
    assert result["tested"] == 1
    assert result["failed"] == 1
    assert result["control_version"] == "1.0.0"
    assert result["input_hash"]


def test_acc_002_passes_identity():
    defn = get_control_definition("AR-ACC-002")
    good = _party()
    result = execute_control(defn, [good])
    assert result["failed"] == 0
    assert result["passed"] == 1


def test_acc_004_flags_provision_over_net():
    defn = get_control_definition("AR-ACC-004")
    bad = _party(net_os=100, provision=200)
    result = execute_control(defn, [bad])
    assert result["failed"] == 1


def test_comp_001_set_missing_entity():
    defn = get_control_definition("AR-COMP-001")
    result = execute_control(
        defn,
        [_party(entity="PP")],
        ctx={"expected_entities": ["PP", "HH"]},
    )
    assert result["status"] == "executed"
    assert result["mode"] == "set"
    assert result["failed"] == 1
    assert result["failed_records"][0]["entity"] == "HH"


def test_comp_002_set_entity_total_mismatch():
    defn = get_control_definition("AR-COMP-002")
    parties = [_party(id="A", entity="PP", total=1000), _party(id="B", entity="PP", total=500)]
    result = execute_control(
        defn,
        parties,
        ctx={"entity_totals": {"PP": 2000}},
    )
    assert result["failed"] == 1


def test_comp_003_blank_tcode():
    defn = get_control_definition("AR-COMP-003")
    result = execute_control(defn, [_party(tcode="")])
    assert result["failed"] == 1


def test_age_005_old_without_provision():
    defn = get_control_definition("AR-AGE-005")
    bad = _party(b_361_730=5000, provision=0, b_0_30=0, total=5000, net_os=5000, net_after_provision=5000)
    result = execute_control(defn, [bad])
    assert result["failed"] == 1


def test_prov_003_below_policy_floor():
    defn = get_control_definition("AR-PROV-003")
    # aged360=10000 → floor 5000; provision 100 fails
    bad = _party(
        b_0_30=0,
        b_361_730=10000,
        total=10000,
        net_os=10000,
        provision=100,
        net_after_provision=9900,
    )
    result = execute_control(defn, [bad])
    assert result["failed"] == 1


def test_evd_003_litigation_keyword():
    defn = get_control_definition("AR-EVD-003")
    bad = _party(ia_remark="Under litigation in Bombay HC")
    result = execute_control(defn, [bad])
    assert result["failed"] == 1


def test_evd_001_uses_consider_population():
    defn = get_control_definition("AR-EVD-001")
    consider_missing = _party(id="P1", reason="", consider="Consider")
    not_consider = _party(id="P2", reason="", consider="Not consider")
    result = execute_control(defn, [consider_missing, not_consider])
    assert result["tested"] == 1  # only Consider
    assert result["failed"] == 1


def test_execute_library_marks_unimplemented():
    library = [
        {"id": "AR-ACC-001", "group": "Accuracy", "title": "x", "severity": "Critical"},
        {"id": "AR-FAKE-999", "group": "Test", "title": "y", "severity": "Critical"},
    ]
    parties = [_party()]
    results, summary = execute_library(library, parties, actor="tester")
    assert summary["executed"] == 1
    assert summary["not_executable"] == 1
    assert summary["engine_version"] == "1.2.0"
    assert summary["executable_definitions"] >= 40
    by_id = {r["control_id"]: r for r in results}
    assert by_id["AR-ACC-001"]["status"] == "executed"
    assert by_id["AR-FAKE-999"]["status"] == "not_executable"
    assert by_id["AR-ACC-001"]["tested"] == 1  # dynamic, not hard-coded 306


def test_comp_007_now_executable():
    """AR-COMP-007 is now executable in v1.2.0."""
    defn = get_control_definition("AR-COMP-007")
    assert defn["executable"] is True
    assert defn["version"] == "1.2.0"
    result = execute_control(defn, [_party()])
    assert result["status"] == "executed"
    assert result["failed"] == 0  # no expected_party_count in ctx


def test_controls_run_api_uses_engine(session, api_url, auth_headers):
    r = session.post(f"{api_url}/controls/run", headers=auth_headers, json={})
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["status"] == "ok"
    assert "summary" in data
    assert data["summary"]["engine_version"] == "1.2.0"
    assert data["summary"]["executed"] >= 40
    runs = data["runs"]
    acc = next(x for x in runs if x["control_id"] == "AR-ACC-001")
    assert acc["status"] == "executed"
    assert "tested" in acc and acc["tested"] > 0
    assert acc.get("tested") != 306 or acc["tested"] > 306  # live population
    wf = next(x for x in runs if x["control_id"] == "AR-WF-009")
    assert wf["status"] == "not_executable"
