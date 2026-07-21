"""Entity-scoped ABAC — optional user.entities[] filter on parties and related rows."""
from __future__ import annotations

import os
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set

FEATURE_FLAG_DEFAULTS = {
    "security.entity_abac": True,
}

# Roles that see all entities even when ABAC is on (group / board / audit).
UNSCOPED_ROLES = frozenset({
    "Admin",
    "CFO",
    "Group IA Head",
    "Audit Committee",
    "External Auditor",
    "Finance Controller",
})


def get_abac_flags() -> Dict[str, bool]:
    flags = dict(FEATURE_FLAG_DEFAULTS)
    for key in list(flags.keys()):
        env_key = "OTA_FF_" + key.replace(".", "_").upper()
        raw = os.environ.get(env_key)
        if raw is None:
            continue
        flags[key] = str(raw).strip().lower() in ("1", "true", "yes", "on")
    return flags


def feature_enabled(name: str) -> bool:
    return bool(get_abac_flags().get(name, False))


def enrich_user(user: Optional[Dict[str, Any]], store: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Merge JWT/actor with STORE user so entities[] is available."""
    base = dict(user or {})
    email = (base.get("email") or "").strip()
    if store and email:
        full = (store.get("users") or {}).get(email)
        if full:
            for k, v in full.items():
                if k == "password":
                    continue
                if k not in base or base.get(k) in (None, "", []):
                    base[k] = v
            if "entities" in full:
                base["entities"] = list(full.get("entities") or [])
    base.setdefault("entities", list(base.get("entities") or []))
    return base


def allowed_entities(user: Optional[Dict[str, Any]]) -> Optional[Set[str]]:
    """
    None = unrestricted (ABAC off, unscoped role, or empty assignment treated as all for unscoped).
    Set = only these entity codes (and matching names resolved by caller via party_entity_code).
    """
    if not feature_enabled("security.entity_abac"):
        return None
    role = (user or {}).get("role") or ""
    if role in UNSCOPED_ROLES:
        return None
    ents = [str(e).strip() for e in ((user or {}).get("entities") or []) if str(e).strip()]
    if not ents:
        # Scoped role with no assignments → see nothing (fail closed)
        return set()
    return set(ents)


def _record_entity_code(rec: Dict[str, Any], party_entity_code_fn=None) -> str:
    if party_entity_code_fn and ("entity" in rec or "entity_name" in rec):
        try:
            return party_entity_code_fn(rec) or ""
        except Exception:
            pass
    return str(rec.get("entity") or "").strip()


def in_entity_scope(
    rec: Dict[str, Any],
    user: Optional[Dict[str, Any]],
    party_entity_code_fn=None,
) -> bool:
    allowed = allowed_entities(user)
    if allowed is None:
        return True
    code = _record_entity_code(rec, party_entity_code_fn)
    if code in allowed:
        return True
    # Also allow if entity field stores full name matching a known assignment
    name = str(rec.get("entity_name") or rec.get("entity") or "")
    return name in allowed


def filter_by_entity(
    items: Sequence[Dict[str, Any]],
    user: Optional[Dict[str, Any]],
    party_entity_code_fn=None,
) -> List[Dict[str, Any]]:
    allowed = allowed_entities(user)
    if allowed is None:
        return list(items)
    return [i for i in items if in_entity_scope(i, user, party_entity_code_fn)]


def assert_entity_access(
    rec: Dict[str, Any],
    user: Optional[Dict[str, Any]],
    party_entity_code_fn=None,
) -> None:
    if not in_entity_scope(rec, user, party_entity_code_fn):
        raise PermissionError("Entity out of scope for this user")


def public_user_view(user: Dict[str, Any]) -> Dict[str, Any]:
    return {k: v for k, v in user.items() if k != "password"}
