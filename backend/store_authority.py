"""
Authoritative Mongo STORE mode (G1).

When OTA_STORE_AUTHORITY=mongo, critical reads re-hydrate parties (and optionally
core lists) from Mongo before serving — STORE is a write-through cache only.
"""
from __future__ import annotations

import logging
import os
from typing import Any, Dict, Optional

from core_persistence import apply_core_snapshot, load_core_state, load_parties_collection

logger = logging.getLogger(__name__)


def store_authority_mode() -> str:
    return (os.environ.get("OTA_STORE_AUTHORITY") or "mongo").strip().lower()


def authority_is_mongo() -> bool:
    return store_authority_mode() in ("mongo", "authoritative", "1", "true", "yes")


async def refresh_store_from_mongo(db, store: Dict[str, Any], *, include_core: bool = True) -> Dict[str, Any]:
    """
    Re-load parties (+ core_state) from Mongo into STORE.
    Returns meta for observability.
    """
    parties = await load_parties_collection(db)
    meta: Dict[str, Any] = {
        "authority": store_authority_mode(),
        "parties_loaded": len(parties),
        "core_loaded": False,
    }
    if parties:
        store["parties"] = parties
    if include_core:
        core = await load_core_state(db)
        if core:
            apply_core_snapshot(store, core)
            meta["core_loaded"] = True
    return meta


async def maybe_refresh_before_read(db, store: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    if not authority_is_mongo():
        return None
    try:
        return await refresh_store_from_mongo(db, store, include_core=False)
    except Exception:
        logger.exception("authoritative mongo refresh failed — serving cache")
        return {"authority": "cache_fallback", "error": True}
