"""Idempotency key helpers for write APIs (Gate 1 / Loop 8)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional


def _now() -> datetime:
    return datetime.now(timezone.utc)


def scoped_idempotency_key(scope: str, *parts: str) -> str:
    """Build a namespaced key, e.g. evidence:TSK-1:client-uuid."""
    chunks = [scope] + [str(p) for p in parts if p is not None and str(p) != ""]
    return ":".join(chunks)


async def get_idempotent_response(db, key: str) -> Optional[Dict[str, Any]]:
    if not key:
        return None
    doc = await db.idempotency_keys.find_one({"key": key})
    if not doc:
        return None
    return doc.get("response")


async def put_idempotent_response(
    db,
    key: str,
    response: Dict[str, Any],
    *,
    ttl_hours: int = 24,
) -> None:
    if not key:
        return
    expires = _now() + timedelta(hours=ttl_hours)
    await db.idempotency_keys.update_one(
        {"key": key},
        {
            "$set": {
                "key": key,
                "response": response,
                "created_at": _now().isoformat(),
                "expires_at": expires,
            }
        },
        upsert=True,
    )
