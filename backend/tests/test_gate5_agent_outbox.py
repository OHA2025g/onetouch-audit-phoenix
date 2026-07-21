"""Loop 25 — Agent approval timeout via durable outbox."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from workflow_handlers import apply_agent_approval_timeout, apply_agent_resume


def test_agent_approval_timeout_timed_out_actions():
    """When run is awaiting_approval, timeout handler marks actions as timed_out."""
    store = {
        "agent_runs": [
            {
                "id": "ARN-TEST001",
                "agent": "test_agent",
                "goal": "Test goal",
                "status": "awaiting_approval",
                "proposed_actions": [
                    {"id": "ACT-1", "status": "pending", "title": "Action 1"},
                    {"id": "ACT-2", "status": "pending", "title": "Action 2"},
                ],
                "steps": [],
            }
        ],
        "audit_trail": [],
    }
    
    result = apply_agent_approval_timeout(
        store, {"run_id": "ARN-TEST001", "actor": "test", "job_id": "JOB-TEST"}
    )
    
    assert result["timed_out_actions"] == 2
    assert result["run_id"] == "ARN-TEST001"
    
    run = store["agent_runs"][0]
    assert run["status"] == "timed_out"
    assert run["completed_at"] is not None
    assert all(a["status"] == "timed_out" for a in run["proposed_actions"])
    assert any("timeout" in step.get("type", "") for step in run["steps"])
    assert any("Agent Approval Timeout" in a["event"] for a in store["audit_trail"])


def test_agent_approval_timeout_run_not_found():
    """When run_id doesn't exist, handler returns error."""
    store = {"agent_runs": [], "audit_trail": []}
    
    result = apply_agent_approval_timeout(
        store, {"run_id": "NONEXISTENT", "actor": "test"}
    )
    
    assert result.get("error") == "run_not_found"
    assert result["run_id"] == "NONEXISTENT"


def test_agent_approval_timeout_already_completed():
    """When run status changed to completed, handler skips."""
    store = {
        "agent_runs": [
            {
                "id": "ARN-TEST002",
                "agent": "test_agent",
                "goal": "Test goal",
                "status": "completed",
                "proposed_actions": [],
                "steps": [],
            }
        ],
        "audit_trail": [],
    }
    
    result = apply_agent_approval_timeout(
        store, {"run_id": "ARN-TEST002", "actor": "test"}
    )
    
    assert result.get("skipped") is True
    assert "run_status_changed" in result.get("reason", "")
    
    run = store["agent_runs"][0]
    assert run["status"] == "completed"


def test_agent_approval_timeout_missing_run_id():
    """When run_id is missing from payload, handler returns error."""
    store = {"agent_runs": [], "audit_trail": []}
    
    result = apply_agent_approval_timeout(store, {"actor": "test"})
    
    assert result.get("error") == "missing_run_id"


def test_agent_approval_timeout_idempotent():
    """Multiple calls to timeout handler don't double-mutate (effect ledger prevents)."""
    store = {
        "agent_runs": [
            {
                "id": "ARN-TEST003",
                "agent": "test_agent",
                "goal": "Test goal",
                "status": "awaiting_approval",
                "proposed_actions": [
                    {"id": "ACT-1", "status": "pending", "title": "Action 1"},
                ],
                "steps": [],
            }
        ],
        "audit_trail": [],
    }
    
    r1 = apply_agent_approval_timeout(
        store, {"run_id": "ARN-TEST003", "actor": "test", "job_id": "JOB-1"}
    )
    assert r1["timed_out_actions"] == 1
    
    r2 = apply_agent_approval_timeout(
        store, {"run_id": "ARN-TEST003", "actor": "test", "job_id": "JOB-2"}
    )
    assert r2.get("skipped") is True
    assert "run_status_changed" in r2.get("reason", "")


def test_agent_resume_placeholder():
    """Agent resume is a placeholder returning no-op."""
    store = {"agent_runs": [], "audit_trail": []}
    
    result = apply_agent_resume(store, {"run_id": "ARN-TEST", "actor": "test"})
    
    assert result.get("skipped") is True
    assert "not_implemented" in result.get("reason", "")
