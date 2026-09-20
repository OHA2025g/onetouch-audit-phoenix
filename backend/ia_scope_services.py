"""IA Scope workbook ingestion — Sample-2 style multi-sheet packs."""
from __future__ import annotations

import hashlib
import io
import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font

from evidence_vault import put_object
from email_services import email_config_status, send_email, smtp_configured
from phase2_services import feature_enabled

UPLOAD_ROOT = Path(__file__).parent / "uploads" / "ia_scope"
UPLOAD_ROOT.mkdir(parents=True, exist_ok=True)

DATA_REQ_TEMPLATE_PATH = Path(__file__).parent / "data" / "ia_data_requirement_template.json"

IA_SCOPE_SESSIONS: Dict[str, Dict[str, Any]] = {}

DATA_REQ_STATUSES = [
    {"id": "", "label": "—"},
    {"id": "Pending", "label": "Pending"},
    {"id": "Received", "label": "Received"},
    {"id": "Partially Received", "label": "Partially Received"},
    {"id": "Not Applicable", "label": "Not Applicable"},
]

# Canonical sheet ids → accepted Excel sheet name aliases (normalized)
SHEET_ALIASES: Dict[str, List[str]] = {
    "entities": ["list of entities", "entities", "entity list", "unit/spv"],
    "tbd": ["tbd with vp", "tbd", "open items", "notes"],
    "audit_scope": ["audit scope", "scope and frequency", "annual internal audit scope"],
    "revenue": ["revenue", "revenue and receivables", "revenue & receivables"],
    "other_operating_income": [
        "other operating income",
        "other income",
        "ooi",
    ],
    "expenses": [
        "expenses",
        "expenses, vendor management and bank payments",
        "expense",
        "vendor management",
    ],
    "cash_bank": ["cash & bank", "cash and bank", "cash bank"],
    "statutory": ["statutory compliances", "statutory", "statutory compliance"],
    "book_closure": ["book closure", "book closure process", "book closing"],
    "fixed_assets": [
        "fixed assets & cwip",
        "fixed assets and cwip",
        "fixed assets",
        "cwip",
    ],
}

REQUIRED_SHEETS = ("entities", "audit_scope")
PROCESS_AREA_IDS = (
    "revenue",
    "other_operating_income",
    "expenses",
    "cash_bank",
    "statutory",
    "book_closure",
    "fixed_assets",
)

ENTITY_FIELDS = [
    {"field": "sr_no", "aliases": ["sr. no", "sr no", "sr.no", "s.no", "sno"]},
    {"field": "unit_spv_name", "aliases": ["unit/spv name", "unit name", "spv name", "entity", "unit"]},
    {"field": "auditor_name", "aliases": ["auditor name", "auditor", "external auditor"]},
]

AUDIT_SCOPE_FIELDS = [
    {"field": "sr_no", "aliases": ["sr. no", "sr no", "sr.no"]},
    {"field": "scope", "aliases": ["scope", "area"]},
    {"field": "q1", "aliases": ["q1"]},
    {"field": "q2", "aliases": ["q2"]},
    {"field": "q3", "aliases": ["q3"]},
    {"field": "q4", "aliases": ["q4"]},
    {"field": "remarks", "aliases": ["remarks", "coverage", "period of coverage", "notes"]},
]

CHECKPOINT_FIELDS = [
    {"field": "process_sr", "aliases": ["sr.no", "sr no", "process sr"]},
    {"field": "sub_process", "aliases": ["sub process", "sub-process", "subprocess"]},
    {"field": "checkpoint_sr", "aliases": ["sr.no", "checkpoint sr"]},
    {"field": "checkpoint", "aliases": ["checkpoints", "checkpoint"]},
    {"field": "q1", "aliases": ["q1"]},
    {"field": "q2", "aliases": ["q2"]},
    {"field": "q3", "aliases": ["q3"]},
    {"field": "q4", "aliases": ["q4"]},
]

CHECKPOINT_NO_Q_FIELDS = [
    {"field": "process_sr", "aliases": ["sr.no", "sr no", "sr.no"]},
    {"field": "sub_process", "aliases": ["sub process", "sub-process", "subprocess", "sub-proces"]},
    {"field": "checkpoint_sr", "aliases": ["sr.no", "checkpoint sr"]},
    {"field": "checkpoint", "aliases": ["checkpoints", "checkpoint"]},
]

PROCESS_AREAS_WITH_QUARTERS = {"revenue", "other_operating_income", "expenses"}

# Catalogs for Audit Scope planning UI
SCOPE_CATEGORIES = [
    {"id": "core", "label": "Core / Recurring"},
    {"id": "thematic", "label": "Thematic"},
    {"id": "special", "label": "Special / Ad-hoc"},
    {"id": "compliance", "label": "Compliance"},
    {"id": "follow_up", "label": "Follow-up / ATR"},
]

SCOPE_OPTIONS = [
    {"id": "", "label": "—"},
    {"id": "P", "label": "P — Planned"},
    {"id": "A", "label": "A — Applicable"},
    {"id": "NA", "label": "NA — Not applicable"},
    {"id": "R", "label": "R — Review only"},
]

FUNCTIONAL_AREAS = [
    {"id": "revenue", "label": "Revenue & Receivables"},
    {"id": "other_operating_income", "label": "Other Operating Income"},
    {"id": "expenses", "label": "Expenses / Vendor / Payables"},
    {"id": "cash_bank", "label": "Cash & Bank"},
    {"id": "statutory", "label": "Statutory Compliances"},
    {"id": "book_closure", "label": "Book Closure"},
    {"id": "fixed_assets", "label": "Fixed Assets & CWIP"},
    {"id": "cross_cutting", "label": "Cross-cutting / HO"},
]

_SCOPE_TO_FUNCTIONAL = [
    (r"revenue|receivable|billing|provision|unbill", "revenue"),
    (r"other operating|parking|signage|gift voucher|event", "other_operating_income"),
    (r"expense|vendor|payable|budget", "expenses"),
    (r"cash|bank", "cash_bank"),
    (r"statutory|tds|gst|msme|pf", "statutory"),
    (r"book closure|book closing|ind as", "book_closure"),
    (r"fixed asset|cwip|capex", "fixed_assets"),
]


def infer_functional_area(scope_text: str) -> str:
    n = _norm(scope_text)
    for pattern, area_id in _SCOPE_TO_FUNCTIONAL:
        if re.search(pattern, n):
            return area_id
    return "cross_cutting"


def infer_category(scope_text: str, q1: str, q2: str, q3: str, q4: str) -> str:
    n = _norm(scope_text)
    flags = [str(q or "").strip().upper() for q in (q1, q2, q3, q4)]
    planned = sum(1 for f in flags if f in ("P", "A"))
    if "special" in n or "ad-hoc" in n or "ad hoc" in n:
        return "special"
    if "statutory" in n or "compliance" in n:
        return "compliance"
    if "follow" in n or "atr" in n:
        return "follow_up"
    if planned >= 3:
        return "core"
    if planned == 1 or planned == 2:
        return "thematic"
    return "core"


def empty_bu_allocation() -> Dict[str, List[str]]:
    return {"q1": [], "q2": [], "q3": [], "q4": []}


def normalize_scope_option(value: Any) -> str:
    raw = _safe_str(value)
    if not raw:
        return ""
    upper = raw.upper().replace(".", "").replace("/", "")
    if upper == "P":
        return "P"
    if upper == "A":
        return "A"
    if upper in ("NA", "N A"):
        return "NA"
    if upper == "R":
        return "R"
    return raw


def enrich_audit_scope_row(row: Dict[str, Any]) -> Dict[str, Any]:
    """Ensure category, functional_area, options, assignment, and bu_allocation exist."""
    out = dict(row or {})
    out["q1"] = normalize_scope_option(out.get("q1"))
    out["q2"] = normalize_scope_option(out.get("q2"))
    out["q3"] = normalize_scope_option(out.get("q3"))
    out["q4"] = normalize_scope_option(out.get("q4"))
    scope = _safe_str(out.get("scope"))
    if not out.get("functional_area"):
        out["functional_area"] = infer_functional_area(scope)
    if not out.get("category"):
        out["category"] = infer_category(scope, out.get("q1"), out.get("q2"), out.get("q3"), out.get("q4"))
    out["team_lead_id"] = _safe_str(out.get("team_lead_id"))
    out["team_lead_name"] = _safe_str(out.get("team_lead_name"))
    emails = out.get("reminder_emails")
    if isinstance(emails, str):
        emails = [e.strip() for e in emails.replace(";", ",").split(",") if e.strip()]
    elif not isinstance(emails, list):
        emails = []
    out["reminder_emails"] = [_safe_str(e) for e in emails if _safe_str(e) and "@" in _safe_str(e)]
    alloc = out.get("bu_allocation")
    if not isinstance(alloc, dict):
        out["bu_allocation"] = empty_bu_allocation()
    else:
        cleaned = empty_bu_allocation()
        for q in ("q1", "q2", "q3", "q4"):
            vals = alloc.get(q) or []
            if isinstance(vals, list):
                cleaned[q] = [str(v) for v in vals if str(v).strip()]
            elif vals:
                cleaned[q] = [str(vals)]
        out["bu_allocation"] = cleaned
    return out


def enrich_pack_audit_scope(pack: Dict[str, Any]) -> Dict[str, Any]:
    if not isinstance(pack, dict):
        return pack
    rows = pack.get("audit_scope") or []
    pack["audit_scope"] = [enrich_audit_scope_row(r) for r in rows]
    return pack


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _norm(value: Any) -> str:
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value).strip().lower())


