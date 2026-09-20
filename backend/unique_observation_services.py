"""Unique Observation consolidated registry (Sample-7 style).

Group IA tags thematic Unique themes across entities/units/areas for
business-wise analytics and presentation generation.
"""
from __future__ import annotations

import io
import logging
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from openpyxl import Workbook, load_workbook

from entity_unit_config import infer_unit_from_config

logger = logging.getLogger(__name__)

SAMPLE_UNIQUE_FILENAME = "Sample 7 - Unique Observation Consolidated List.xlsx"
SEED_KEY = "seed:unique_obs_sample7"

VALID_STATUSES = ("draft", "validated", "locked")
VALID_VALIDATION = ("proposed", "confirmed", "rejected")

RATING_ORDER = {"High": 4, "Medium": 3, "Low": 2, "Recommendatory": 1, "Informative": 0}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_str(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:10].upper()}"


def _resolve_sample_path() -> Optional[Path]:
    here = Path(__file__).resolve().parent
    candidates = [
        here.parent / "Audit Automation" / SAMPLE_UNIQUE_FILENAME,
        here / "data" / "samples" / SAMPLE_UNIQUE_FILENAME,
        Path("/app") / "data" / "samples" / SAMPLE_UNIQUE_FILENAME,
        Path("/app") / "Audit Automation" / SAMPLE_UNIQUE_FILENAME,
    ]
    for p in candidates:
        if p.is_file():
            return p
    return None


def infer_unit(entity: str, unit: str = "") -> str:
    return infer_unit_from_config(entity, unit)


def normalize_rating(raw: Any) -> str:
    text = _safe_str(raw)
    if not text:
        return ""
    low = text.lower()
    for label in ("High", "Medium", "Low", "Recommendatory", "Informative"):
        if label.lower() in low:
            return label
    return text


def _header_map(ws, header_row: int = 2) -> Dict[str, int]:
    mapping: Dict[str, int] = {}
    for col in range(1, (ws.max_column or 20) + 1):
        val = _safe_str(ws.cell(header_row, col).value).lower()
        if not val:
            continue
        mapping[val] = col
    return mapping


def _col(headers: Dict[str, int], *aliases: str) -> Optional[int]:
    for a in aliases:
        if a.lower() in headers:
            return headers[a.lower()]
    for key, col in headers.items():
        for a in aliases:
            if a.lower() in key:
                return col
    return None


def parse_unique_workbook(content: bytes, *, filename: str = "") -> Dict[str, Any]:
    """Parse Sample-7 Unique Observation Consolidated List."""
    wb = load_workbook(io.BytesIO(content), data_only=True)
    ws = wb.active
    headers = _header_map(ws, 2)
    if not headers:
        headers = _header_map(ws, 1)
        start_row = 2
    else:
        start_row = 3

    c_qtr = _col(headers, "qtr", "quarter")
    c_entity = _col(headers, "entity name", "entity")
    c_unit = _col(headers, "unit", "business")
    c_area = _col(headers, "area")
    c_title = _col(headers, "title")
    c_rating = _col(headers, "rating", "risk rating", "risk")
    c_unique = _col(headers, "unique", "unique theme", "theme")
    c_obs = _col(headers, "observation")

    if not c_entity or not c_unique:
        raise ValueError("Workbook must include Entity Name and Unique columns")

    items: List[Dict[str, Any]] = []
    qtrs: List[str] = []
    empty_streak = 0
    for row in range(start_row, min((ws.max_row or start_row) + 1, start_row + 5000)):
        entity = _safe_str(ws.cell(row, c_entity).value) if c_entity else ""
        theme = _safe_str(ws.cell(row, c_unique).value) if c_unique else ""
        title = _safe_str(ws.cell(row, c_title).value) if c_title else ""
        obs = _safe_str(ws.cell(row, c_obs).value) if c_obs else ""
        if not entity and not theme and not title and not obs:
            empty_streak += 1
            if empty_streak >= 20:
                break
            continue
        empty_streak = 0
        if not entity and not theme:
            continue
        qtr = _safe_str(ws.cell(row, c_qtr).value) if c_qtr else ""
        if qtr:
            qtrs.append(qtr)
        unit = infer_unit(entity, _safe_str(ws.cell(row, c_unit).value) if c_unit else "")
        items.append({
            "id": _new_id("UO"),
            "sr_no": len(items) + 1,
            "qtr": qtr or "Q4",
            "entity": entity,
            "unit": unit,
            "area": _safe_str(ws.cell(row, c_area).value) if c_area else "",
            "title": title or obs[:120],
            "rating": normalize_rating(ws.cell(row, c_rating).value) if c_rating else "",
            "unique_theme": theme,
            "observation_text": obs or title,
            "implication": "",
            "root_cause_theme": "",
            "corrective_action": "",
            "current_status": "",
            "target_closure_date": "",
            "owner": "",
            "source_report_id": None,
            "source_observation_id": None,
            "validation_status": "proposed",
            "mgmt_focus": False,
            "linked_dataset_refs": [],
        })

    period = qtrs[0] if qtrs else "Q4"
    # collapse period label
    period_label = f"{period} Consolidated Unique Observations"
    return {
        "title": period_label,
        "period": period,
        "qtr": period,
        "fy": "",
        "sheet_name": ws.title,
        "source_filename": filename,
        "items": items,
    }


