"""Excel ingestion pipeline for Main.xlsx, PPT.xlsx, and Partywise.xlsx."""
from __future__ import annotations

import hashlib
import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import pandas as pd

UPLOAD_ROOT = Path(__file__).parent / "uploads"
UPLOAD_ROOT.mkdir(exist_ok=True)

FILE_TYPES = ("main", "ppt", "partywise")

ENTITY_NAME_TO_CODE = {
    "Phoenix Palladium": "PP",
    "PMC Mumbai": "PMM",
    "PMC Pune": "PMP",
    "PMC Bangalore": "PMB",
    "PMC Chennai": "PMC",
    "Palladium Chennai": "PCH",
    "Phoenix Palassio": "PPA",
    "PUL": "PUL",
    "PUB": "PUB",
    "Palladium Ahmedabad": "PAH",
    "Phoenix Citadel": "PCI",
    "Mall of Asia": "MOA",
    "Mall of Millennium": "MOM",
}

ENTITY_CODE_TO_NAME = {v: k for k, v in ENTITY_NAME_TO_CODE.items()}
ENTITY_CODES = set(ENTITY_NAME_TO_CODE.values())

# Ageing bucket aliases shared by Main / Partywise / PPT headers
AGEING_FIELD_ALIASES: Dict[str, List[str]] = {
    "b_0_30": [
        "ageing in days (0 to 30)",
        "0 to 30",
        "0-30",
        "0_30",
        "b_0_30",
    ],
    "b_31_60": [
        "ageing in days (31 - 60)",
        "ageing in days (31-60)",
        "ageing in days (31 to 60)",
        "31 - 60",
        "31 to 60",
        "31-60",
        "31_60",
        "b_31_60",
    ],
    "b_61_90": [
        "ageing in days (61 - 90)",
        "ageing in days (61-90)",
        "ageing in days (61 to 90)",
        "61 - 90",
        "61 to 90",
        "61-90",
        "61_90",
        "b_61_90",
    ],
    "b_91_180": [
        "ageing in days (91 to 180)",
        "ageing in days (91-180)",
        "91 to 180",
        "91-180",
        "91_180",
        "b_91_180",
    ],
    "b_181_360": [
        "ageing in days (181 to 360)",
        "ageing in days (181-360)",
        "181 to 360",
        "181-360",
        "181_360",
        "b_181_360",
    ],
    "b_361_730": [
        "ageing in days (361 to 730)",
        "ageing in days (361-730)",
        "361 to 730",
        "361-730",
        "361_730",
        "b_361_730",
    ],
    "b_above_730": [
        "ageing in days (above 730)",
        "above 730",
        "above730",
        ">730",
        "b_above_730",
    ],
}

# Target DB field -> list of acceptable Excel header aliases (lowercased)
PARTY_FIELD_ALIASES: Dict[str, List[str]] = {
    "entity": ["entity name", "entity", "unit", "mall", "entity code"],
    "party": ["brand / retailer name / tenant name", "brand/ retailer name/ tenant name", "party", "tenant", "brand"],
    "tcode": ["tcode", "t code", "t-code", "customer code"],
    **AGEING_FIELD_ALIASES,
    "total": ["total", "gross total", "total outstanding"],
    "prepayment": ["prepayments", "prepayment", "prepay"],
    "security_deposit": ["sd", "security deposit", "security_deposit"],
    "net_os": ["net o/s", "net os", "net_os", "net outstanding"],
    "provision": ["provision"],
    "net_after_provision": ["net off provision", "net after provision", "net_after_provision"],
    "consider": ["consider/no consider", "consider", "consideration"],
    "ia_remark": ["group ia remarks", "ia remark", "ia_remark", "group ia remark"],
    "reason": ["reason why amount is outstanding", "reason", "management reason"],
}

MAIN_FIELD_ALIASES: Dict[str, List[str]] = {
    "entity_name": ["unit", "entity name", "entity", "mall"],
    **AGEING_FIELD_ALIASES,
    "total": ["total"],
    "prepayment": ["prepay", "prepayment", "prepayments"],
    "gross": ["gross", "gross total"],
}