def _safe_str(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _safe_cell(value: Any) -> Any:
    if value is None:
        return ""
    if isinstance(value, (int, float, bool)):
        return value
    return str(value).strip()


def get_schema() -> Dict[str, Any]:
    return {
        "file_types": [
            {
                "id": "ia_scope",
                "label": "IA Scope workbook",
                "description": "Sample-2 style Retail Malls IA Scope (multi-sheet)",
                "accept": [".xlsx", ".xls"],
            }
        ],
        "required_sheets": list(REQUIRED_SHEETS),
        "sheets": [
            {
                "id": sid,
                "label": label,
                "aliases": SHEET_ALIASES[sid],
                "kind": kind,
            }
            for sid, label, kind in (
                ("entities", "List of Entities", "entities"),
                ("tbd", "TBD with VP", "notes"),
                ("audit_scope", "Audit Scope", "audit_scope"),
                ("revenue", "Revenue", "checkpoints_q"),
                ("other_operating_income", "Other Operating Income", "checkpoints_q"),
                ("expenses", "Expenses", "checkpoints_q"),
                ("cash_bank", "Cash & Bank", "checkpoints"),
                ("statutory", "Statutory Compliances", "checkpoints"),
                ("book_closure", "Book Closure", "checkpoints"),
                ("fixed_assets", "Fixed Assets & CWIP", "checkpoints"),
            )
        ],
        "entity_fields": ENTITY_FIELDS,
        "audit_scope_fields": AUDIT_SCOPE_FIELDS + [
            {"field": "category", "aliases": ["category", "scope category"]},
            {"field": "functional_area", "aliases": ["functional area", "area"]},
            {"field": "bu_allocation", "aliases": ["business unit allocation", "bu allocation"]},
        ],
        "checkpoint_fields": CHECKPOINT_FIELDS,
        "checkpoint_no_q_fields": CHECKPOINT_NO_Q_FIELDS,
        "scope_categories": SCOPE_CATEGORIES,
        "scope_options": SCOPE_OPTIONS,
        "functional_areas": FUNCTIONAL_AREAS,
        "data_requirement_statuses": DATA_REQ_STATUSES,
    }


def create_session() -> str:
    sid = f"IAS-{uuid.uuid4().hex[:8].upper()}"
    IA_SCOPE_SESSIONS[sid] = {
        "id": sid,
        "status": "created",
        "created_at": _now_iso(),
        "filename": None,
        "sha256": None,
        "size": None,
        "path": None,
        "excel_sheets": [],
        "sheet_map": {},
        "column_maps": {},
        "pack": None,
        "mapping": None,
        "fy": None,
        "period": None,
        "committed_at": None,
    }
    (UPLOAD_ROOT / sid).mkdir(parents=True, exist_ok=True)
    return sid


def get_session(session_id: str) -> Dict[str, Any]:
    session = IA_SCOPE_SESSIONS.get(session_id)
    if not session:
        raise ValueError("Session not found")
    return session


def infer_fy_period(filename: str) -> Tuple[Optional[str], Optional[str]]:
    name = filename or ""
    period = None
    m_q = re.search(r"\bQ([1-4])\b", name, re.I)
    if m_q:
        period = f"Q{m_q.group(1)}"
    fy = None
    m_fy = re.search(r"(20\d{2})\s*[-–/]\s*(\d{2})\b", name)
    if m_fy:
        fy = f"{m_fy.group(1)}-{m_fy.group(2)}"
    else:
        m_fy2 = re.search(r"FY\s*(20\d{2})\s*[-–/]?\s*(\d{2})?", name, re.I)
        if m_fy2:
            y1 = m_fy2.group(1)
            y2 = m_fy2.group(2) or str(int(y1[2:]) + 1).zfill(2)
            fy = f"{y1}-{y2}"
    return fy, period


def _match_sheet_id(sheet_name: str) -> Optional[str]:
    n = _norm(sheet_name)
    if not n or n.startswith("~$"):
        return None
    for sid, aliases in SHEET_ALIASES.items():
        for alias in aliases:
            if alias == n or alias in n or n in alias:
                return sid
    return None


def _find_header_row(rows: List[List[Any]], must_have: List[str], scan: int = 12) -> int:
    for idx in range(min(scan, len(rows))):
        norms = [_norm(c) for c in rows[idx]]
        hits = 0
        for needle in must_have:
            if any(needle in cell for cell in norms if cell):
                hits += 1
        if hits >= max(1, len(must_have) - 1):
            return idx
    return 0


def _map_columns(header_cells: List[Any], field_defs: List[Dict[str, Any]]) -> Dict[str, Optional[int]]:
    norms = [_norm(c) for c in header_cells]
    mapping: Dict[str, Optional[int]] = {}
    used: set = set()
    for fd in field_defs:
        found = None
        for alias in fd["aliases"]:
            for i, cell in enumerate(norms):
                if i in used or not cell:
                    continue
                if alias == cell or alias in cell:
                    found = i
                    used.add(i)
                    break
            if found is not None:
                break
        mapping[fd["field"]] = found
    return mapping


def _parse_entities(rows: List[List[Any]]) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    hdr = _find_header_row(rows, ["sr", "unit", "auditor"])
    col_map = _map_columns(rows[hdr] if hdr < len(rows) else [], ENTITY_FIELDS)
    # Fallback positional
    if col_map.get("unit_spv_name") is None and len(rows[hdr]) >= 2:
        col_map = {"sr_no": 0, "unit_spv_name": 1, "auditor_name": 2 if len(rows[hdr]) > 2 else None}
    records = []
    for row in rows[hdr + 1 :]:
        name_idx = col_map.get("unit_spv_name")
        if name_idx is None:
            continue
        name = _safe_str(row[name_idx] if name_idx < len(row) else None)
        if not name or _norm(name) in ("unit/spv name", "total"):
            continue
        sr_idx = col_map.get("sr_no")
        aud_idx = col_map.get("auditor_name")
        records.append({
            "sr_no": _safe_cell(row[sr_idx] if sr_idx is not None and sr_idx < len(row) else len(records) + 1),
            "unit_spv_name": name,
            "auditor_name": _safe_str(row[aud_idx] if aud_idx is not None and aud_idx < len(row) else None),
        })
    matched = [
        {
            "db_field": f["field"],
            "excel_column": (
                _safe_str(rows[hdr][col_map[f["field"]]])
                if col_map.get(f["field"]) is not None and col_map[f["field"]] < len(rows[hdr])
                else None
            ),
            "status": "mapped" if col_map.get(f["field"]) is not None else "missing",
        }
        for f in ENTITY_FIELDS
    ]
    return records, {"matched": matched, "header_row": hdr, "coverage_pct": _coverage(matched)}


def _parse_tbd(rows: List[List[Any]]) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    records = []
    for row in rows:
        text = _safe_str(row[0] if row else None)
        note = _safe_str(row[1] if row and len(row) > 1 else None)
        if not text and not note:
            continue
        records.append({"text": text, "note": note})
    matched = [
        {"db_field": "text", "excel_column": "Column A", "status": "mapped"},
        {"db_field": "note", "excel_column": "Column B", "status": "mapped"},
    ]
    return records, {"matched": matched, "header_row": 0, "coverage_pct": 100.0}


def _parse_audit_scope(rows: List[List[Any]]) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    hdr = _find_header_row(rows, ["scope", "sr"])
    q_row = hdr + 1 if hdr + 1 < len(rows) else hdr
    # Sample 2 layout is positional: Sr | Scope | blank | Q1 | Q2 | Q3 | Q4 | Remarks
    col_map = {
        "sr_no": 0,
        "scope": 1,
        "q1": 3,
        "q2": 4,
        "q3": 5,
        "q4": 6,
        "remarks": 7,
    }
    header = rows[hdr] if hdr < len(rows) else []
    q_header = rows[q_row] if q_row < len(rows) else []
    # Prefer quarter labels from the Q row when present
    for i, q in enumerate(("q1", "q2", "q3", "q4")):
        idx = 3 + i
        if idx < len(q_header) and _norm(q_header[idx]) == q:
            col_map[q] = idx
        elif idx < len(header) and _norm(header[idx]) == q:
            col_map[q] = idx

    data_start = max(hdr, q_row) + 1
    records = []
    for row in rows[data_start:]:
        if not row or not any(_safe_str(c) for c in row):
            continue
        scope = _safe_str(row[col_map["scope"]] if col_map["scope"] < len(row) else None)
        sr_val = _safe_str(row[col_map["sr_no"]] if col_map["sr_no"] < len(row) else None)
        # Footnotes / narrative lines without a real scope title in col B
        if not scope:
            continue
        scope_n = _norm(scope)
        sr_n = _norm(sr_val)
        if scope_n in ("scope", "sr. no", "sr no") or sr_n in ("sr. no", "sr no", "sr.no"):
            continue
        if scope.startswith("*") or "period of coverage" in scope_n or "related areas in ho" in scope_n:
            continue
        # Require a numeric-ish serial for real scope lines
        if sr_val and not re.match(r"^\d+", sr_val):
            continue
        if not sr_val and len(scope) < 8:
            continue

        records.append(enrich_audit_scope_row({
            "sr_no": _safe_cell(row[col_map["sr_no"]] if col_map["sr_no"] < len(row) else len(records) + 1),
            "scope": scope,
            "q1": _safe_str(row[col_map["q1"]] if col_map["q1"] < len(row) else None),
            "q2": _safe_str(row[col_map["q2"]] if col_map["q2"] < len(row) else None),
            "q3": _safe_str(row[col_map["q3"]] if col_map["q3"] < len(row) else None),
            "q4": _safe_str(row[col_map["q4"]] if col_map["q4"] < len(row) else None),
            "remarks": _safe_str(row[col_map["remarks"]] if col_map["remarks"] < len(row) else None),
        }))

    display_header = ["Sr. No", "Scope", "", "Q1", "Q2", "Q3", "Q4", "Remarks"]
    matched = [
        {
            "db_field": f["field"],
            "excel_column": display_header[col_map[f["field"]]] if f["field"] in col_map else None,
            "status": "mapped",
        }
        for f in AUDIT_SCOPE_FIELDS
    ]
    return records, {"matched": matched, "header_row": hdr, "coverage_pct": _coverage(matched)}


def _parse_checkpoints(
    rows: List[List[Any]],
    *,
    with_quarters: bool,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any], str]:
    title = _safe_str(rows[0][0]) if rows and rows[0] else ""
    field_defs = CHECKPOINT_FIELDS if with_quarters else CHECKPOINT_NO_Q_FIELDS
    hdr = _find_header_row(rows, ["checkpoint", "sub"])
    header = rows[hdr] if hdr < len(rows) else []

    # Sample layout: process_sr | sub_process | checkpoint_sr | checkpoint | [q1..q4]
    # Two "Sr.No" columns — map positionally with light alias help
    col_map: Dict[str, Optional[int]] = {
        "process_sr": 0,
        "sub_process": 1,
        "checkpoint_sr": 2,
        "checkpoint": 3,
    }
    if with_quarters:
        col_map.update({"q1": 4, "q2": 5, "q3": 6, "q4": 7})

    norms = [_norm(c) for c in header]
    # Find checkpoint column
    for i, cell in enumerate(norms):
        if "checkpoint" in cell:
            col_map["checkpoint"] = i
        if cell in ("sub process", "sub-process", "subprocess", "sub-proces") or "sub process" in cell:
            col_map["sub_process"] = i
        if cell in ("q1", "q2", "q3", "q4"):
            col_map[cell] = i

    # Detect two Sr columns: first before sub_process, second before checkpoint
    sr_idxs = [i for i, c in enumerate(norms) if c.startswith("sr")]
    if len(sr_idxs) >= 2:
        col_map["process_sr"] = sr_idxs[0]
        col_map["checkpoint_sr"] = sr_idxs[1]
    elif len(sr_idxs) == 1:
        col_map["process_sr"] = sr_idxs[0]

    records: List[Dict[str, Any]] = []
    last_process_sr = ""
    last_sub = ""
    for row in rows[hdr + 1 :]:
        if not row or not any(_safe_str(c) for c in row):
            continue
        def cell(field: str) -> str:
            i = col_map.get(field)
            if i is None or i >= len(row):
                return ""
            return _safe_str(row[i])

        checkpoint = cell("checkpoint")
        sub = cell("sub_process")
        process_sr = cell("process_sr")
        checkpoint_sr = cell("checkpoint_sr")

        if process_sr:
            last_process_sr = process_sr
        else:
            process_sr = last_process_sr
        if sub:
            last_sub = sub
        else:
            sub = last_sub

        if not checkpoint and not sub:
            continue
        if _norm(checkpoint) in ("checkpoints", "checkpoint"):
            continue

        rec: Dict[str, Any] = {
            "process_sr": process_sr or last_process_sr,
            "sub_process": sub or last_sub,
            "checkpoint_sr": checkpoint_sr,
            "checkpoint": checkpoint,
        }
        if with_quarters:
            for q in ("q1", "q2", "q3", "q4"):
                rec[q] = cell(q)
        records.append(rec)

    matched = [
        {
            "db_field": f["field"],
            "excel_column": (
                _safe_str(header[col_map[f["field"]]])
                if col_map.get(f["field"]) is not None and col_map[f["field"]] < len(header)
                else None
            ),
            "status": "mapped" if col_map.get(f["field"]) is not None else "missing",
        }
        for f in field_defs
    ]
    return records, {"matched": matched, "header_row": hdr, "coverage_pct": _coverage(matched)}, title


