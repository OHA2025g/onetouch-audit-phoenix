"""
ATR (Action Taken Report) module — track open audit observations across periods.

Supports Sample-6 style Excel import, status classification, updates with
non-closure reasons / revised targets, roll-forward of open items, dashboards,
and overdue reminder emails.
"""
from __future__ import annotations

import logging
import os
import re
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from openpyxl import load_workbook

from email_services import email_config_status, send_email, smtp_configured
from phase2_services import feature_enabled
from audit_score_services import compute_audit_score

logger = logging.getLogger(__name__)

SAMPLE_ATR_FILENAME = "Sample 6 - Q1 2026-27 CMDCL ATR.xlsx"

CLASS_OPEN = "open_pending"
CLASS_CLOSED = "implemented_closed"

STATUS_ALIASES = {
    "implemented": CLASS_CLOSED,
    "closed": CLASS_CLOSED,
    "complete": CLASS_CLOSED,
    "completed": CLASS_CLOSED,
    "done": CLASS_CLOSED,
    "open": CLASS_OPEN,
    "pending": CLASS_OPEN,
    "not implemented": CLASS_OPEN,
    "not due for implementation": CLASS_OPEN,
    "due for implementation": CLASS_OPEN,
    "in progress": CLASS_OPEN,
    "partially implemented": CLASS_OPEN,
    "ongoing": CLASS_OPEN,
}

# Period update column bands in Sample-6 (0-indexed? No — 1-indexed Excel cols)
# Latest / current reporting period band is last.
PERIOD_BANDS = [
    {"label": "Q1 & Q2 FY 24-25", "start": 11, "end": 15},
    {"label": "Q3 FY 24-25", "start": 16, "end": 20},
    {"label": "Q4 FY 24-25", "start": 21, "end": 26},
    {"label": "Q1 FY 25-26", "start": 28, "end": 33},
    {"label": "Q2 FY 25-26", "start": 34, "end": 39},
    {"label": "Q3 FY 25-26", "start": 40, "end": 45},
    {"label": "Q4 FY 25-26", "start": 46, "end": 51},
    {"label": "Q1 FY 26-27", "start": 52, "end": 57},
]


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_str(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return str(value).strip()


def _new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:10].upper()}"


def _env_int(name: str, default: int) -> int:
    try:
        return max(0, int(os.environ.get(name, str(default))))
    except (TypeError, ValueError):
        return default


def atr_reminder_lead_days() -> int:
    return _env_int("OTA_ATR_REMINDER_LEAD_DAYS", 3)


def parse_atr_date(raw: Any) -> Optional[date]:
    if isinstance(raw, datetime):
        return raw.date()
    if isinstance(raw, date):
        return raw
    text = _safe_str(raw)
    if not text or text.lower() in ("ongoing", "n/a", "na", "-", "tbd"):
        return None
    text = text.replace("/", "-").replace(".", "-")
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d-%m-%y", "%d-%b-%Y", "%d-%b-%y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    m = re.match(r"^(\d{1,2})-(\d{1,2})-(\d{2,4})$", text)
    if m:
        d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if y < 100:
            y += 2000
        try:
            return date(y, mo, d)
        except ValueError:
            return None
    return None


def classify_status(raw: Any) -> str:
    """Map free-text / auditor status → open_pending | implemented_closed."""
    text = _safe_str(raw).lower()
    if not text:
        return CLASS_OPEN
    if text in STATUS_ALIASES:
        return STATUS_ALIASES[text]
    if any(k in text for k in ("implemented", "closed", "completed", "complete")):
        if "not" in text or "partial" in text:
            return CLASS_OPEN
        return CLASS_CLOSED
    return CLASS_OPEN


def _cell(ws, row: int, col: int) -> Any:
    return ws.cell(row, col).value


