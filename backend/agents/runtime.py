"""Agent run lifecycle and HITL approval."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

from agents.skills import run_skill
from agents.tools import ToolContext, execute_tool, list_tools_for_agent

# Agents allowed to run even when DQ gate is blocked (they fix or inspect data)
DQ_EXEMPT_AGENTS = {
    "dq_gate", "ingestion", "controls_run", "portfolio_qa", "ac_pack", "investigate", "ptp_monitor",
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _new_id(prefix: str = "ARN") -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8].upper()}"


def ensure_agent_store(store: Dict[str, Any]) -> None:
    store.setdefault("agent_runs", [])
    store.setdefault("agent_approvals", [])
    store.setdefault("dq_exceptions", [])
    store.setdefault("collection_queues", [])
    store.setdefault("reason_classifications", [])
    store.setdefault("promises", [])
    store.setdefault("communications", [])
    store.setdefault("nba_recommendations", [])
    store.setdefault("comm_templates", [])


def create_run(
    store: Dict[str, Any],
    agent: str,
    goal: str,
    params: Optional[Dict[str, Any]],
    actor: Optional[Dict[str, Any]],
) -> Dict[str, Any]:
    ensure_agent_store(store)
    run = {
        "id": _new_id(),
        "agent": agent,
        "goal": goal,
        "params": params or {},
        "status": "running",
        "steps": [],
        "tool_calls": [],
        "proposed_actions": [],
        "brief": None,
        "insights": [],
        "links": [],
        "error": None,
        "actor": (actor or {}).get("email") or (actor or {}).get("name") or "system",
        "created_at": _now(),
        "updated_at": _now(),
        "completed_at": None,
    }
    store["agent_runs"].insert(0, run)
    return run


def get_run(store: Dict[str, Any], run_id: str) -> Optional[Dict[str, Any]]:
    ensure_agent_store(store)
    return next((r for r in store["agent_runs"] if r["id"] == run_id), None)


def list_runs(store: Dict[str, Any], limit: int = 50, agent: Optional[str] = None) -> List[Dict[str, Any]]:
    ensure_agent_store(store)
    items = store["agent_runs"]
    if agent:
        items = [r for r in items if r["agent"] == agent]
    return items[:limit]


def pending_approvals(store: Dict[str, Any]) -> List[Dict[str, Any]]:
    ensure_agent_store(store)
    out = []
    for run in store["agent_runs"]:
        for a in run.get("proposed_actions") or []:
            if a.get("status") == "pending":
                out.append({**a, "run_id": run["id"], "agent": run["agent"], "goal": run["goal"]})
    return out


def execute_agent_run(
    store: Dict[str, Any],
    agent: str,
    params: Optional[Dict[str, Any]] = None,
    goal: Optional[str] = None,
    actor: Optional[Dict[str, Any]] = None,
    fmt_inr: Optional[Callable[[float], str]] = None,
    entity_names: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    params = params or {}
    goal = goal or f"Run {agent} agent"
    run = create_run(store, agent, goal, params, actor)

    # DQ preflight — block write-oriented agents when critical formula breaks exist
    force = bool(params.get("force"))
    if agent not in DQ_EXEMPT_AGENTS and not force:
        try:
            from dq_service import gate_blocks_writes, ensure_dq_store
            ensure_dq_store(store)
            if gate_blocks_writes(store):
                gate = store.get("dq_gate") or {}
                run["status"] = "failed"
                run["error"] = "preflight_failed"
                run["brief"] = (
                    f"DQ gate blocked (critical={gate.get('critical')}). "
                    "Run the Data Quality Gate agent, clear critical exceptions, or pass force=true."
                )
                run["insights"] = [
                    f"Gate status: {gate.get('status')}",
                    f"Critical open: {gate.get('critical')}",
                    "Open /dq/exceptions or Workflow → Controls → DQ gate",
                ]
                run["links"] = [
                    {"label": "DQ Exceptions", "path": "/dq/exceptions"},
                    {"label": "DQ Gate agent", "path": "/agents?agent=dq_gate"},
                ]
                run["completed_at"] = _now()
                run["updated_at"] = _now()
                run["steps"].append({"at": _now(), "type": "preflight", "summary": "Blocked by DQ gate"})
                return run
        except Exception:
            pass

    ctx = ToolContext(
        store=store,
        run=run,
        actor=actor or {"email": "system", "name": "Agent"},
        fmt_inr=fmt_inr or (lambda x: f"{x:,.0f}"),
        entity_names=entity_names or {},
    )

    def tool_fn(name: str, arguments: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        result = execute_tool(name, arguments or {}, ctx)
        run["tool_calls"].append({
            "id": _new_id("TL"),
            "tool": name,
            "arguments": arguments or {},
            "ok": result.get("ok", False),
            "at": _now(),
            "summary": result.get("summary") or ("ok" if result.get("ok") else result.get("error")),
        })
        run["steps"].append({
            "at": _now(),
            "type": "tool",
            "tool": name,
            "summary": run["tool_calls"][-1]["summary"],
        })
        run["updated_at"] = _now()
        return result

    try:
        allowed = list_tools_for_agent(agent)
        run["steps"].append({
            "at": _now(),
            "type": "plan",
            "summary": f"Agent '{agent}' starting with tools: {', '.join(allowed)}",
        })
        outcome = run_skill(agent, params, tool_fn, ctx)
        run["brief"] = outcome.get("brief")
        run["insights"] = outcome.get("insights") or []
        run["links"] = outcome.get("links") or []
        run["answer"] = outcome.get("answer")
        if outcome.get("queue"):
            run["queue"] = outcome["queue"]
        if outcome.get("gate"):
            run["gate"] = outcome["gate"]
        if outcome.get("classifications"):
            run["classifications"] = outcome["classifications"]
        proposed = outcome.get("proposed_actions") or []
        for i, action in enumerate(proposed):
            action.setdefault("id", f"ACT-{run['id'][-8:]}-{i+1:02d}")
            action.setdefault("status", "pending")
            action.setdefault("requires_approval", True)
        run["proposed_actions"] = proposed
        run["status"] = "awaiting_approval" if any(a.get("status") == "pending" for a in proposed) else "completed"
        if run["status"] == "completed":
            run["completed_at"] = _now()
        run["steps"].append({"at": _now(), "type": "result", "summary": run["brief"] or "Completed"})
    except Exception as e:
        run["status"] = "failed"
        run["error"] = str(e)
        run["steps"].append({"at": _now(), "type": "error", "summary": str(e)})
        run["completed_at"] = _now()

    run["updated_at"] = _now()
    return run


def approve_actions(
    store: Dict[str, Any],
    run_id: str,
    action_ids: Optional[List[str]],
    actor: Optional[Dict[str, Any]],
    fmt_inr: Optional[Callable[[float], str]] = None,
    entity_names: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    run = get_run(store, run_id)
    if not run:
        raise ValueError("Run not found")

    ctx = ToolContext(
        store=store,
        run=run,
        actor=actor or {"email": "system", "name": "Approver"},
        fmt_inr=fmt_inr or (lambda x: f"{x:,.0f}"),
        entity_names=entity_names or {},
    )

    targets = action_ids or [a["id"] for a in run["proposed_actions"] if a.get("status") == "pending"]
    results = []
    for action in run["proposed_actions"]:
        if action["id"] not in targets:
            continue
        if action.get("status") != "pending":
            continue
        tool = action.get("tool")
        args = action.get("arguments") or {}
        if not tool:
            action["status"] = "skipped"
            action["result"] = {"error": "No tool bound"}
            continue
        result = execute_tool(tool, args, ctx)
        action["status"] = "executed" if result.get("ok") else "failed"
        action["result"] = result
        action["executed_at"] = _now()
        action["executed_by"] = (actor or {}).get("email") or "approver"
        results.append({"action_id": action["id"], "status": action["status"], "summary": result.get("summary")})
        run["tool_calls"].append({
            "id": _new_id("TL"),
            "tool": tool,
            "arguments": args,
            "ok": result.get("ok", False),
            "at": _now(),
            "summary": f"Approved: {result.get('summary')}",
            "action_id": action["id"],
        })
        run["steps"].append({
            "at": _now(),
            "type": "approve",
            "summary": f"{action['status']}: {action.get('title') or action['id']}",
        })
        store["audit_trail"].append({
            "id": f"AT-{len(store['audit_trail'])+1:05d}",
            "event": "Agent Action Approved",
            "actor": (actor or {}).get("email") or "approver",
            "at": _now(),
            "details": f"{run['agent']} · {action.get('title')} · {action['status']}",
            "task_id": args.get("task_id"),
        })

    if not any(a.get("status") == "pending" for a in run["proposed_actions"]):
        run["status"] = "completed"
        run["completed_at"] = _now()
    run["updated_at"] = _now()
    return {"run": run, "results": results}


def reject_actions(
    store: Dict[str, Any],
    run_id: str,
    action_ids: Optional[List[str]],
    actor: Optional[Dict[str, Any]],
    reason: str = "",
) -> Dict[str, Any]:
    run = get_run(store, run_id)
    if not run:
        raise ValueError("Run not found")
    targets = action_ids or [a["id"] for a in run["proposed_actions"] if a.get("status") == "pending"]
    for action in run["proposed_actions"]:
        if action["id"] in targets and action.get("status") == "pending":
            action["status"] = "rejected"
            action["rejected_at"] = _now()
            action["rejected_by"] = (actor or {}).get("email") or "approver"
            action["reject_reason"] = reason
    if not any(a.get("status") == "pending" for a in run["proposed_actions"]):
        run["status"] = "completed"
        run["completed_at"] = _now()
    run["steps"].append({"at": _now(), "type": "reject", "summary": reason or "Actions rejected"})
    run["updated_at"] = _now()
    store["audit_trail"].append({
        "id": f"AT-{len(store['audit_trail'])+1:05d}",
        "event": "Agent Actions Rejected",
        "actor": (actor or {}).get("email") or "approver",
        "at": _now(),
        "details": f"{run['agent']} · {len(targets)} actions · {reason}",
    })
    return {"run": run}