# Canonical Main.xlsx ageing sub-headers -> display label used in mapping UI / aliases
MAIN_AGEING_DISPLAY: Dict[str, str] = {
    "0 to 30": "Ageing in days (0 to 30)",
    "0-30": "Ageing in days (0 to 30)",
    "31-60": "Ageing in days (31 - 60)",
    "31 - 60": "Ageing in days (31 - 60)",
    "31 to 60": "Ageing in days (31 - 60)",
    "61-90": "Ageing in days (61 - 90)",
    "61 - 90": "Ageing in days (61 - 90)",
    "61 to 90": "Ageing in days (61 - 90)",
    "91 to 180": "Ageing in days (91 to 180)",
    "91-180": "Ageing in days (91 to 180)",
    "181 to 360": "Ageing in days (181 to 360)",
    "181-360": "Ageing in days (181 to 360)",
    "361 to 730": "Ageing in days (361 to 730)",
    "361-730": "Ageing in days (361 to 730)",
    "above 730": "Ageing in days (Above 730)",
}

REQUIRED_PARTY_FIELDS = ["entity", "party", "tcode", "total", "net_os", "net_after_provision"]

INGESTION_SESSIONS: Dict[str, Dict[str, Any]] = {}


def is_considered(party: Dict[str, Any]) -> bool:
    """Excel 'Consider/No consider' — only exact 'Consider' is in the managed net portfolio.

    Rows marked e.g. 'Not consider as Net Os is NIL' still contribute to gross Total
    Debtor Ageing (Main.xlsx / Partywise Total) but must be excluded from Net O/S,
    Provision, and Net-after-Provision KPIs or those sums go deeply negative.
    """
    return str(party.get("consider") or "").strip().lower() == "consider"


