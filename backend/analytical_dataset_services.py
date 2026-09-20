"""Analytical dataset packs — Sample-8 Open Exposure and extensible BU uploads."""
from __future__ import annotations

import io
import logging
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from openpyxl import load_workbook

logger = logging.getLogger(__name__)

SAMPLE_OPEN_EXPOSURE_FILENAME = "Sample 8 - Open Exposure_Retail Q4.xlsx"
SEED_KEY_OPEN_EXPOSURE = "seed:open_exposure_sample8"

DATASET_TYPES = (
    "open_exposure",
    "outstanding_recoverables",
    "occupancy",
    "inventory",
    "vendor_procurement",
    "compliance_tracker",
    "custom",
)

# Column maps for typed Excel templates / generic ingest
DATASET_SCHEMAS: Dict[str, Dict[str, Any]] = {
    "open_exposure": {
        "label": "Open Exposure",
        "description": "Retail debtors / net exposure with Consider flags (Sample 8)",
        "headers": [
            "Entity Name", "Brand / Retailer", "Tcode", "Total", "Net O/s",
            "Provision", "Consider/No consider", "Group IA Remarks", "Reason",
        ],
        "linked_unique_theme": "Open Exposure",
    },
    "outstanding_recoverables": {
        "label": "Outstanding Recoverables",
        "description": "Recoverable balances by entity / party",
        "headers": [
            "Entity", "Party", "Area", "Amount", "Ageing bucket", "Status", "Owner", "Remarks",
        ],
        "linked_unique_theme": None,
    },
    "occupancy": {
        "label": "Leasing / Mall Occupancy",
        "description": "Occupancy and vacancy by mall / unit",
        "headers": [
            "Mall / Entity", "Unit", "GLA sqft", "Occupied sqft", "Occupancy %",
            "Vacant units", "As of date", "Remarks",
        ],
        "linked_unique_theme": None,
    },
    "inventory": {
        "label": "Inventory Reports",
        "description": "Inventory ageing / valuation by entity",
        "headers": [
            "Entity", "SKU / Item", "Category", "Qty", "Value", "Ageing", "Location", "Remarks",
        ],
        "linked_unique_theme": None,
    },
    "vendor_procurement": {
        "label": "Vendor and Procurement",
        "description": "Vendor advances, MSME, PO backlog",
        "headers": [
            "Entity", "Vendor", "PO no", "Amount", "Advance", "Due date", "Status", "Remarks",
        ],
        "linked_unique_theme": "Unadjusted vendor advances",
    },
    "compliance_tracker": {
        "label": "Compliance and Regulatory",
        "description": "Statutory / regulatory tracker",
        "headers": [
            "Entity", "Regulation", "Due date", "Status", "Owner", "Risk", "Remarks",
        ],
        "linked_unique_theme": None,
    },
    "custom": {
        "label": "Custom dataset",
        "description": "Free-form tabular upload",
        "headers": ["Column 1", "Column 2", "Column 3", "Column 4", "Column 5"],
        "linked_unique_theme": None,
    },
}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_str(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:10].upper()}"


def _to_float(value: Any) -> Optional[float]:
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = _safe_str(value).replace(",", "").replace("₹", "").replace("Rs.", "").replace("Rs", "")
    try:
        return float(text)
    except ValueError:
        return None


def _resolve_sample_path() -> Optional[Path]:
    here = Path(__file__).resolve().parent
    candidates = [
        here.parent / "Audit Automation" / SAMPLE_OPEN_EXPOSURE_FILENAME,
        here / "data" / "samples" / SAMPLE_OPEN_EXPOSURE_FILENAME,
        Path("/app") / "data" / "samples" / SAMPLE_OPEN_EXPOSURE_FILENAME,
        Path("/app") / "Audit Automation" / SAMPLE_OPEN_EXPOSURE_FILENAME,
    ]
    for p in candidates:
        if p.is_file():
            return p
    return None


def _header_map(ws, row: int = 1) -> Dict[str, int]:
    mapping: Dict[str, int] = {}
    for col in range(1, (ws.max_column or 30) + 1):
        val = _safe_str(ws.cell(row, col).value).lower()
        if val:
            mapping[val] = col
    return mapping


