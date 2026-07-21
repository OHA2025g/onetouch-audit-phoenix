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

# Target DB field -> list of acceptable Excel header aliases (lowercased)
PARTY_FIELD_ALIASES: Dict[str, List[str]] = {
    "entity": ["entity name", "entity", "unit", "mall", "entity code"],
    "party": ["brand / retailer name / tenant name", "brand/ retailer name/ tenant name", "party", "tenant", "brand"],
    "tcode": ["tcode", "t code", "t-code", "customer code"],
    "b_0_30": ["0 to 30", "0-30", "0_30", "b_0_30"],
    "b_31_60": ["31 to 60", "31-60", "31_60", "b_31_60"],
    "b_61_90": ["61 to 90", "61-90", "61_90", "b_61_90"],
    "b_91_180": ["91 to 180", "91-180", "91_180", "b_91_180"],
    "b_181_360": ["181 to 360", "181-360", "181_360", "b_181_360"],
    "b_361_730": ["361 to 730", "361-730", "361_730", "b_361_730"],
    "b_above_730": ["above 730", "above730", "b_above_730", ">730"],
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
    "b_0_30": ["0 to 30", "0-30"],
    "b_31_60": ["31-60", "31 to 60"],
    "b_61_90": ["61-90", "61 to 90"],
    "b_91_180": ["91 to 180", "91-180"],
    "b_181_360": ["181 to 360", "181-360"],
    "b_361_730": ["361 to 730", "361-730"],
    "b_above_730": ["above 730", "above 730"],
    "total": ["total"],
    "prepayment": ["prepay", "prepayment", "prepayments"],
    "gross": ["gross", "gross total"],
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


def parse_main_sheet(df_raw: pd.DataFrame) -> Dict[str, Any]:
    # Header buckets on row 6, entity names from row 7
    header = df_raw.iloc[6].tolist()
    df = df_raw.iloc[7:].copy()
    df.columns = header
    df = df.dropna(how="all")
    rename_map = {}
    cols = list(df.columns)
    if cols:
        rename_map[cols[0]] = "entity_name"
    for i, c in enumerate(cols[1:], 1):
        rename_map[c] = f"col_{i}"
    df = df.rename(columns=rename_map)
    # Standardize known positions
    std_cols = ["entity_name", "b_0_30", "b_31_60", "b_61_90", "b_91_180", "b_181_360", "b_361_730", "b_above_730", "total", "prepayment", "gross"]
    if len(df.columns) >= len(std_cols):
        df.columns = std_cols[: len(df.columns)]

    mapping_info = build_column_mapping(list(df.columns), MAIN_FIELD_ALIASES)
    records = []
    for idx, row in df.iterrows():
        name = _safe_str(row.get("entity_name"))
        if not name or name.lower().startswith("total"):
            continue
        rec = {
            "_row": int(idx) + 1,
            "entity_name": name,
            "entity_code": normalize_entity(name),
            "b_0_30": _safe_float(row.get("b_0_30")),
            "b_31_60": _safe_float(row.get("b_31_60")),
            "b_61_90": _safe_float(row.get("b_61_90")),
            "b_91_180": _safe_float(row.get("b_91_180")),
            "b_181_360": _safe_float(row.get("b_181_360")),
            "b_361_730": _safe_float(row.get("b_361_730")),
            "b_above_730": _safe_float(row.get("b_above_730")),
            "total": _safe_float(row.get("total")),
            "prepayment": _safe_float(row.get("prepayment")),
            "gross": _safe_float(row.get("gross")),
        }
        records.append(rec)

    return {
        "header_row": 6,
        "columns": std_cols,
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

    source = "partywise" if "partywise" in session["files"] else "ppt" if "ppt" in session["files"] else None
    if not source:
        report = {
            "session_id": session_id,
            "status": "fail",
            "overall_score": 0,
            "ready_to_commit": False,
            "summary": "Upload Partywise.xlsx or PPT.xlsx for party-level data.",
            "files": {k: {"row_count": v["parsed"]["row_count"]} for k, v in session["files"].items()},
            "mapping": get_mapping_report(session_id),
            "quality": {},
            "reconciliation": {},
            "issues": [{"severity": "critical", "message": "Missing party-level file (Partywise.xlsx or PPT.xlsx)"}],
        }
        session["validation"] = report
        session["status"] = "validated"
        return report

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

    report = {
        "session_id": session_id,
        "status": status,
        "overall_score": score,
        "ready_to_commit": ready,
        "summary": (
            f"{len(parties)} parties from {source.upper()} ready for ingestion. "
            f"Mapping coverage {mapping.get('coverage_pct', 0)}%. "
            f"Quality score {score}/100."
            + (
                f" DQ gate BLOCKED ({formula_summary.get('critical')} critical)."
                if formula_summary.get("blocked")
                else f" DQ gate {formula_summary.get('gate_status')}."
            )
        ),
        "source_file": source,
        "dq_gate": formula_summary,
        "dq_critical_samples": formula_criticals,
        "files": {
            ft: {
                "filename": meta["filename"],
                "row_count": meta["parsed"]["row_count"],
                "mapping_coverage_pct": meta["parsed"]["mapping"].get("coverage_pct"),
            }
            for ft, meta in session["files"].items()
        },
        "mapping": get_mapping_report(session_id),
        "quality": quality,
        "reconciliation": reconciliation,
        "issues": issues[:50],
        "sample_parties": parties[:5],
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
