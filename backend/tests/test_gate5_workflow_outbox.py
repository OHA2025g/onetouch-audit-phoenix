"""Loop 14 — durable outbox worker for SLA + PTP (no double fire)."""
from __future__ import annotations

import uuid

import pytest

from workflow_handlers import apply_ptp_monitor, apply_sla_monitor_tick
from workflow_outbox import (
    JOB_SLA_MONITOR,
    schedule_dedupe_key,
)


def test_schedule_dedupe_key_stable_in_bucket():
    a = schedule_dedupe_key(JOB_SLA_MONITOR, 3600)
    b = schedule_dedupe_key(JOB_SLA_MONITOR, 3600)
    assert a == b
    assert a.startswith("sla_monitor:sched:")


def test_apply_sla_monitor_tick_increments_once():
    store = {
        "tasks": [
            {"id": "T1", "status": "Open", "sla_consumed_pct": 70, "priority": "P1", "party": "Acme"},
            {"id": "T2", "status": "Closed", "sla_consumed_pct": 10, "priority": "P2", "party": "Beta"},
        ],
        "notifications": [],
        "audit_trail": [],
    }
    r1 = apply_sla_monitor_tick(store, {"actor": "test", "job_id": "J1"})
    assert r1["touched"] == 1
    assert store["tasks"][0]["sla_consumed_pct"] == 75
    assert store["tasks"][1]["sla_consumed_pct"] == 10
    assert any(n["type"] == "SLA Warning 75%" for n in store["notifications"])
    r2 = apply_sla_monitor_tick(store, {"actor": "test", "job_id": "J2"})
    assert store["tasks"][0]["sla_consumed_pct"] == 80
    assert r2["touched"] == 1


def test_apply_ptp_monitor_idempotent_on_status():
    store = {
        "promises": [
            {
                "id": "PTP-1",
                "status": "open",
                "promised_date": "2000-01-01",
                "task_id": "T1",
            }
        ],
        "communications": [],
        "nba_recommendations": [],
        "comm_templates": [],
        "audit_trail": [],
        "tasks": [],
    }
    r1 = apply_ptp_monitor(store, {"actor": "test", "job_id": "J1"})
    assert r1["newly_broken"] == 1
    assert store["promises"][0]["status"] == "broken"
    r2 = apply_ptp_monitor(store, {"actor": "test", "job_id": "J2"})
    assert r2["newly_broken"] == 0
    assert store["promises"][0]["status"] == "broken"


def _open_sla_map(session, api_url, auth_headers) -> dict:
    r = session.get(f"{api_url}/tasks", headers=auth_headers, params={"limit": 500})
    assert r.status_code == 200, r.text
    items = r.json().get("items") or []
    return {
        t["id"]: int(t.get("sla_consumed_pct") or 0)
        for t in items
        if t.get("status") != "Closed"
    }


def _assert_tick(before: dict, after: dict, steps: int = 1) -> None:
    assert set(before) == set(after)
    assert before, "No open tasks"
    for tid, pct in before.items():
        expected = pct
        for _ in range(steps):
            expected = min(180, expected + 5)
        assert after[tid] == expected, f"{tid}: {pct} -> {after[tid]} (want {expected})"


def test_outbox_status_endpoint(session, api_url, auth_headers):
    r = session.get(f"{api_url}/workflows/outbox/status", headers=auth_headers)
    assert r.status_code == 200, r.text
    body = r.json()
    assert "by_status" in body
    assert "total" in body


def test_sla_run_monitor_via_outbox(session, api_url, auth_headers):
    before = _open_sla_map(session, api_url, auth_headers)
    if not before:
        pytest.skip("No open tasks")
    r = session.post(f"{api_url}/sla/run-monitor", headers=auth_headers)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body.get("job_id")
    assert body.get("status") == "completed"
    assert body.get("skipped") is False
    after = _open_sla_map(session, api_url, auth_headers)
    _assert_tick(before, after, steps=1)


def test_failure_injection_no_double_fire(session, api_url, auth_headers):
    """Crash after mutate → retry must not apply SLA tick twice."""
    before = _open_sla_map(session, api_url, auth_headers)
    if not before:
        pytest.skip("No open tasks")

    inj = session.post(
        f"{api_url}/workflows/outbox/inject-failure",
        headers=auth_headers,
        json={"job_type": "sla_monitor", "inject_fail_after_handler": True},
    )
    assert inj.status_code == 200, inj.text
    inj_body = inj.json()
    assert inj_body.get("ok") is False
    job_id = inj_body.get("job_id")
    assert job_id

    mid = _open_sla_map(session, api_url, auth_headers)
    _assert_tick(before, mid, steps=1)

    drain = session.post(
        f"{api_url}/workflows/outbox/drain",
        headers=auth_headers,
        params={"max_jobs": 20},
    )
    assert drain.status_code == 200, drain.text

    after = _open_sla_map(session, api_url, auth_headers)
    assert after == mid, "retry must not double-fire SLA increment"

    jobs = session.get(
        f"{api_url}/workflows/outbox/jobs",
        headers=auth_headers,
        params={"limit": 50},
    )
    assert jobs.status_code == 200
    match = next((j for j in jobs.json().get("items") or [] if j.get("job_id") == job_id), None)
    assert match is not None
    assert match.get("status") == "completed"
    assert (match.get("result") or {}).get("skipped") is True


def test_duplicate_dedupe_key_no_second_apply(session, api_url, auth_headers):
    """Same dedupe_key re-enqueue does not apply a second SLA tick."""
    before = _open_sla_map(session, api_url, auth_headers)
    if not before:
        pytest.skip("No open tasks")
    key = f"sla_monitor:test-dedupe:{uuid.uuid4().hex}"
    r1 = session.post(
        f"{api_url}/workflows/outbox/enqueue",
        headers=auth_headers,
        json={"job_type": "sla_monitor", "dedupe_key": key, "process": True},
    )
    assert r1.status_code == 200, r1.text
    assert r1.json().get("status") == "completed"
    assert r1.json().get("result", {}).get("skipped") is False
    mid = _open_sla_map(session, api_url, auth_headers)
    _assert_tick(before, mid, steps=1)

    r2 = session.post(
        f"{api_url}/workflows/outbox/enqueue",
        headers=auth_headers,
        json={"job_type": "sla_monitor", "dedupe_key": key, "process": True},
    )
    assert r2.status_code == 200, r2.text
    assert r2.json().get("job_id") == r1.json().get("job_id")
    after = _open_sla_map(session, api_url, auth_headers)
    assert after == mid, "deduped enqueue must not double-fire"


def test_sla_run_monitor_unique_manual_keys(session, api_url, auth_headers):
    before = _open_sla_map(session, api_url, auth_headers)
    if not before:
        pytest.skip("No open tasks")
    r1 = session.post(f"{api_url}/sla/run-monitor", headers=auth_headers)
    r2 = session.post(f"{api_url}/sla/run-monitor", headers=auth_headers)
    assert r1.status_code == 200 and r2.status_code == 200
    assert r1.json().get("job_id") != r2.json().get("job_id")
    after = _open_sla_map(session, api_url, auth_headers)
    _assert_tick(before, after, steps=2)