def _band_update(ws, row: int, band: Dict[str, Any]) -> Dict[str, Any]:
    """Extract a period-band update from a Sample-6 row.

    Band layouts vary slightly; we pull by relative position within the band.
    """
    start = band["start"]
    end = band["end"]
    width = end - start + 1
    vals = [_safe_str(_cell(ws, row, c)) for c in range(start, end + 1)]
    # Heuristic mapping by band width
    update: Dict[str, Any] = {
        "period_label": band["label"],
        "target_date": "",
        "implementation_due": "",
        "owner_status": "",
        "management_response_update": "",
        "auditor_status": "",
        "auditor_remarks": "",
    }
    if width == 5:
        # due, owner_status, mgmt, auditor_status, remarks
        update["implementation_due"] = vals[0]
        update["owner_status"] = vals[1]
        update["management_response_update"] = vals[2]
        update["auditor_status"] = vals[3]
        update["auditor_remarks"] = vals[4]
    elif width == 6:
        # target, due, owner, mgmt, auditor, remarks
        update["target_date"] = vals[0]
        update["implementation_due"] = vals[1]
        update["owner_status"] = vals[2]
        update["management_response_update"] = vals[3]
        update["auditor_status"] = vals[4]
        update["auditor_remarks"] = vals[5]
    else:
        update["raw"] = vals
    # Drop empty bands
    meaningful = any(
        update.get(k)
        for k in (
            "target_date", "implementation_due", "owner_status",
            "management_response_update", "auditor_status", "auditor_remarks",
        )
    )
    update["has_data"] = meaningful
    status_src = update.get("auditor_status") or update.get("owner_status") or update.get("implementation_due")
    update["classification"] = classify_status(status_src) if meaningful else CLASS_OPEN
    return update


def _resolve_sample_path() -> Optional[Path]:
    here = Path(__file__).resolve().parent
    candidates = [
        here.parent / "Audit Automation" / SAMPLE_ATR_FILENAME,
        here / "data" / "samples" / SAMPLE_ATR_FILENAME,
        Path("/app") / "data" / "samples" / SAMPLE_ATR_FILENAME,
        Path("/app") / "Audit Automation" / SAMPLE_ATR_FILENAME,
    ]
    for p in candidates:
        if p.is_file():
            return p
    return None


