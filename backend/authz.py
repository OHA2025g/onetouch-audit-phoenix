"""
Role × action authorization matrix (Loop 10 / Gate 3 + G3-02 expansion).

External Auditor and Audit Committee are platform-wide read-only.
Mutating routes resolve to action flags enforced in auth_gate middleware.
"""
from __future__ import annotations

from typing import Any, Dict, FrozenSet, Optional

# Platform read-only roles (board / external assurance)
READ_ONLY_ROLES: FrozenSet[str] = frozenset(
    {
        "External Auditor",
        "Audit Committee",
    }
)

MUTATING_METHODS: FrozenSet[str] = frozenset({"POST", "PUT", "PATCH", "DELETE"})

_WRITE_ACTIONS = (
    "can_run_controls",
    "can_ingest",
    "can_run_agents",
    "can_approve_agents",
    "can_mutate_provision",
    "can_mutate_tasks",
    "can_mutate_phase2",
    "can_mutate_phase3",
    "can_admin_workflows",
    "can_ai",
    "can_write_generic",
)

# Explicit matrix for docs + /auth/me capabilities
ROLE_MATRIX: Dict[str, Dict[str, Any]] = {
    "CFO": {
        "read": True, "write": True, "scope": "all",
        "can_run_controls": True, "can_ingest": True, "can_run_agents": True,
        "can_approve_agents": True, "can_mutate_provision": True,
        "can_mutate_tasks": True, "can_mutate_phase2": True, "can_mutate_phase3": True,
        "can_admin_workflows": True, "can_ai": True, "can_write_generic": True,
    },
    "Admin": {
        "read": True, "write": True, "scope": "all",
        "can_run_controls": True, "can_ingest": True, "can_run_agents": True,
        "can_approve_agents": True, "can_mutate_provision": True,
        "can_mutate_tasks": True, "can_mutate_phase2": True, "can_mutate_phase3": True,
        "can_admin_workflows": True, "can_ai": True, "can_write_generic": True,
    },
    "Group IA Head": {
        "read": True, "write": True, "scope": "all",
        "can_run_controls": True, "can_ingest": True, "can_run_agents": True,
        "can_approve_agents": True, "can_mutate_provision": True,
        "can_mutate_tasks": True, "can_mutate_phase2": True, "can_mutate_phase3": True,
        "can_admin_workflows": True, "can_ai": True, "can_write_generic": True,
    },
    "Finance Controller": {
        "read": True, "write": True, "scope": "all",
        "can_run_controls": True, "can_ingest": True, "can_run_agents": True,
        "can_approve_agents": True, "can_mutate_provision": True,
        "can_mutate_tasks": True, "can_mutate_phase2": True, "can_mutate_phase3": True,
        "can_admin_workflows": False, "can_ai": True, "can_write_generic": True,
    },
    "Department Head": {
        "read": True, "write": True, "scope": "entity",
        "can_run_controls": False, "can_ingest": False, "can_run_agents": False,
        "can_approve_agents": False, "can_mutate_provision": False,
        "can_mutate_tasks": True, "can_mutate_phase2": True, "can_mutate_phase3": False,
        "can_admin_workflows": False, "can_ai": False, "can_write_generic": True,
    },
    "Team Lead": {
        "read": True, "write": True, "scope": "entity",
        "can_run_controls": False, "can_ingest": False, "can_run_agents": False,
        "can_approve_agents": False, "can_mutate_provision": False,
        "can_mutate_tasks": True, "can_mutate_phase2": True, "can_mutate_phase3": False,
        "can_admin_workflows": False, "can_ai": False, "can_write_generic": True,
    },
    "Delegate": {
        "read": True, "write": True, "scope": "entity",
        "can_run_controls": False, "can_ingest": False, "can_run_agents": False,
        "can_approve_agents": False, "can_mutate_provision": False,
        "can_mutate_tasks": True, "can_mutate_phase2": True, "can_mutate_phase3": False,
        "can_admin_workflows": False, "can_ai": False, "can_write_generic": True,
    },
    "Collection Manager": {
        "read": True, "write": True, "scope": "entity",
        "can_run_controls": False, "can_ingest": False, "can_run_agents": False,
        "can_approve_agents": False, "can_mutate_provision": False,
        "can_mutate_tasks": True, "can_mutate_phase2": True, "can_mutate_phase3": False,
        "can_admin_workflows": False, "can_ai": False, "can_write_generic": True,
    },
    "Legal Manager": {
        "read": True, "write": True, "scope": "entity",
        "can_run_controls": False, "can_ingest": False, "can_run_agents": False,
        "can_approve_agents": False, "can_mutate_provision": False,
        "can_mutate_tasks": True, "can_mutate_phase2": False, "can_mutate_phase3": True,
        "can_admin_workflows": False, "can_ai": False, "can_write_generic": True,
    },
    "Leasing Manager": {
        "read": True, "write": True, "scope": "entity",
        "can_run_controls": False, "can_ingest": False, "can_run_agents": False,
        "can_approve_agents": False, "can_mutate_provision": False,
        "can_mutate_tasks": True, "can_mutate_phase2": False, "can_mutate_phase3": True,
        "can_admin_workflows": False, "can_ai": False, "can_write_generic": True,
    },
    "External Auditor": {
        "read": True, "write": False, "scope": "all",
        "can_run_controls": False, "can_ingest": False, "can_run_agents": False,
        "can_approve_agents": False, "can_mutate_provision": False,
        "can_mutate_tasks": False, "can_mutate_phase2": False, "can_mutate_phase3": False,
        "can_admin_workflows": False, "can_ai": False, "can_write_generic": False,
    },
    "Audit Committee": {
        "read": True, "write": False, "scope": "all",
        "can_run_controls": False, "can_ingest": False, "can_run_agents": False,
        "can_approve_agents": False, "can_mutate_provision": False,
        "can_mutate_tasks": False, "can_mutate_phase2": False, "can_mutate_phase3": False,
        "can_admin_workflows": False, "can_ai": False, "can_write_generic": False,
    },
}