def _coverage(matched: List[Dict[str, Any]]) -> float:
    if not matched:
        return 0.0
    ok = sum(1 for m in matched if m.get("status") == "mapped")
    return round(100.0 * ok / len(matched), 1)


def _sheet_rows(ws) -> List[List[Any]]:
    rows: List[List[Any]] = []
    for row in ws.iter_rows(values_only=True):
        rows.append(list(row))
    return rows


def parse_ia_scope_workbook(path: Path) -> Dict[str, Any]:
    wb = load_workbook(path, data_only=True, read_only=True)
    excel_sheets = list(wb.sheetnames)
    sheet_map: Dict[str, str] = {}
    for name in excel_sheets:
        if str(name).startswith("~$"):
            continue
        sid = _match_sheet_id(name)
        if sid and sid not in sheet_map:
            sheet_map[sid] = name

    pack: Dict[str, Any] = {
        "entities": [],
        "tbd_notes": [],
        "audit_scope": [],
        "process_areas": {},
    }
    per_sheet_mapping: Dict[str, Any] = {}
    sheet_reports: List[Dict[str, Any]] = []

    for sid, excel_name in sheet_map.items():
        ws = wb[excel_name]
        rows = _sheet_rows(ws)
        if sid == "entities":
            data, mapping = _parse_entities(rows)
            pack["entities"] = data
        elif sid == "tbd":
            data, mapping = _parse_tbd(rows)
            pack["tbd_notes"] = data
        elif sid == "audit_scope":
            data, mapping = _parse_audit_scope(rows)
            pack["audit_scope"] = data
        elif sid in PROCESS_AREA_IDS:
            with_q = sid in PROCESS_AREAS_WITH_QUARTERS
            data, mapping, title = _parse_checkpoints(rows, with_quarters=with_q)
            pack["process_areas"][sid] = {
                "id": sid,
                "title": title or excel_name,
                "excel_sheet": excel_name,
                "with_quarters": with_q,
                "rows": data,
            }
        else:
            continue
        per_sheet_mapping[sid] = mapping
        sheet_reports.append({
            "sheet_id": sid,
            "excel_sheet": excel_name,
            "status": "mapped",
            "row_count": len(data) if isinstance(data, list) else len(data.get("rows", [])),
            "coverage_pct": mapping.get("coverage_pct", 0),
            "mapping": mapping,
        })

    wb.close()

    # Missing required / known sheets
    for sid in list(SHEET_ALIASES.keys()):
        if sid in sheet_map:
            continue
        sheet_reports.append({
            "sheet_id": sid,
            "excel_sheet": None,
            "status": "missing",
            "row_count": 0,
            "coverage_pct": 0,
            "mapping": {"matched": [], "coverage_pct": 0},
        })

    mapped_n = sum(1 for s in sheet_reports if s["status"] == "mapped")
    overall = round(100.0 * mapped_n / max(1, len(SHEET_ALIASES)), 1)
    missing_required = [s for s in REQUIRED_SHEETS if s not in sheet_map]
    process_present = [s for s in PROCESS_AREA_IDS if s in sheet_map]

    return {
        "excel_sheets": excel_sheets,
        "sheet_map": sheet_map,
        "pack": pack,
        "mapping": {
            "sheets": sheet_reports,
            "coverage_pct": overall,
            "mapped_sheets": mapped_n,
            "total_sheets": len(SHEET_ALIASES),
            "missing_required": missing_required,
            "process_areas_present": process_present,
            "ready": not missing_required and len(process_present) >= 1,
        },
        "column_maps": per_sheet_mapping,
    }


def save_upload(session_id: str, filename: str, content: bytes) -> Dict[str, Any]:
    session = get_session(session_id)
    if filename.startswith("~$"):
        raise ValueError("Temporary Excel lock files (~$…) are not valid uploads")
    dest = UPLOAD_ROOT / session_id / filename
    dest.write_bytes(content)
    digest = hashlib.sha256(content).hexdigest()
    parsed = parse_ia_scope_workbook(dest)
    fy, period = infer_fy_period(filename)
    session.update({
        "status": "uploaded",
        "filename": filename,
        "sha256": digest,
        "size": len(content),
        "path": str(dest),
        "excel_sheets": parsed["excel_sheets"],
        "sheet_map": parsed["sheet_map"],
        "column_maps": parsed["column_maps"],
        "pack": parsed["pack"],
        "mapping": parsed["mapping"],
        "fy": fy or session.get("fy") or "2026-27",
        "period": period or session.get("period") or "Q1",
        "uploaded_at": _now_iso(),
    })
    return {
        "filename": filename,
        "sha256": digest,
        "size": len(content),
        "excel_sheets": parsed["excel_sheets"],
        "mapped_sheets": parsed["mapping"]["mapped_sheets"],
        "coverage_pct": parsed["mapping"]["coverage_pct"],
        "fy": session["fy"],
        "period": session["period"],
        "ready": parsed["mapping"]["ready"],
    }


def get_mapping_report(session_id: str) -> Dict[str, Any]:
    session = get_session(session_id)
    if not session.get("mapping"):
        raise ValueError("No workbook uploaded")
    return {
        "session_id": session_id,
        "filename": session.get("filename"),
        "fy": session.get("fy"),
        "period": session.get("period"),
        "excel_sheets": session.get("excel_sheets") or [],
        "sheet_map": session.get("sheet_map") or {},
        "mapping": session.get("mapping"),
    }


def patch_mapping(session_id: str, body: Dict[str, Any]) -> Dict[str, Any]:
    """Override sheet_map entries and/or fy/period. Re-parse if sheet_map changes."""
    session = get_session(session_id)
    if body.get("fy"):
        session["fy"] = str(body["fy"]).strip()
    if body.get("period"):
        session["period"] = str(body["period"]).strip().upper()
    new_map = body.get("sheet_map")
    if isinstance(new_map, dict) and session.get("path"):
        # Validate keys
        cleaned = {}
        excel_set = set(session.get("excel_sheets") or [])
        for sid, excel_name in new_map.items():
            if sid not in SHEET_ALIASES:
                continue
            if excel_name and excel_name not in excel_set:
                raise ValueError(f"Unknown Excel sheet: {excel_name}")
            if excel_name:
                cleaned[sid] = excel_name
        # Re-parse with forced map by rebuilding from file using override
        path = Path(session["path"])
        wb = load_workbook(path, data_only=True, read_only=True)
        pack: Dict[str, Any] = {
            "entities": [],
            "tbd_notes": [],
            "audit_scope": [],
            "process_areas": {},
        }
        sheet_reports = []
        per_sheet_mapping = {}
        for sid, excel_name in cleaned.items():
            ws = wb[excel_name]
            rows = _sheet_rows(ws)
            if sid == "entities":
                data, mapping = _parse_entities(rows)
                pack["entities"] = data
            elif sid == "tbd":
                data, mapping = _parse_tbd(rows)
                pack["tbd_notes"] = data
            elif sid == "audit_scope":
                data, mapping = _parse_audit_scope(rows)
                pack["audit_scope"] = data
            elif sid in PROCESS_AREA_IDS:
                with_q = sid in PROCESS_AREAS_WITH_QUARTERS
                data, mapping, title = _parse_checkpoints(rows, with_quarters=with_q)
                pack["process_areas"][sid] = {
                    "id": sid,
                    "title": title or excel_name,
                    "excel_sheet": excel_name,
                    "with_quarters": with_q,
                    "rows": data,
                }
            else:
                continue
            per_sheet_mapping[sid] = mapping
            sheet_reports.append({
                "sheet_id": sid,
                "excel_sheet": excel_name,
                "status": "mapped",
                "row_count": len(data) if isinstance(data, list) else 0,
                "coverage_pct": mapping.get("coverage_pct", 0),
                "mapping": mapping,
            })
        wb.close()
        for sid in SHEET_ALIASES:
            if sid in cleaned:
                continue
            sheet_reports.append({
                "sheet_id": sid,
                "excel_sheet": None,
                "status": "missing",
                "row_count": 0,
                "coverage_pct": 0,
                "mapping": {"matched": [], "coverage_pct": 0},
            })
        mapped_n = sum(1 for s in sheet_reports if s["status"] == "mapped")
        missing_required = [s for s in REQUIRED_SHEETS if s not in cleaned]
        process_present = [s for s in PROCESS_AREA_IDS if s in cleaned]
        session["sheet_map"] = cleaned
        session["pack"] = pack
        session["column_maps"] = per_sheet_mapping
        session["mapping"] = {
            "sheets": sheet_reports,
            "coverage_pct": round(100.0 * mapped_n / max(1, len(SHEET_ALIASES)), 1),
            "mapped_sheets": mapped_n,
            "total_sheets": len(SHEET_ALIASES),
            "missing_required": missing_required,
            "process_areas_present": process_present,
            "ready": not missing_required and len(process_present) >= 1,
        }
    return get_mapping_report(session_id)


