"""
Ingestion commit lifecycle (Loop 13 / Gate 6 + full reverse/replay).

- SHA-256 per uploaded file; block re-commit of the same bytes
- Commit applies STORE mutation only after Mongo persistence succeeds
  (or rolls STORE back if persistence fails mid-flight)
- Pre/post party snapshots enable reverse + full replay
"""
from __future__ import annotations

import hashlib
import logging
from copy import deepcopy
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Sequence

logger = logging.getLogger(__name__)

HASH_COLLECTION = "ingestion_file_hashes"
RUNS_COLLECTION = "ingestion_runs"
SNAPSHOTS_COLLECTION = "ingestion_run_snapshots"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def session_file_hashes(session: Dict[str, Any]) -> List[Dict[str, str]]:
    """Return [{file_type, filename, sha256}, ...] for files that have digests."""
    out: List[Dict[str, str]] = []
    for ft, meta in (session.get("files") or {}).items():
        digest = meta.get("sha256")
        if not digest:
            continue
        out.append({
            "file_type": ft,
            "filename": meta.get("filename") or "",
            "sha256": digest,
        })
    return out


async def ensure_ingestion_indexes(db) -> None:
    await db[HASH_COLLECTION].create_index("sha256", unique=True)
    await db[HASH_COLLECTION].create_index("session_id")
    await db[RUNS_COLLECTION].create_index("session_id")
    await db[SNAPSHOTS_COLLECTION].create_index("session_id", unique=True)


async def find_duplicate_hashes(db, digests: Sequence[str]) -> List[Dict[str, Any]]:
    digests = [d for d in digests if d]
    if not digests:
        return []
    cursor = db[HASH_COLLECTION].find({"sha256": {"$in": list(digests)}})
    return await cursor.to_list(length=1000)


async def register_file_hashes(
    db,
    *,
    session_id: str,
    hashes: Sequence[Dict[str, str]],
    committed_by: Optional[str],
    committed_at: Optional[str] = None,
) -> None:
    now = committed_at or datetime.now(timezone.utc).isoformat()
    for row in hashes:
        doc = {
            "sha256": row["sha256"],
            "file_type": row.get("file_type"),
            "filename": row.get("filename"),
            "session_id": session_id,
            "committed_by": committed_by,
            "committed_at": now,
        }
        await db[HASH_COLLECTION].update_one(
            {"sha256": row["sha256"]},
            {"$set": doc},
            upsert=True,
        )


def snapshot_operational_store(store: Dict[str, Any]) -> Dict[str, Any]:
    """Shallow+list snapshot of domains mutated by rebuild_derived_state / DQ apply."""
    keys = (
        "parties",
        "exceptions",
        "tasks",
        "notifications",
        "audit_trail",
        "control_runs",
        "dq_exceptions",
        "dq_gate",
        "sla_rules",
        "escalation_matrix",
    )
    snap: Dict[str, Any] = {}
    for k in keys:
        val = store.get(k)
        if isinstance(val, list):
            snap[k] = deepcopy(val)
        elif isinstance(val, dict):
            snap[k] = deepcopy(val)
        else:
            snap[k] = val
    return snap


def restore_operational_store(store: Dict[str, Any], snap: Dict[str, Any]) -> None:
    for k, v in snap.items():
        store[k] = v


async def persist_commit_mongo(
    db,
    *,
    store: Dict[str, Any],
    parties: List[Dict[str, Any]],
    session: Dict[str, Any],
    session_id: str,
    run_doc: Dict[str, Any],
    hashes: Sequence[Dict[str, str]],
    committed_by: Optional[str],
    parties_for_mongo_fn,
    replace_core_state_fn,
    parties_before: Optional[List[Dict[str, Any]]] = None,
    operational_before: Optional[Dict[str, Any]] = None,
) -> None:
    """
    Persist commit artefacts. Order:
    0) Store pre/post snapshots for reverse + full replay
    1) Register file hashes
    2) Replace parties
    3) Core state
    4) Ingestion run record
    """
    await ensure_ingestion_indexes(db)

    before = parties_before if parties_before is not None else []
    snap_doc = {
        "session_id": session_id,
        "parties_before_count": len(before),
        "parties_before": deepcopy(before),
        "parties_after": deepcopy(parties),
        "operational_before": deepcopy(operational_before) if operational_before else None,
        "snapshot_at": run_doc.get("committed_at"),
        "committed_by": committed_by,
    }
    await db[SNAPSHOTS_COLLECTION].update_one(
        {"session_id": session_id},
        {"$set": snap_doc},
        upsert=True,
    )

    await register_file_hashes(
        db,
        session_id=session_id,
        hashes=hashes,
        committed_by=committed_by,
        committed_at=run_doc.get("committed_at"),
    )
    await db.parties.delete_many({})
    mongo_parties = parties_for_mongo_fn(parties)
    if mongo_parties:
        await db.parties.insert_many(mongo_parties, ordered=False)
    await replace_core_state_fn(db, store)

    run_doc["party_ids"] = [p.get("id") for p in parties if p.get("id")]
    run_doc["parties_count"] = len(parties)
    run_doc["has_full_snapshot"] = True

    await db[RUNS_COLLECTION].insert_one(run_doc)
    if "main" in (session.get("files") or {}):
        await db.entity_summaries.delete_many({})
        main_rows = session["files"]["main"]["parsed"]["records"]
        if main_rows:
            await db.entity_summaries.insert_many([dict(r) for r in main_rows])