def _find_header_row(ws, must_have: List[str], scan: int = 15) -> int:
    for r in range(1, scan + 1):
        headers = _header_map(ws, r)
        joined = " ".join(headers.keys())
        if all(any(m in h for h in headers) or m in joined for m in must_have):
            return r
    return 1


def list_dataset_schemas() -> List[Dict[str, Any]]:
    out = []
    for key in DATASET_TYPES:
        schema = DATASET_SCHEMAS.get(key) or {}
        out.append({
            "dataset_type": key,
            "label": schema.get("label") or key,
            "description": schema.get("description") or "",
            "headers": schema.get("headers") or [],
            "linked_unique_theme": schema.get("linked_unique_theme"),
        })
    return out


def build_dataset_template_xlsx(dataset_type: str) -> bytes:
    from openpyxl import Workbook
    dtype = _safe_str(dataset_type).lower() or "custom"
    schema = DATASET_SCHEMAS.get(dtype) or DATASET_SCHEMAS["custom"]
    wb = Workbook()
    ws = wb.active
    ws.title = "Main"
    headers = schema.get("headers") or ["Column 1"]
    for i, h in enumerate(headers, start=1):
        ws.cell(1, i, h)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def parse_generic_dataset_workbook(
    content: bytes,
    *,
    filename: str = "",
    dataset_type: str = "custom",
) -> Dict[str, Any]:
    """Parse first sheet into row dicts using header row 1."""
    dtype = _safe_str(dataset_type).lower() or "custom"
    schema = DATASET_SCHEMAS.get(dtype) or DATASET_SCHEMAS["custom"]
    wb = load_workbook(io.BytesIO(content), data_only=True)
    ws = wb.active
    headers = [_safe_str(ws.cell(1, c).value) for c in range(1, (ws.max_column or 1) + 1)]
    headers = [h or f"Column {i+1}" for i, h in enumerate(headers)]
    rows: List[Dict[str, Any]] = []
    empty_streak = 0
    for r in range(2, min((ws.max_row or 2) + 1, 5002)):
        vals = [_safe_str(ws.cell(r, c).value) for c in range(1, len(headers) + 1)]
        if not any(vals):
            empty_streak += 1
            if empty_streak >= 20:
                break
            continue
        empty_streak = 0
        row = {headers[i]: vals[i] for i in range(len(headers))}
        rows.append(row)

    # Derive simple by_mall / entity aggregates when Amount / Net columns exist
    by_entity: Dict[str, float] = defaultdict(float)
    amount_keys = [h for h in headers if any(k in h.lower() for k in ("amount", "net", "value", "o/s", "os"))]
    entity_keys = [h for h in headers if any(k in h.lower() for k in ("entity", "mall", "unit"))]
    for row in rows:
        ent = _safe_str(row.get(entity_keys[0])) if entity_keys else "Unknown"
        amt = _to_float(row.get(amount_keys[0])) if amount_keys else None
        if amt is not None:
            by_entity[ent or "Unknown"] += amt

    return {
        "dataset_type": dtype,
        "title": f"{schema.get('label') or dtype} — {filename}",
        "unit": "",
        "period": "",
        "as_of_date": "",
        "source_filename": filename,
        "sheets_meta": {"names": wb.sheetnames, "headers": headers},
        "row_count": len(rows),
        "consider_count": len(rows),
        "main_rows": rows[:200],
        "consider_rows": rows[:500],
        "top_retailers": rows[:25],
        "by_mall": [
            {"entity": k, "net_os": round(v, 2)}
            for k, v in sorted(by_entity.items(), key=lambda x: -x[1])
        ],
        "filters_applied": {},
        "linked_unique_theme": schema.get("linked_unique_theme"),
        "generic_rows": True,
    }