def parse_atr_workbook(content: bytes, *, filename: str = "") -> Dict[str, Any]:
    """Parse Sample-6 style ATR workbook into pack + items."""
    import io

    wb = load_workbook(io.BytesIO(content), data_only=True)
    # Prefer sheet whose name starts with ATR
    sheet_name = next((n for n in wb.sheetnames if n.lower().startswith("atr")), wb.sheetnames[-1])
    ws = wb[sheet_name]

    entity = _safe_str(_cell(ws, 1, 1)) or "Unknown Entity"
    report_title = _safe_str(_cell(ws, 2, 1))
    # Derive period from title e.g. "Internal audit - Q1 (FY 26-27)"
    period = "Q1 FY 26-27"
    m = re.search(r"(Q[1-4]).*?(FY\s*[\d\-]+|FY\s*[\d']+)", report_title, re.I)
    if m:
        period = f"{m.group(1).upper()} {m.group(2).upper().replace(' ', '')}"
    elif "Q1" in report_title.upper():
        period = "Q1 FY26-27"

    items: List[Dict[str, Any]] = []
    for r in range(6, (ws.max_row or 6) + 1):
        sn = _cell(ws, r, 1)
        area = _safe_str(_cell(ws, r, 3))
        recommendation = _safe_str(_cell(ws, r, 6))
        observation = _safe_str(_cell(ws, r, 5))
        if not area and not recommendation and not observation:
            # skip blank / formula-only trailing
            if sn is None:
                continue
        # Skip if S.No evaluates empty and no content
        try:
            if sn is None and not recommendation:
                continue
        except Exception:
            pass

        history = []
        latest = None
        for band in PERIOD_BANDS:
            upd = _band_update(ws, r, band)
            if upd.get("has_data"):
                history.append(upd)
                latest = upd

        target_raw = _cell(ws, r, 9) or (latest or {}).get("target_date") or ""
        target_date = parse_atr_date(target_raw)
        auditor_status = (latest or {}).get("auditor_status") or _safe_str(_cell(ws, r, 10))
        owner_status = (latest or {}).get("owner_status") or ""
        impl_due = (latest or {}).get("implementation_due") or ""
        classification = classify_status(auditor_status or owner_status or impl_due)

        item = {
            "id": _new_id("ATRO"),
            "sr_no": int(sn) if isinstance(sn, (int, float)) else len(items) + 1,
            "source_audit_period": _safe_str(_cell(ws, r, 2)),
            "area": area,
            "risk_rating": _safe_str(_cell(ws, r, 4)) or "Medium",
            "observation": observation if observation != "-" else "",
            "recommendation": recommendation,
            "management_response": _safe_str(_cell(ws, r, 7)),
            "person_responsible": _safe_str(_cell(ws, r, 8)),
            "owner_email": "",
            "target_date": target_date.isoformat() if target_date else _safe_str(target_raw),
            "revised_target_date": (latest or {}).get("target_date") or "",
            "implementation_due": impl_due,
            "owner_status": owner_status,
            "auditor_status": auditor_status,
            "auditor_remarks": (latest or {}).get("auditor_remarks") or "",
            "non_closure_reason": "",
            "classification": classification,
            "status_label": "Implemented/Closed" if classification == CLASS_CLOSED else "Open/Pending",
            "period_history": history,
            "rolled_from_id": None,
            "closed_at": _now_iso() if classification == CLASS_CLOSED else None,
            "created_at": _now_iso(),
            "updated_at": _now_iso(),
        }
        items.append(item)

    # Summary sheet optional
    summary_by_area: List[Dict[str, Any]] = []
    if "Summary" in wb.sheetnames:
        sw = wb["Summary"]
        for r in range(5, (sw.max_row or 5) + 1):
            label = _safe_str(_cell(sw, r, 1))
            if not label or label.lower().startswith("grand"):
                continue
            summary_by_area.append({
                "area": label,
                "due": int(_cell(sw, r, 2) or 0),
                "not_due": int(_cell(sw, r, 3) or 0),
                "total": int(_cell(sw, r, 4) or 0),
            })

    return {
        "entity": entity,
        "title": report_title or f"ATR — {period}",
        "period": period,
        "sheet_name": sheet_name,
        "source_filename": filename or SAMPLE_ATR_FILENAME,
        "items": items,
        "summary_by_area": summary_by_area,
    }


def _public_pack(doc: Dict[str, Any], *, include_items: bool = True) -> Dict[str, Any]:
    out = {k: v for k, v in doc.items() if k != "_id"}
    if not include_items:
        out["item_count"] = len(doc.get("items") or [])
        out.pop("items", None)
    return out


def _aging_bucket(target: Optional[date], today: Optional[date] = None) -> str:
    today = today or datetime.now(timezone.utc).date()
    if not target:
        return "no_date"
    delta = (today - target).days
    if delta < 0:
        return "not_due"
    if delta == 0:
        return "due_today"
    if delta <= 30:
        return "1_30"
    if delta <= 60:
        return "31_60"
    if delta <= 90:
        return "61_90"
    return "90_plus"


def enrich_item(item: Dict[str, Any]) -> Dict[str, Any]:
    """Attach overdue / aging derived fields."""
    out = dict(item)
    td = parse_atr_date(out.get("revised_target_date") or out.get("target_date"))
    today = datetime.now(timezone.utc).date()
    out["parsed_target_date"] = td.isoformat() if td else None
    out["aging_bucket"] = _aging_bucket(td, today)
    overdue = bool(
        out.get("classification") == CLASS_OPEN
        and td
        and td < today
    )
    out["overdue"] = overdue
    out["days_overdue"] = (today - td).days if overdue and td else 0
    out["status_label"] = (
        "Implemented/Closed" if out.get("classification") == CLASS_CLOSED else "Open/Pending"
    )
    return out