async def reverse_ingestion_run(
    db,
    *,
    session_id: str,
    store: Dict[str, Any],
    actor: Optional[str],
    rebuild_fn,
    parties_for_mongo_fn=None,
    replace_core_state_fn=None,
) -> Dict[str, Any]:
    """Restore parties (+ operational domains when stored) to pre-commit snapshot."""
    run = await db[RUNS_COLLECTION].find_one({"session_id": session_id})
    if not run:
        return {"ok": False, "error": "run_not_found", "session_id": session_id}
    if run.get("reversed"):
        return {"ok": False, "error": "already_reversed", "session_id": session_id}

    snapshot = await db[SNAPSHOTS_COLLECTION].find_one({"session_id": session_id})
    now = datetime.now(timezone.utc).isoformat()

    before = list((snapshot or {}).get("parties_before") or [])
    op_before = (snapshot or {}).get("operational_before")

    if op_before and isinstance(op_before, dict):
        restore_operational_store(store, op_before)
    else:
        store["parties"] = deepcopy(before)
        rebuild_fn(list(store["parties"]))

    await db[HASH_COLLECTION].delete_many({"session_id": session_id})

    if parties_for_mongo_fn and replace_core_state_fn:
        await db.parties.delete_many({})
        docs = parties_for_mongo_fn(store.get("parties") or [])
        if docs:
            await db.parties.insert_many(docs, ordered=False)
        await replace_core_state_fn(db, store)

    await db[RUNS_COLLECTION].update_one(
        {"session_id": session_id},
        {"$set": {"reversed": True, "reversed_at": now, "reversed_by": actor}},
    )

    store.setdefault("audit_trail", []).append({
        "id": f"AT-{len(store['audit_trail'])+1:05d}",
        "event": "Ingestion Run Reversed",
        "actor": actor or "system",
        "at": now,
        "details": (
            f"Session {session_id} reversed; restored {len(store.get('parties') or [])} parties "
            f"(removed commit of {run.get('party_count', 0)})"
        ),
        "action": "ingestion_reverse",
        "entity_type": "ingestion_run",
        "entity_id": session_id,
    })

    return {
        "ok": True,
        "session_id": session_id,
        "parties_restored": len(store.get("parties") or []),
        "parties_removed": run.get("party_count", 0),
        "reversed_at": now,
    }


async def replay_ingestion_run(
    db,
    *,
    session_id: str,
    store: Dict[str, Any],
    actor: Optional[str],
    rebuild_fn,
    parties_for_mongo_fn=None,
    replace_core_state_fn=None,
) -> Dict[str, Any]:
    """
    Full replay: restore committed parties_after from snapshot into STORE + Mongo.
    """
    run = await db[RUNS_COLLECTION].find_one({"session_id": session_id})
    if not run:
        return {"ok": False, "error": "run_not_found", "session_id": session_id}

    snapshot = await db[SNAPSHOTS_COLLECTION].find_one({"session_id": session_id})
    parties_after = list((snapshot or {}).get("parties_after") or [])
    if not parties_after:
        party_ids = run.get("party_ids") or []
        return {
            "ok": False,
            "error": "replay_not_available",
            "message": (
                "Full party snapshot not stored for this run. "
                "Re-commit with a build that persists parties_after."
            ),
            "session_id": session_id,
            "party_ids": party_ids,
        }

    now = datetime.now(timezone.utc).isoformat()
    store["parties"] = deepcopy(parties_after)
    rebuild_fn(list(store["parties"]))

    if parties_for_mongo_fn and replace_core_state_fn:
        await db.parties.delete_many({})
        docs = parties_for_mongo_fn(store.get("parties") or [])
        if docs:
            await db.parties.insert_many(docs, ordered=False)
        await replace_core_state_fn(db, store)

    await db[RUNS_COLLECTION].update_one(
        {"session_id": session_id},
        {"$set": {"replayed_at": now, "replayed_by": actor, "reversed": False}},
    )

    store.setdefault("audit_trail", []).append({
        "id": f"AT-{len(store['audit_trail'])+1:05d}",
        "event": "Ingestion Run Replayed",
        "actor": actor or "system",
        "at": now,
        "details": f"Session {session_id} replayed; {len(parties_after)} parties restored",
        "action": "ingestion_replay",
        "entity_type": "ingestion_run",
        "entity_id": session_id,
    })

    return {
        "ok": True,
        "session_id": session_id,
        "party_count": len(parties_after),
        "party_ids": [p.get("id") for p in parties_after if p.get("id")],
        "replayed_at": now,
        "full_restore": True,
    }