def parse_open_exposure_workbook(
    content: bytes,
    *,
    filename: str = "",
) -> Dict[str, Any]:
    """Parse Sample-8 Open Exposure — Main summary + Consider party rows."""
    wb = load_workbook(io.BytesIO(content), data_only=True)
    sheet_names = wb.sheetnames

    main_rows: List[Dict[str, Any]] = []
    if "Main" in wb.sheetnames:
        ws = wb["Main"]
        # Main is a mall ageing summary — scan for entity-like first column
        for r in range(1, min(ws.max_row or 1, 40) + 1):
            name = _safe_str(ws.cell(r, 1).value)
            if not name or name.lower() in ("entity", "unit", "particulars", "mall"):
                continue
            # skip totals
            if "total" in name.lower() and r > 5:
                continue
            row_vals = [_to_float(ws.cell(r, c).value) for c in range(2, 12)]
            if not any(v is not None for v in row_vals):
                continue
            main_rows.append({
                "entity_or_mall": name,
                "ageing": row_vals,
                "raw": [_safe_str(ws.cell(r, c).value) for c in range(1, 12)],
            })

    consider_rows: List[Dict[str, Any]] = []
    party_total = 0
    consider_count = 0
    party_sheet = None
    for name in ("Party wise", "PPT", "MOA new", "Sheet3"):
        if name in wb.sheetnames:
            party_sheet = wb[name]
            break
    if party_sheet is None and len(wb.sheetnames) > 1:
        party_sheet = wb[wb.sheetnames[1]]

    if party_sheet is not None:
        hdr_row = _find_header_row(party_sheet, ["entity", "net"], scan=20)
        headers = _header_map(party_sheet, hdr_row)
        # resolve columns flexibly
        def col(*aliases: str) -> Optional[int]:
            for a in aliases:
                for k, c in headers.items():
                    if a in k:
                        return c
            return None

        c_entity = col("entity")
        c_brand = col("brand", "retailer", "tenant", "party")
        c_tcode = col("tcode")
        c_net = col("net o/s", "net os", "net o")
        c_consider = col("consider")
        c_remarks = col("group ia", "remarks")
        c_reason = col("reason")
        c_provision = col("provision")
        c_total = col("total")

        empty_streak = 0
        for r in range(hdr_row + 1, min((party_sheet.max_row or hdr_row) + 1, hdr_row + 8000)):
            entity = _safe_str(party_sheet.cell(r, c_entity).value) if c_entity else ""
            brand = _safe_str(party_sheet.cell(r, c_brand).value) if c_brand else ""
            if not entity and not brand:
                empty_streak += 1
                if empty_streak >= 30:
                    break
                continue
            empty_streak = 0
            party_total += 1
            consider_flag = _safe_str(party_sheet.cell(r, c_consider).value) if c_consider else ""
            is_consider = consider_flag.lower().startswith("consider") and "not" not in consider_flag.lower()
            if is_consider:
                consider_count += 1
                consider_rows.append({
                    "entity": entity,
                    "brand": brand,
                    "tcode": _safe_str(party_sheet.cell(r, c_tcode).value) if c_tcode else "",
                    "net_os": _to_float(party_sheet.cell(r, c_net).value) if c_net else None,
                    "total": _to_float(party_sheet.cell(r, c_total).value) if c_total else None,
                    "provision": _to_float(party_sheet.cell(r, c_provision).value) if c_provision else None,
                    "consider_flag": consider_flag,
                    "group_ia_remarks": _safe_str(party_sheet.cell(r, c_remarks).value) if c_remarks else "",
                    "reason": _safe_str(party_sheet.cell(r, c_reason).value) if c_reason else "",
                })

    # Top by net exposure
    consider_rows.sort(key=lambda x: -(x.get("net_os") or 0))
    top_n = consider_rows[:25]

    by_mall: Dict[str, float] = defaultdict(float)
    for row in consider_rows:
        by_mall[_safe_str(row.get("entity")) or "Unknown"] += float(row.get("net_os") or 0)

    return {
        "dataset_type": "open_exposure",
        "title": "Open Exposure — Retail",
        "unit": "Retail",
        "period": "Q4",
        "as_of_date": "",
        "source_filename": filename,
        "sheets_meta": {"names": sheet_names, "party_sheet": party_sheet.title if party_sheet else None},
        "row_count": party_total,
        "consider_count": consider_count,
        "main_rows": main_rows,
        "consider_rows": consider_rows[:500],  # cap for Mongo
        "top_retailers": top_n,
        "by_mall": [{"entity": k, "net_os": round(v, 2)} for k, v in sorted(by_mall.items(), key=lambda x: -x[1])],
        "filters_applied": {"consider_only": True},
        "linked_unique_theme": "Open Exposure",
    }