def get_preview(session_id: str) -> Dict[str, Any]:
    session = get_session(session_id)
    if not session.get("pack"):
        raise ValueError("No workbook uploaded")
    pack = enrich_pack_audit_scope(session["pack"])
    session["pack"] = pack
    summary = {
        "entities": len(pack.get("entities") or []),
        "tbd_notes": len(pack.get("tbd_notes") or []),
        "audit_scope": len(pack.get("audit_scope") or []),
        "process_areas": {
            k: len((v or {}).get("rows") or [])
            for k, v in (pack.get("process_areas") or {}).items()
        },
    }
    return {
        "session_id": session_id,
        "filename": session.get("filename"),
        "fy": session.get("fy"),
        "period": session.get("period"),
        "sha256": session.get("sha256"),
        "mapping": session.get("mapping"),
        "pack": pack,
        "summary": summary,
        "ready_to_commit": bool((session.get("mapping") or {}).get("ready")) and summary["entities"] > 0,
    }


def patch_preview(session_id: str, body: Dict[str, Any]) -> Dict[str, Any]:
    session = get_session(session_id)
    if not session.get("pack"):
        raise ValueError("No workbook uploaded")
    if "fy" in body and body["fy"] is not None:
        session["fy"] = str(body["fy"]).strip()
    if "period" in body and body["period"] is not None:
        session["period"] = str(body["period"]).strip().upper()
    pack = body.get("pack")
    if isinstance(pack, dict):
        current = session["pack"]
        for key in ("entities", "tbd_notes", "audit_scope", "process_areas"):
            if key in pack:
                current[key] = pack[key]
        session["pack"] = enrich_pack_audit_scope(current)
        session["status"] = "edited"
    return get_preview(session_id)


def validate_pack_for_commit(pack: Dict[str, Any], mapping: Dict[str, Any]) -> List[str]:
    issues = []
    if mapping.get("missing_required"):
        issues.append(f"Required sheets missing: {', '.join(mapping['missing_required'])}")
    if not (pack.get("entities") or []):
        issues.append("List of Entities is empty")
    if not (mapping.get("process_areas_present") or []):
        issues.append("At least one process-area sheet (e.g. Revenue) is required")
    return issues


def empty_pack() -> Dict[str, Any]:
    return {
        "entities": [],
        "tbd_notes": [],
        "audit_scope": [],
        "process_areas": {},
    }


def build_export_xlsx(pack_doc: Dict[str, Any]) -> bytes:
    """Rebuild a Sample-2-shaped workbook from a committed pack."""
    wb = Workbook()
    sheets = pack_doc.get("sheets") or pack_doc.get("pack") or {}
    # Support both committed doc.sheets and raw pack
    if "entities" in sheets or "process_areas" in sheets:
        pack = sheets
    else:
        pack = pack_doc

    # Entities
    ws = wb.active
    ws.title = "List of Entities"
    ws["A1"] = "Phoenix Group - Retail"
    ws["A1"].font = Font(bold=True)
    ws.append([])
    ws.append(["Sr. No", "Unit/SPV name", "Auditor Name"])
    for row in pack.get("entities") or []:
        ws.append([row.get("sr_no"), row.get("unit_spv_name"), row.get("auditor_name")])

    # TBD
    ws = wb.create_sheet("TBD with VP")
    for row in pack.get("tbd_notes") or []:
        ws.append([row.get("text"), row.get("note")])

    # Audit Scope
    ws = wb.create_sheet("Audit Scope")
    ws["A1"] = "Phoenix Group"
    ws["A1"].font = Font(bold=True)
    ws["A2"] = f"Annual Internal Audit Scope and Frequency - Malls FY {pack_doc.get('fy') or ''}"
    ws.append([])
    ws.append(["Sr. No", "Scope", None, "Actual FY", None, None, None, "Remarks"])
    ws.append([None, None, None, "Q1", "Q2", "Q3", "Q4", None])
    for row in pack.get("audit_scope") or []:
        ws.append([
            row.get("sr_no"), row.get("scope"), None,
            row.get("q1"), row.get("q2"), row.get("q3"), row.get("q4"),
            row.get("remarks"),
        ])

    sheet_titles = {
        "revenue": "Revenue",
        "other_operating_income": "Other Operating Income",
        "expenses": "Expenses",
        "cash_bank": "Cash & Bank",
        "statutory": "Statutory Compliances",
        "book_closure": "Book Closure",
        "fixed_assets": "Fixed Assets & CWIP",
    }
    for aid, title in sheet_titles.items():
        area = (pack.get("process_areas") or {}).get(aid) or {}
        ws = wb.create_sheet(title[:31])
        ws["A1"] = area.get("title") or title
        ws["A1"].font = Font(bold=True)
        ws.append([])
        with_q = area.get("with_quarters", aid in PROCESS_AREAS_WITH_QUARTERS)
        if with_q:
            ws.append(["Sr.No", "Sub Process", "Sr.No", "Checkpoints", "Q1", "Q2", "Q3", "Q4"])
        else:
            ws.append(["Sr.no", "Sub-Process", "Sr.No", "Checkpoint"])
        for row in area.get("rows") or []:
            base = [
                row.get("process_sr"),
                row.get("sub_process"),
                row.get("checkpoint_sr"),
                row.get("checkpoint"),
            ]
            if with_q:
                base.extend([row.get("q1"), row.get("q2"), row.get("q3"), row.get("q4")])
            ws.append(base)

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


# ---------------- Mongo persistence helpers ----------------

def pack_summary_counts(pack: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "entities": len(pack.get("entities") or []),
        "tbd_notes": len(pack.get("tbd_notes") or []),
        "audit_scope": len(pack.get("audit_scope") or []),
        "process_area_rows": sum(
            len((v or {}).get("rows") or [])
            for v in (pack.get("process_areas") or {}).values()
        ),
        "process_areas": list((pack.get("process_areas") or {}).keys()),
    }


async def next_version(db, fy: str, period: str) -> int:
    cursor = db.ia_scope_packs.find({"fy": fy, "period": period}, {"version": 1})
    versions = []
    async for doc in cursor:
        try:
            versions.append(int(doc.get("version") or 0))
        except (TypeError, ValueError):
            continue
    return (max(versions) if versions else 0) + 1


async def archive_live_for_period(db, fy: str, period: str) -> int:
    result = await db.ia_scope_packs.update_many(
        {"fy": fy, "period": period, "status": "live"},
        {"$set": {"status": "archived", "archived_at": _now_iso()}},
    )
    return result.modified_count


async def commit_session_to_mongo(
    db,
    store: Dict[str, Any],
    session_id: str,
    user: Dict[str, Any],
) -> Dict[str, Any]:
    session = get_session(session_id)
    pack = session.get("pack")
    mapping = session.get("mapping") or {}
    if not pack:
        raise ValueError("No workbook uploaded")
    issues = validate_pack_for_commit(pack, mapping)
    if issues:
        raise ValueError("; ".join(issues))

    fy = session.get("fy") or "2026-27"
    period = (session.get("period") or "Q1").upper()
    pack = enrich_pack_audit_scope(pack)
    session["pack"] = pack
    version = await next_version(db, fy, period)
    await archive_live_for_period(db, fy, period)

    pack_id = f"IASCOPE-{fy.replace('-', '')}-{period}-V{version}"
    doc = {
        "_id": pack_id,
        "id": pack_id,
        "fy": fy,
        "period": period,
        "version": version,
        "status": "live",
        "source_filename": session.get("filename"),
        "sha256": session.get("sha256"),
        "committed_at": _now_iso(),
        "committed_by": user.get("email") or user.get("name") or "unknown",
        "updated_at": _now_iso(),
        "sheets": pack,
        "summary": pack_summary_counts(pack),
        "session_id": session_id,
    }
    await db.ia_scope_packs.replace_one({"_id": pack_id}, doc, upsert=True)
    store["ia_scope_live"] = doc
    session["status"] = "committed"
    session["committed_at"] = doc["committed_at"]
    session["committed_pack_id"] = pack_id
    await migrate_session_data_requirements(db, session_id, pack_id)
    return {
        "status": "committed",
        "pack_id": pack_id,
        "fy": fy,
        "period": period,
        "version": version,
        "summary": doc["summary"],
        "message": f"IA Scope pack {pack_id} is now live (FY {fy} {period} v{version}).",
    }


