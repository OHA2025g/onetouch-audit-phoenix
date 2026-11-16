"""Prior-year / prior-quarter Internal Audit report library (Operational Work Step 0).

Uploads Sample-1 style PDFs, keeps them as a maintained archive, and derives
trend, risk, recurring-issue, and planning signals for the next IA scope.
"""
from __future__ import annotations

import re
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from audit_observation_services import (
    extract_pdf_text,
    extract_report_metadata,
    parse_observations_from_pdf,
)
from evidence_vault import delete_object, put_object, sha256_bytes

RATING_ORDER = ("High", "Medium", "Low", "Recommendatory", "Informative")


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_str(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _new_id() -> str:
    return f"PAR-{uuid.uuid4().hex[:10].upper()}"


def _clip(value: Any, limit: int = 400) -> str:
    text = re.sub(r"\s+", " ", _safe_str(value))
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


def normalize_rating(value: Any) -> str:
    raw = _safe_str(value).lower()
    if raw.startswith("high") or raw in ("h", "critical"):
        return "High"
    if raw.startswith("med"):
        return "Medium"
    if raw.startswith("low"):
        return "Low"
    if raw.startswith("recommend"):
        return "Recommendatory"
    if raw.startswith("inform"):
        return "Informative"
    return "Other" if raw else ""


def infer_period_meta(filename: str, meta_period: str, text_head: str = "") -> Dict[str, Any]:
    blob = "\n".join([filename or "", meta_period or "", (text_head or "")[:2500]])
    period_label = _safe_str(meta_period)
    quarter = None
    year = None

    m = re.search(
        r"(?i)Q\s*([1-4]).{0,16}?FY\s*((?:20)?\d{2})\s*[-–/]\s*((?:20)?\d{2})",
        blob,
    )
    if m:
        quarter = int(m.group(1))
        start = int(m.group(2))
        end = int(m.group(3))
        if start < 100:
            start += 2000
        if end < 100:
            end = (start // 100) * 100 + end
        year = end
        period_label = period_label or f"Q{quarter} FY {start}-{str(end)[2:]}"

    if quarter is None:
        m = re.search(r"(?i)Q\s*([1-4])\s*['’]?\s*((?:20)?\d{2})(?!\d)", blob)
        if m:
            quarter = int(m.group(1))
            year = int(m.group(2))
            if year < 100:
                year += 2000
            period_label = period_label or f"Q{quarter}'{str(year)[2:]}"

    if year is None:
        m = re.search(r"(?i)FY\s*['’]?\s*((?:20)?\d{2})(?:\s*[-–/]\s*((?:20)?\d{2}))?", blob)
        if m:
            start = int(m.group(1))
            if start < 100:
                start += 2000
            end_raw = m.group(2)
            if end_raw:
                end = int(end_raw)
                if end < 100:
                    end = (start // 100) * 100 + end
                year = end
            else:
                year = start
            if not period_label:
                period_label = f"FY{str(year)[2:]}"

    fy = ""
    if year:
        fy = f"{year - 1}-{str(year)[2:]}"
    sort_key = (year or 0) * 10 + (quarter or 0)
    return {
        "period": period_label,
        "fy": fy,
        "quarter": quarter,
        "year": year,
        "period_sort": sort_key,
    }


def _slim_finding(obs: Dict[str, Any], index: int) -> Dict[str, Any]:
    rating = normalize_rating(obs.get("risk_rating"))
    area = _safe_str(obs.get("area")) or "Unspecified"
    title = _safe_str(obs.get("title")) or _clip(obs.get("observation"), 120) or f"Observation {index}"
    return {
        "id": _safe_str(obs.get("id")) or f"F{index}",
        "sr_no": obs.get("sr_no") or index,
        "area": area,
        "title": _clip(title, 180),
        "risk_rating": rating,
        "point_type": _safe_str(obs.get("point_type")),
        "risk_category": _safe_str(obs.get("risk_category")),
        "background": _clip(obs.get("background")),
        "observation": _clip(obs.get("observation")),
        "recommendation": _clip(obs.get("recommendation")),
    }


def _rating_counts(findings: List[Dict[str, Any]]) -> Dict[str, int]:
    counts = {name: 0 for name in (*RATING_ORDER, "Other")}
    for row in findings:
        key = normalize_rating(row.get("risk_rating")) or "Other"
        counts[key] = counts.get(key, 0) + 1
    return counts


_ROOT_CAUSE = (
    r"People\s*&\s*Process|People\s*&\s*System|Process\s*&\s*System|People|Process|System"
)
_RATINGS = r"High|Medium|Low|Recommendatory|Informative"
_POINT = r"New|Repeat"
_AREA_HINTS = (
    "Revenue and receivables",
    "Expenses, vendor management and payables",
    "Statutory Compliance",
    "Statutory compliances",
    "Cash and Bank",
    "Cash & Bank",
    "Book closure",
    "Fixed Assets & CWIP",
    "Fixed assets",
)


def parse_area_wise_findings(text: str) -> List[Dict[str, Any]]:
    """Read the area-wise summary table (Sr / Area / Particulars / Risk / New-Repeat)."""
    clean = re.sub(r"[ \t]+", " ", text or "")
    anchor = re.search(
        r"(?is)sr\.\s*no\.\s+area\s+particulars\s+root cause\s+risk rating",
        clean,
    )
    if not anchor:
        return []
    body = clean[anchor.end():]
    end = re.search(r"(?i)\bdetailed observations\b", body)
    if end:
        body = body[: end.start()]
    flat = re.sub(r"\s+", " ", body)
    hints = sorted(_AREA_HINTS, key=len, reverse=True)
    area_alt = "|".join(re.escape(hint) for hint in hints)
    row_re = re.compile(
        rf"(\d{{1,3}})\s+({area_alt})\s+(.{{12,420}}?)\s+({_ROOT_CAUSE})\s+({_RATINGS})\s+({_POINT})\s+(\d+(?:-\d+)?)",
        re.IGNORECASE,
    )
    findings: List[Dict[str, Any]] = []
    seen = set()
    for match in row_re.finditer(flat):
        sr = int(match.group(1))
        if sr in seen or sr > 200:
            continue
        particulars = re.sub(r"\s+", " ", match.group(3)).strip(" -–")
        if len(particulars) < 12 or re.search(r"(?i)sr\.\s*no\.|area wise summary", particulars):
            continue
        seen.add(sr)
        findings.append({
            "id": f"F{sr}",
            "sr_no": sr,
            "area": re.sub(r"\s+", " ", match.group(2)).strip(),
            "title": _clip(particulars, 180),
            "risk_rating": normalize_rating(match.group(5)),
            "point_type": match.group(6).title(),
            "risk_category": re.sub(r"\s+", " ", match.group(4)).strip(),
            "background": "",
            "observation": _clip(particulars),
            "recommendation": "",
        })
    findings.sort(key=lambda row: row["sr_no"])
    return findings


def _public(doc: Dict[str, Any], *, include_findings: bool = False) -> Dict[str, Any]:
    findings = list(doc.get("findings") or [])
    out = {
        "id": doc.get("id") or doc.get("_id"),
        "title": doc.get("title") or "",
        "entity": doc.get("entity") or "",
        "unit": doc.get("unit") or "",
        "location": doc.get("location") or "",
        "period": doc.get("period") or "",
        "fy": doc.get("fy") or "",
        "quarter": doc.get("quarter"),
        "year": doc.get("year"),
        "period_sort": doc.get("period_sort") or 0,
        "report_no": doc.get("report_no") or "",
        "auditor": doc.get("auditor") or "",
        "final_date": doc.get("final_date") or "",
        "status": doc.get("status") or "active",
        "notes": doc.get("notes") or "",
        "source_filename": doc.get("source_filename") or "",
        "source_sha256": doc.get("source_sha256") or "",
        "finding_count": len(findings),
        "rating_counts": doc.get("rating_counts") or _rating_counts(findings),
        "parse_note": doc.get("parse_note") or "",
        "created_at": doc.get("created_at"),
        "updated_at": doc.get("updated_at"),
        "created_by": doc.get("created_by"),
        "updated_by": doc.get("updated_by"),
    }
    if include_findings:
        out["findings"] = findings
    return out


async def list_prior_reports(
    db,
    *,
    status: Optional[str] = None,
    limit: int = 100,
) -> List[Dict[str, Any]]:
    query: Dict[str, Any] = {}
    if status and status != "all":
        query["status"] = status
    cursor = db.prior_audit_reports.find(query).sort([("period_sort", -1), ("updated_at", -1)]).limit(min(limit, 200))
    items = []
    async for doc in cursor:
        items.append(_public(doc, include_findings=False))
    return items


async def get_prior_report(db, report_id: str) -> Optional[Dict[str, Any]]:
    doc = await db.prior_audit_reports.find_one({"$or": [{"_id": report_id}, {"id": report_id}]})
    if not doc:
        return None
    return _public(doc, include_findings=True)


async def upload_prior_report(
    db,
    *,
    filename: str,
    data: bytes,
    content_type: str,
    user: Dict[str, Any],
) -> Dict[str, Any]:
    if not data:
        raise ValueError("Empty file")
    name = _safe_str(filename) or "prior-audit-report.pdf"
    if not name.lower().endswith(".pdf"):
        raise ValueError("Upload a PDF Internal Audit Report (Sample 1 style)")

    digest = sha256_bytes(data)
    existing = await db.prior_audit_reports.find_one({"source_sha256": digest})
    if existing:
        public = _public(existing, include_findings=True)
        public["already_exists"] = True
        return public

    text = extract_pdf_text(data)
    if len(text.strip()) < 80:
        raise ValueError("Could not extract text from PDF — use a text-based Internal Audit Report")

    meta = extract_report_metadata(text, name)
    period_meta = infer_period_meta(name, meta.get("period") or "", text[:2500])
    summary_rows = parse_area_wise_findings(text)
    if len(summary_rows) >= 5:
        findings = summary_rows[:400]
        parse_note = "Findings taken from the area-wise summary (risk rating and new/repeat)."
    else:
        raw_obs = parse_observations_from_pdf(data)
        findings = [_slim_finding(obs, i + 1) for i, obs in enumerate(raw_obs[:400])]
        parse_note = ""
        if not findings:
            parse_note = "Report stored. Observation blocks were not detected — review entity and period, or re-upload a text-based report."

    report_id = _new_id()
    stored = put_object(
        evidence_id=report_id,
        filename=name,
        data=data,
        content_type=content_type or "application/pdf",
    )
    actor = _safe_str(user.get("email") or user.get("name") or "unknown")
    now = _now_iso()
    entity = meta.get("entity") or ""
    doc = {
        "_id": report_id,
        "id": report_id,
        "title": meta.get("title") or f"Prior Internal Audit — {entity or name}",
        "entity": entity,
        "unit": "",
        "location": meta.get("location") or "",
        "period": period_meta.get("period") or meta.get("period") or "",
        "fy": period_meta.get("fy") or "",
        "quarter": period_meta.get("quarter"),
        "year": period_meta.get("year"),
        "period_sort": period_meta.get("period_sort") or 0,
        "report_no": meta.get("report_no") or "",
        "auditor": meta.get("auditor") or "",
        "final_date": meta.get("final_date") or "",
        "status": "active",
        "notes": "",
        "source_filename": name,
        "source_sha256": stored.get("sha256") or digest,
        "source_content_type": content_type or "application/pdf",
        "source_object_key": stored.get("object_key"),
        "source_storage_backend": stored.get("backend"),
        "source_bucket": stored.get("bucket"),
        "findings": findings,
        "rating_counts": _rating_counts(findings),
        "parse_note": parse_note,
        "created_at": now,
        "updated_at": now,
        "created_by": actor,
        "updated_by": actor,
    }
    await db.prior_audit_reports.insert_one(doc)
    public = _public(doc, include_findings=True)
    public["already_exists"] = False
    return public


async def update_prior_report(
    db,
    report_id: str,
    patch: Dict[str, Any],
    user: Dict[str, Any],
) -> Dict[str, Any]:
    doc = await db.prior_audit_reports.find_one({"$or": [{"_id": report_id}, {"id": report_id}]})
    if not doc:
        raise ValueError("Prior audit report not found")
    allowed = ("title", "entity", "unit", "location", "period", "fy", "report_no", "auditor", "status", "notes")
    updates: Dict[str, Any] = {}
    for key in allowed:
        if key not in patch or patch.get(key) is None:
            continue
        value = _safe_str(patch.get(key))
        if key == "status" and value not in ("active", "archived"):
            raise ValueError("status must be active or archived")
        updates[key] = value
    if "period" in updates or "fy" in updates:
        period_meta = infer_period_meta(
            doc.get("source_filename") or "",
            updates.get("period") or doc.get("period") or "",
            updates.get("fy") or "",
        )
        if period_meta.get("period_sort"):
            updates["period_sort"] = period_meta["period_sort"]
            updates["quarter"] = period_meta.get("quarter")
            updates["year"] = period_meta.get("year")
            if not updates.get("fy") and period_meta.get("fy"):
                updates["fy"] = period_meta["fy"]
    if not updates:
        return _public(doc, include_findings=True)
    updates["updated_at"] = _now_iso()
    updates["updated_by"] = _safe_str(user.get("email") or user.get("name") or "unknown")
    await db.prior_audit_reports.update_one({"_id": doc["_id"]}, {"$set": updates})
    fresh = await db.prior_audit_reports.find_one({"_id": doc["_id"]})
    return _public(fresh or doc, include_findings=True)


async def delete_prior_report(db, report_id: str) -> Dict[str, Any]:
    doc = await db.prior_audit_reports.find_one({"$or": [{"_id": report_id}, {"id": report_id}]})
    if not doc:
        raise ValueError("Prior audit report not found")
    key = doc.get("source_object_key")
    if key:
        try:
            delete_object(key, backend=doc.get("source_storage_backend"), bucket=doc.get("source_bucket"))
        except Exception:
            pass
    await db.prior_audit_reports.delete_one({"_id": doc["_id"]})
    return {"deleted": True, "id": doc.get("id") or doc.get("_id")}


def _norm_key(area: str, title: str) -> str:
    blob = re.sub(r"[^a-z0-9]+", " ", f"{area} {title}".lower()).strip()
    return " ".join(blob.split()[:12])


async def build_prior_insights(db) -> Dict[str, Any]:
    docs: List[Dict[str, Any]] = []
    cursor = db.prior_audit_reports.find({"status": {"$ne": "archived"}}).sort("period_sort", 1)
    async for doc in cursor:
        docs.append(doc)

    by_period: List[Dict[str, Any]] = []
    by_rating = {name: 0 for name in (*RATING_ORDER, "Other")}
    area_periods: Dict[str, set] = defaultdict(set)
    area_high: Dict[str, int] = defaultdict(int)
    area_medium: Dict[str, int] = defaultdict(int)
    area_repeat: Dict[str, int] = defaultdict(int)
    area_total: Dict[str, int] = defaultdict(int)
    issue_bucket: Dict[str, Dict[str, Any]] = {}

    for doc in docs:
        counts = doc.get("rating_counts") or _rating_counts(doc.get("findings") or [])
        period = _safe_str(doc.get("period")) or "Unspecified"
        entity = _safe_str(doc.get("entity")) or "Unspecified"
        by_period.append({
            "report_id": doc.get("id") or doc.get("_id"),
            "period": period,
            "fy": doc.get("fy") or "",
            "entity": entity,
            "period_sort": doc.get("period_sort") or 0,
            "finding_count": len(doc.get("findings") or []),
            "High": int(counts.get("High") or 0),
            "Medium": int(counts.get("Medium") or 0),
            "Low": int(counts.get("Low") or 0),
            "Other": int(counts.get("Other") or 0),
        })
        for key in by_rating:
            by_rating[key] += int(counts.get(key) or 0)
        for finding in doc.get("findings") or []:
            area = _safe_str(finding.get("area")) or "Unspecified"
            rating = normalize_rating(finding.get("risk_rating")) or "Other"
            area_periods[area].add(period)
            area_total[area] += 1
            if rating == "High":
                area_high[area] += 1
            elif rating == "Medium":
                area_medium[area] += 1
            is_repeat = _safe_str(finding.get("point_type")).lower() == "repeat"
            if is_repeat:
                area_repeat[area] += 1
            key = _norm_key(area, finding.get("title") or finding.get("observation") or "")
            if not key:
                continue
            bucket = issue_bucket.setdefault(key, {
                "key": key,
                "area": area,
                "title": _clip(finding.get("title"), 160),
                "max_rating": rating or "Other",
                "periods": set(),
                "entities": set(),
                "count": 0,
                "repeat": False,
            })
            bucket["count"] += 1
            bucket["repeat"] = bucket["repeat"] or is_repeat
            bucket["periods"].add(period)
            bucket["entities"].add(entity)
            rank = {"High": 5, "Medium": 4, "Low": 3, "Recommendatory": 2, "Informative": 1, "Other": 0}
            if rank.get(rating, 0) > rank.get(bucket["max_rating"], 0):
                bucket["max_rating"] = rating

    recurring = []
    for bucket in issue_bucket.values():
        periods = sorted(bucket["periods"])
        if len(periods) < 2 and not bucket.get("repeat"):
            continue
        recurring.append({
            "area": bucket["area"],
            "title": bucket["title"],
            "max_rating": bucket["max_rating"],
            "occurrence_count": bucket["count"],
            "period_count": len(periods),
            "periods": periods if len(periods) > 1 or not bucket.get("repeat") else periods + ["Repeat"],
            "entities": sorted(bucket["entities"]),
        })
    recurring.sort(key=lambda r: (-{"High": 5, "Medium": 4, "Low": 3, "Recommendatory": 2, "Informative": 1}.get(r["max_rating"], 0), -r["period_count"], -r["occurrence_count"]))

    planning = []
    for area, periods in area_periods.items():
        period_list = sorted(periods)
        high_n = area_high.get(area, 0)
        medium_n = area_medium.get(area, 0)
        repeat_n = area_repeat.get(area, 0)
        if high_n <= 0 and medium_n <= 0 and repeat_n <= 0 and len(period_list) < 2:
            continue
        if high_n > 0 and len(period_list) >= 2:
            reason = f"High-risk findings repeat across {len(period_list)} periods"
        elif high_n > 0:
            reason = "High-risk findings in the prior archive"
        elif repeat_n > 0:
            reason = f"{repeat_n} finding(s) already marked Repeat in the prior report"
        elif medium_n > 0:
            reason = f"{medium_n} medium-risk finding(s) to carry into the next scope"
        else:
            reason = f"Area recurs across {len(period_list)} periods"
        planning.append({
            "area": area,
            "reason": reason,
            "high_count": high_n,
            "medium_count": medium_n,
            "repeat_count": repeat_n,
            "finding_count": area_total.get(area, 0),
            "periods": period_list,
            "suggestion": "Carry into the next IA Scope Pack as a focus area",
        })
    planning.sort(key=lambda r: (-r["high_count"], -r["medium_count"], -r["repeat_count"], -r["finding_count"]))

    trend_series = [
        {"name": row["period"], "value": row["finding_count"], "key": row["report_id"]}
        for row in by_period
    ]
    rating_series = [
        {"name": name, "value": by_rating[name], "key": name}
        for name in (*RATING_ORDER, "Other")
        if by_rating.get(name)
    ]
    area_series = [
        {"name": area[:28], "value": area_total[area], "key": area}
        for area in sorted(area_total, key=lambda a: -area_total[a])[:12]
    ]

    return {
        "report_count": len(docs),
        "finding_count": sum(len(d.get("findings") or []) for d in docs),
        "by_period": by_period,
        "by_rating": rating_series,
        "by_area": area_series,
        "trend_series": trend_series,
        "recurring_issues": recurring[:25],
        "planning_focus": planning[:15],
        "rating_totals": by_rating,
    }
