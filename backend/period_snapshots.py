"""
Period snapshot store (Loop 7 / Gate 2).

Non-live reporting periods resolve from Mongo `period_snapshots` (or in-process
cache). Missing periods return empty populations with `snapshot_missing=True`
— never silently reuse live data.
"""
from __future__ import annotations

import copy
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from money import as_float, money, q2

LIVE_PERIOD = "2026-02"
AVAILABLE_PERIODS = ["2026-02", "2026-01", "2025-12"]

# Demo seed scales applied to live parties when capturing historical periods
SEED_SCALES: Dict[str, float] = {
    "2026-01": 0.97,
    "2025-12": 0.94,
}

SEED_AS_OF: Dict[str, str] = {
    "2026-01": "2026-01-31T23:59:59+00:00",
    "2025-12": "2025-12-31T23:59:59+00:00",
}

MONEY_FIELDS = (
    "total",
    "prepayment",
    "security_deposit",
    "net_os",
    "provision",
    "net_after_provision",
    "b_0_30",
    "b_31_60",
    "b_61_90",
    "b_91_180",
    "b_181_360",
    "b_361_730",
    "b_above_730",
)

FORMULA_CFO_DASHBOARD = "cfo_dashboard_v1"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def new_snapshot_id(period: str) -> str:
    return f"SNAP-{period.replace('-', '')}-{uuid.uuid4().hex[:8].upper()}"


def scale_party(party: Dict[str, Any], factor: float) -> Dict[str, Any]:
    row = copy.deepcopy(party)
    f = money(factor)
    for key in MONEY_FIELDS:
        if key in row and row[key] is not None and row[key] != "":
            row[key] = as_float(q2(money(row[key]) * f))
    return row


def build_snapshot_doc(
    period: str,
    parties: List[Dict[str, Any]],
    *,
    tasks: Optional[List[Dict[str, Any]]] = None,
    exceptions: Optional[List[Dict[str, Any]]] = None,
    source: str = "capture",
    as_of: Optional[str] = None,
    scale: Optional[float] = None,
    snapshot_id: Optional[str] = None,
) -> Dict[str, Any]:
    if scale is not None and scale != 1.0:
        parties_out = [scale_party(p, scale) for p in parties]
    else:
        parties_out = [copy.deepcopy(p) for p in parties]

    sid = snapshot_id or new_snapshot_id(period)
    return {
        "_id": period,
        "period": period,
        "snapshot_id": sid,
        "as_of": as_of or _now(),
        "source": source,
        "schema_version": 1,
        "created_at": _now(),
        "party_count": len(parties_out),
        "parties": parties_out,
        "tasks": list(tasks or []),
        "exceptions": list(exceptions or []),
    }


def strip_mongo_id(doc: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(doc)
    # Keep period as _id for Mongo; expose clean copy without mutating callers
    return out


def lineage_for(
    *,
    period: str,
    snapshot_id: Optional[str],
    as_of: Optional[str],
    snapshot_missing: bool,
    population: str = "parties",
    exclusions: Optional[List[str]] = None,
) -> Dict[str, Any]:
    return {
        "snapshot_id": snapshot_id,
        "period": period,
        "as_of": as_of,
        "formula_id": FORMULA_CFO_DASHBOARD,
        "population": population,
        "exclusions": list(exclusions or []),
        "live": period == LIVE_PERIOD and not snapshot_missing,
        "snapshot_missing": snapshot_missing,
    }


def resolve_period_population(
    period: str,
    live_parties: List[Dict[str, Any]],
    live_tasks: List[Dict[str, Any]],
    live_exceptions: List[Dict[str, Any]],
    snapshots_by_period: Dict[str, Dict[str, Any]],
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, Any]]:
    """
    Returns (parties, tasks, exceptions, meta).
    meta always includes snapshot_missing, live_period, snapshot_id, as_of, lineage.
    """
    period = (period or LIVE_PERIOD).strip() or LIVE_PERIOD

    if period == LIVE_PERIOD:
        live_id = f"LIVE-{LIVE_PERIOD}"
        as_of = _now()
        meta = {
            "period": period,
            "snapshot_missing": False,
            "live_period": LIVE_PERIOD,
            "snapshot_id": live_id,
            "as_of": as_of,
            "lineage": lineage_for(
                period=period,
                snapshot_id=live_id,
                as_of=as_of,
                snapshot_missing=False,
            ),
        }
        return list(live_parties), list(live_tasks), list(live_exceptions), meta

    snap = snapshots_by_period.get(period)
    if not snap:
        meta = {
            "period": period,
            "snapshot_missing": True,
            "live_period": LIVE_PERIOD,
            "snapshot_id": None,
            "as_of": None,
            "lineage": lineage_for(
                period=period,
                snapshot_id=None,
                as_of=None,
                snapshot_missing=True,
            ),
        }
        return [], [], [], meta

    as_of = snap.get("as_of")
    sid = snap.get("snapshot_id")
    meta = {
        "period": period,
        "snapshot_missing": False,
        "live_period": LIVE_PERIOD,
        "snapshot_id": sid,
        "as_of": as_of,
        "snapshot_source": snap.get("source"),
        "lineage": lineage_for(
            period=period,
            snapshot_id=sid,
            as_of=as_of,
            snapshot_missing=False,
        ),
    }
    return (
        list(snap.get("parties") or []),
        list(snap.get("tasks") or []),
        list(snap.get("exceptions") or []),
        meta,
    )