def _public_pack(doc: Dict[str, Any], *, include_rows: bool = True) -> Dict[str, Any]:
    out = {
        "id": doc.get("id") or doc.get("_id"),
        "dataset_type": doc.get("dataset_type"),
        "title": doc.get("title"),
        "unit": doc.get("unit"),
        "period": doc.get("period"),
        "as_of_date": doc.get("as_of_date"),
        "version": doc.get("version") or 1,
        "supersedes_pack_id": doc.get("supersedes_pack_id"),
        "source_filename": doc.get("source_filename"),
        "row_count": doc.get("row_count") or 0,
        "consider_count": doc.get("consider_count") or 0,
        "sheets_meta": doc.get("sheets_meta") or {},
        "filters_applied": doc.get("filters_applied") or {},
        "linked_unique_theme": doc.get("linked_unique_theme"),
        "generic_rows": bool(doc.get("generic_rows")),
        "by_mall": doc.get("by_mall") or [],
        "created_at": doc.get("created_at"),
        "updated_at": doc.get("updated_at"),
        "seed_key": doc.get("seed_key"),
    }
    if include_rows:
        out["main_rows"] = doc.get("main_rows") or []
        out["consider_rows"] = doc.get("consider_rows") or []
        out["top_retailers"] = doc.get("top_retailers") or []
    return out


async def list_dataset_packs(
    db,
    *,
    dataset_type: Optional[str] = None,
    limit: int = 50,
) -> List[Dict[str, Any]]:
    query: Dict[str, Any] = {}
    if dataset_type:
        query["dataset_type"] = dataset_type
    cursor = db.analytical_dataset_packs.find(query).sort("updated_at", -1).limit(limit)
    out = []
    async for doc in cursor:
        out.append(_public_pack(doc, include_rows=False))
    return out


async def get_dataset_pack(db, pack_id: str) -> Optional[Dict[str, Any]]:
    doc = await db.analytical_dataset_packs.find_one({"_id": pack_id})
    if not doc:
        doc = await db.analytical_dataset_packs.find_one({"id": pack_id})
    if not doc:
        return None
    return _public_pack(doc)


async def import_dataset_bytes(
    db,
    *,
    content: bytes,
    filename: str,
    user: Dict[str, Any],
    dataset_type: str = "open_exposure",
    period: Optional[str] = None,
    as_of_date: Optional[str] = None,
    supersede_latest: bool = True,
) -> Dict[str, Any]:
    dtype = _safe_str(dataset_type).lower() or "open_exposure"
    if dtype not in DATASET_TYPES:
        dtype = "custom"

    if dtype == "open_exposure":
        parsed = parse_open_exposure_workbook(content, filename=filename)
    else:
        parsed = parse_generic_dataset_workbook(
            content, filename=filename, dataset_type=dtype,
        )
    if period:
        parsed["period"] = period
    if as_of_date:
        parsed["as_of_date"] = as_of_date

    actor = _safe_str(user.get("email") or user.get("name") or "unknown")
    now = _now_iso()
    period_val = period or parsed.get("period") or ""
    as_of = as_of_date or parsed.get("as_of_date") or ""

    supersedes = None
    version = 1
    if supersede_latest:
        latest = await db.analytical_dataset_packs.find_one(
            {"dataset_type": dtype, "period": period_val or parsed.get("period")},
            sort=[("version", -1)],
        )
        if latest:
            supersedes = latest.get("id") or latest.get("_id")
            version = int(latest.get("version") or 1) + 1

    pack_id = _new_id("ADS")
    doc = {
        "_id": pack_id,
        "id": pack_id,
        "dataset_type": dtype,
        "title": parsed.get("title"),
        "unit": parsed.get("unit") or "",
        "period": period_val or parsed.get("period") or "",
        "as_of_date": as_of,
        "version": version,
        "supersedes_pack_id": supersedes,
        "source_filename": filename,
        "sheets_meta": parsed.get("sheets_meta") or {},
        "row_count": parsed.get("row_count") or 0,
        "consider_count": parsed.get("consider_count") or 0,
        "main_rows": parsed.get("main_rows") or [],
        "consider_rows": parsed.get("consider_rows") or [],
        "top_retailers": parsed.get("top_retailers") or [],
        "by_mall": parsed.get("by_mall") or [],
        "filters_applied": parsed.get("filters_applied") or {},
        "linked_unique_theme": parsed.get("linked_unique_theme"),
        "generic_rows": bool(parsed.get("generic_rows")),
        "created_at": now,
        "created_by": actor,
        "updated_at": now,
        "updated_by": actor,
        "seed_key": None,
    }
    await db.analytical_dataset_packs.insert_one(doc)

    # Link to Unique Open Exposure theme items if present
    if parsed.get("linked_unique_theme"):
        await _link_unique_theme(db, theme=parsed["linked_unique_theme"], pack_id=pack_id, dataset_type=dtype)

    return await get_dataset_pack(db, pack_id)


