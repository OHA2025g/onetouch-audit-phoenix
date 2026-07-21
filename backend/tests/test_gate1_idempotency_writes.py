"""Loop 8 — Idempotency-Key on evidence upload, task assign, agent approve."""
from __future__ import annotations

import os
import time

import pytest

from idempotency import scoped_idempotency_key


def test_scoped_idempotency_key():
    assert scoped_idempotency_key("evidence", "TSK-1", "abc") == "evidence:TSK-1:abc"


def _first_task_id(session, api_url, auth_headers):
    r = session.get(f"{api_url}/tasks", headers=auth_headers, params={"limit": 5})
    assert r.status_code == 200
    items = r.json().get("items") or []
    if not items:
        return None
    return items[0]["id"]


def test_evidence_upload_idempotency_key(session, api_url, auth_headers):
    tid = _first_task_id(session, api_url, auth_headers)
    if not tid:
        pytest.skip("No tasks in environment")
    key = f"evd-{os.getpid()}-{time.time_ns()}"
    headers = {**auth_headers, "Idempotency-Key": key}
    body = {"name": f"idem-{key}.pdf", "doc_type": "Other", "note": "loop8"}
    r1 = session.post(f"{api_url}/tasks/{tid}/evidence", headers=headers, json=body)
    assert r1.status_code == 200, r1.text
    id1 = r1.json()["evidence"]["id"]
    r2 = session.post(f"{api_url}/tasks/{tid}/evidence", headers=headers, json=body)
    assert r2.status_code == 200, r2.text
    assert r2.json()["evidence"]["id"] == id1
    detail = session.get(f"{api_url}/tasks/{tid}", headers=auth_headers)
    assert detail.status_code == 200
    names = [e.get("name") for e in (detail.json().get("evidence") or [])]
    assert names.count(body["name"]) == 1


def test_task_assign_idempotency_key(session, api_url, auth_headers):
    tid = _first_task_id(session, api_url, auth_headers)
    if not tid:
        pytest.skip("No tasks in environment")
    key = f"asn-{os.getpid()}-{time.time_ns()}"
    headers = {**auth_headers, "Idempotency-Key": key}
    body = {"delegate": "loop8.delegate@onetouch.audit", "note": f"idem-{key}"}
    r1 = session.post(f"{api_url}/tasks/{tid}/assign", headers=headers, json=body)
    assert r1.status_code == 200, r1.text
    assert r1.json()["task"].get("delegate") == body["delegate"]
    r2 = session.post(f"{api_url}/tasks/{tid}/assign", headers=headers, json=body)
    assert r2.status_code == 200, r2.text
    assert r2.json()["task"].get("delegate") == body["delegate"]
    trail = session.get(f"{api_url}/audit-trail", headers=auth_headers, params={"task_id": tid, "limit": 200})
    assert trail.status_code == 200
    matches = [
        x for x in (trail.json().get("items") or [])
        if x.get("event") == "Task Assigned" and body["note"] in (x.get("details") or "")
    ]
    assert len(matches) == 1


def test_agent_approve_idempotency_key(session, api_url, auth_headers):
    run = session.post(
        f"{api_url}/agents/run",
        headers=auth_headers,
        json={"agent": "investigate", "goal": "Loop8 idempotency", "params": {"force": True}},
    )
    assert run.status_code == 200, run.text
    run_data = run.json().get("run") or {}
    run_id = run_data.get("id")
    pending = [a for a in (run_data.get("proposed_actions") or []) if a.get("status") == "pending"]
    if not run_id or not pending:
        pytest.skip("No pending agent actions available for approve idempotency test")

    key = f"appr-{os.getpid()}-{time.time_ns()}"
    headers = {**auth_headers, "Idempotency-Key": key}
    payload = {"action_ids": [pending[0]["id"]]}
    r1 = session.post(f"{api_url}/agents/runs/{run_id}/approve", headers=headers, json=payload)
    assert r1.status_code == 200, r1.text
    results1 = r1.json().get("results") or []
    r2 = session.post(f"{api_url}/agents/runs/{run_id}/approve", headers=headers, json=payload)
    assert r2.status_code == 200, r2.text
    assert (r2.json().get("results") or []) == results1

    status = session.get(f"{api_url}/agents/runs/{run_id}", headers=auth_headers)
    assert status.status_code == 200
    tool_calls = (status.json().get("run") or {}).get("tool_calls") or []
    approve_calls = [c for c in tool_calls if c.get("action_id") == pending[0]["id"]]
    assert len(approve_calls) == 1