def list_period_status(snapshots_by_period: Dict[str, Dict[str, Any]]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for period in AVAILABLE_PERIODS:
        if period == LIVE_PERIOD:
            out.append({
                "period": period,
                "status": "live",
                "snapshot_id": f"LIVE-{LIVE_PERIOD}",
                "party_count": None,
                "as_of": None,
            })
            continue
        snap = snapshots_by_period.get(period)
        if snap:
            out.append({
                "period": period,
                "status": "available",
                "snapshot_id": snap.get("snapshot_id"),
                "party_count": snap.get("party_count") or len(snap.get("parties") or []),
                "as_of": snap.get("as_of"),
                "source": snap.get("source"),
            })
        else:
            out.append({
                "period": period,
                "status": "missing",
                "snapshot_id": None,
                "party_count": 0,
                "as_of": None,
            })
    return out


async def ensure_period_indexes(db) -> None:
    await db.period_snapshots.create_index("period", unique=True)
    await db.period_snapshots.create_index("snapshot_id")


async def load_period_snapshots(db) -> Dict[str, Dict[str, Any]]:
    cursor = db.period_snapshots.find({})
    docs = await cursor.to_list(length=100)
    by_period: Dict[str, Dict[str, Any]] = {}
    for doc in docs:
        d = dict(doc)
        period = d.get("period") or d.get("_id")
        if not period:
            continue
        d["period"] = period
        by_period[str(period)] = d
    return by_period


async def replace_period_snapshot(db, doc: Dict[str, Any]) -> Dict[str, Any]:
    period = doc.get("period")
    if not period:
        raise ValueError("period required")
    payload = dict(doc)
    payload["_id"] = period
    await db.period_snapshots.replace_one({"_id": period}, payload, upsert=True)
    return payload


async def ensure_seed_period_snapshots(
    db,
    live_parties: List[Dict[str, Any]],
    *,
    force: bool = False,
) -> Dict[str, Dict[str, Any]]:
    """
    Ensure non-live AVAILABLE_PERIODS have a snapshot.
    Seeds by scaling live parties when missing (demo / first boot).
    """
    await ensure_period_indexes(db)
    existing = await load_period_snapshots(db)
    changed = False

    for period, scale in SEED_SCALES.items():
        if period == LIVE_PERIOD:
            continue
        if period in existing and not force:
            continue
        doc = build_snapshot_doc(
            period,
            live_parties,
            tasks=[],
            exceptions=[],
            source="seed",
            as_of=SEED_AS_OF.get(period),
            scale=scale,
        )
        await replace_period_snapshot(db, doc)
        existing[period] = doc
        changed = True
        logging.info(
            "Seeded period snapshot %s id=%s parties=%s scale=%s",
            period,
            doc["snapshot_id"],
            doc["party_count"],
            scale,
        )

    if changed:
        logging.info("Period snapshots ready: %s", sorted(existing.keys()))
    return existing