async def list_packs(db, *, limit: int = 50) -> List[Dict[str, Any]]:
    cursor = db.atr_packs.find({}).sort("updated_at", -1).limit(limit)
    out = []
    async for doc in cursor:
        pub = _public_pack(doc, include_items=False)
        items = [enrich_item(i) for i in (doc.get("items") or [])]
        pub["open_count"] = sum(1 for i in items if i.get("classification") == CLASS_OPEN)
        pub["closed_count"] = sum(1 for i in items if i.get("classification") == CLASS_CLOSED)
        pub["overdue_count"] = sum(1 for i in items if i.get("overdue"))
        pub["item_count"] = len(items)
        out.append(pub)
    return out


async def get_pack(db, pack_id: str) -> Optional[Dict[str, Any]]:
    doc = await db.atr_packs.find_one({"_id": pack_id})
    if not doc:
        doc = await db.atr_packs.find_one({"id": pack_id})
    if not doc:
        return None
    pub = _public_pack(doc)
    pub["items"] = [enrich_item(i) for i in (pub.get("items") or [])]
    return pub


async def import_atr_bytes(
    db,
    *,
    content: bytes,
    filename: str,
    user: Dict[str, Any],
    entity_override: Optional[str] = None,
    period_override: Optional[str] = None,
) -> Dict[str, Any]:
    parsed = parse_atr_workbook(content, filename=filename)
    actor = _safe_str(user.get("email") or user.get("name") or "unknown")
    now = _now_iso()
    pack_id = _new_id("ATR")
    entity = entity_override or parsed["entity"]
    period = period_override or parsed["period"]

    # Upsert by entity+period if exists
    existing = await db.atr_packs.find_one({"entity": entity, "period": period})
    if existing:
        pack_id = existing.get("id") or existing.get("_id")
        doc = {
            **existing,
            "title": parsed["title"],
            "source_filename": filename,
            "summary_by_area": parsed["summary_by_area"],
            "items": parsed["items"],
            "updated_at": now,
            "updated_by": actor,
            "version": int(existing.get("version") or 1) + 1,
        }
        await db.atr_packs.replace_one({"_id": existing["_id"]}, {**doc, "_id": existing["_id"]})
    else:
        doc = {
            "_id": pack_id,
            "id": pack_id,
            "entity": entity,
            "period": period,
            "title": parsed["title"],
            "source_filename": filename,
            "sheet_name": parsed["sheet_name"],
            "summary_by_area": parsed["summary_by_area"],
            "items": parsed["items"],
            "version": 1,
            "created_at": now,
            "created_by": actor,
            "updated_at": now,
            "updated_by": actor,
            "seed_key": None,
        }
        await db.atr_packs.insert_one(doc)

    return await get_pack(db, pack_id)


async def ensure_sample_atr_pack(db, user: Dict[str, Any]) -> Dict[str, Any]:
    """Seed CMDCL Sample-6 ATR if missing."""
    existing = await db.atr_packs.find_one({"seed_key": "seed:cmdcl_atr_sample6"})
    if existing:
        return await get_pack(db, existing.get("id") or existing["_id"])

    path = _resolve_sample_path()
    if not path:
        raise FileNotFoundError(
            f"Sample ATR file not found ({SAMPLE_ATR_FILENAME}). Place it under Audit Automation/."
        )
    content = path.read_bytes()
    result = await import_atr_bytes(
        db, content=content, filename=path.name, user=user,
    )
    await db.atr_packs.update_one(
        {"id": result["id"]},
        {"$set": {"seed_key": "seed:cmdcl_atr_sample6", "is_seed": True}},
    )
    return await get_pack(db, result["id"])


