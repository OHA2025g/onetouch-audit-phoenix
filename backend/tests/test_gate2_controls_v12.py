"""
Unit tests for Gate 2 control engine v1.2.0 — AGE-008, PROV-007, WF-007, COMP-007.
In-memory parties/ctx, no stack required.
"""
import pytest
from control_engine import (
    eval_age_008,
    eval_prov_007,
    eval_comp_007_set,
    eval_wf_007_set,
    execute_control,
    get_control_definition,
)


def test_age_008_repeated_old_exposure_pass():
    """AGE-008: Party aged>360 in current but not prior — should pass."""
    party = {
        "id": "P001",
        "entity": "ENT1",
        "party": "TestCo",
        "b_361_730": 50000,
        "b_above_730": 10000,
        "total": 100000,
    }
    ctx = {
        "prior_parties": {
            "P001": {
                "id": "P001",
                "b_361_730": 0,
                "b_above_730": 0,
            }
        }
    }
    result = eval_age_008(party, ctx)
    assert result is None


def test_age_008_repeated_old_exposure_fail():
    """AGE-008: Party aged>360 in both current and prior period — should fail."""
    party = {
        "id": "P002",
        "entity": "ENT2",
        "party": "OldCo",
        "b_361_730": 30000,
        "b_above_730": 20000,
        "total": 100000,
    }
    ctx = {
        "prior_parties": {
            "P002": {
                "id": "P002",
                "b_361_730": 25000,
                "b_above_730": 15000,
            }
        }
    }
    result = eval_age_008(party, ctx)
    assert result is not None
    assert "repeated old exposure" in result["reason"].lower()
    assert result["exposure"] == 50000.0


def test_age_008_no_prior_data():
    """AGE-008: Party aged>360 but no prior data — should pass."""
    party = {
        "id": "P003",
        "entity": "ENT3",
        "party": "NewCo",
        "b_361_730": 10000,
        "b_above_730": 5000,
        "total": 50000,
    }
    ctx = {"prior_parties": {}}
    result = eval_age_008(party, ctx)
    assert result is None


def test_age_008_lookup_by_entity_party_name():
    """AGE-008: Prior lookup by (entity, party) when id not available."""
    party = {
        "id": "P_NEW",
        "entity": "ENT4",
        "party": "RenameCo",
        "b_361_730": 10000,
        "b_above_730": 0,
        "total": 50000,
    }
    ctx = {
        "prior_parties": {
            ("ENT4", "RenameCo"): {
                "b_361_730": 5000,
                "b_above_730": 2000,
            }
        }
    }
    result = eval_age_008(party, ctx)
    assert result is not None
    assert "repeated old exposure" in result["reason"].lower()


def test_prov_007_provision_movement_without_reason():
    """PROV-007: Provision changed >₹1 but no reason/ia_remark — should fail."""
    party = {
        "id": "P010",
        "entity": "ENT10",
        "party": "ProvCo",
        "provision": 150000,
        "reason": "",
        "ia_remark": "",
        "net_after_provision": 50000,
    }
    ctx = {
        "prior_parties": {
            "P010": {
                "provision": 100000,
            }
        }
    }
    result = eval_prov_007(party, ctx)
    assert result is not None
    assert "provision movement" in result["reason"].lower()
    assert result["exposure"] == 50000.0


def test_prov_007_provision_movement_with_reason():
    """PROV-007: Provision changed >₹1 with reason — should pass."""
    party = {
        "id": "P011",
        "entity": "ENT11",
        "party": "ExplainedCo",
        "provision": 200000,
        "reason": "Partial recovery received from customer",
        "ia_remark": "",
        "net_after_provision": 50000,
    }
    ctx = {
        "prior_parties": {
            "P011": {
                "provision": 150000,
            }
        }
    }
    result = eval_prov_007(party, ctx)
    assert result is None


def test_prov_007_no_prior():
    """PROV-007: No prior provision data — should pass."""
    party = {
        "id": "P012",
        "entity": "ENT12",
        "party": "FirstTimeCo",
        "provision": 100000,
        "reason": "",
        "ia_remark": "",
    }
    ctx = {"prior_parties": {}}
    result = eval_prov_007(party, ctx)
    assert result is None


def test_prov_007_provision_stable():
    """PROV-007: Provision unchanged (within ₹1) — should pass."""
    party = {
        "id": "P013",
        "entity": "ENT13",
        "party": "StableCo",
        "provision": 100000,
        "reason": "",
        "ia_remark": "",
    }
    ctx = {
        "prior_parties": {
            "P013": {
                "provision": 100000.50,
            }
        }
    }
    result = eval_prov_007(party, ctx)
    assert result is None