def considered_parties(parties: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return [p for p in parties if is_considered(p)]


def _norm_header(value: Any) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    return re.sub(r"\s+", " ", str(value).strip().lower())


def _safe_float(value: Any) -> float:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return 0.0
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _safe_str(value: Any) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    return str(value).strip()


def _safe_column_name(value: Any) -> str:
    s = _safe_str(value)
    return s if s and not s.lower().startswith("unnamed") else ""


def _json_safe(value: Any) -> Any:
    """Recursively replace NaN/Inf so FastAPI can serialize responses."""
    if isinstance(value, dict):
        return {k: _json_safe(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_json_safe(v) for v in value]
    if isinstance(value, float):
        if pd.isna(value) or value in (float("inf"), float("-inf")):
            return None
        return value
    return value


def normalize_entity(value: Any) -> str:
    raw = _safe_str(value)
    if not raw:
        return ""
    if raw in ENTITY_CODES:
        return raw
    if raw in ENTITY_NAME_TO_CODE:
        return ENTITY_NAME_TO_CODE[raw]
    for name, code in ENTITY_NAME_TO_CODE.items():
        if name.lower() == raw.lower():
            return code
    return raw


def entity_display(code: str) -> str:
    return ENTITY_CODE_TO_NAME.get(code, code)


def detect_party_header_row(df: pd.DataFrame) -> int:
    for idx in range(min(20, len(df))):
        row = [_norm_header(v) for v in df.iloc[idx].tolist()]
        if "entity name" in row or ("entity" in row and "tcode" in row):
            return idx
    return 7


def build_column_mapping(columns: List[str], alias_map: Dict[str, List[str]]) -> Dict[str, Any]:
    normalized = {_norm_header(c): c for c in columns if _norm_header(c)}
    mapping: Dict[str, Optional[str]] = {}
    matched: List[Dict[str, str]] = []
    unmapped_excel: List[str] = []
    missing_required: List[str] = []

    used_excel_cols: set = set()
    for target, aliases in alias_map.items():
        found = None
        for alias in aliases:
            if alias in normalized:
                found = normalized[alias]
                break
        if not found:
            for col_norm, col_orig in normalized.items():
                if col_orig in used_excel_cols:
                    continue
                if any(alias in col_norm for alias in aliases):
                    found = col_orig
                    break
        mapping[target] = found
        if found:
            matched.append({"db_field": target, "excel_column": found, "status": "mapped"})
            used_excel_cols.add(found)
        else:
            matched.append({"db_field": target, "excel_column": None, "status": "missing"})
            if target in REQUIRED_PARTY_FIELDS:
                missing_required.append(target)

    for col in columns:
        if col and col not in used_excel_cols and _norm_header(col) and not str(col).startswith("Unnamed"):
            unmapped_excel.append(col)

    return {
        "mapping": mapping,
        "matched": matched,
        "unmapped_excel_columns": unmapped_excel,
        "missing_required": missing_required,
        "coverage_pct": round(
            100 * len([m for m in matched if m["status"] == "mapped"]) / max(1, len(alias_map)), 1
        ),
    }


def parse_party_sheet(df_raw: pd.DataFrame, source: str) -> Dict[str, Any]:
    header_row = detect_party_header_row(df_raw)
    df = df_raw.iloc[header_row + 1 :].copy()
    df.columns = df_raw.iloc[header_row].tolist()
    df = df.dropna(how="all")
    mapping_info = build_column_mapping(list(df.columns), PARTY_FIELD_ALIASES)
    records: List[Dict[str, Any]] = []
    issues: List[Dict[str, Any]] = []

    for idx, row in df.iterrows():
        rec: Dict[str, Any] = {"_source": source, "_row": int(idx) + 1}
        for field, col in mapping_info["mapping"].items():
            if not col:
                rec[field] = "" if field in ("consider", "ia_remark", "reason", "party", "entity") else 0.0
                continue
            val = row.get(col)
            if field == "entity":
                rec[field] = normalize_entity(val)
            elif field in ("party", "consider", "ia_remark", "reason"):
                rec[field] = _safe_str(val)
            elif field == "tcode":
                rec[field] = _safe_str(val) or ""
            else:
                rec[field] = _safe_float(val)

        if not rec.get("party") and not rec.get("entity"):
            continue
        if not rec.get("tcode"):
            issues.append({"row": rec["_row"], "type": "missing_tcode", "party": rec.get("party")})

        bucket_sum = sum(rec.get(k, 0) or 0 for k in (
            "b_0_30", "b_31_60", "b_61_90", "b_91_180", "b_181_360", "b_361_730", "b_above_730"
        ))
        total = rec.get("total") or 0
        if total and abs(bucket_sum - total) > max(1.0, abs(total) * 0.02):
            issues.append({
                "row": rec["_row"],
                "type": "bucket_total_mismatch",
                "party": rec.get("party"),
                "bucket_sum": round(bucket_sum, 2),
                "total": round(total, 2),
            })

        calc_net = (rec.get("total") or 0) - (rec.get("prepayment") or 0) - (rec.get("security_deposit") or 0)
        if rec.get("net_os") and abs(calc_net - rec["net_os"]) > max(1.0, abs(rec["net_os"]) * 0.02):
            issues.append({
                "row": rec["_row"],
                "type": "net_os_mismatch",
                "party": rec.get("party"),
                "expected": round(calc_net, 2),
                "actual": round(rec["net_os"], 2),
            })

        records.append(rec)

    return {
        "header_row": header_row,
        "columns": [_safe_column_name(c) for c in df.columns if _safe_column_name(c)],
        "mapping": mapping_info,
        "records": records,
        "row_count": len(records),
        "issues": issues[:200],
    }


def _build_main_headers(parent_row: List[Any], child_row: List[Any]) -> List[str]:
    """Combine Main.xlsx dual header rows into mapping-friendly column names.

    Row layout (typical):
      parent: Unit | Ageing in days | … | Prepay | Gross
      child:  (blank) | 0 to 30 | 31-60 | … | Above 730 | Total | (blank) | (blank)
    Ageing children become e.g. "Ageing in days (0 to 30)".
    """
    width = max(len(parent_row), len(child_row))
    headers: List[str] = []
    last_parent = ""
    for i in range(width):
        parent = _safe_str(parent_row[i] if i < len(parent_row) else None)
        child = _safe_str(child_row[i] if i < len(child_row) else None)
        if parent:
            last_parent = parent

        parent_norm = _norm_header(last_parent)
        child_norm = _norm_header(child)

        if child_norm in ("total", "prepay", "prepayment", "prepayments", "gross"):
            headers.append(child if child else parent)
            continue
        if parent_norm in ("unit", "prepay", "prepayment", "prepayments", "gross") and not child:
            headers.append(parent)
            continue
        if parent_norm == "ageing in days" or (child_norm and parent_norm.startswith("ageing")):
            display = MAIN_AGEING_DISPLAY.get(child_norm)
            if display:
                headers.append(display)
            elif child:
                headers.append(f"Ageing in days ({child})")
            else:
                headers.append(parent or f"col_{i}")
            continue
        if child:
            headers.append(child)
        elif parent:
            headers.append(parent)
        else:
            headers.append(f"col_{i}")
    return headers


def parse_main_sheet(df_raw: pd.DataFrame) -> Dict[str, Any]:
    # Dual header: group labels on row 5, ageing buckets on row 6; data from row 7
    parent_row = df_raw.iloc[5].tolist()
    child_row = df_raw.iloc[6].tolist()
    headers = _build_main_headers(parent_row, child_row)
    df = df_raw.iloc[7:].copy()
    df.columns = headers
    df = df.dropna(how="all")

    mapping_info = build_column_mapping(list(df.columns), MAIN_FIELD_ALIASES)
    records = []
    for idx, row in df.iterrows():
        entity_col = mapping_info["mapping"].get("entity_name")
        name = _safe_str(row.get(entity_col) if entity_col else None)
        if not name or name.lower().startswith("total"):
            continue
        rec: Dict[str, Any] = {
            "_row": int(idx) + 1,
            "entity_name": name,
            "entity_code": normalize_entity(name),
        }
        for field in (
            "b_0_30", "b_31_60", "b_61_90", "b_91_180", "b_181_360", "b_361_730", "b_above_730",
            "total", "prepayment", "gross",
        ):
            col = mapping_info["mapping"].get(field)
            rec[field] = _safe_float(row.get(col) if col else None)
        records.append(rec)

    return {
        "header_row": 5,
        "columns": [_safe_column_name(c) for c in df.columns if _safe_column_name(c)],
        "mapping": mapping_info,
        "records": records,
        "row_count": len(records),
        "issues": [],
    }


def parse_excel_file(path: Path, file_type: str) -> Dict[str, Any]:
    sheet = {"main": "Main", "ppt": "PPT", "partywise": "Partywise"}.get(file_type, 0)
    df_raw = pd.read_excel(path, sheet_name=sheet, header=None)
    if file_type == "main":
        parsed = parse_main_sheet(df_raw)
    else:
        parsed = parse_party_sheet(df_raw, file_type)
    parsed["file_type"] = file_type
    parsed["filename"] = path.name
    return parsed


def create_session() -> str:
    sid = f"ING-{uuid.uuid4().hex[:8].upper()}"
    INGESTION_SESSIONS[sid] = {
        "id": sid,
        "status": "created",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "files": {},
        "validation": None,
        "committed_at": None,
    }
    (UPLOAD_ROOT / sid).mkdir(exist_ok=True)
    return sid


def save_upload(session_id: str, file_type: str, filename: str, content: bytes) -> Dict[str, Any]:
    if file_type not in FILE_TYPES:
        raise ValueError(f"Invalid file type: {file_type}")
    session = INGESTION_SESSIONS.get(session_id)
    if not session:
        raise ValueError("Session not found")

    dest = UPLOAD_ROOT / session_id / f"{file_type}_{filename}"
    dest.write_bytes(content)
    digest = hashlib.sha256(content).hexdigest()
    parsed = parse_excel_file(dest, file_type)
    session["files"][file_type] = {
        "filename": filename,
        "path": str(dest),
        "sha256": digest,
        "size": len(content),
        "parsed": parsed,
        "uploaded_at": datetime.now(timezone.utc).isoformat(),
    }
    session["status"] = "uploaded"
    session["validation"] = None
    return session["files"][file_type]


def get_mapping_report(session_id: str) -> Dict[str, Any]:
    session = INGESTION_SESSIONS.get(session_id)
    if not session:
        raise ValueError("Session not found")
    report = {"session_id": session_id, "files": {}, "recommended_source": None}
    for ft, meta in session["files"].items():
        parsed = meta["parsed"]
        report["files"][ft] = {
            "filename": meta["filename"],
            "row_count": parsed["row_count"],
            "header_row": parsed.get("header_row"),
            "columns_detected": parsed.get("columns", []),
            "mapping": parsed["mapping"],
        }
    if "partywise" in session["files"]:
        report["recommended_source"] = "partywise"
    elif "ppt" in session["files"]:
        report["recommended_source"] = "ppt"
    return _json_safe(report)


def _sample_field_values(records: List[Dict[str, Any]], field: str, limit: int = 3) -> List[Any]:
    values: List[Any] = []
    for rec in records:
        if field not in rec:
            continue
        val = rec.get(field)
        if val is None or val == "" or val == 0 or val == 0.0:
            continue
        values.append(val)
        if len(values) >= limit:
            break
    if values:
        return values
    # Fall back to raw first values (including blanks/zeros) so the UI still shows the flow
    for rec in records[:limit]:
        if field in rec:
            values.append(rec.get(field))
    return values


def build_validation_snapshot(session: Dict[str, Any], sample_limit: int = 5) -> Dict[str, Any]:
    """Excel → DB column flow + sample rows for the Review step."""
    files: List[Dict[str, Any]] = []
    for ft, meta in session.get("files", {}).items():
        parsed = meta["parsed"]
        mapping_info = parsed.get("mapping") or {}
        records = parsed.get("records") or []
        matched = mapping_info.get("matched") or []
        column_flows = []
        for item in matched:
            db_field = item.get("db_field")
            excel_col = item.get("excel_column")
            column_flows.append({
                "excel_column": excel_col,
                "db_field": db_field,
                "status": item.get("status") or ("mapped" if excel_col else "missing"),
                "sample_values": _sample_field_values(records, db_field) if db_field else [],
            })
        preview_fields = [f["db_field"] for f in column_flows if f.get("status") == "mapped"]
        sample_rows = []
        for rec in records[:sample_limit]:
            row = {field: rec.get(field) for field in preview_fields}
            # Keep useful identity keys even if not in mapped list
            for key in ("entity_name", "entity_code", "entity", "party", "tcode", "_row"):
                if key in rec and key not in row:
                    row[key] = rec.get(key)
            sample_rows.append(row)
        mapped_n = sum(1 for f in column_flows if f.get("status") == "mapped")
        files.append({
            "file_type": ft,
            "filename": meta.get("filename"),
            "row_count": parsed.get("row_count") or len(records),
            "header_row": parsed.get("header_row"),
            "columns_detected": parsed.get("columns") or [],
            "coverage_pct": mapping_info.get("coverage_pct") or 0,
            "mapped_fields": mapped_n,
            "total_fields": len(column_flows),
            "unmapped_excel_columns": mapping_info.get("unmapped_excel_columns") or [],
            "missing_required": mapping_info.get("missing_required") or [],
            "column_flows": column_flows,
            "sample_rows": sample_rows,
        })
    return {
        "files": files,
        "file_count": len(files),
        "total_rows": sum(f["row_count"] for f in files),
    }


def _build_summary_detail(
    session: Dict[str, Any],
    *,
    source: Optional[str],
    avg_cov: float,
    ready: bool,
    score: int,
    quality: Dict[str, Any],
) -> Dict[str, Any]:
    """Structured validation narrative for the Review UI."""
    file_lines = []
    for ft, meta in session.get("files", {}).items():
        cov = meta["parsed"]["mapping"].get("coverage_pct") or 0
        rows = meta["parsed"].get("row_count") or 0
        file_lines.append({
            "file_type": ft,
            "filename": meta.get("filename"),
            "rows": rows,
            "coverage_pct": cov,
            "role": (
                "party_source" if ft == source
                else "entity_summary" if ft == "main"
                else "supporting"
            ),
        })
    checklist = [
        {
            "id": "files_uploaded",
            "label": "Excel file(s) staged in session",
            "ok": bool(session.get("files")),
            "detail": f"{len(session.get('files') or {})} file(s)",
        },
        {
            "id": "mapping_coverage",
            "label": "Column mapping coverage ≥ 90%",
            "ok": avg_cov >= 90,
            "detail": f"{avg_cov}% average",
        },
        {
            "id": "party_source",
            "label": "Party-level source present (Partywise or PPT)",
            "ok": bool(source),
            "detail": source.upper() if source else "Missing — commit blocked",
        },
        {
            "id": "dq_gate",
            "label": "DQ formula identity gate clear",
            "ok": not quality.get("dq_blocked"),
            "detail": (
                "Blocked" if quality.get("dq_blocked")
                else quality.get("dq_gate_status") or ("n/a (no party source)" if not source else "pass")
            ),
        },
        {
            "id": "ready_to_commit",
            "label": "Ready to write to live database",
            "ok": ready,
            "detail": "Yes" if ready else "No — staging only",
        },
    ]
    headline = (
        f"Validation score {score}/100 · {len(session.get('files') or {})} file(s) · "
        f"avg mapping {avg_cov}% · "
        + ("ready to commit." if ready else "not ready to commit (staging review).")
    )
    return {
        "headline": headline,
        "files": file_lines,
        "checklist": checklist,
        "notes": [
            "Mapped Excel columns are transformed into database fields shown in the snapshot below.",
            "Nothing is written to the live store until Push to database succeeds.",
        ],
    }


def _aggregate_parties_by_entity(parties: List[Dict[str, Any]]) -> Dict[str, Dict[str, float]]:
    agg: Dict[str, Dict[str, float]] = {}
    for p in parties:
        code = p.get("entity") or ""
        agg.setdefault(code, {"total": 0.0, "net_os": 0.0, "net_after_provision": 0.0, "parties": 0})
        agg[code]["total"] += p.get("total") or 0
        agg[code]["net_os"] += p.get("net_os") or 0
        agg[code]["net_after_provision"] += p.get("net_after_provision") or 0
        agg[code]["parties"] += 1
    return agg


def validate_session(session_id: str) -> Dict[str, Any]:
    session = INGESTION_SESSIONS.get(session_id)
    if not session:
        raise ValueError("Session not found")
    if not session["files"]:
        raise ValueError("No files uploaded")

    mapping_report = get_mapping_report(session_id)
    snapshot = build_validation_snapshot(session)
    source = "partywise" if "partywise" in session["files"] else "ppt" if "ppt" in session["files"] else None
    if not source:
        # Allow mapping/review for Main-only (or any non-party upload). Never commit without a party file.
        file_summaries = {
            ft: {
                "filename": meta["filename"],
                "row_count": meta["parsed"]["row_count"],
                "mapping_coverage_pct": meta["parsed"]["mapping"].get("coverage_pct"),
                "mapped_fields": sum(
                    1 for m in (meta["parsed"]["mapping"].get("matched") or [])
                    if m.get("status") == "mapped"
                ),
                "total_fields": len(meta["parsed"]["mapping"].get("matched") or []),
                "unmapped_excel_columns": meta["parsed"]["mapping"].get("unmapped_excel_columns") or [],
            }
            for ft, meta in session["files"].items()
        }
        coverages = [
            float(meta["parsed"]["mapping"].get("coverage_pct") or 0)
            for meta in session["files"].values()
        ]
        avg_cov = round(sum(coverages) / len(coverages), 1) if coverages else 0.0
        score = max(0, int(avg_cov * 0.5))
        quality = {
            "total_rows": sum(v["row_count"] for v in file_summaries.values()),
            "mapping_coverage_pct": avg_cov,
            "party_source_present": False,
            "dq_blocked": False,
            "dq_gate_status": None,
        }
        issues = [
            {
                "severity": "critical",
                "message": (
                    "Party-level file missing: upload Partywise.xlsx (preferred) or PPT.xlsx "
                    "before commit. You can still review column mapping and the Excel→DB snapshot below."
                ),
            }
        ]
        for ft, meta in session["files"].items():
            missing = meta["parsed"]["mapping"].get("missing_required") or []
            for field in missing:
                issues.append({
                    "severity": "warn",
                    "message": f"{ft}: required field not mapped: {field}",
                })
            cov = meta["parsed"]["mapping"].get("coverage_pct") or 0
            issues.append({
                "severity": "info",
                "message": (
                    f"{meta['filename']}: {meta['parsed']['row_count']} rows parsed, "
                    f"{cov}% columns mapped to database fields."
                ),
            })
        summary_detail = _build_summary_detail(
            session,
            source=None,
            avg_cov=avg_cov,
            ready=False,
            score=score,
            quality=quality,
        )
        report = {
            "session_id": session_id,
            "status": "fail",
            "overall_score": score,
            "ready_to_commit": False,
            "summary": summary_detail["headline"],
            "summary_detail": summary_detail,
            "source_file": None,
            "files": file_summaries,
            "mapping": mapping_report,
            "mapping_snapshot": snapshot,
            "quality": quality,
            "reconciliation": {},
            "issues": issues,
            "dq_gate": None,
            "dq_critical_samples": [],
            "sample_parties": [],
            "sample_main": [
                r for r in (
                    (session["files"].get("main") or {}).get("parsed", {}).get("records") or []
                )[:5]
            ],
        }
        session["validation"] = report
        session["status"] = "validated"
        session["parties_normalized"] = []
        session["party_source"] = None
        return _json_safe(report)

    party_parsed = session["files"][source]["parsed"]
    parties = party_parsed["records"]
    mapping = party_parsed["mapping"]
    issues: List[Dict[str, Any]] = []
    quality = {
        "total_rows": len(parties),
        "missing_reason": sum(1 for p in parties if not (p.get("reason") or "").strip()),
        "missing_ia_remark": sum(1 for p in parties if not (p.get("ia_remark") or "").strip()),
        "missing_tcode": sum(1 for p in parties if not (p.get("tcode") or "").strip()),
        "zero_total_rows": sum(1 for p in parties if not (p.get("total") or 0)),
        "parse_issues": len(party_parsed.get("issues") or []),
        "mapping_coverage_pct": mapping.get("coverage_pct", 0),
        "missing_required_fields": mapping.get("missing_required", []),
        "party_source_present": True,
    }

    if mapping.get("missing_required"):
        for field in mapping["missing_required"]:
            issues.append({"severity": "critical", "message": f"Required field not mapped: {field}"})

    tcode_seen: Dict[str, int] = {}
    for p in parties:
        key = f"{p.get('entity')}|{p.get('tcode')}"
        tcode_seen[key] = tcode_seen.get(key, 0) + 1
    dupes = [k for k, v in tcode_seen.items() if v > 1]
    quality["duplicate_tcode_keys"] = len(dupes)
    if dupes:
        issues.append({"severity": "warn", "message": f"{len(dupes)} duplicate entity+tcode combinations found"})

    reconciliation: Dict[str, Any] = {}
    if "main" in session["files"]:
        main_records = session["files"]["main"]["parsed"]["records"]
        party_by_entity = _aggregate_parties_by_entity(parties)
        rows = []
        for m in main_records:
            code = m["entity_code"]
            agg = party_by_entity.get(code, {})
            party_total = agg.get("total", 0)
            main_total = m.get("total") or 0
            variance = party_total - main_total
            variance_pct = (abs(variance) / main_total * 100) if main_total else 0
            status = "match" if variance_pct <= 2 else "warn" if variance_pct <= 10 else "fail"
            rows.append({
                "entity_code": code,
                "entity_name": m["entity_name"],
                "main_total": round(main_total, 2),
                "partywise_total": round(party_total, 2),
                "variance": round(variance, 2),
                "variance_pct": round(variance_pct, 2),
                "status": status,
                "party_count": agg.get("parties", 0),
            })
            if status != "match":
                issues.append({
                    "severity": "warn" if status == "warn" else "critical",
                    "message": f"Entity {m['entity_name']}: Main total vs Partywise aggregate variance {variance_pct:.1f}%",
                })
        reconciliation["main_vs_partywise"] = rows

    if "ppt" in session["files"] and source == "partywise":
        ppt_records = session["files"]["ppt"]["parsed"]["records"]
        ppt_keys = {(normalize_entity(p.get("entity")), _safe_str(p.get("tcode"))) for p in ppt_records}
        party_keys = {(p.get("entity"), _safe_str(p.get("tcode"))) for p in parties}
        missing_in_partywise = len(ppt_keys - party_keys)
        quality["ppt_rows"] = len(ppt_records)
        quality["ppt_missing_in_partywise"] = missing_in_partywise
        reconciliation["ppt_subset_check"] = {
            "ppt_rows": len(ppt_records),
            "missing_in_partywise": missing_in_partywise,
            "coverage_pct": round(100 * (1 - missing_in_partywise / max(1, len(ppt_keys))), 1),
        }
        if missing_in_partywise:
            issues.append({"severity": "warn", "message": f"{missing_in_partywise} PPT rows not found in Partywise register"})

    score = 100
    score -= len(mapping.get("missing_required", [])) * 15
    score -= min(30, quality["parse_issues"])
    score -= min(15, quality["duplicate_tcode_keys"])
    if reconciliation.get("main_vs_partywise"):
        fails = sum(1 for r in reconciliation["main_vs_partywise"] if r["status"] == "fail")
        score -= fails * 5

    # Deterministic formula DQ gate (Phase 1) — critical mismatches block commit
    formula_summary = {"critical": 0, "warn": 0, "info": 0, "blocked": False, "gate_status": "pass"}
    formula_criticals: List[Dict[str, Any]] = []
    try:
        from dq_service import audit_parties
        formula = audit_parties(parties, source="ingestion_validate")
        formula_summary = formula["summary"]
        formula_criticals = [e for e in formula["exceptions"] if e.get("severity") == "critical"][:25]
        quality["formula_critical"] = formula_summary.get("critical", 0)
        quality["formula_warn"] = formula_summary.get("warn", 0)
        quality["dq_gate_status"] = formula_summary.get("gate_status")
        if formula_summary.get("blocked"):
            score -= min(40, formula_summary["critical"] * 2)
            issues.append({
                "severity": "critical",
                "message": (
                    f"DQ formula gate blocked: {formula_summary['critical']} critical identity breaks "
                    "(bucket total / net O/s / residual). Fix source Excel before commit."
                ),
            })
    except Exception as exc:  # pragma: no cover
        quality["formula_audit_error"] = str(exc)

    score = max(0, min(100, score))

    status = "pass" if score >= 80 and not mapping.get("missing_required") else "warn" if score >= 60 else "fail"
    ready = (
        score >= 60
        and not mapping.get("missing_required")
        and len(parties) > 0
        and not formula_summary.get("blocked")
    )

    quality["dq_blocked"] = bool(formula_summary.get("blocked"))
    coverages = [
        float(meta["parsed"]["mapping"].get("coverage_pct") or 0)
        for meta in session["files"].values()
    ]
    avg_cov = round(sum(coverages) / len(coverages), 1) if coverages else float(mapping.get("coverage_pct") or 0)
    summary_detail = _build_summary_detail(
        session,
        source=source,
        avg_cov=avg_cov,
        ready=ready,
        score=score,
        quality=quality,
    )
    issues.append({
        "severity": "info",
        "message": (
            f"{len(parties)} parties from {source.upper()} · mapping coverage "
            f"{mapping.get('coverage_pct', 0)}% · DQ gate {formula_summary.get('gate_status')}."
        ),
    })

    report = {
        "session_id": session_id,
        "status": status,
        "overall_score": score,
        "ready_to_commit": ready,
        "summary": summary_detail["headline"],
        "summary_detail": summary_detail,
        "source_file": source,
        "dq_gate": formula_summary,
        "dq_critical_samples": formula_criticals,
        "files": {
            ft: {
                "filename": meta["filename"],
                "row_count": meta["parsed"]["row_count"],
                "mapping_coverage_pct": meta["parsed"]["mapping"].get("coverage_pct"),
                "mapped_fields": sum(
                    1 for m in (meta["parsed"]["mapping"].get("matched") or [])
                    if m.get("status") == "mapped"
                ),
                "total_fields": len(meta["parsed"]["mapping"].get("matched") or []),
                "unmapped_excel_columns": meta["parsed"]["mapping"].get("unmapped_excel_columns") or [],
            }
            for ft, meta in session["files"].items()
        },
        "mapping": get_mapping_report(session_id),
        "mapping_snapshot": snapshot,
        "quality": quality,
        "reconciliation": reconciliation,
        "issues": issues[:50],
        "sample_parties": parties[:5],
        "sample_main": [
            r for r in (
                (session["files"].get("main") or {}).get("parsed", {}).get("records") or []
            )[:5]
        ],
    }
    session["validation"] = report
    session["status"] = "validated"
    session["parties_normalized"] = parties
    session["party_source"] = source
    return _json_safe(report)


def parties_for_commit(session_id: str) -> List[Dict[str, Any]]:
    session = INGESTION_SESSIONS.get(session_id)
    if not session:
        raise ValueError("Session not found")
    if not session.get("validation", {}).get("ready_to_commit"):
        raise ValueError("Session not validated or not ready to commit")
    return session.get("parties_normalized") or []


def get_schema() -> Dict[str, Any]:
    return {
        "file_types": [
            {
                "id": "main",
                "label": "Main.xlsx",
                "description": "Entity-level ageing summary (13 malls/units)",
                "sheet": "Main",
                "required": False,
            },
            {
                "id": "ppt",
                "label": "PPT.xlsx",
                "description": "Presentation party register (~307 parties)",
                "sheet": "PPT",
                "required": False,
            },
            {
                "id": "partywise",
                "label": "Partywise.xlsx",
                "description": "Full party-wise ageing register (~4000 parties)",
                "sheet": "Partywise",
                "required": True,
            },
        ],
        "party_fields": [{"field": k, "aliases": v} for k, v in PARTY_FIELD_ALIASES.items()],
        "main_fields": [{"field": k, "aliases": v} for k, v in MAIN_FIELD_ALIASES.items()],
        "entity_map": ENTITY_NAME_TO_CODE,
    }