def build_unique_template_xlsx(items: Optional[List[Dict[str, Any]]] = None) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Main"
    headers = ["Qtr", "Entity Name", "Unit", "Area", "Title", "Rating", "Unique", "Observation"]
    for i, h in enumerate(headers, start=1):
        ws.cell(2, i, h)
    rows = items or []
    for idx, it in enumerate(rows):
        r = idx + 3
        ws.cell(r, 1, it.get("qtr") or "")
        ws.cell(r, 2, it.get("entity") or "")
        ws.cell(r, 3, it.get("unit") or "")
        ws.cell(r, 4, it.get("area") or "")
        ws.cell(r, 5, it.get("title") or "")
        ws.cell(r, 6, it.get("rating") or "")
        ws.cell(r, 7, it.get("unique_theme") or "")
        ws.cell(r, 8, it.get("observation_text") or "")
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _public_pack(doc: Dict[str, Any], *, include_items: bool = True) -> Dict[str, Any]:
    items = list(doc.get("items") or [])
    themes = { _safe_str(i.get("unique_theme")) for i in items if _safe_str(i.get("unique_theme")) }
    out = {
        "id": doc.get("id") or doc.get("_id"),
        "title": doc.get("title"),
        "period": doc.get("period"),
        "qtr": doc.get("qtr") or doc.get("period"),
        "fy": doc.get("fy") or "",
        "status": doc.get("status") or "draft",
        "source_filename": doc.get("source_filename"),
        "item_count": len(items),
        "theme_count": len(themes),
        "version": doc.get("version") or 1,
        "seed_key": doc.get("seed_key"),
        "created_at": doc.get("created_at"),
        "updated_at": doc.get("updated_at"),
        "updated_by": doc.get("updated_by"),
    }
    if include_items:
        out["items"] = items
    return out


async def list_packs(db, *, limit: int = 50) -> List[Dict[str, Any]]:
    cursor = db.unique_observation_packs.find({}).sort("updated_at", -1).limit(limit)
    out = []
    async for doc in cursor:
        out.append(_public_pack(doc, include_items=False))
    return out


async def get_pack(db, pack_id: str) -> Optional[Dict[str, Any]]:
    doc = await db.unique_observation_packs.find_one({"_id": pack_id})
    if not doc:
        doc = await db.unique_observation_packs.find_one({"id": pack_id})
    if not doc:
        return None
    return _public_pack(doc)


async def import_unique_bytes(
    db,
    *,
    content: bytes,
    filename: str,
    user: Dict[str, Any],
    period_override: Optional[str] = None,
) -> Dict[str, Any]:
    parsed = parse_unique_workbook(content, filename=filename)
    actor = _safe_str(user.get("email") or user.get("name") or "unknown")
    now = _now_iso()
    period = period_override or parsed["period"] or "Q4"

    existing = await db.unique_observation_packs.find_one({"period": period})
    if existing:
        pack_id = existing.get("id") or existing["_id"]
        doc = {
            **existing,
            "title": parsed["title"],
            "qtr": parsed.get("qtr") or period,
            "source_filename": filename,
            "items": parsed["items"],
            "updated_at": now,
            "updated_by": actor,
            "version": int(existing.get("version") or 1) + 1,
            "status": existing.get("status") or "draft",
        }
        await db.unique_observation_packs.replace_one({"_id": existing["_id"]}, {**doc, "_id": existing["_id"]})
        return await get_pack(db, pack_id)

    pack_id = _new_id("UOP")
    doc = {
        "_id": pack_id,
        "id": pack_id,
        "title": parsed["title"],
        "period": period,
        "qtr": parsed.get("qtr") or period,
        "fy": parsed.get("fy") or "",
        "status": "draft",
        "source_filename": filename,
        "sheet_name": parsed.get("sheet_name"),
        "items": parsed["items"],
        "version": 1,
        "created_at": now,
        "created_by": actor,
        "updated_at": now,
        "updated_by": actor,
        "seed_key": None,
    }
    await db.unique_observation_packs.insert_one(doc)
    return await get_pack(db, pack_id)