def test_wf_007_breached_sla_open():
    """WF-007: Open task with sla_consumed_pct>=100 — should fail."""
    ctx = {
        "tasks": [
            {
                "id": "T001",
                "party_id": "P100",
                "party_name": "TaskCo",
                "entity": "ENTA",
                "status": "Open",
                "sla_consumed_pct": 110,
            }
        ]
    }
    failures = eval_wf_007_set([], ctx)
    assert len(failures) == 1
    assert "breached SLA" in failures[0]["reason"]


def test_wf_007_at_risk_but_not_breached():
    """WF-007: Task at 90% SLA — should not fail WF-007."""
    ctx = {
        "tasks": [
            {
                "id": "T002",
                "party_id": "P101",
                "party_name": "RiskCo",
                "entity": "ENTB",
                "status": "Open",
                "sla_consumed_pct": 90,
            }
        ]
    }
    failures = eval_wf_007_set([], ctx)
    assert len(failures) == 0


def test_wf_007_breached_but_closed():
    """WF-007: Closed task with sla_consumed_pct>=100 — should pass."""
    ctx = {
        "tasks": [
            {
                "id": "T003",
                "party_id": "P102",
                "party_name": "ClosedCo",
                "entity": "ENTC",
                "status": "Closed",
                "sla_consumed_pct": 150,
            }
        ]
    }
    failures = eval_wf_007_set([], ctx)
    assert len(failures) == 0


def test_wf_007_no_sla_data():
    """WF-007: Task without sla_consumed_pct — should pass."""
    ctx = {
        "tasks": [
            {
                "id": "T004",
                "party_id": "P103",
                "party_name": "NoSLACo",
                "entity": "ENTD",
                "status": "Open",
            }
        ]
    }
    failures = eval_wf_007_set([], ctx)
    assert len(failures) == 0


def test_comp_007_population_match():
    """COMP-007: Population count matches expected — should pass."""
    rows = [{"id": f"P{i}"} for i in range(150)]
    ctx = {"expected_party_count": 150}
    failures = eval_comp_007_set(rows, ctx)
    assert len(failures) == 0


def test_comp_007_population_mismatch():
    """COMP-007: Population count doesn't match expected — should fail."""
    rows = [{"id": f"P{i}"} for i in range(145)]
    ctx = {"expected_party_count": 150}
    failures = eval_comp_007_set(rows, ctx)
    assert len(failures) == 1
    assert "145 != expected 150" in failures[0]["reason"]


def test_comp_007_no_expected():
    """COMP-007: No expected_party_count in ctx — should pass."""
    rows = [{"id": f"P{i}"} for i in range(200)]
    ctx = {}
    failures = eval_comp_007_set(rows, ctx)
    assert len(failures) == 0


def test_execute_control_age_008_definition():
    """Integration test: execute AR-AGE-008 via engine."""
    defn = get_control_definition("AR-AGE-008")
    assert defn is not None
    assert defn["executable"] is True
    assert defn["version"] == "1.2.0"

    parties = [
        {
            "id": "P200",
            "entity": "TEST",
            "party": "ExecTestCo",
            "tcode": "VALID",
            "status": "Open",
            "consider": "Consider",
            "b_0_30": 0,
            "b_31_60": 0,
            "b_61_90": 0,
            "b_91_180": 0,
            "b_181_360": 0,
            "b_361_730": 10000,
            "b_above_730": 5000,
            "total": 15000,
            "net_os": 15000,
            "provision": 7500,
            "net_after_provision": 7500,
            "prepayment": 0,
            "security_deposit": 0,
        }
    ]
    ctx = {
        "prior_parties": {
            "P200": {
                "b_361_730": 8000,
                "b_above_730": 3000,
            }
        }
    }
    result = execute_control(defn, parties, ctx=ctx)
    assert result["status"] == "executed"
    assert result["tested"] == 1
    assert result["failed"] == 1
    assert result["failed_records"][0]["reason"] == "repeated old exposure: aged >360 in current and prior period"


def test_execute_control_wf_007_definition():
    """Integration test: execute AR-WF-007 via engine."""
    defn = get_control_definition("AR-WF-007")
    assert defn is not None
    assert defn["executable"] is True
    assert defn["version"] == "1.2.0"
    assert defn["mode"] == "set"

    parties = []
    ctx = {
        "tasks": [
            {
                "id": "T500",
                "party_id": "P500",
                "party_name": "WFTestCo",
                "entity": "WF",
                "status": "Open",
                "sla_consumed_pct": 120,
            }
        ]
    }
    result = execute_control(defn, parties, ctx=ctx)
    assert result["status"] == "executed"
    assert result["failed"] == 1
    assert "breached SLA" in result["failed_records"][0]["reason"]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
