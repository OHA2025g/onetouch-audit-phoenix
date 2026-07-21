"""
Core domain persistence — MongoDB as authoritative SoT for operational STORE keys.

Parties live in collection `parties` (one doc per party, keyed by `id`).
Other core domains live in singleton `core_state`.

STORE remains an in-process cache hydrated on startup and flushed on mutation.
"""
from __future__ import annotations

import logging
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

CORE_LIST_KEYS = (
    "exceptions",
    "tasks",
    "evidence",
    "comments",
    "audit_trail",
    "notifications",
    "agent_runs",
    "dq_exceptions",
    "collection_queues",
    "reason_classifications",
    "control_runs",
    "escalation_matrix",
)

CORE_DICT_KEYS = (
    "dq_gate",
    "sla_rules",
)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def force_reseed() -> bool:
    return os.environ.get("OTA_FORCE_RESEED", "").strip() in ("1", "true", "True", "yes")


def core_snapshot(store: Dict[str, Any]) -> Dict[str, Any]:
    snap: Dict[str, Any] = {
        "_id": "core_singleton",
        "updated_at": _now(),
        "schema_version": 1,
    }
    for key in CORE_LIST_KEYS:
        snap[key] = list(store.get(key) or [])
    for key in CORE_DICT_KEYS:
        val = store.get(key)
        snap[key] = dict(val) if isinstance(val, dict) else (val or {})
    return snap


def apply_core_snapshot(store: Dict[str, Any], snap: Dict[str, Any]) -> None:
    if not snap:
        return
    for key in CORE_LIST_KEYS:
        if key in snap and snap[key] is not None:
            store[key] = list(snap[key] or [])
    for key in CORE_DICT_KEYS:
        if key in snap and snap[key] is not None:
            store[key] = dict(snap[key]) if isinstance(snap[key], dict) else snap[key]


def parties_for_mongo(parties: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Prepare party docs for Mongo (stable _id = party id)."""
    out: List[Dict[str, Any]] = []
    for p in parties:
        doc = dict(p)
        pid = doc.get("id") or doc.get("party_id")
        if not pid:
            continue
        doc["_id"] = pid
        out.append(doc)
    return out


def parties_from_mongo_docs(docs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for d in docs:
        row = dict(d)
        row.pop("_id", None)
        out.append(row)
    return out


async def load_parties_collection(db) -> List[Dict[str, Any]]:
    cursor = db.parties.find({})
    docs = await cursor.to_list(length=100_000)
    return parties_from_mongo_docs(docs)


async def replace_parties_collection(db, parties: List[Dict[str, Any]]) -> int:
    docs = parties_for_mongo(parties)
    await db.parties.delete_many({})
    if docs:
        await db.parties.insert_many(docs, ordered=False)
    return len(docs)


async def load_core_state(db) -> Optional[Dict[str, Any]]:
    doc = await db.core_state.find_one({"_id": "core_singleton"})
    if not doc:
        return None
    doc = dict(doc)
    doc.pop("_id", None)
    return doc


async def replace_core_state(db, store: Dict[str, Any]) -> None:
    snap = core_snapshot(store)
    await db.core_state.replace_one({"_id": "core_singleton"}, snap, upsert=True)


async def ensure_core_indexes(db) -> None:
    try:
        await db.parties.create_index("id", unique=True, sparse=True)
        await db.parties.create_index("entity")
        await db.parties.create_index("tcode")
        await db.core_state.create_index("updated_at")
        await db.idempotency_keys.create_index("key", unique=True)
        await db.idempotency_keys.create_index("expires_at", expireAfterSeconds=0)
    except Exception:
        logging.exception("ensure_core_indexes failed")


async def persist_core_and_parties(db, store: Dict[str, Any], *, include_parties: bool = True) -> None:
    await replace_core_state(db, store)
    if include_parties:
        n = await replace_parties_collection(db, store.get("parties") or [])
        logging.info("Persisted core_state + parties=%s", n)
    else:
        logging.info("Persisted core_state (parties unchanged)")
