"""
Mongo transactional outbox + worker (Loop 14 / Gate 5).

Goals:
- SLA + PTP monitor jobs survive process restart
- Atomic claim with lease prevents two workers double-firing the same job
- Effect ledger (unique job_id) enforces at-most-once side effects for non-idempotent handlers
"""
from __future__ import annotations

import logging
import os
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Awaitable, Callable, Dict, List, Optional, Sequence

from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

logger = logging.getLogger(__name__)

OUTBOX_COLLECTION = "workflow_outbox"
EFFECTS_COLLECTION = "workflow_effects"

STATUS_PENDING = "pending"
STATUS_PROCESSING = "processing"
STATUS_COMPLETED = "completed"
STATUS_FAILED = "failed"
STATUS_DEAD = "dead"

JOB_SLA_MONITOR = "sla_monitor"
JOB_PTP_MONITOR = "ptp_monitor"
JOB_AGENT_APPROVAL_TIMEOUT = "agent_approval_timeout"
JOB_AGENT_RESUME = "agent_resume"
JOB_IA_DR_REMINDER = "ia_dr_reminder"
JOB_OBS_CLOSURE_REMINDER = "obs_closure_reminder"
JOB_ATR_REMINDER = "atr_reminder"

HandlerFn = Callable[[Dict[str, Any], Dict[str, Any]], Dict[str, Any]]
PersistFn = Callable[[], Awaitable[None]]


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: Optional[datetime] = None) -> str:
    return (dt or _now()).isoformat()


def new_job_id() -> str:
    return f"JOB-{uuid.uuid4().hex[:12].upper()}"


def new_worker_id() -> str:
    return f"w-{uuid.uuid4().hex[:10]}"


def schedule_dedupe_key(job_type: str, bucket_seconds: int) -> str:
    """Stable key for a schedule window so duplicate ticks do not enqueue twice."""
    bucket_seconds = max(1, int(bucket_seconds))
    epoch = int(_now().timestamp())
    bucket = epoch - (epoch % bucket_seconds)
    return f"{job_type}:sched:{bucket}"


async def ensure_outbox_indexes(db) -> None:
    await db[OUTBOX_COLLECTION].create_index("job_id", unique=True)
    await db[OUTBOX_COLLECTION].create_index("dedupe_key", unique=True)
    await db[OUTBOX_COLLECTION].create_index(
        [("status", 1), ("available_at", 1), ("lease_until", 1)]
    )
    await db[EFFECTS_COLLECTION].create_index("job_id", unique=True)