async def update_atr_item(
    db,
    *,
    pack_id: str,
    item_id: str,
    patch: Dict[str, Any],
    user: Dict[str, Any],
) -> Dict[str, Any]:
    doc = await db.atr_packs.find_one({"_id": pack_id})
    if not doc:
        doc = await db.atr_packs.find_one({"id": pack_id})
    if not doc:
        raise ValueError("ATR pack not found")

    items = list(doc.get("items") or [])
    idx = next((i for i, it in enumerate(items) if it.get("id") == item_id), None)
    if idx is None:
        raise ValueError("ATR observation not found")

    item = dict(items[idx])
    actor = _safe_str(user.get("email") or user.get("name") or "unknown")
    now = _now_iso()

    for key in (
        "person_responsible", "owner_email", "target_date", "revised_target_date",
        "implementation_due", "owner_status", "auditor_status", "auditor_remarks",
        "non_closure_reason", "management_response",
    ):
        if key in patch:
            item[key] = _safe_str(patch.get(key))

    # Explicit classification or derive from status fields
    if "classification" in patch:
        item["classification"] = (
            CLASS_CLOSED if classify_status(patch.get("classification")) == CLASS_CLOSED
            or _safe_str(patch.get("classification")).lower() in ("implemented_closed", "closed", "implemented")
            else CLASS_OPEN
        )
    elif any(k in patch for k in ("auditor_status", "owner_status", "implementation_due")):
        item["classification"] = classify_status(
            item.get("auditor_status") or item.get("owner_status") or item.get("implementation_due")
        )

    if item["classification"] == CLASS_CLOSED:
        item["closed_at"] = item.get("closed_at") or now
        item["closed_by"] = actor
    else:
        item["closed_at"] = None
        item["closed_by"] = None

    item["status_label"] = (
        "Implemented/Closed" if item["classification"] == CLASS_CLOSED else "Open/Pending"
    )
    item["updated_at"] = now
    item["updated_by"] = actor

    # Append history snapshot for current pack period
    hist = list(item.get("period_history") or [])
    hist.append({
        "period_label": doc.get("period"),
        "target_date": item.get("revised_target_date") or item.get("target_date"),
        "implementation_due": item.get("implementation_due"),
        "owner_status": item.get("owner_status"),
        "management_response_update": item.get("management_response"),
        "auditor_status": item.get("auditor_status"),
        "auditor_remarks": item.get("auditor_remarks"),
        "non_closure_reason": item.get("non_closure_reason"),
        "classification": item.get("classification"),
        "has_data": True,
        "at": now,
        "by": actor,
    })
    item["period_history"] = hist[-40:]
    items[idx] = item

    await db.atr_packs.update_one(
        {"_id": doc["_id"]},
        {
            "$set": {
                "items": items,
                "updated_at": now,
                "updated_by": actor,
                "version": int(doc.get("version") or 1) + 1,
            }
        },
    )
    return await get_pack(db, pack_id)


def next_period_label(period: str) -> str:
    """Advance Qn FY… → next quarter label (best-effort)."""
    text = _safe_str(period).upper().replace(" ", "")
    m = re.search(r"Q([1-4]).*?(\d{2})-?(\d{2})", text)
    if not m:
        return f"Next after {period}"
    q = int(m.group(1))
    y1, y2 = int(m.group(2)), int(m.group(3))
    if q < 4:
        return f"Q{q + 1} FY{y1:02d}-{y2:02d}"
    return f"Q1 FY{y2:02d}-{(y2 + 1) % 100:02d}"