async def load_live_pack(db, store: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    cached = store.get("ia_scope_live")
    if cached and cached.get("status") == "live":
        if isinstance(cached.get("sheets"), dict):
            cached["sheets"] = enrich_pack_audit_scope(cached["sheets"])
        return cached
    doc = await db.ia_scope_packs.find_one({"status": "live"}, sort=[("committed_at", -1)])
    if doc:
        if isinstance(doc.get("sheets"), dict):
            doc["sheets"] = enrich_pack_audit_scope(doc["sheets"])
        store["ia_scope_live"] = doc
    return doc


async def list_versions(db, fy: Optional[str] = None, period: Optional[str] = None) -> List[Dict[str, Any]]:
    query: Dict[str, Any] = {}
    if fy:
        query["fy"] = fy
    if period:
        query["period"] = period.upper()
    cursor = db.ia_scope_packs.find(
        query,
        {
            "id": 1, "fy": 1, "period": 1, "version": 1, "status": 1,
            "source_filename": 1, "committed_at": 1, "committed_by": 1,
            "updated_at": 1, "summary": 1,
        },
    ).sort([("fy", -1), ("period", -1), ("version", -1)])
    out = []
    async for doc in cursor:
        out.append({
            "id": doc.get("id") or doc.get("_id"),
            "fy": doc.get("fy"),
            "period": doc.get("period"),
            "version": doc.get("version"),
            "status": doc.get("status"),
            "source_filename": doc.get("source_filename"),
            "committed_at": doc.get("committed_at"),
            "committed_by": doc.get("committed_by"),
            "updated_at": doc.get("updated_at"),
            "summary": doc.get("summary"),
        })
    return out


async def get_pack_by_id(db, pack_id: str) -> Optional[Dict[str, Any]]:
    doc = await db.ia_scope_packs.find_one({"$or": [{"_id": pack_id}, {"id": pack_id}]})
    if doc and isinstance(doc.get("sheets"), dict):
        doc["sheets"] = enrich_pack_audit_scope(doc["sheets"])
    return doc


async def save_live_pack(db, store: Dict[str, Any], body: Dict[str, Any], user: Dict[str, Any]) -> Dict[str, Any]:
    live = await load_live_pack(db, store)
    if not live:
        raise ValueError("No live IA Scope pack to edit")
    sheets = body.get("sheets") or body.get("pack")
    if isinstance(sheets, dict):
        live["sheets"] = enrich_pack_audit_scope(sheets)
        live["summary"] = pack_summary_counts(live["sheets"])
    if body.get("fy"):
        live["fy"] = str(body["fy"]).strip()
    if body.get("period"):
        live["period"] = str(body["period"]).strip().upper()
    if "reminder_override_emails" in body:
        raw = body.get("reminder_override_emails") or []
        if isinstance(raw, str):
            raw = [e.strip() for e in raw.replace(";", ",").split(",") if e.strip()]
        live["reminder_override_emails"] = [
            str(e).strip() for e in raw if str(e).strip() and "@" in str(e)
        ]
    live["updated_at"] = _now_iso()
    live["updated_by"] = user.get("email") or user.get("name") or "unknown"
    await db.ia_scope_packs.replace_one({"_id": live["_id"]}, live, upsert=True)
    store["ia_scope_live"] = live
    return live


# ---------------- Data requirements (Sample 3 preliminary list) ----------------

def load_data_requirement_template() -> List[Dict[str, Any]]:
    if not DATA_REQ_TEMPLATE_PATH.exists():
        return []
    raw = json.loads(DATA_REQ_TEMPLATE_PATH.read_text(encoding="utf-8"))
    out: List[Dict[str, Any]] = []
    for item in raw or []:
        if not isinstance(item, dict):
            continue
        sr = item.get("sr_no")
        particulars = _safe_str(item.get("particulars"))
        if sr is None and not particulars:
            continue
        out.append({
            "sr_no": sr,
            "area": _safe_str(item.get("area")),
            "particulars": particulars,
            "relevant_period": _safe_str(item.get("relevant_period")),
            "annexure": _safe_str(item.get("annexure")),
        })
    return out


def _data_req_context_key(*, pack_id: Optional[str] = None, session_id: Optional[str] = None) -> str:
    if pack_id:
        return f"pack:{pack_id}"
    if session_id:
        return f"session:{session_id}"
    raise ValueError("pack_id or session_id is required")


async def ensure_data_requirement_questions(db) -> List[Dict[str, Any]]:
    """Seed Sample-3 Initial Requirements questions into Mongo if empty."""
    count = await db.ia_data_requirement_questions.count_documents({})
    if count == 0:
        template = load_data_requirement_template()
        docs = []
        for q in template:
            sr = q.get("sr_no")
            qid = f"DRQ-{sr}"
            docs.append({
                "_id": qid,
                "id": qid,
                "sr_no": sr,
                "area": q.get("area") or "",
                "particulars": q.get("particulars") or "",
                "relevant_period": q.get("relevant_period") or "",
                "annexure": q.get("annexure") or "",
                "source_file": "Sample 3 - CMDCL_Q1_Preliminary Requirement List.xlsx",
                "source_sheet": "Initial Requirements",
                "seeded_at": _now_iso(),
            })
        if docs:
            await db.ia_data_requirement_questions.insert_many(docs)
    cursor = db.ia_data_requirement_questions.find({}).sort([("sr_no", 1)])
    return [doc async for doc in cursor]


def _normalize_attachment(att: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    if not isinstance(att, dict):
        return None
    aid = _safe_str(att.get("id"))
    if not aid:
        return None
    return {
        "id": aid,
        "name": _safe_str(att.get("name") or att.get("filename")),
        "sha256": _safe_str(att.get("sha256")),
        "size": att.get("size") or 0,
        "content_type": _safe_str(att.get("content_type") or "application/octet-stream"),
        "object_key": _safe_str(att.get("object_key")),
        "storage_backend": _safe_str(att.get("storage_backend") or att.get("backend")),
        "bucket": att.get("bucket"),
        "uploaded_by": _safe_str(att.get("uploaded_by")),
        "uploaded_at": _safe_str(att.get("uploaded_at")),
        "sr_no": att.get("sr_no"),
        "question_id": _safe_str(att.get("question_id")),
    }


def _normalize_response_row(row: Dict[str, Any]) -> Dict[str, Any]:
    attachments = []
    for att in row.get("attachments") or []:
        cleaned = _normalize_attachment(att)
        if cleaned:
            attachments.append(cleaned)
    return {
        "sr_no": row.get("sr_no"),
        "date_of_request": _safe_str(row.get("date_of_request")),
        "date_of_receipt": _safe_str(row.get("date_of_receipt")),
        "status": _safe_str(row.get("status")),
        "remarks": _safe_str(row.get("remarks")),
        "team_member_id": _safe_str(row.get("team_member_id")),
        "team_member_name": _safe_str(row.get("team_member_name")),
        "attachments": attachments,
    }


async def get_data_requirements(
    db,
    *,
    scope_row_index: int,
    pack_id: Optional[str] = None,
    session_id: Optional[str] = None,
    scope_sr_no: str = "",
    scope_label: str = "",
) -> Dict[str, Any]:
    if scope_row_index < 0:
        raise ValueError("scope_row_index must be >= 0")
    questions = await ensure_data_requirement_questions(db)
    context_key = _data_req_context_key(pack_id=pack_id, session_id=session_id)
    saved = await db.ia_data_requirement_responses.find_one({
        "context_key": context_key,
        "scope_row_index": scope_row_index,
    })
    by_sr: Dict[str, Dict[str, Any]] = {}
    if saved:
        for r in saved.get("responses") or []:
            if isinstance(r, dict) and r.get("sr_no") is not None:
                by_sr[str(r.get("sr_no"))] = r

    rows: List[Dict[str, Any]] = []
    answered = 0
    for q in questions:
        sr = q.get("sr_no")
        resp = by_sr.get(str(sr), {})
        status = _safe_str(resp.get("status"))
        date_req = _safe_str(resp.get("date_of_request"))
        date_rec = _safe_str(resp.get("date_of_receipt"))
        remarks = _safe_str(resp.get("remarks"))
        team_member_id = _safe_str(resp.get("team_member_id"))
        team_member_name = _safe_str(resp.get("team_member_name"))
        attachments = []
        for att in resp.get("attachments") or []:
            cleaned = _normalize_attachment(att)
            if cleaned:
                attachments.append(cleaned)
        if status or date_req or date_rec or remarks or attachments or team_member_id:
            answered += 1
        rows.append({
            "question_id": q.get("id") or q.get("_id") or f"DRQ-{sr}",
            "sr_no": sr,
            "area": q.get("area") or "",
            "particulars": q.get("particulars") or "",
            "relevant_period": q.get("relevant_period") or "",
            "date_of_request": date_req,
            "date_of_receipt": date_rec,
            "status": status,
            "remarks": remarks,
            "team_member_id": team_member_id,
            "team_member_name": team_member_name,
            "attachments": attachments,
        })
    return {
        "context_key": context_key,
        "pack_id": pack_id,
        "session_id": session_id,
        "scope_row_index": scope_row_index,
        "scope_sr_no": scope_sr_no or (saved or {}).get("scope_sr_no") or "",
        "scope_label": scope_label or (saved or {}).get("scope_label") or "",
        "statuses": DATA_REQ_STATUSES,
        "question_count": len(rows),
        "answered_count": answered,
        "rows": rows,
        "updated_at": (saved or {}).get("updated_at"),
        "updated_by": (saved or {}).get("updated_by"),
    }


async def save_data_requirements(
    db,
    *,
    scope_row_index: int,
    responses: List[Dict[str, Any]],
    user: Dict[str, Any],
    pack_id: Optional[str] = None,
    session_id: Optional[str] = None,
    scope_sr_no: str = "",
    scope_label: str = "",
) -> Dict[str, Any]:
    if scope_row_index < 0:
        raise ValueError("scope_row_index must be >= 0")
    await ensure_data_requirement_questions(db)
    context_key = _data_req_context_key(pack_id=pack_id, session_id=session_id)
    existing = await db.ia_data_requirement_responses.find_one({
        "context_key": context_key,
        "scope_row_index": scope_row_index,
    })
    existing_by_sr: Dict[str, Dict[str, Any]] = {}
    if existing:
        for r in existing.get("responses") or []:
            if isinstance(r, dict) and r.get("sr_no") is not None:
                existing_by_sr[str(r.get("sr_no"))] = r

    cleaned: List[Dict[str, Any]] = []
    for r in (responses or []):
        if not isinstance(r, dict):
            continue
        row = _normalize_response_row(r)
        # Preserve vault attachments unless the client explicitly sends them
        if not row.get("attachments"):
            prev = existing_by_sr.get(str(row.get("sr_no")), {})
            for att in prev.get("attachments") or []:
                cleaned_att = _normalize_attachment(att)
                if cleaned_att:
                    row["attachments"].append(cleaned_att)
        cleaned.append(row)

    # Keep response rows that only have attachments (not present in payload)
    seen = {str(r.get("sr_no")) for r in cleaned}
    for sr, prev in existing_by_sr.items():
        if sr in seen:
            continue
        prev_row = _normalize_response_row(prev)
        if prev_row.get("attachments"):
            cleaned.append(prev_row)

    doc_id = f"{context_key}::row::{scope_row_index}"
    doc = {
        "_id": doc_id,
        "id": doc_id,
        "context_key": context_key,
        "pack_id": pack_id,
        "session_id": session_id,
        "scope_row_index": scope_row_index,
        "scope_sr_no": _safe_str(scope_sr_no),
        "scope_label": _safe_str(scope_label),
        "responses": cleaned,
        "updated_at": _now_iso(),
        "updated_by": user.get("email") or user.get("name") or "unknown",
    }
    await db.ia_data_requirement_responses.replace_one({"_id": doc_id}, doc, upsert=True)
    return await get_data_requirements(
        db,
        scope_row_index=scope_row_index,
        pack_id=pack_id,
        session_id=session_id,
        scope_sr_no=scope_sr_no,
        scope_label=scope_label,
    )


async def migrate_session_data_requirements(db, session_id: str, pack_id: str) -> int:
    """Re-key session-scoped responses onto the committed pack."""
    old_key = f"session:{session_id}"
    new_key = f"pack:{pack_id}"
    cursor = db.ia_data_requirement_responses.find({"context_key": old_key})
    moved = 0
    async for old in cursor:
        row_idx = old.get("scope_row_index")
        if row_idx is None:
            continue
        new_id = f"{new_key}::row::{row_idx}"
        new_doc = dict(old)
        new_doc["_id"] = new_id
        new_doc["id"] = new_id
        new_doc["context_key"] = new_key
        new_doc["pack_id"] = pack_id
        new_doc["session_id"] = session_id
        new_doc["migrated_at"] = _now_iso()
        await db.ia_data_requirement_responses.replace_one({"_id": new_id}, new_doc, upsert=True)
        await db.ia_data_requirement_responses.delete_one({"_id": old["_id"]})
        moved += 1
    return moved


DATA_REQ_MAX_UPLOAD_BYTES = 25 * 1024 * 1024


async def _load_or_init_response_doc(
    db,
    *,
    scope_row_index: int,
    pack_id: Optional[str],
    session_id: Optional[str],
    scope_sr_no: str,
    scope_label: str,
) -> Dict[str, Any]:
    context_key = _data_req_context_key(pack_id=pack_id, session_id=session_id)
    doc_id = f"{context_key}::row::{scope_row_index}"
    existing = await db.ia_data_requirement_responses.find_one({"_id": doc_id})
    if existing:
        return existing
    return {
        "_id": doc_id,
        "id": doc_id,
        "context_key": context_key,
        "pack_id": pack_id,
        "session_id": session_id,
        "scope_row_index": scope_row_index,
        "scope_sr_no": _safe_str(scope_sr_no),
        "scope_label": _safe_str(scope_label),
        "responses": [],
    }


async def add_data_requirement_attachment(
    db,
    *,
    scope_row_index: int,
    sr_no: Any,
    filename: str,
    data: bytes,
    content_type: str,
    user: Dict[str, Any],
    pack_id: Optional[str] = None,
    session_id: Optional[str] = None,
    scope_sr_no: str = "",
    scope_label: str = "",
    question_id: str = "",
) -> Dict[str, Any]:
    if scope_row_index < 0:
        raise ValueError("scope_row_index must be >= 0")
    if not data:
        raise ValueError("Empty file")
    if len(data) > DATA_REQ_MAX_UPLOAD_BYTES:
        raise ValueError("File too large (max 25MB)")
    if sr_no is None or str(sr_no).strip() == "":
        raise ValueError("sr_no is required")

    await ensure_data_requirement_questions(db)
    file_id = f"DRF-{uuid.uuid4().hex[:12].upper()}"
    stored = put_object(
        evidence_id=file_id,
        filename=filename or "upload.bin",
        data=data,
        content_type=content_type or "application/octet-stream",
    )
    actor = user.get("email") or user.get("name") or "unknown"
    attachment = {
        "id": file_id,
        "name": stored.get("filename") or filename or "upload.bin",
        "sha256": stored["sha256"],
        "size": stored["size"],
        "content_type": stored.get("content_type") or content_type or "application/octet-stream",
        "object_key": stored["object_key"],
        "storage_backend": stored["backend"],
        "bucket": stored.get("bucket"),
        "uploaded_by": actor,
        "uploaded_at": _now_iso(),
        "sr_no": sr_no,
        "question_id": question_id or f"DRQ-{sr_no}",
    }

    doc = await _load_or_init_response_doc(
        db,
        scope_row_index=scope_row_index,
        pack_id=pack_id,
        session_id=session_id,
        scope_sr_no=scope_sr_no,
        scope_label=scope_label,
    )
    responses = list(doc.get("responses") or [])
    target_idx = None
    for i, row in enumerate(responses):
        if isinstance(row, dict) and str(row.get("sr_no")) == str(sr_no):
            target_idx = i
            break
    if target_idx is None:
        responses.append({
            "sr_no": sr_no,
            "date_of_request": "",
            "date_of_receipt": "",
            "status": "Received",
            "remarks": "",
            "attachments": [attachment],
        })
    else:
        row = dict(responses[target_idx])
        atts = list(row.get("attachments") or [])
        atts.append(attachment)
        row["attachments"] = atts
        if not _safe_str(row.get("status")):
            row["status"] = "Received"
        responses[target_idx] = row

    doc["responses"] = responses
    doc["scope_sr_no"] = _safe_str(scope_sr_no) or doc.get("scope_sr_no") or ""
    doc["scope_label"] = _safe_str(scope_label) or doc.get("scope_label") or ""
    doc["updated_at"] = _now_iso()
    doc["updated_by"] = actor
    await db.ia_data_requirement_responses.replace_one({"_id": doc["_id"]}, doc, upsert=True)

    payload = await get_data_requirements(
        db,
        scope_row_index=scope_row_index,
        pack_id=pack_id,
        session_id=session_id,
        scope_sr_no=scope_sr_no,
        scope_label=scope_label,
    )
    payload["uploaded"] = attachment
    return payload


async def find_data_requirement_attachment(db, file_id: str) -> Optional[Dict[str, Any]]:
    cursor = db.ia_data_requirement_responses.find({"responses.attachments.id": file_id})
    async for doc in cursor:
        for row in doc.get("responses") or []:
            if not isinstance(row, dict):
                continue
            for att in row.get("attachments") or []:
                if isinstance(att, dict) and att.get("id") == file_id:
                    return {
                        "attachment": _normalize_attachment(att),
                        "doc": doc,
                        "sr_no": row.get("sr_no"),
                    }
    return None


async def delete_data_requirement_attachment(
    db,
    *,
    file_id: str,
    user: Dict[str, Any],
) -> Dict[str, Any]:
    found = await find_data_requirement_attachment(db, file_id)
    if not found or not found.get("attachment"):
        raise ValueError("Attachment not found")
    doc = found["doc"]
    responses = []
    for row in doc.get("responses") or []:
        if not isinstance(row, dict):
            continue
        atts = [a for a in (row.get("attachments") or []) if not (isinstance(a, dict) and a.get("id") == file_id)]
        next_row = dict(row)
        next_row["attachments"] = atts
        responses.append(next_row)
    doc["responses"] = responses
    doc["updated_at"] = _now_iso()
    doc["updated_by"] = user.get("email") or user.get("name") or "unknown"
    await db.ia_data_requirement_responses.replace_one({"_id": doc["_id"]}, doc, upsert=True)
    return {
        "deleted": file_id,
        "pack_id": doc.get("pack_id"),
        "session_id": doc.get("session_id"),
        "scope_row_index": doc.get("scope_row_index"),
    }


# ---------------- Pending data-requirement reminders ----------------

PENDING_DR_STATUSES = {"", "pending"}
MANAGER_ROLES = {"Group IA Head", "Department Head"}


def is_pending_dr_row(row: Dict[str, Any]) -> bool:
    """Pending = blank or Pending status, and not Not Applicable."""
    if not isinstance(row, dict):
        return False
    status = _safe_str(row.get("status")).lower()
    if status in ("not applicable", "received"):
        return False
    if status in PENDING_DR_STATUSES:
        return True
    # Partially received still needs follow-up
    if status == "partially received":
        return True
    return False


def _users_by_id(users: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    out: Dict[str, Dict[str, Any]] = {}
    for u in users or []:
        if isinstance(u, dict) and u.get("id"):
            out[str(u["id"])] = u
    return out


def _normalize_email_list(raw: Any) -> List[str]:
    if raw is None:
        return []
    if isinstance(raw, str):
        items = [e.strip() for e in raw.replace(";", ",").split(",")]
    elif isinstance(raw, list):
        items = [str(e).strip() for e in raw]
    else:
        return []
    seen = set()
    out: List[str] = []
    for e in items:
        key = e.lower()
        if e and "@" in e and key not in seen:
            seen.add(key)
            out.append(e)
    return out


def _email_for_user(user: Optional[Dict[str, Any]]) -> str:
    if not user:
        return ""
    return _safe_str(user.get("email"))


async def collect_pending_data_requirements(
    db,
    pack: Dict[str, Any],
    *,
    scope_row_index: Optional[int] = None,
) -> List[Dict[str, Any]]:
    """Return pending DR items for a pack (optionally one scope row)."""
    sheets = pack.get("sheets") or {}
    if not isinstance(sheets, dict):
        sheets = {}
    scope_rows = sheets.get("audit_scope") or []
    pack_id = pack.get("id") or pack.get("_id")
    pending: List[Dict[str, Any]] = []

    indices = range(len(scope_rows))
    if scope_row_index is not None:
        if scope_row_index < 0 or scope_row_index >= len(scope_rows):
            return []
        indices = [scope_row_index]

    for idx in indices:
        scope = scope_rows[idx] if isinstance(scope_rows[idx], dict) else {}
        payload = await get_data_requirements(
            db,
            scope_row_index=idx,
            pack_id=str(pack_id) if pack_id else None,
            scope_sr_no=_safe_str(scope.get("sr_no")),
            scope_label=_safe_str(scope.get("scope")),
        )
        for row in payload.get("rows") or []:
            if not is_pending_dr_row(row):
                continue
            pending.append({
                "scope_row_index": idx,
                "scope_sr_no": _safe_str(scope.get("sr_no")),
                "scope_label": _safe_str(scope.get("scope")),
                "team_lead_id": _safe_str(scope.get("team_lead_id")),
                "team_lead_name": _safe_str(scope.get("team_lead_name")),
                "scope_reminder_emails": list(scope.get("reminder_emails") or []),
                "sr_no": row.get("sr_no"),
                "area": row.get("area") or "",
                "particulars": row.get("particulars") or "",
                "status": row.get("status") or "Pending",
                "team_member_id": _safe_str(row.get("team_member_id")),
                "team_member_name": _safe_str(row.get("team_member_name")),
                "attachment_count": len(row.get("attachments") or []),
            })
    return pending


def _classify_dr_status(status: str) -> str:
    s = _safe_str(status).lower()
    if s == "received":
        return "received"
    if s == "partially received":
        return "partially_received"
    if s == "not applicable":
        return "not_applicable"
    if s in ("", "pending"):
        return "pending"
    return "pending"


def _annexure_label(row: Dict[str, Any], question: Optional[Dict[str, Any]] = None) -> str:
    """Sample-4 Annexure column: explicit annexure ref, else attachment names/count."""
    q = question or {}
    explicit = _safe_str(row.get("annexure") or q.get("annexure"))
    if explicit:
        return explicit
    attachments = row.get("attachments") or []
    names = [_safe_str(a.get("name")) for a in attachments if isinstance(a, dict) and _safe_str(a.get("name"))]
    if names:
        return ", ".join(names[:3]) + ("…" if len(names) > 3 else "")
    if attachments:
        return str(len(attachments))
    return ""


def _display_dr_status(status: str) -> str:
    bucket = _classify_dr_status(status)
    if bucket == "received":
        return "Received"
    if bucket == "partially_received":
        return "Partially Received"
    if bucket == "not_applicable":
        return "Not Applicable"
    raw = _safe_str(status)
    return raw if raw else "Pending"


def _pack_entity_label(pack: Dict[str, Any]) -> str:
    sheets = pack.get("sheets") or {}
    if not isinstance(sheets, dict):
        return ""
    entities = sheets.get("entities") or []
    names: List[str] = []
    for ent in entities:
        if not isinstance(ent, dict):
            continue
        label = (
            _safe_str(ent.get("entity_name"))
            or _safe_str(ent.get("name"))
            or _safe_str(ent.get("spv"))
            or _safe_str(ent.get("unit"))
            or _safe_str(ent.get("entity"))
        )
        if label and label not in names:
            names.append(label)
        if len(names) >= 3:
            break
    if not names:
        return _safe_str(pack.get("title") or pack.get("name"))
    if len(names) == 1:
        return names[0]
    return f"{names[0]} (+{len(names) - 1} more)"


async def build_data_submission_dashboard(
    db,
    pack: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Sample-4 style Pending Requirement List dashboard:
    - pack header (entity / period)
    - KPI totals + per-scope submission %
    - flat requirement rows (Area, Particulars, dates, Status, Remarks, Annexure)
    """
    sheets = pack.get("sheets") or {}
    if not isinstance(sheets, dict):
        sheets = {}
    scope_rows = sheets.get("audit_scope") or []
    pack_id = pack.get("id") or pack.get("_id")
    pack_id_str = str(pack_id) if pack_id else None
    context_key = _data_req_context_key(pack_id=pack_id_str) if pack_id_str else None

    questions = await ensure_data_requirement_questions(db)
    saved_by_scope: Dict[int, Dict[str, Any]] = {}
    if context_key:
        cursor = db.ia_data_requirement_responses.find({"context_key": context_key})
        async for doc in cursor:
            try:
                idx = int(doc.get("scope_row_index"))
            except (TypeError, ValueError):
                continue
            saved_by_scope[idx] = doc

    scopes_out: List[Dict[str, Any]] = []
    requirements: List[Dict[str, Any]] = []
    areas_seen: List[str] = []
    area_set = set()
    area_totals: Dict[str, Dict[str, int]] = {}

    totals = {
        "scopes": len(scope_rows),
        "questions": 0,
        "applicable": 0,
        "received": 0,
        "partially_received": 0,
        "pending": 0,
        "not_applicable": 0,
        "with_documents": 0,
        "assigned": 0,
        "requirement_rows": 0,
    }

    for idx, scope in enumerate(scope_rows):
        if not isinstance(scope, dict):
            scope = {}
        saved = saved_by_scope.get(idx) or {}
        by_sr: Dict[str, Dict[str, Any]] = {}
        for r in saved.get("responses") or []:
            if isinstance(r, dict) and r.get("sr_no") is not None:
                by_sr[str(r.get("sr_no"))] = r

        received = partially = pending = na = with_docs = assigned = 0
        scope_label = _safe_str(scope.get("scope"))
        team_lead_id = _safe_str(scope.get("team_lead_id"))
        team_lead_name = _safe_str(scope.get("team_lead_name"))

        for q in questions:
            sr = q.get("sr_no")
            resp = by_sr.get(str(sr), {})
            attachments = []
            for att in resp.get("attachments") or []:
                cleaned = _normalize_attachment(att)
                if cleaned:
                    attachments.append(cleaned)
            status_raw = _safe_str(resp.get("status"))
            bucket = _classify_dr_status(status_raw)
            status_label = _display_dr_status(status_raw)
            area = _safe_str(q.get("area")) or "Unspecified"
            particulars = _safe_str(q.get("particulars"))
            relevant_period = _safe_str(q.get("relevant_period"))
            date_req = _safe_str(resp.get("date_of_request"))
            date_rec = _safe_str(resp.get("date_of_receipt"))
            remarks = _safe_str(resp.get("remarks"))
            tm_id = _safe_str(resp.get("team_member_id"))
            tm_name = _safe_str(resp.get("team_member_name"))
            annexure = _annexure_label(resp, q)

            if bucket == "received":
                received += 1
            elif bucket == "partially_received":
                partially += 1
            elif bucket == "not_applicable":
                na += 1
            else:
                pending += 1
            if attachments:
                with_docs += 1
            if tm_id:
                assigned += 1

            if area not in area_set:
                area_set.add(area)
                areas_seen.append(area)
            at = area_totals.setdefault(
                area,
                {"total": 0, "pending": 0, "partially_received": 0, "received": 0, "not_applicable": 0},
            )
            at["total"] += 1
            at[bucket if bucket in at else "pending"] += 1

            requirements.append({
                "id": f"{idx}-{sr}",
                "scope_row_index": idx,
                "scope_sr_no": _safe_str(scope.get("sr_no")),
                "scope": scope_label,
                "team_lead_id": team_lead_id,
                "team_lead_name": team_lead_name,
                "sr_no": sr,
                "area": area,
                "particulars": particulars,
                "relevant_period": relevant_period,
                "annexure": annexure,
                "date_of_request": date_req,
                "date_of_receipt": date_rec,
                "status": status_label,
                "status_bucket": bucket,
                "remarks": remarks,
                "team_member_id": tm_id,
                "team_member_name": tm_name,
                "attachment_count": len(attachments),
                "is_open": bucket in ("pending", "partially_received"),
            })

        total = len(questions)
        applicable = max(0, total - na)
        weighted = received + (0.5 * partially)
        submission_pct = round((100.0 * weighted / applicable), 1) if applicable else 100.0
        received_pct = round((100.0 * received / applicable), 1) if applicable else 100.0

        if submission_pct >= 100:
            health = "complete"
        elif submission_pct >= 60:
            health = "on_track"
        elif submission_pct >= 25:
            health = "at_risk"
        else:
            health = "critical"

        scopes_out.append({
            "scope_row_index": idx,
            "sr_no": scope.get("sr_no"),
            "scope": scope_label,
            "category": _safe_str(scope.get("category")),
            "functional_area": _safe_str(scope.get("functional_area")),
            "team_lead_id": team_lead_id,
            "team_lead_name": team_lead_name,
            "total": total,
            "applicable": applicable,
            "received": received,
            "partially_received": partially,
            "pending": pending,
            "not_applicable": na,
            "with_documents": with_docs,
            "assigned": assigned,
            "submission_pct": submission_pct,
            "received_pct": received_pct,
            "health": health,
        })

        totals["questions"] += total
        totals["applicable"] += applicable
        totals["received"] += received
        totals["partially_received"] += partially
        totals["pending"] += pending
        totals["not_applicable"] += na
        totals["with_documents"] += with_docs
        totals["assigned"] += assigned

    totals["requirement_rows"] = len(requirements)
    overall_applicable = totals["applicable"]
    overall_weighted = totals["received"] + (0.5 * totals["partially_received"])
    overall_pct = round((100.0 * overall_weighted / overall_applicable), 1) if overall_applicable else 100.0
    open_count = totals["pending"] + totals["partially_received"]

    as_of = _safe_str(pack.get("updated_at") or pack.get("committed_at") or "")
    as_of_label = ""
    if as_of:
        # Keep ISO date fragment for UI "as on" formatting
        as_of_label = as_of[:10]

    return {
        "pack_id": pack_id,
        "fy": pack.get("fy"),
        "period": pack.get("period"),
        "version": pack.get("version"),
        "status": pack.get("status"),
        "entity_label": _pack_entity_label(pack),
        "list_title": "Pending Requirement List",
        "period_label": f"Internal Audit - {_safe_str(pack.get('period'))} (FY {_safe_str(pack.get('fy'))})".strip(),
        "as_of": as_of,
        "as_of_label": as_of_label,
        "overall_submission_pct": overall_pct,
        "open_count": open_count,
        "totals": totals,
        "areas": areas_seen,
        "area_totals": [
            {"area": area, **area_totals[area]}
            for area in areas_seen
        ],
        "statuses": [s for s in DATA_REQ_STATUSES if s.get("id")],
        "scopes": scopes_out,
        "requirements": requirements,
    }


def resolve_dr_reminder_recipients(
    pending_items: List[Dict[str, Any]],
    users: List[Dict[str, Any]],
    *,
    pack_override_emails: Optional[List[str]] = None,
    extra_emails: Optional[List[str]] = None,
) -> List[Dict[str, Any]]:
    """
    Build recipient list with role tags:
    team_member | team_lead | manager | override
    """
    by_id = _users_by_id(users)
    recipients: Dict[str, Dict[str, Any]] = {}

    def add(email: str, role: str, name: str = "") -> None:
        email = _safe_str(email)
        if not email or "@" not in email:
            return
        key = email.lower()
        if key not in recipients:
            recipients[key] = {
                "email": email,
                "name": name or email,
                "roles": [],
            }
        if role not in recipients[key]["roles"]:
            recipients[key]["roles"].append(role)
        if name and recipients[key]["name"] == email:
            recipients[key]["name"] = name

    for item in pending_items:
        tm = by_id.get(item.get("team_member_id") or "")
        if tm:
            add(_email_for_user(tm), "team_member", _safe_str(tm.get("name")))
        tl = by_id.get(item.get("team_lead_id") or "")
        if tl:
            add(_email_for_user(tl), "team_lead", _safe_str(tl.get("name")))
        for e in item.get("scope_reminder_emails") or []:
            add(e, "override")

    for u in users or []:
        if u.get("role") in MANAGER_ROLES:
            add(_email_for_user(u), "manager", _safe_str(u.get("name")))

    for e in _normalize_email_list(pack_override_emails):
        add(e, "override")
    for e in _normalize_email_list(extra_emails):
        add(e, "override")

    return list(recipients.values())


def build_dr_reminder_message(
    pack: Dict[str, Any],
    pending_items: List[Dict[str, Any]],
    recipient: Dict[str, Any],
) -> Tuple[str, str]:
    fy = pack.get("fy") or ""
    period = pack.get("period") or ""
    pack_id = pack.get("id") or pack.get("_id") or ""
    roles = ", ".join(recipient.get("roles") or [])
    subject = f"Reminder: Pending IA data requirements — FY {fy} {period}"
    lines = [
        f"Hello {recipient.get('name') or 'Team'},",
        "",
        f"This is an automated reminder for pending Internal Audit data submissions "
        f"({roles or 'stakeholder'}) on pack {pack_id} (FY {fy} {period}).",
        "",
        f"Pending items: {len(pending_items)}",
        "",
    ]
    # Tailor: team members see only their assignments
    roles_set = set(recipient.get("roles") or [])
    shown = pending_items
    if roles_set == {"team_member"}:
        # Match by email → user name is hard; filter by recipient email via team_member later
        # Use name match if possible
        rname = _safe_str(recipient.get("name")).lower()
        filtered = [
            p for p in pending_items
            if _safe_str(p.get("team_member_name")).lower() == rname
            or not p.get("team_member_name")
        ]
        if filtered:
            shown = filtered

    for p in shown[:40]:
        lines.append(
            f"- Scope {p.get('scope_sr_no') or p.get('scope_row_index')}: "
            f"{p.get('scope_label') or '—'} | DR #{p.get('sr_no')} "
            f"[{p.get('area')}] {(_safe_str(p.get('particulars'))[:120])} "
            f"(status: {p.get('status') or 'Pending'}; "
            f"assignee: {p.get('team_member_name') or 'Unassigned'}; "
            f"lead: {p.get('team_lead_name') or 'Unassigned'})"
        )
    if len(shown) > 40:
        lines.append(f"  … and {len(shown) - 40} more")
    lines.extend([
        "",
        "Please upload the required documents / update status in OneTouch Audit → IA Scope Pack → Data Requirement.",
        "",
        "— OneTouch Audit (automated reminder)",
    ])
    return subject, "\n".join(lines)


async def send_data_requirement_reminders(
    db,
    store: Dict[str, Any],
    *,
    pack: Dict[str, Any],
    users: List[Dict[str, Any]],
    actor: Dict[str, Any],
    scope_row_index: Optional[int] = None,
    override_emails: Optional[List[str]] = None,
    source: str = "manual",
) -> Dict[str, Any]:
    """Send/queue reminder emails for pending DR rows; always log + in-app notify."""
    pending = await collect_pending_data_requirements(
        db, pack, scope_row_index=scope_row_index
    )
    pack_overrides = list(pack.get("reminder_override_emails") or [])
    recipients = resolve_dr_reminder_recipients(
        pending,
        users,
        pack_override_emails=pack_overrides,
        extra_emails=override_emails,
    )

    deliveries: List[Dict[str, Any]] = []
    email_flag = feature_enabled("integrations.email_send")
    smtp_ok = smtp_configured()

    if not pending:
        result = {
            "status": "noop",
            "pending_count": 0,
            "recipient_count": 0,
            "deliveries": [],
            "message": "No pending data requirements found",
            "source": source,
        }
        return result

    if not recipients:
        result = {
            "status": "noop",
            "pending_count": len(pending),
            "recipient_count": 0,
            "deliveries": [],
            "message": "Pending items found but no recipient emails (assign team members/leads or add override emails)",
            "source": source,
        }
        return result

    for rec in recipients:
        subject, body = build_dr_reminder_message(pack, pending, rec)
        delivery = {
            "email": rec["email"],
            "name": rec.get("name"),
            "roles": rec.get("roles") or [],
            "subject": subject,
        }
        if not email_flag:
            delivery["status"] = "queued_email"
            delivery["detail"] = "integrations.email_send=false — held as queued_email"
        elif not smtp_ok:
            delivery["status"] = "queued_email"
            delivery["detail"] = "SMTP_HOST not set — held as queued_email"
        else:
            ok, detail = send_email(rec["email"], subject, body)
            delivery["status"] = "delivered" if ok else "queued_email"
            delivery["detail"] = detail
        deliveries.append(delivery)

    actor_email = (actor or {}).get("email") or (actor or {}).get("name") or "system"
    log_doc = {
        "_id": f"DRREM-{uuid.uuid4().hex[:12].upper()}",
        "id": None,
        "pack_id": pack.get("id") or pack.get("_id"),
        "fy": pack.get("fy"),
        "period": pack.get("period"),
        "scope_row_index": scope_row_index,
        "pending_count": len(pending),
        "pending_items": pending[:100],
        "recipients": recipients,
        "deliveries": deliveries,
        "override_emails": _normalize_email_list(override_emails),
        "pack_override_emails": _normalize_email_list(pack_overrides),
        "email_flag": email_flag,
        "smtp": email_config_status(),
        "source": source,
        "created_at": _now_iso(),
        "created_by": actor_email,
    }
    log_doc["id"] = log_doc["_id"]
    await db.ia_data_requirement_reminders.insert_one(log_doc)

    # In-app notification for audit team visibility
    store.setdefault("notifications", [])
    store["notifications"].insert(0, {
        "id": f"NOT-{uuid.uuid4().hex[:8].upper()}",
        "type": "IA Data Requirement Reminder",
        "severity": "Medium",
        "title": f"Reminders sent for {len(pending)} pending data requirements",
        "recipients": ["Internal Audit", "Team Lead", "Department Head"],
        "created_at": _now_iso(),
        "read": False,
        "body": (
            f"Pack {pack.get('id')}: {len(pending)} pending · "
            f"{len(recipients)} recipients · "
            f"delivered={sum(1 for d in deliveries if d['status']=='delivered')} "
            f"queued={sum(1 for d in deliveries if d['status']=='queued_email')}"
        ),
    })

    delivered_n = sum(1 for d in deliveries if d["status"] == "delivered")
    queued_n = sum(1 for d in deliveries if d["status"] == "queued_email")
    return {
        "status": "ok",
        "reminder_id": log_doc["id"],
        "pending_count": len(pending),
        "recipient_count": len(recipients),
        "delivered_count": delivered_n,
        "queued_count": queued_n,
        "deliveries": deliveries,
        "pending_preview": pending[:20],
        "source": source,
        "message": (
            f"Reminders processed for {len(pending)} pending items → "
            f"{delivered_n} emailed, {queued_n} queued"
        ),
    }


async def list_data_requirement_reminders(
    db,
    *,
    pack_id: Optional[str] = None,
    limit: int = 20,
) -> List[Dict[str, Any]]:
    query: Dict[str, Any] = {}
    if pack_id:
        query["pack_id"] = pack_id
    cursor = db.ia_data_requirement_reminders.find(query).sort("created_at", -1).limit(limit)
    out = []
    async for doc in cursor:
        doc.pop("_id", None)
        # Trim bulky pending_items in list view
        if doc.get("pending_items") and len(doc["pending_items"]) > 5:
            doc["pending_items"] = doc["pending_items"][:5]
            doc["pending_items_truncated"] = True
        out.append(doc)
    return out


async def send_scheduled_data_requirement_reminders(
    db,
    store: Dict[str, Any],
    users: List[Dict[str, Any]],
) -> Optional[Dict[str, Any]]:
    """Run automated reminders for the live pack (called from outbox worker)."""
    live = await load_live_pack(db, store)
    if not live:
        return {"status": "noop", "message": "No live IA Scope pack"}
    return await send_data_requirement_reminders(
        db,
        store,
        pack=live,
        users=users,
        actor={"email": "scheduler", "name": "Automated Reminder"},
        source="scheduled",
    )