def role_of(user: Optional[Dict[str, Any]]) -> str:
    return str((user or {}).get("role") or "").strip()


def is_read_only_role(role: Optional[str]) -> bool:
    return (role or "").strip() in READ_ONLY_ROLES


def is_read_only_user(user: Optional[Dict[str, Any]]) -> bool:
    return is_read_only_role(role_of(user))


def can_write(user: Optional[Dict[str, Any]]) -> bool:
    """True if the user may call mutating business APIs."""
    if not user:
        return False
    if is_read_only_user(user):
        return False
    return True


def capabilities_for(user: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    role = role_of(user)
    row = ROLE_MATRIX.get(role) or {
        "read": True,
        "write": not is_read_only_role(role),
        "scope": "unknown",
        **{a: (not is_read_only_role(role) and a == "can_write_generic") for a in _WRITE_ACTIONS},
    }
    caps = {
        "role": role or None,
        "read": bool(row.get("read", True)),
        "write": bool(row.get("write", True)) and can_write(user),
        "scope": row.get("scope") or "unknown",
        "read_only": is_read_only_role(role),
    }
    for action in _WRITE_ACTIONS:
        caps[action] = bool(row.get(action, False)) and can_write(user)
    return caps


def action_allowed(user: Optional[Dict[str, Any]], action: str) -> bool:
    if not user or not action:
        return False
    if is_read_only_user(user):
        return False
    caps = capabilities_for(user)
    if action == "can_write_generic":
        return bool(caps.get("write"))
    return bool(caps.get(action, False))


def require_action(user: Optional[Dict[str, Any]], action: str) -> None:
    """
    Check if user has permission for the specified action.

    Raises:
        PermissionError: If user lacks the required action permission
    """
    if not user:
        raise PermissionError(f"Authentication required for action: {action}")
    if not action_allowed(user, action):
        role = role_of(user)
        raise PermissionError(
            f"Role '{role}' is not authorized for action: {action}"
        )


def deny_write_detail(role: str) -> str:
    return (
        f"Role '{role}' is read-only and cannot mutate data "
        "(External Auditor / Audit Committee AuthZ matrix)"
    )


def deny_action_detail(role: str, action: str) -> str:
    return f"Role '{role}' is not authorized for action '{action}'"