async def roll_forward_pack(
    db,
    *,
    pack_id: str,
    user: Dict[str, Any],
    target_period: Optional[str] = None,
) -> Dict[str, Any]:
    """Create/merge next-period ATR with all non-implemented observations."""
    source = await db.atr_packs.find_one({"_id": pack_id})
    if not source:
        source = await db.atr_packs.find_one({"id": pack_id})
    if not source:
        raise ValueError("ATR pack not found")

    actor = _safe_str(user.get("email") or user.get("name") or "unknown")
    now = _now_iso()
    new_period = target_period or next_period_label(source.get("period") or "")
    entity = source.get("entity")

    open_items = []
    for it in source.get("items") or []:
        if classify_status(it.get("classification") or it.get("auditor_status")) == CLASS_CLOSED:
            continue
        copy = dict(it)
        copy["id"] = _new_id("ATRO")
        copy["rolled_from_id"] = it.get("id")
        copy["rolled_from_period"] = source.get("period")
        copy["classification"] = CLASS_OPEN
        copy["status_label"] = "Open/Pending"
        copy["updated_at"] = now
        copy["created_at"] = now
        open_items.append(copy)

    existing = await db.atr_packs.find_one({"entity": entity, "period": new_period})
    if existing:
        # Merge: keep existing closed; add rolled open if not already present by recommendation fingerprint
        existing_items = list(existing.get("items") or [])
        fingerprints = {
            (_safe_str(i.get("recommendation"))[:80], _safe_str(i.get("source_audit_period")))
            for i in existing_items
        }
        added = 0
        for it in open_items:
            fp = (_safe_str(it.get("recommendation"))[:80], _safe_str(it.get("source_audit_period")))
            if fp in fingerprints:
                continue
            it["sr_no"] = len(existing_items) + 1
            existing_items.append(it)
            fingerprints.add(fp)
            added += 1
        await db.atr_packs.update_one(
            {"_id": existing["_id"]},
            {
                "$set": {
                    "items": existing_items,
                    "updated_at": now,
                    "updated_by": actor,
                    "version": int(existing.get("version") or 1) + 1,
                    "rolled_from_pack_id": source.get("id") or source.get("_id"),
                }
            },
        )
        pack = await get_pack(db, existing.get("id") or existing["_id"])
        return {"rolled": True, "merged": True, "added": added, "pack": pack}

    new_id = _new_id("ATR")
    for i, it in enumerate(open_items, start=1):
        it["sr_no"] = i
    doc = {
        "_id": new_id,
        "id": new_id,
        "entity": entity,
        "period": new_period,
        "title": f"Action taken report — {entity} — {new_period}",
        "source_filename": source.get("source_filename"),
        "summary_by_area": [],
        "items": open_items,
        "version": 1,
        "created_at": now,
        "created_by": actor,
        "updated_at": now,
        "updated_by": actor,
        "rolled_from_pack_id": source.get("id") or source.get("_id"),
        "seed_key": None,
    }
    await db.atr_packs.insert_one(doc)
    pack = await get_pack(db, new_id)
    return {"rolled": True, "merged": False, "added": len(open_items), "pack": pack}