async def _link_unique_theme(db, *, theme: str, pack_id: str, dataset_type: str) -> None:
    cursor = db.unique_observation_packs.find({})
    async for pack in cursor:
        items = list(pack.get("items") or [])
        changed = False
        for it in items:
            if _safe_str(it.get("unique_theme")).lower() == theme.lower():
                refs = list(it.get("linked_dataset_refs") or [])
                refs = [r for r in refs if r.get("dataset_type") != dataset_type]
                refs.append({"dataset_type": dataset_type, "pack_id": pack_id})
                it["linked_dataset_refs"] = refs
                changed = True
        if changed:
            await db.unique_observation_packs.update_one(
                {"_id": pack["_id"]},
                {"$set": {"items": items, "updated_at": _now_iso()}},
            )


async def ensure_sample_open_exposure(db, user: Dict[str, Any]) -> Dict[str, Any]:
    existing = await db.analytical_dataset_packs.find_one({"seed_key": SEED_KEY_OPEN_EXPOSURE})
    if existing:
        return await get_dataset_pack(db, existing.get("id") or existing["_id"])
    path = _resolve_sample_path()
    if not path:
        raise FileNotFoundError(
            f"Sample Open Exposure file not found ({SAMPLE_OPEN_EXPOSURE_FILENAME})."
        )
    content = path.read_bytes()
    result = await import_dataset_bytes(
        db, content=content, filename=path.name, user=user, dataset_type="open_exposure",
        supersede_latest=False,
    )
    await db.analytical_dataset_packs.update_one(
        {"id": result["id"]},
        {"$set": {"seed_key": SEED_KEY_OPEN_EXPOSURE, "is_seed": True}},
    )
    return await get_dataset_pack(db, result["id"])


async def variance_open_exposure(db, *, pack_a_id: str, pack_b_id: str) -> Dict[str, Any]:
    a = await get_dataset_pack(db, pack_a_id)
    b = await get_dataset_pack(db, pack_b_id)
    if not a or not b:
        raise ValueError("One or both dataset packs not found")

    def mall_map(pack: Dict[str, Any]) -> Dict[str, float]:
        return {r["entity"]: float(r.get("net_os") or 0) for r in (pack.get("by_mall") or [])}

    ma, mb = mall_map(a), mall_map(b)
    keys = sorted(set(ma) | set(mb))
    rows = []
    for k in keys:
        va, vb = ma.get(k, 0.0), mb.get(k, 0.0)
        rows.append({
            "entity": k,
            "pack_a_net_os": round(va, 2),
            "pack_b_net_os": round(vb, 2),
            "variance": round(vb - va, 2),
        })
    rows.sort(key=lambda x: -abs(x["variance"]))
    return {
        "pack_a": {"id": a["id"], "period": a.get("period"), "as_of_date": a.get("as_of_date"), "version": a.get("version")},
        "pack_b": {"id": b["id"], "period": b.get("period"), "as_of_date": b.get("as_of_date"), "version": b.get("version")},
        "rows": rows,
        "generated_at": _now_iso(),
    }


async def build_dataset_dashboard(db, *, dataset_type: str = "open_exposure") -> Dict[str, Any]:
    packs = await list_dataset_packs(db, dataset_type=dataset_type, limit=20)
    latest = None
    if packs:
        latest = await get_dataset_pack(db, packs[0]["id"])
    return {
        "dataset_type": dataset_type,
        "pack_count": len(packs),
        "packs": packs,
        "latest": latest,
        "generated_at": _now_iso(),
    }