async def ensure_sample_unique_pack(db, user: Dict[str, Any]) -> Dict[str, Any]:
    existing = await db.unique_observation_packs.find_one({"seed_key": SEED_KEY})
    if existing:
        return await get_pack(db, existing.get("id") or existing["_id"])
    path = _resolve_sample_path()
    if not path:
        raise FileNotFoundError(
            f"Sample Unique file not found ({SAMPLE_UNIQUE_FILENAME}). Place it under Audit Automation/."
        )
    content = path.read_bytes()
    result = await import_unique_bytes(db, content=content, filename=path.name, user=user)
    await db.unique_observation_packs.update_one(
        {"id": result["id"]},
        {"$set": {"seed_key": SEED_KEY, "is_seed": True, "period": result.get("period") or "Q4"}},
    )
    return await get_pack(db, result["id"])


async def update_unique_item(
    db,
    *,
    pack_id: str,
    item_id: str,
    patch: Dict[str, Any],
    user: Dict[str, Any],
) -> Dict[str, Any]:
    doc = await db.unique_observation_packs.find_one({"_id": pack_id})
    if not doc:
        doc = await db.unique_observation_packs.find_one({"id": pack_id})
    if not doc:
        raise ValueError("Unique observation pack not found")

    items = list(doc.get("items") or [])
    idx = next((i for i, it in enumerate(items) if it.get("id") == item_id), None)
    if idx is None:
        raise ValueError("Unique observation item not found")

    item = dict(items[idx])
    actor = _safe_str(user.get("email") or user.get("name") or "unknown")
    now = _now_iso()

    for key in (
        "qtr", "entity", "unit", "area", "title", "rating", "unique_theme",
        "observation_text", "implication", "root_cause_theme", "corrective_action",
        "current_status", "target_closure_date", "owner",
        "source_report_id", "source_observation_id",
    ):
        if key in patch:
            item[key] = _safe_str(patch.get(key)) if key not in ("source_report_id", "source_observation_id") else (
                _safe_str(patch.get(key)) or None
            )
    if "rating" in patch:
        item["rating"] = normalize_rating(patch.get("rating"))
    if "validation_status" in patch:
        vs = _safe_str(patch.get("validation_status")).lower()
        item["validation_status"] = vs if vs in VALID_VALIDATION else item.get("validation_status") or "proposed"
    if "mgmt_focus" in patch:
        item["mgmt_focus"] = bool(patch.get("mgmt_focus"))
    if "unit" in patch or "entity" in patch:
        item["unit"] = infer_unit(item.get("entity") or "", item.get("unit") or "")

    item["updated_at"] = now
    item["updated_by"] = actor
    items[idx] = item

    await db.unique_observation_packs.update_one(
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


async def validate_pack_items(
    db,
    *,
    pack_id: str,
    item_ids: Optional[List[str]],
    validation_status: str,
    user: Dict[str, Any],
) -> Dict[str, Any]:
    status = _safe_str(validation_status).lower()
    if status not in VALID_VALIDATION:
        raise ValueError("validation_status must be proposed|confirmed|rejected")
    doc = await db.unique_observation_packs.find_one({"$or": [{"id": pack_id}, {"_id": pack_id}]})
    if not doc:
        raise ValueError("Unique observation pack not found")
    ids = set(item_ids or [])
    items = list(doc.get("items") or [])
    actor = _safe_str(user.get("email") or user.get("name") or "unknown")
    now = _now_iso()
    changed = 0
    for it in items:
        if ids and it.get("id") not in ids:
            continue
        it["validation_status"] = status
        it["validated_at"] = now
        it["validated_by"] = actor
        changed += 1
    pack_status = doc.get("status") or "draft"
    if status == "confirmed" and changed and not ids:
        pack_status = "validated"
    await db.unique_observation_packs.update_one(
        {"_id": doc["_id"]},
        {"$set": {"items": items, "status": pack_status, "updated_at": now, "updated_by": actor}},
    )
    return {"updated": changed, "pack": await get_pack(db, pack_id)}


async def promote_from_aor(
    db,
    *,
    report_id: str,
    observation_ids: List[str],
    unique_theme: str,
    user: Dict[str, Any],
    pack_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Promote AOR observations into Unique pack with denormalized entity/unit."""
    theme = _safe_str(unique_theme)
    if not theme:
        raise ValueError("unique_theme is required")

    report = await db.audit_observation_reports.find_one({"_id": report_id})
    if not report:
        report = await db.audit_observation_reports.find_one({"id": report_id})
    if not report:
        raise ValueError("Report not found")

    if pack_id:
        pack = await db.unique_observation_packs.find_one({"$or": [{"id": pack_id}, {"_id": pack_id}]})
    else:
        pack = await db.unique_observation_packs.find_one({"seed_key": SEED_KEY})
        if not pack:
            packs = await list_packs(db, limit=1)
            if packs:
                pack = await db.unique_observation_packs.find_one({"id": packs[0]["id"]})
    if not pack:
        # create a new pack for report period
        actor = _safe_str(user.get("email") or user.get("name") or "unknown")
        now = _now_iso()
        period = _safe_str(report.get("period")) or "Ad-hoc"
        pack_id_new = _new_id("UOP")
        pack = {
            "_id": pack_id_new,
            "id": pack_id_new,
            "title": f"{period} Unique Observations",
            "period": period,
            "qtr": period,
            "fy": "",
            "status": "draft",
            "items": [],
            "version": 1,
            "created_at": now,
            "created_by": actor,
            "updated_at": now,
            "updated_by": actor,
        }
        await db.unique_observation_packs.insert_one(pack)

    entity = _safe_str(report.get("entity"))
    unit = infer_unit(entity)
    period = _safe_str(report.get("period")) or pack.get("period") or ""
    id_set = set(observation_ids or [])
    obs_list = [o for o in (report.get("observations") or []) if o.get("id") in id_set]
    if not obs_list:
        raise ValueError("No matching observations to promote")

    actor = _safe_str(user.get("email") or user.get("name") or "unknown")
    now = _now_iso()
    items = list(pack.get("items") or [])
    added = []
    for obs in obs_list:
        item = {
            "id": _new_id("UO"),
            "sr_no": len(items) + 1,
            "qtr": period,
            "entity": entity,
            "unit": unit,
            "area": _safe_str(obs.get("area")),
            "title": _safe_str(obs.get("title")) or _safe_str(obs.get("observation"))[:120],
            "rating": normalize_rating(obs.get("risk_rating")),
            "unique_theme": theme,
            "observation_text": _safe_str(obs.get("observation")) or _safe_str(obs.get("title")),
            "implication": _safe_str(obs.get("implication_risk")),
            "root_cause_theme": _safe_str(obs.get("root_cause"))[:200],
            "corrective_action": _safe_str((obs.get("management_response") or {}).get("raw") or obs.get("recommendation")),
            "current_status": _safe_str(obs.get("action_plan_status") or obs.get("workflow_status")),
            "target_closure_date": _safe_str((obs.get("management_response") or {}).get("target_date")),
            "owner": _safe_str((obs.get("management_response") or {}).get("person_responsible")),
            "source_report_id": report.get("id") or report.get("_id"),
            "source_observation_id": obs.get("id"),
            "validation_status": "proposed",
            "mgmt_focus": False,
            "linked_dataset_refs": [],
        }
        items.append(item)
        added.append(item["id"])
        # tag AOR observation
        obs["unique_theme"] = theme
        obs["is_unique_candidate"] = True
        obs["unique_pack_item_id"] = item["id"]

    for i, it in enumerate(items, start=1):
        it["sr_no"] = i

    await db.unique_observation_packs.update_one(
        {"_id": pack["_id"]},
        {"$set": {"items": items, "updated_at": now, "updated_by": actor, "version": int(pack.get("version") or 1) + 1}},
    )
    await db.audit_observation_reports.update_one(
        {"_id": report["_id"]},
        {"$set": {"observations": report.get("observations"), "updated_at": now}},
    )
    return {
        "added": len(added),
        "item_ids": added,
        "pack": await get_pack(db, pack.get("id") or pack["_id"]),
    }


def _max_rating(ratings: List[str]) -> str:
    best = ""
    best_score = -1
    for r in ratings:
        score = RATING_ORDER.get(normalize_rating(r), -1)
        if score > best_score:
            best_score = score
            best = normalize_rating(r)
    return best


def _filter_items(
    items: List[Dict[str, Any]],
    *,
    unit: Optional[str] = None,
    entity: Optional[str] = None,
    area: Optional[str] = None,
    rating: Optional[str] = None,
    theme: Optional[str] = None,
) -> List[Dict[str, Any]]:
    out = items
    if unit:
        ul = unit.lower()
        out = [i for i in out if ul in _safe_str(i.get("unit")).lower()]
    if entity:
        el = entity.lower()
        out = [i for i in out if el in _safe_str(i.get("entity")).lower()]
    if area:
        al = area.lower()
        out = [i for i in out if al in _safe_str(i.get("area")).lower()]
    if rating:
        rl = normalize_rating(rating).lower()
        out = [i for i in out if normalize_rating(i.get("rating")).lower() == rl]
    if theme:
        tl = theme.lower()
        out = [i for i in out if tl in _safe_str(i.get("unique_theme")).lower()]
    return out


async def build_unique_dashboard(
    db,
    *,
    pack_id: Optional[str] = None,
    period: Optional[str] = None,
    unit: Optional[str] = None,
    entity: Optional[str] = None,
) -> Dict[str, Any]:
    query: Dict[str, Any] = {}
    if pack_id:
        query["$or"] = [{"id": pack_id}, {"_id": pack_id}]
    elif period:
        query["period"] = period

    packs: List[Dict[str, Any]] = []
    cursor = db.unique_observation_packs.find(query).sort("updated_at", -1)
    async for doc in cursor:
        packs.append(doc)

    all_items: List[Dict[str, Any]] = []
    for p in packs:
        all_items.extend(list(p.get("items") or []))
    items = _filter_items(all_items, unit=unit, entity=entity)

    by_unit: Dict[str, Dict[str, int]] = defaultdict(lambda: {"total": 0, "High": 0, "Medium": 0, "Low": 0, "Other": 0})
    by_entity: Dict[str, Dict[str, int]] = defaultdict(lambda: {"total": 0, "High": 0, "Medium": 0, "Low": 0, "Other": 0})
    by_area: Dict[str, int] = defaultdict(int)
    by_rating: Dict[str, int] = defaultdict(int)
    theme_map: Dict[str, Dict[str, Any]] = {}

    for it in items:
        u = _safe_str(it.get("unit")) or "Unspecified"
        e = _safe_str(it.get("entity")) or "Unknown"
        a = _safe_str(it.get("area")) or "Unspecified"
        r = normalize_rating(it.get("rating")) or "Other"
        theme = _safe_str(it.get("unique_theme")) or "(untagged)"

        by_unit[u]["total"] += 1
        by_entity[e]["total"] += 1
        if r in ("High", "Medium", "Low"):
            by_unit[u][r] += 1
            by_entity[e][r] += 1
        else:
            by_unit[u]["Other"] += 1
            by_entity[e]["Other"] += 1
        by_area[a] += 1
        by_rating[r] += 1

        tm = theme_map.setdefault(theme, {
            "theme": theme,
            "observation_count": 0,
            "entities": set(),
            "units": set(),
            "ratings": [],
            "areas": set(),
        })
        tm["observation_count"] += 1
        tm["entities"].add(e)
        tm["units"].add(u)
        tm["ratings"].append(r)
        tm["areas"].add(a)

    by_theme = []
    for theme, tm in theme_map.items():
        by_theme.append({
            "theme": theme,
            "observation_count": tm["observation_count"],
            "entity_count": len(tm["entities"]),
            "entities": sorted(tm["entities"]),
            "units": sorted(tm["units"]),
            "max_rating": _max_rating(tm["ratings"]),
            "areas": sorted(tm["areas"]),
        })
    by_theme.sort(key=lambda x: (-x["entity_count"], -x["observation_count"], x["theme"]))

    cross_entity = [t for t in by_theme if t["entity_count"] >= 2]

    # Recurring themes across packs (same theme in ≥2 packs)
    theme_periods: Dict[str, set] = defaultdict(set)
    for p in packs:
        per = _safe_str(p.get("period") or p.get("qtr")) or p.get("id")
        for it in p.get("items") or []:
            th = _safe_str(it.get("unique_theme"))
            if th:
                theme_periods[th].add(per)
    recurring = [
        {"theme": th, "periods": sorted(pers), "period_count": len(pers)}
        for th, pers in theme_periods.items()
        if len(pers) >= 2
    ]
    recurring.sort(key=lambda x: -x["period_count"])

    # Heatmap: area × rating
    areas = sorted(by_area.keys(), key=lambda a: -by_area[a])
    rating_bands = ["High", "Medium", "Low", "Recommendatory", "Informative"]
    heat_counts: Dict[Tuple[str, str], int] = defaultdict(int)
    for it in items:
        a = _safe_str(it.get("area")) or "Unspecified"
        r = normalize_rating(it.get("rating")) or "Other"
        heat_counts[(a, r)] += 1
    heatmap_series = []
    for a in areas[:20]:
        row = {"key": a, "entity": a}
        for b in rating_bands:
            row[b] = heat_counts.get((a, b), 0)
        row["total"] = by_area[a]
        heatmap_series.append(row)

    # Unit × rating heatmap alternative
    unit_heat = []
    for u, stats in sorted(by_unit.items(), key=lambda x: -x[1]["total"]):
        unit_heat.append({
            "key": u,
            "entity": u,
            "High": stats["High"],
            "Medium": stats["Medium"],
            "Low": stats["Low"],
            "Other": stats["Other"],
            "total": stats["total"],
        })

    return {
        "packs_scanned": len(packs),
        "totals": {
            "observations": len(items),
            "themes": len(by_theme),
            "cross_entity_themes": len(cross_entity),
            "entities": len(by_entity),
            "units": len(by_unit),
        },
        "by_unit": [{"unit": k, **v} for k, v in sorted(by_unit.items(), key=lambda x: -x[1]["total"])],
        "by_entity": [{"entity": k, **v} for k, v in sorted(by_entity.items(), key=lambda x: -x[1]["total"])],
        "by_area": [{"area": k, "total": v} for k, v in sorted(by_area.items(), key=lambda x: -x[1])],
        "by_rating": [{"rating": k, "total": v} for k, v in sorted(by_rating.items(), key=lambda x: -x[1])],
        "by_theme": by_theme,
        "cross_entity_themes": cross_entity,
        "recurring_themes": recurring,
        "heatmap_matrix": {"bands": rating_bands, "series": heatmap_series},
        "unit_heatmap": {"bands": ["High", "Medium", "Low", "Other"], "series": unit_heat},
        "generated_at": _now_iso(),
    }


async def drill_unique_items(
    db,
    *,
    pack_id: Optional[str] = None,
    theme: Optional[str] = None,
    unit: Optional[str] = None,
    entity: Optional[str] = None,
    area: Optional[str] = None,
    rating: Optional[str] = None,
    limit: int = 200,
) -> Dict[str, Any]:
    query: Dict[str, Any] = {}
    if pack_id:
        query["$or"] = [{"id": pack_id}, {"_id": pack_id}]
    items: List[Dict[str, Any]] = []
    cursor = db.unique_observation_packs.find(query).sort("updated_at", -1)
    async for doc in cursor:
        for it in doc.get("items") or []:
            row = dict(it)
            row["pack_id"] = doc.get("id") or doc.get("_id")
            row["pack_period"] = doc.get("period")
            items.append(row)
    filtered = _filter_items(items, unit=unit, entity=entity, area=area, rating=rating, theme=theme)
    return {
        "count": len(filtered),
        "items": filtered[:limit],
        "filters": {
            "pack_id": pack_id,
            "theme": theme,
            "unit": unit,
            "entity": entity,
            "area": area,
            "rating": rating,
        },
    }


async def list_theme_catalog(db, *, pack_id: Optional[str] = None) -> List[str]:
    themes = set()
    query: Dict[str, Any] = {}
    if pack_id:
        query["$or"] = [{"id": pack_id}, {"_id": pack_id}]
    cursor = db.unique_observation_packs.find(query)
    async for doc in cursor:
        for it in doc.get("items") or []:
            t = _safe_str(it.get("unique_theme"))
            if t:
                themes.add(t)
    return sorted(themes)