async def build_atr_dashboard(db, *, pack_id: Optional[str] = None) -> Dict[str, Any]:
    """Aggregate open/closed/overdue/aging across packs (or one pack)."""
    query: Dict[str, Any] = {}
    if pack_id:
        query["$or"] = [{"id": pack_id}, {"_id": pack_id}]

    by_entity: Dict[str, Dict[str, int]] = {}
    by_area: Dict[str, Dict[str, int]] = {}
    entity_items: Dict[str, List[Dict[str, Any]]] = {}
    aging = {"no_date": 0, "not_due": 0, "due_today": 0, "1_30": 0, "31_60": 0, "61_90": 0, "90_plus": 0}
    totals = {"open": 0, "closed": 0, "overdue": 0, "total": 0}
    overdue_samples: List[Dict[str, Any]] = []

    cursor = db.atr_packs.find(query)
    packs_scanned = 0
    async for doc in cursor:
        packs_scanned += 1
        entity = _safe_str(doc.get("entity")) or "Unknown"
        by_entity.setdefault(entity, {"open": 0, "closed": 0, "overdue": 0, "total": 0})
        entity_items.setdefault(entity, [])
        for raw in doc.get("items") or []:
            it = enrich_item(raw)
            entity_items[entity].append(it)
            totals["total"] += 1
            by_entity[entity]["total"] += 1
            area = _safe_str(it.get("area")) or "Unspecified"
            by_area.setdefault(area, {"open": 0, "closed": 0, "overdue": 0, "total": 0})
            by_area[area]["total"] += 1
            if it.get("classification") == CLASS_CLOSED:
                totals["closed"] += 1
                by_entity[entity]["closed"] += 1
                by_area[area]["closed"] += 1
            else:
                totals["open"] += 1
                by_entity[entity]["open"] += 1
                by_area[area]["open"] += 1
                bucket = it.get("aging_bucket") or "no_date"
                aging[bucket] = aging.get(bucket, 0) + 1
                if it.get("overdue"):
                    totals["overdue"] += 1
                    by_entity[entity]["overdue"] += 1
                    by_area[area]["overdue"] += 1
                    if len(overdue_samples) < 25:
                        overdue_samples.append({
                            "pack_id": doc.get("id") or doc.get("_id"),
                            "item_id": it.get("id"),
                            "entity": entity,
                            "period": doc.get("period"),
                            "area": area,
                            "recommendation": (it.get("recommendation") or "")[:160],
                            "target_date": it.get("parsed_target_date") or it.get("target_date"),
                            "days_overdue": it.get("days_overdue"),
                            "person_responsible": it.get("person_responsible"),
                        })

    entity_scores: List[Dict[str, Any]] = []
    for entity, stats in by_entity.items():
        items = entity_items.get(entity) or []
        # Process from ATR risk ratings; action from closure
        obs_proxy = [{"risk_rating": it.get("risk_rating")} for it in items]
        score = compute_audit_score(observations=obs_proxy, atr_items=items)
        breakdown = score.get("breakdown") or {}
        proc_bd = breakdown.get("process") or {}
        entity_scores.append({
            "entity": entity,
            "process": score.get("process"),
            "action": score.get("action"),
            "total": score.get("total"),
            "tier": score.get("tier"),
            "open": stats.get("open", 0),
            "closed": stats.get("closed", 0),
            "overdue": stats.get("overdue", 0),
            "total_items": stats.get("total", 0),
            "observation_proxy_counts": proc_bd.get("counts_by_rating") or {},
        })
    entity_scores.sort(key=lambda x: -(x.get("open") or 0))

    return {
        "packs_scanned": packs_scanned,
        "totals": totals,
        "by_entity": [
            {"entity": k, **v} for k, v in sorted(by_entity.items(), key=lambda x: -x[1]["open"])
        ],
        "entity_scores": entity_scores,
        "by_area": [
            {"area": k, **v} for k, v in sorted(by_area.items(), key=lambda x: -x[1]["open"])
        ],
        "aging": aging,
        "overdue_samples": overdue_samples,
        "generated_at": _now_iso(),
    }


async def compute_pack_score(db, *, pack_id: str) -> Dict[str, Any]:
    """Compute audit score for a single ATR pack (on-read, optional cache write)."""
    doc = await db.atr_packs.find_one({"$or": [{"id": pack_id}, {"_id": pack_id}]})
    if not doc:
        raise ValueError("ATR pack not found")
    items = [enrich_item(raw) for raw in (doc.get("items") or [])]
    obs_proxy = [{"risk_rating": it.get("risk_rating")} for it in items]
    score = compute_audit_score(observations=obs_proxy, atr_items=items)
    payload = {
        "pack_id": doc.get("id") or doc.get("_id"),
        "entity": doc.get("entity"),
        "period": doc.get("period"),
        **{k: score.get(k) for k in ("process", "action", "total", "tier")},
        "breakdown": score.get("breakdown"),
        "computed_at": score.get("computed_at"),
    }
    await db.atr_packs.update_one(
        {"_id": doc["_id"]},
        {"$set": {"computed_score": payload, "updated_at": _now_iso()}},
    )
    return payload


