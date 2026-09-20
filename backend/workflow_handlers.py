"""
Outbox job handlers for SLA + PTP monitors (Loop 14).
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict

from phase2_services import monitor_promises, seed_phase2


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def apply_sla_monitor_tick(store: Dict[str, Any], payload: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """
    Advance SLA consumption +5 for open tasks and emit threshold notifications.
    Intended to run at-most-once per outbox job_id (enforced by effect ledger).
    """
    payload = payload or {}
    step = int(payload.get("step") or 5)
    actor = payload.get("actor") or "outbox"
    triggered = 0
    now = _now_iso()
    touched = 0
    for t in store.get("tasks") or []:
        if t.get("status") == "Closed":
            continue
        touched += 1
        prev = int(t.get("sla_consumed_pct") or 0)
        new_pct = min(180, prev + step)
        if new_pct >= 75 and prev < 75:
            store.setdefault("notifications", []).append({
                "id": f"NOT-{len(store['notifications'])+1:05d}",
                "type": "SLA Warning 75%",
                "task_id": t["id"],
                "priority": t.get("priority"),
                "title": f"SLA warning 75% — {str(t.get('party') or '')[:40]}",
                "recipients": ["Delegate", "Team Lead"],
                "created_at": now,
                "read": False,
                "source_job": payload.get("job_id"),
            })
            triggered += 1
        if new_pct >= 100 and prev < 100:
            t["escalation_level"] = "L3"
            store.setdefault("notifications", []).append({
                "id": f"NOT-{len(store['notifications'])+1:05d}",
                "type": "SLA Breached",
                "task_id": t["id"],
                "priority": "Critical",
                "title": f"SLA BREACHED — {str(t.get('party') or '')[:40]}",
                "recipients": ["Delegate", "Team Lead", "Department Head", "CFO"],
                "created_at": now,
                "read": False,
                "source_job": payload.get("job_id"),
            })
            triggered += 1
        t["sla_consumed_pct"] = new_pct
        if new_pct >= 150:
            t["escalation_level"] = "L5"
        elif new_pct >= 120:
            t["escalation_level"] = "L4"
        elif new_pct >= 100:
            t["escalation_level"] = "L3"
        elif new_pct >= 90:
            t["escalation_level"] = "L2"
        elif new_pct >= 75:
            t["escalation_level"] = "L1"
    store.setdefault("audit_trail", []).append({
        "id": f"AT-{len(store['audit_trail'])+1:05d}",
        "event": "SLA Monitor Run",
        "actor": actor,
        "at": now,
        "details": f"{triggered} alerts triggered",
        "action": "sla_monitor",
        "entity_type": "task",
        "entity_id": "batch",
        "source_job": payload.get("job_id"),
    })
    return {
        "triggered": triggered,
        "touched": touched,
        "step": step,
    }


def apply_ptp_monitor(store: Dict[str, Any], payload: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """Mark past-due open promises broken. Naturally idempotent on promise status."""
    payload = payload or {}
    actor = payload.get("actor") or "outbox"
    seed_phase2(store)
    result = monitor_promises(store)
    store.setdefault("audit_trail", []).insert(0, {
        "id": f"AT-{uuid.uuid4().hex[:8].upper()}",
        "at": _now_iso(),
        "actor": actor,
        "action": "ptp_monitor",
        "entity_type": "promise",
        "entity_id": "batch",
        "details": f"newly_broken={result['newly_broken']}",
        "event": "PTP Monitor",
        "source_job": payload.get("job_id"),
    })
    return {
        "scanned": result.get("scanned", 0),
        "newly_broken": result.get("newly_broken", 0),
        "items": result.get("items") or [],
    }


def apply_agent_approval_timeout(store: Dict[str, Any], payload: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """
    Auto-reject or mark timed_out agent runs still awaiting_approval after timeout.
    At-most-once enforced by effect ledger.
    """
    payload = payload or {}
    run_id = payload.get("run_id")
    actor = payload.get("actor") or "outbox_timeout"
    
    if not run_id:
        return {"error": "missing_run_id", "run_id": None}
    
    runs = store.get("agent_runs") or []
    run = next((r for r in runs if r["id"] == run_id), None)
    
    if not run:
        return {"error": "run_not_found", "run_id": run_id}
    
    if run.get("status") != "awaiting_approval":
        return {
            "skipped": True,
            "reason": f"run_status_changed_to_{run.get('status')}",
            "run_id": run_id,
        }
    
    now = _now_iso()
    
    # Mark all pending actions as timed_out
    timed_out_count = 0
    for action in run.get("proposed_actions") or []:
        if action.get("status") == "pending":
            action["status"] = "timed_out"
            action["timed_out_at"] = now
            action["timeout_reason"] = "approval_timeout"
            timed_out_count += 1
    
    # Update run status
    run["status"] = "timed_out"
    run["completed_at"] = now
    run["updated_at"] = now
    run["steps"].append({
        "at": now,
        "type": "timeout",
        "summary": f"Auto-timed out after approval timeout ({timed_out_count} actions)",
    })
    
    # Write audit trail
    store.setdefault("audit_trail", []).append({
        "id": f"AT-{len(store['audit_trail'])+1:05d}",
        "event": "Agent Approval Timeout",
        "actor": actor,
        "at": now,
        "details": f"{run['agent']} · {run['goal']} · {timed_out_count} actions timed out",
        "action": "agent_approval_timeout",
        "entity_type": "agent_run",
        "entity_id": run_id,
        "source_job": payload.get("job_id"),
    })
    
    return {
        "run_id": run_id,
        "timed_out_actions": timed_out_count,
        "agent": run.get("agent"),
    }


def apply_agent_resume(store: Dict[str, Any], payload: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """
    Resume an agent run (placeholder for future extensibility).
    Currently returns a no-op.
    """
    payload = payload or {}
    run_id = payload.get("run_id")
    
    return {
        "skipped": True,
        "reason": "agent_resume_not_implemented",
        "run_id": run_id,
    }


def apply_ia_dr_reminder_noop(store: Dict[str, Any], payload: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """IA DR reminders run async in outbox_worker_loop; sync handler is a no-op safety net."""
    return {"skipped": True, "reason": "async_worker_owns_ia_dr_reminder", "job_type": "ia_dr_reminder"}


def apply_obs_closure_reminder_noop(store: Dict[str, Any], payload: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """Observation closure reminders run async in outbox_worker_loop; sync handler is a no-op."""
    return {
        "skipped": True,
        "reason": "async_worker_owns_obs_closure_reminder",
        "job_type": "obs_closure_reminder",
    }


def apply_atr_reminder_noop(store: Dict[str, Any], payload: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """ATR reminders run async in outbox_worker_loop; sync handler is a no-op."""
    return {
        "skipped": True,
        "reason": "async_worker_owns_atr_reminder",
        "job_type": "atr_reminder",
    }


def default_handlers() -> Dict[str, Any]:
    from workflow_outbox import (
        JOB_AGENT_APPROVAL_TIMEOUT,
        JOB_AGENT_RESUME,
        JOB_PTP_MONITOR,
        JOB_SLA_MONITOR,
        JOB_IA_DR_REMINDER,
        JOB_OBS_CLOSURE_REMINDER,
        JOB_ATR_REMINDER,
    )

    return {
        JOB_SLA_MONITOR: apply_sla_monitor_tick,
        JOB_PTP_MONITOR: apply_ptp_monitor,
        JOB_AGENT_APPROVAL_TIMEOUT: apply_agent_approval_timeout,
        JOB_AGENT_RESUME: apply_agent_resume,
        JOB_IA_DR_REMINDER: apply_ia_dr_reminder_noop,
        JOB_OBS_CLOSURE_REMINDER: apply_obs_closure_reminder_noop,
        JOB_ATR_REMINDER: apply_atr_reminder_noop,
    }
