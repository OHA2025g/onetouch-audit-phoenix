"""
Route → AuthZ action mapping + middleware enforcement (Gate 3 / G3-02).

Every mutating /api route resolves to a capability flag checked against ROLE_MATRIX.
"""
from __future__ import annotations

from typing import Dict, List, Optional, Tuple

# Longest-prefix / pattern rules: (method or "*", path_prefix_or_regex, action)
# Checked in order; first match wins.
_ACTION_RULES: List[Tuple[str, str, str]] = [
    ("POST", "/api/controls/run", "can_run_controls"),
    ("POST", "/api/ingestion/", "can_ingest"),
    # Auditee document upload/delete on data requirements (before broad ia-scope ingest gate)
    ("POST", "/api/ia-scope/data-requirements/files", "can_write_generic"),
    ("DELETE", "/api/ia-scope/data-requirements/files", "can_write_generic"),
    ("POST", "/api/ia-scope/data-requirements/reminders", "can_write_generic"),
    ("*", "/api/ia-scope/", "can_ingest"),
    ("*", "/api/prior-audits", "can_ingest"),
    ("*", "/api/audit-observations", "can_ingest"),
    ("*", "/api/atr", "can_ingest"),
    ("POST", "/api/agents/runs/", "can_approve_agents"),  # approve/reject — before /agents/run
    ("POST", "/api/agents/run", "can_run_agents"),
    ("POST", "/api/provision", "can_mutate_provision"),
    ("PATCH", "/api/provision", "can_mutate_provision"),
    ("POST", "/api/workflows/", "can_admin_workflows"),
    ("POST", "/api/sla/", "can_admin_workflows"),
    ("POST", "/api/ai/", "can_ai"),
    ("POST", "/api/evidence/", "can_ai"),
    ("*", "/api/disputes", "can_mutate_phase3"),
    ("*", "/api/waivers", "can_mutate_phase3"),
    ("*", "/api/exits", "can_mutate_phase3"),
    ("*", "/api/litigation", "can_mutate_phase3"),
    ("*", "/api/sd-adjustments", "can_mutate_phase3"),
    ("*", "/api/promises", "can_mutate_phase2"),
    ("*", "/api/comms", "can_mutate_phase2"),
    ("*", "/api/collections", "can_mutate_phase2"),
    ("*", "/api/nba", "can_mutate_phase2"),
    ("*", "/api/reasons", "can_mutate_phase2"),
    ("*", "/api/tasks", "can_mutate_tasks"),
    ("*", "/api/exceptions", "can_mutate_tasks"),
    ("*", "/api/dq/", "can_mutate_tasks"),
    ("*", "/api/notifications", "can_mutate_tasks"),
    ("*", "/api/periods/", "can_ingest"),
]


def resolve_mutation_action(method: str, path: str) -> Optional[str]:
    """Return capability key for a mutating request, or None if no specific action (generic write)."""
    m = (method or "").upper()
    p = path or ""
    for rule_method, prefix, action in _ACTION_RULES:
        if rule_method != "*" and rule_method != m:
            continue
        # Exact match for short paths that are prefixes of others (e.g. /agents/run vs /agents/runs/)
        if prefix.endswith("/") or p == prefix or p.startswith(prefix + "/") or p.startswith(prefix):
            if prefix.rstrip("/") == "/api/agents/run" and p.startswith("/api/agents/runs"):
                continue
            if p == prefix or p.startswith(prefix):
                return action
    return "can_write_generic"


# Default write capability for roles that can write but lack finer flags
GENERIC_WRITE = "can_write_generic"