async def send_scheduled_atr_reminders(
    db,
    store: Dict[str, Any],
    *,
    source: str = "schedule",
    actor: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Email owners for overdue / near-due open ATR observations."""
    today = datetime.now(timezone.utc).date()
    lead = atr_reminder_lead_days()
    bucket = today.isoformat()
    actor_email = _safe_str((actor or {}).get("email") or "scheduler")
    email_flag = feature_enabled("integrations.email_send")
    smtp_ok = smtp_configured()
    sent: List[Dict[str, Any]] = []
    skipped = 0
    scanned = 0

    cursor = db.atr_packs.find({})
    async for pack in cursor:
        for raw in pack.get("items") or []:
            scanned += 1
            it = enrich_item(raw)
            if it.get("classification") == CLASS_CLOSED:
                continue
            td = parse_atr_date(it.get("revised_target_date") or it.get("target_date"))
            if not td:
                continue
            days_until = (td - today).days
            if days_until > lead:
                continue
            to_email = _safe_str(it.get("owner_email")).lower()
            if not to_email or "@" not in to_email:
                skipped += 1
                continue
            item_id = it.get("id")
            existing = await db.atr_reminders.find_one({
                "item_id": item_id,
                "date_bucket": bucket,
            })
            if existing:
                skipped += 1
                continue

            overdue = days_until < 0
            title = (it.get("recommendation") or it.get("observation") or item_id)[:80]
            subject = f"ATR reminder: observation {'OVERDUE' if overdue else 'due soon'} — {title}"
            body = (
                f"Entity: {pack.get('entity')}\n"
                f"Period: {pack.get('period')}\n"
                f"Area: {it.get('area')}\n"
                f"Target date: {td.isoformat()} ({'OVERDUE' if overdue else 'due soon'})\n"
                f"Person responsible: {it.get('person_responsible')}\n\n"
                f"Recommendation:\n{it.get('recommendation') or '—'}\n\n"
                f"Please update status / revised target date in the ATR tracker.\n"
            )
            delivery: Dict[str, Any] = {"email": to_email, "subject": subject}
            if not email_flag:
                delivery["status"] = "queued_email"
                delivery["detail"] = "integrations.email_send=false"
            elif not smtp_ok:
                delivery["status"] = "queued_email"
                delivery["detail"] = "SMTP_HOST not set"
            else:
                ok, detail = send_email(to_email, subject, body)
                delivery["status"] = "delivered" if ok else "queued_email"
                delivery["detail"] = detail

            log_doc = {
                "_id": f"ATRREM-{uuid.uuid4().hex[:12].upper()}",
                "pack_id": pack.get("id") or pack.get("_id"),
                "item_id": item_id,
                "date_bucket": bucket,
                "owner_email": to_email,
                "overdue": overdue,
                "days_until": days_until,
                "deliveries": [delivery],
                "source": source,
                "created_at": _now_iso(),
                "created_by": actor_email,
                "title": title,
            }
            log_doc["id"] = log_doc["_id"]
            await db.atr_reminders.insert_one(log_doc)
            sent.append(log_doc)

    if sent:
        store.setdefault("notifications", [])
        store["notifications"].insert(0, {
            "id": f"NOT-{uuid.uuid4().hex[:8].upper()}",
            "type": "ATR Overdue Reminder",
            "severity": "High",
            "title": f"{len(sent)} ATR observation reminder(s)",
            "recipients": ["Internal Audit"],
            "created_at": _now_iso(),
            "read": False,
            "body": f"source={source} · scanned={scanned} · sent={len(sent)} · skipped={skipped}",
        })

    return {
        "status": "ok" if sent else "noop",
        "source": source,
        "scanned": scanned,
        "sent_count": len(sent),
        "skipped": skipped,
        "reminders": [{"id": r["id"], "item_id": r["item_id"], "owner_email": r["owner_email"]} for r in sent],
        "message": f"ATR reminders: {len(sent)} sent, {skipped} skipped, {scanned} scanned",
    }


async def list_atr_reminders(db, *, limit: int = 50) -> List[Dict[str, Any]]:
    cursor = db.atr_reminders.find({}).sort("created_at", -1).limit(limit)
    out = []
    async for doc in cursor:
        doc.pop("_id", None)
        out.append(doc)
    return out