async def enqueue_job(
    db,
    *,
    job_type: str,
    dedupe_key: str,
    payload: Optional[Dict[str, Any]] = None,
    available_at: Optional[datetime] = None,
    max_attempts: int = 5,
    correlation_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Insert a pending outbox job. Duplicate dedupe_key returns the existing document
    (idempotent enqueue).
    """
    await ensure_outbox_indexes(db)
    now = _now()
    job_id = new_job_id()
    doc = {
        "job_id": job_id,
        "job_type": job_type,
        "dedupe_key": dedupe_key,
        "payload": payload or {},
        "status": STATUS_PENDING,
        "attempts": 0,
        "max_attempts": max_attempts,
        "available_at": available_at or now,
        "lease_until": None,
        "locked_by": None,
        "locked_at": None,
        "completed_at": None,
        "last_error": None,
        "result": None,
        "correlation_id": correlation_id or job_id,
        "created_at": now,
        "updated_at": now,
    }
    try:
        await db[OUTBOX_COLLECTION].insert_one(doc)
        doc.pop("_id", None)
        return {"created": True, "job": doc}
    except DuplicateKeyError:
        existing = await db[OUTBOX_COLLECTION].find_one({"dedupe_key": dedupe_key})
        if existing:
            existing.pop("_id", None)
            return {"created": False, "job": existing}
        # Rare race on job_id collision — retry once with new id
        doc["job_id"] = new_job_id()
        doc["correlation_id"] = correlation_id or doc["job_id"]
        await db[OUTBOX_COLLECTION].insert_one(doc)
        doc.pop("_id", None)
        return {"created": True, "job": doc}


async def claim_next_job(
    db,
    *,
    worker_id: str,
    job_types: Optional[Sequence[str]] = None,
    lease_seconds: int = 60,
) -> Optional[Dict[str, Any]]:
    """Atomically claim one available job (pending/failed with expired lease)."""
    now = _now()
    lease_until = now + timedelta(seconds=max(5, lease_seconds))
    filt: Dict[str, Any] = {
        "status": {"$in": [STATUS_PENDING, STATUS_FAILED, STATUS_PROCESSING]},
        "available_at": {"$lte": now},
        "$or": [
            {"lease_until": None},
            {"lease_until": {"$lte": now}},
        ],
    }
    if job_types:
        filt["job_type"] = {"$in": list(job_types)}

    doc = await db[OUTBOX_COLLECTION].find_one_and_update(
        filt,
        {
            "$set": {
                "status": STATUS_PROCESSING,
                "locked_by": worker_id,
                "locked_at": now,
                "lease_until": lease_until,
                "updated_at": now,
            },
            "$inc": {"attempts": 1},
        },
        sort=[("available_at", 1), ("created_at", 1)],
        return_document=ReturnDocument.AFTER,
    )
    if not doc:
        return None
    doc.pop("_id", None)
    return doc


async def effect_already_applied(db, job_id: str) -> bool:
    return bool(await db[EFFECTS_COLLECTION].find_one({"job_id": job_id}))


async def begin_effect(db, job_id: str, job_type: str) -> bool:
    """
    Record that side effects for this job are reserved (at-most-once).
    Returns True if this caller owns the effect; False if already applied/reserved.
    """
    try:
        await db[EFFECTS_COLLECTION].insert_one(
            {
                "job_id": job_id,
                "job_type": job_type,
                "applied_at": _now(),
            }
        )
        return True
    except DuplicateKeyError:
        return False


async def complete_job(db, job_id: str, result: Dict[str, Any]) -> None:
    now = _now()
    await db[OUTBOX_COLLECTION].update_one(
        {"job_id": job_id},
        {
            "$set": {
                "status": STATUS_COMPLETED,
                "result": result,
                "completed_at": now,
                "lease_until": None,
                "locked_by": None,
                "updated_at": now,
                "last_error": None,
            }
        },
    )


async def fail_job(
    db,
    job_id: str,
    error: str,
    *,
    max_attempts: int,
    attempts: int,
    retry_delay_seconds: int = 10,
) -> str:
    now = _now()
    dead = attempts >= max_attempts
    status = STATUS_DEAD if dead else STATUS_FAILED
    await db[OUTBOX_COLLECTION].update_one(
        {"job_id": job_id},
        {
            "$set": {
                "status": status,
                "last_error": error[:2000],
                "available_at": now + timedelta(seconds=retry_delay_seconds),
                "lease_until": None,
                "locked_by": None,
                "updated_at": now,
            }
        },
    )
    return status


async def claim_job_by_id(
    db,
    job_id: str,
    *,
    worker_id: str,
    lease_seconds: int = 60,
) -> Optional[Dict[str, Any]]:
    """Claim a specific job if it is still runnable (manual/API path)."""
    now = _now()
    lease_until = now + timedelta(seconds=max(5, lease_seconds))
    doc = await db[OUTBOX_COLLECTION].find_one_and_update(
        {
            "job_id": job_id,
            "status": {"$in": [STATUS_PENDING, STATUS_FAILED, STATUS_PROCESSING]},
            "$or": [
                {"lease_until": None},
                {"lease_until": {"$lte": now}},
            ],
        },
        {
            "$set": {
                "status": STATUS_PROCESSING,
                "locked_by": worker_id,
                "locked_at": now,
                "lease_until": lease_until,
                "updated_at": now,
            },
            "$inc": {"attempts": 1},
        },
        return_document=ReturnDocument.AFTER,
    )
    if not doc:
        existing = await get_job(db, job_id)
        return existing
    doc.pop("_id", None)
    return doc


async def enqueue_and_process(
    db,
    *,
    job_type: str,
    dedupe_key: str,
    handlers: Dict[str, HandlerFn],
    store: Dict[str, Any],
    payload: Optional[Dict[str, Any]] = None,
    persist: Optional[PersistFn] = None,
    worker_id: Optional[str] = None,
    inject_fail_after_handler: bool = False,
) -> Dict[str, Any]:
    """Enqueue (idempotent by dedupe_key) and process immediately if not already completed."""
    enq = await enqueue_job(
        db, job_type=job_type, dedupe_key=dedupe_key, payload=payload
    )
    job = enq["job"]
    if job.get("status") == STATUS_COMPLETED:
        return {
            "ok": True,
            "created": enq["created"],
            "job_id": job["job_id"],
            "status": STATUS_COMPLETED,
            "result": job.get("result") or {"skipped": True, "reason": "already_completed"},
            "deduped": not enq["created"],
        }
    wid = worker_id or new_worker_id()
    claimed = await claim_job_by_id(db, job["job_id"], worker_id=wid)
    if not claimed:
        return {"ok": False, "job_id": job["job_id"], "error": "claim_failed"}
    if claimed.get("status") == STATUS_COMPLETED:
        return {
            "ok": True,
            "created": enq["created"],
            "job_id": claimed["job_id"],
            "status": STATUS_COMPLETED,
            "result": claimed.get("result"),
            "deduped": not enq["created"],
        }
    if claimed.get("status") != STATUS_PROCESSING or claimed.get("locked_by") != wid:
        # Another worker holds it — return current state
        return {
            "ok": True,
            "created": enq["created"],
            "job_id": claimed["job_id"],
            "status": claimed.get("status"),
            "result": claimed.get("result"),
            "deduped": not enq["created"],
            "note": "job_held_by_other_worker",
        }
    outcome = await process_claimed_job(
        db,
        claimed,
        handlers=handlers,
        store=store,
        persist=persist,
        inject_fail_after_handler=inject_fail_after_handler,
    )
    outcome["created"] = enq["created"]
    outcome["deduped"] = not enq["created"]
    return outcome


async def list_jobs(
    db,
    *,
    status: Optional[str] = None,
    job_type: Optional[str] = None,
    limit: int = 50,
) -> List[Dict[str, Any]]:
    filt: Dict[str, Any] = {}
    if status:
        filt["status"] = status
    if job_type:
        filt["job_type"] = job_type
    cursor = db[OUTBOX_COLLECTION].find(filt).sort("created_at", -1).limit(limit)
    out = []
    async for doc in cursor:
        doc.pop("_id", None)
        out.append(doc)
    return out


async def outbox_stats(db) -> Dict[str, Any]:
    pipeline = [{"$group": {"_id": "$status", "n": {"$sum": 1}}}]
    counts: Dict[str, int] = {}
    async for row in db[OUTBOX_COLLECTION].aggregate(pipeline):
        counts[str(row["_id"])] = int(row["n"])
    return {"by_status": counts, "total": sum(counts.values())}


async def process_claimed_job(
    db,
    job: Dict[str, Any],
    *,
    handlers: Dict[str, HandlerFn],
    store: Dict[str, Any],
    persist: Optional[PersistFn] = None,
    inject_fail_after_handler: bool = False,
) -> Dict[str, Any]:
    """
    Run handler with at-most-once effect ledger (reserve → mutate → complete).

    inject_fail_after_handler: test hook — mutate STORE then raise before complete
    (simulates crash after side effects). Retry must not mutate again.
    """
    job_id = job["job_id"]
    job_type = job["job_type"]
    handler = handlers.get(job_type)
    if not handler:
        status = await fail_job(
            db,
            job_id,
            f"unknown_job_type:{job_type}",
            max_attempts=job.get("max_attempts", 5),
            attempts=job.get("attempts", 1),
        )
        return {"ok": False, "job_id": job_id, "status": status, "error": "unknown_job_type"}

    if await effect_already_applied(db, job_id):
        result = {"skipped": True, "reason": "effect_already_applied", "job_type": job_type}
        await complete_job(db, job_id, result)
        return {"ok": True, "job_id": job_id, "status": STATUS_COMPLETED, "result": result}

    owned = await begin_effect(db, job_id, job_type)
    if not owned:
        result = {"skipped": True, "reason": "effect_already_applied", "job_type": job_type}
        await complete_job(db, job_id, result)
        return {"ok": True, "job_id": job_id, "status": STATUS_COMPLETED, "result": result}

    try:
        payload = dict(job.get("payload") or {})
        payload["job_id"] = job_id
        result = handler(store, payload)
        result = dict(result or {})
        result.setdefault("job_type", job_type)
        result.setdefault("skipped", False)
        if inject_fail_after_handler:
            raise RuntimeError("inject_fail_after_handler")
        if persist is not None:
            await persist()
        await complete_job(db, job_id, result)
        return {"ok": True, "job_id": job_id, "status": STATUS_COMPLETED, "result": result}
    except Exception as exc:
        logger.exception("Outbox handler failed job_id=%s type=%s", job_id, job_type)
        status = await fail_job(
            db,
            job_id,
            str(exc),
            max_attempts=job.get("max_attempts", 5),
            attempts=job.get("attempts", 1),
            retry_delay_seconds=0,
        )
        return {"ok": False, "job_id": job_id, "status": status, "error": str(exc)}


async def drain_outbox(
    db,
    *,
    handlers: Dict[str, HandlerFn],
    store: Dict[str, Any],
    worker_id: Optional[str] = None,
    max_jobs: int = 10,
    job_types: Optional[Sequence[str]] = None,
    persist: Optional[PersistFn] = None,
    lease_seconds: int = 60,
) -> Dict[str, Any]:
    wid = worker_id or new_worker_id()
    processed: List[Dict[str, Any]] = []
    for _ in range(max(1, max_jobs)):
        job = await claim_next_job(
            db, worker_id=wid, job_types=job_types, lease_seconds=lease_seconds
        )
        if not job:
            break
        outcome = await process_claimed_job(
            db, job, handlers=handlers, store=store, persist=persist
        )
        processed.append(outcome)
    return {"worker_id": wid, "processed": processed, "count": len(processed)}


def poll_interval_seconds() -> int:
    return max(1, int(os.environ.get("OTA_OUTBOX_POLL_SECONDS", "5")))


def sla_schedule_seconds() -> int:
    return max(30, int(os.environ.get("OTA_SLA_MONITOR_SECONDS", "3600")))


def ptp_schedule_seconds() -> int:
    return max(60, int(os.environ.get("OTA_PTP_MONITOR_SECONDS", "86400")))


def ia_dr_reminder_schedule_seconds() -> int:
    """Automated pending data-requirement reminder interval (default: daily)."""
    return max(60, int(os.environ.get("OTA_IA_DR_REMINDER_SECONDS", "86400")))


def obs_closure_reminder_schedule_seconds() -> int:
    """Automated observation closure reminder interval (default: daily)."""
    return max(60, int(os.environ.get("OTA_OBS_CLOSURE_REMINDER_SECONDS", "86400")))


def atr_reminder_schedule_seconds() -> int:
    """Automated ATR overdue/near-due reminder interval (default: daily)."""
    return max(60, int(os.environ.get("OTA_ATR_REMINDER_SECONDS", "86400")))


def agent_approval_timeout_hours() -> int:
    return max(1, int(os.environ.get("OTA_AGENT_APPROVAL_TIMEOUT_HOURS", "72")))


async def get_job(db, job_id: str) -> Optional[Dict[str, Any]]:
    """Retrieve a job by ID."""
    doc = await db[OUTBOX_COLLECTION].find_one({"job_id": job_id})
    if doc:
        doc.pop("_id", None)
    return doc
