"""
Audit Observation Management — Sample-5 Internal Audit Report upload, parse, edit, version.

Required observation pointers (per finding):
  Background, Observation, Root Cause, Implication/Risk, Recommendation
"""
from __future__ import annotations

import io
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from audit_sampling_defaults import default_sampling_fields

from pypdf import PdfReader

try:
    import pdfplumber
except ImportError:  # pragma: no cover
    pdfplumber = None  # type: ignore

from evidence_vault import get_object_bytes, put_object, sha256_bytes, delete_object
from observation_closure_services import (
    apply_workflow_timestamps,
    close_action_plan,
    ensure_closure_fields,
    ensure_observation_action_task,
    normalize_action_plan_status,
    normalize_management_response,
    ACTION_PLAN_CLOSED,
)
from audit_score_services import (
    apply_computed_to_key_metrics_fields,
    compute_audit_score,
    mark_key_metrics_manual,
    score_source_of,
)

REQUIRED_FIELDS = (
    "background",
    "observation",
    "root_cause",
    "implication_risk",
    "recommendation",
)

FIELD_LABELS = {
    "background": "Background",
    "observation": "Observation",
    "root_cause": "Root Cause",
    "implication_risk": "Implication/Risk",
    "recommendation": "Recommendation",
    "workflow_status": "Workflow status",
    "action_plan_status": "Action plan status",
    "action_task_id": "Action task",
}

_FIELD_HEADING_RE = re.compile(
    r"(?is)(Background|Observation|Root\s*Cause|Implication(?:\s*/\s*Risk)?|Recommendation)\s*:?\s*"
)

_AREA_HEADERS = (
    "Revenue and receivables",
    "Other operating income",
    "Other income",
    "Expenses, vendor management and payables",
    "Cash & bank",
    "Statutory compliances",
    "Book Closure",
    "Fixed assets",
    "Fixed Assets",
)

SAMPLE_CMDCL_PATH = Path(__file__).parent / "data" / "samples" / "cmdcl_pmcc_q4_fy26.pdf"
SAMPLE_CMDCL_FILENAME = "Sample 5 - CMDCL_PMCC - Q4'26 - Internal Audit Report.pdf"
SAMPLE_CMDCL_SEED_KEY = "seed:cmdcl_pmcc_q4_fy26"

# Full Sample-5 Table of Contents (exact labels from Internal Audit Report TOC page)
REPORT_TOC: List[Dict[str, Any]] = [
    {
        "id": "background",
        "title": "Background",
        "aliases": ["Background"],
        "kind": "narrative",
    },
    {
        "id": "risk_rating_methodology",
        "title": "Risk rating methodology",
        "aliases": ["Risk rating methodology"],
        "kind": "narrative",
    },
    {
        "id": "report_distribution_list",
        "title": "Report distribution list",
        "aliases": ["Report distribution list"],
        "kind": "narrative",
    },
    {
        "id": "audit_scope",
        "title": "Audit scope",
        "aliases": ["Audit scope"],
        "kind": "narrative",
    },
    {
        "id": "sampling_summary",
        "title": "Sampling summary",
        "aliases": ["Sampling summary", "Audit scope and sampling summary"],
        "kind": "narrative",
    },
    {
        "id": "key_metrics_snapshot",
        "title": "Key metrics snapshot",
        "aliases": ["Key metrics snapshot"],
        "kind": "narrative",
    },
    {
        "id": "overall_analysis",
        "title": "Overall analysis",
        "aliases": ["Overall analysis"],
        "kind": "narrative",
    },
    {
        "id": "summary_of_observations",
        "title": "Summary of observations and recommendations",
        "aliases": ["Summary of observations and recommendations"],
        "kind": "narrative",
    },
    {
        "id": "area_wise_summary",
        "title": "Area – wise summary of observations & recommendations",
        "aliases": [
            "Area wise summary of observations and recommendations",
            "Area – wise summary of observations & recommendations",
            "Area-wise summary of observations & recommendations",
            "Areawise Summary of Observations & Recommendations",
        ],
        "kind": "narrative",
    },
    {
        "id": "process_improvement_opportunities",
        "title": "Process Improvement Opportunities",
        "aliases": [
            "Process Improvement Opportunities",
            "Process improvement opportunities",
        ],
        "kind": "narrative",
    },
    {
        "id": "outstanding_customer_due",
        "title": "Outstanding customer due",
        "aliases": [
            "Outstanding customer due",
            "Outstanding customer Section",
            "Outstanding customer dues",
        ],
        "kind": "narrative",
    },
    {
        "id": "unadjusted_vendor_advances",
        "title": "Unadjusted vendor advances",
        "aliases": [
            "Unadjusted vendor advances",
            "Unadjusted Vendor Advances",
            "Unadjusted vendor advances of",
        ],
        "kind": "narrative",
    },
    {
        "id": "detailed_observations",
        "title": "Detailed observations and recommendations",
        "aliases": ["Detailed observations and recommendations"],
        "kind": "observations",
    },
    {
        "id": "action_taken_report",
        "title": "Action taken report",
        "aliases": [
            "Action taken report",
            "Action taken summary for previous audit observations",
            "Action taken summary for previous audit recommendations",
            "Action taken summary",
        ],
        "kind": "narrative",
    },
]


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_str(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:10].upper()}"


def extract_pdf_text(data: bytes) -> str:
    reader = PdfReader(io.BytesIO(data))
    parts: List[str] = []
    for page in reader.pages:
        parts.append(page.extract_text() or "")
    return "\n".join(parts)


def _cell_text(value: Any) -> str:
    if value is None:
        return ""
    text = str(value).replace("\r", "\n")
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{2,}", "\n", text)
    return text.strip()


def _html_escape(value: str) -> str:
    return (
        (value or "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def normalize_table_matrix(matrix: List[List[Any]]) -> Optional[Dict[str, Any]]:
    """Normalize pdfplumber table matrix into headers + rows (handles merged header cells)."""
    if not matrix:
        return None
    cleaned: List[List[str]] = []
    for row in matrix:
        if row is None:
            continue
        cells = [_cell_text(c) for c in row]
        if not any(cells):
            continue
        cleaned.append(cells)
    if not cleaned:
        return None

    max_cols = max(len(r) for r in cleaned)
    for row in cleaned:
        while len(row) < max_cols:
            row.append("")

    header_rows = 1
    # Detect 2-line headers where first row has blanks / second has subcategory labels
    if len(cleaned) >= 2:
        r0, r1 = cleaned[0], cleaned[1]
        blank0 = sum(1 for c in r0 if not c)
        numeric1 = sum(1 for c in r1 if re.fullmatch(r"[-–]?\d+(\.\d+)?", c or ""))
        if blank0 >= max(1, max_cols // 3) and numeric1 == 0:
            header_rows = 2

    if header_rows == 2:
        headers: List[str] = []
        for a, b in zip(cleaned[0], cleaned[1]):
            if a and b and a != b:
                headers.append(f"{a} · {b}")
            else:
                headers.append(a or b or "")
        body = cleaned[2:]
    else:
        headers = cleaned[0]
        body = cleaned[1:]

    # Forward-fill blank header labels from left (common in spanned headers)
    last = ""
    filled_headers: List[str] = []
    for h in headers:
        if h:
            last = h
            filled_headers.append(h)
        else:
            filled_headers.append(last)
    headers = filled_headers

    rows: List[List[str]] = []
    for row in body:
        # Forward-fill leading blanks for continuation rows (e.g. checkpoint lists)
        filled = list(row)
        for i in range(len(filled)):
            if not filled[i] and i > 0 and rows and not any(filled[:i]):
                # keep empty; continuation rows often only fill last columns
                pass
        if any(filled):
            rows.append(filled)

    if not headers and not rows:
        return None
    return {
        "headers": headers,
        "rows": rows,
        "col_count": len(headers),
        "row_count": len(rows),
    }


def table_to_html(table: Dict[str, Any]) -> str:
    headers = table.get("headers") or []
    rows = table.get("rows") or []
    parts = ['<table class="aor-pdf-table">', "<thead><tr>"]
    for h in headers:
        parts.append(f"<th>{_html_escape(h)}</th>")
    parts.append("</tr></thead><tbody>")
    for row in rows:
        parts.append("<tr>")
        for cell in row:
            parts.append(f"<td>{_html_escape(cell).replace(chr(10), '<br/>')}</td>")
        parts.append("</tr>")
    parts.append("</tbody></table>")
    return "".join(parts)


def extract_pdf_page_tables(data: bytes) -> List[Dict[str, Any]]:
    """Extract all tables from PDF pages via pdfplumber (keeps tabular structure)."""
    if pdfplumber is None:
        return []
    out: List[Dict[str, Any]] = []
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        for page_idx, page in enumerate(pdf.pages):
            page_text = page.extract_text() or ""
            raw_tables = page.extract_tables() or []
            for t_idx, matrix in enumerate(raw_tables):
                normalized = normalize_table_matrix(matrix)
                if not normalized:
                    continue
                if normalized["row_count"] == 0 and not any(normalized["headers"]):
                    continue
                html = table_to_html(normalized)
                out.append({
                    "page": page_idx + 1,
                    "table_index": t_idx,
                    "headers": normalized["headers"],
                    "rows": normalized["rows"],
                    "html": html,
                    "page_text": page_text[:2000],
                })
    return out


def _section_page_ranges(data: bytes) -> Dict[str, Tuple[int, int]]:
    """Map TOC section ids to inclusive page ranges (1-based) using page text headings."""
    if pdfplumber is None:
        return {}
    page_texts: List[str] = []
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        for page in pdf.pages:
            page_texts.append(page.extract_text() or "")

    n_pages = len(page_texts)

    def page_has_heading(text: str, alias: str) -> bool:
        if re.search(rf"(?im)^{re.escape(alias)}\s*$", text):
            return True
        if re.search(rf"(?im)^{re.escape(alias)}\s*[–\-]\s*\d+/\d+\s*$", text):
            return True
        return False

    starts: Dict[str, int] = {}
    for entry in REPORT_TOC:
        sid = entry["id"]
        for page_idx, text in enumerate(page_texts):
            page_no = page_idx + 1
            if page_no <= 2:
                continue
            if sid == "background":
                if page_no == 3 or re.search(r"(?im)^(Objective of audit|Scope of work)\b", text):
                    starts[sid] = 3
                    break
                continue
            if sid == "detailed_observations":
                if re.search(r"(?im)^Detailed observations and recommendations\s*$", text):
                    starts[sid] = page_no
                    break
                continue
            if sid == "action_taken_report" and page_no < int(n_pages * 0.75):
                continue
            for alias in entry["aliases"]:
                if page_has_heading(text, alias):
                    starts[sid] = page_no
                    break
            if sid in starts:
                break

    defaults = {
        "background": 3,
        "risk_rating_methodology": 4,
        "report_distribution_list": 5,
        "audit_scope": 6,
        "sampling_summary": 10,
        "key_metrics_snapshot": 12,
        "summary_of_observations": 13,
        "area_wise_summary": 14,
        "detailed_observations": 18,
        "action_taken_report": max(3, n_pages - 2),
    }
    for entry in REPORT_TOC:
        if entry["id"] not in starts:
            starts[entry["id"]] = min(defaults.get(entry["id"], n_pages), n_pages)

    ordered_starts: List[Tuple[str, int]] = []
    last = 2
    for entry in REPORT_TOC:
        sid = entry["id"]
        start = starts.get(sid, last + 1)
        if sid != "background" and start <= last:
            start = last + 1
        start = min(max(start, 1), n_pages)
        ordered_starts.append((sid, start))
        last = start

    ranges: Dict[str, Tuple[int, int]] = {}
    for i, (sid, start) in enumerate(ordered_starts):
        if i + 1 < len(ordered_starts):
            end = max(start, ordered_starts[i + 1][1] - 1)
        else:
            end = n_pages
        ranges[sid] = (start, end)
    return ranges


def _strip_flattened_table_text(narrative: str, tables: List[Dict[str, Any]]) -> str:
    """Remove PDF-flattened table lines from narrative when structured tables exist."""
    text = _safe_str(narrative)
    if not text or not tables:
        return text

    cell_tokens: List[str] = []
    for table in tables:
        for header in table.get("headers") or []:
            token = re.sub(r"\s+", " ", _safe_str(header)).strip().lower()
            if len(token) >= 3:
                cell_tokens.append(token)
        for row in table.get("rows") or []:
            for cell in row or []:
                token = re.sub(r"\s+", " ", _safe_str(cell)).strip().lower()
                if len(token) >= 3:
                    cell_tokens.append(token)
    # Prefer longer tokens first to avoid weak partials
    cell_tokens = sorted(set(cell_tokens), key=len, reverse=True)

    kept: List[str] = []
    for line in text.splitlines():
        raw = line.strip()
        if not raw:
            if kept and kept[-1] != "":
                kept.append("")
            continue
        compact = re.sub(r"\s+", " ", raw).lower()
        hits = sum(1 for token in cell_tokens if token in compact)
        # Table residue usually embeds multiple cell values on one line
        if hits >= 2:
            continue
        if hits >= 1 and (
            len(raw) < 90
            or re.search(r"\d", raw)
            or compact.count(" ") >= 4
        ):
            continue
        # Slide chrome left by extractors
        if re.fullmatch(r"(?:–|-)?\s*\d+/\d+\s*", raw) or raw.lower() in {
            "audit scope", "sampling summary", "key metrics snapshot",
            "summary of observations and recommendations",
            "area wise summary of observations and recommendations",
            "action taken report", "report distribution list",
            "risk rating methodology",
        }:
            continue
        kept.append(raw)

    cleaned = "\n".join(kept).strip()
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned


def build_section_blocks(
    narrative: str,
    tables: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    blocks: List[Dict[str, Any]] = []
    text = _strip_flattened_table_text(narrative, tables)
    if text:
        blocks.append({"type": "text", "text": text})
    for table in tables:
        blocks.append({
            "type": "table",
            "page": table.get("page"),
            "headers": table.get("headers") or [],
            "rows": table.get("rows") or [],
            "html": table.get("html") or table_to_html(table),
        })
    return blocks



def blocks_to_content_html(blocks: List[Dict[str, Any]]) -> str:
    parts: List[str] = []
    for block in blocks:
        if block.get("type") == "table":
            parts.append(block.get("html") or table_to_html(block))
        else:
            text = _html_escape(_safe_str(block.get("text")))
            if text:
                parts.append(f'<div class="aor-section-text">{text.replace(chr(10), "<br/>")}</div>')
    return "\n".join(parts)


def enrich_sections_with_tables(pdf_bytes: bytes, sections: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Attach extracted PDF tables to TOC sections and build content_html for webpage rendering."""
    if not pdf_bytes or pdfplumber is None:
        for section in sections:
            blocks = build_section_blocks(section.get("content") or "", [])
            section["blocks"] = blocks
            section["content_html"] = blocks_to_content_html(blocks)
            section["tables"] = []
        return sections

    all_tables = extract_pdf_page_tables(pdf_bytes)
    ranges = _section_page_ranges(pdf_bytes)
    used: set = set()

    for section in sections:
        sid = section.get("id")
        page_range = ranges.get(sid)
        matched: List[Dict[str, Any]] = []
        # Detailed observations are rendered as structured finding cards, not raw PDF tables.
        if section.get("kind") == "observations" or sid == "detailed_observations":
            matched = []
        elif page_range:
            start, end = page_range
            for t in all_tables:
                key = (t["page"], t["table_index"])
                if key in used:
                    continue
                page_no = int(t["page"])
                if start <= page_no <= end:
                    row_count = len(t.get("rows") or [])
                    if sid == "background" and row_count > 8:
                        continue
                    matched.append(t)
                    used.add(key)

        cleaned_content = _strip_flattened_table_text(section.get("content") or "", matched)
        # Sections that are primarily tabular in Sample-5: keep prose only when short;
        # otherwise prefer the structured webpage tables alone.
        table_primary = {
            "report_distribution_list",
            "audit_scope",
            "sampling_summary",
            "key_metrics_snapshot",
            "summary_of_observations",
            "area_wise_summary",
            "action_taken_report",
            "risk_rating_methodology",
        }
        if matched and sid in table_primary:
            prose = cleaned_content.strip()
            # Keep brief methodology notes; drop long flattened residue
            if sid == "risk_rating_methodology" and len(prose) <= 600:
                cleaned_content = prose
            elif sid == "key_metrics_snapshot" and "Note:" in prose:
                note = prose[prose.find("Note:"):].strip()
                cleaned_content = note[:500]
            else:
                cleaned_content = ""
            section["content"] = cleaned_content
        elif matched:
            section["content"] = cleaned_content
        blocks = build_section_blocks(cleaned_content, matched)
        section["blocks"] = blocks
        section["tables"] = [
            {
                "page": t.get("page"),
                "headers": t.get("headers"),
                "rows": t.get("rows"),
                "html": t.get("html"),
            }
            for t in matched
        ]
        section["content_html"] = blocks_to_content_html(blocks)
    return sections



def _clean_text(text: str) -> str:
    text = re.sub(r"(?m)^For Internal Discussion Only\s*$", "", text)
    text = re.sub(r"(?m)^N\.A\.?\s*Shah Associates LLP.*$", "", text, flags=re.I)
    text = re.sub(r"(?m)^Slide\s*\d+.*$", "", text, flags=re.I)
    text = re.sub(r"(?m)^\d+\s*$", "", text)
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _normalize_field_key(raw: str) -> Optional[str]:
    key = re.sub(r"\s+", " ", (raw or "").strip()).lower()
    if key == "background":
        return "background"
    if key == "observation":
        return "observation"
    if key.startswith("root"):
        return "root_cause"
    if key.startswith("implication"):
        return "implication_risk"
    if key == "recommendation":
        return "recommendation"
    return None


def _trim_field_value(value: str) -> str:
    value = _clean_text(value)
    # Drop trailing slide chrome / tables that often follow recommendation
    value = re.split(
        r"(?i)\n(?:Funds of Rs\.|Particulars\b|Back to index\b|Management Response\b|Incident Fix\b|Systemic Fix\b|Area wise summary\b)",
        value,
        maxsplit=1,
    )[0]
    value = re.split(r"(?i)\n(?:Repeat|New point)\s*\n?\s*(?:High|Medium|Low|Recommendatory|Informative)\b", value, maxsplit=1)[0]
    return value.strip()


def _extract_risk_meta(block: str) -> Dict[str, str]:
    tail = block[-500:] if len(block) > 500 else block
    point_type = ""
    risk_rating = ""
    m = re.search(
        r"(?i)\b(Repeat|New point|New)\b[\s\n]+(High|Medium|Low|Recommendatory|Informative)\b",
        tail,
    )
    if m:
        point_type = m.group(1).strip()
        risk_rating = m.group(2).strip()
    elif re.search(r"(?i)\bMedium\b", tail):
        risk_rating = "Medium"
    elif re.search(r"(?i)\bHigh\b", tail):
        risk_rating = "High"
    return {"point_type": point_type, "risk_rating": risk_rating}


def _detailed_observations_body(text: str) -> str:
    """Use the last 'Detailed observations' section (skip table-of-contents hit)."""
    clean = _clean_text(text)
    matches = list(re.finditer(r"(?is)Detailed observations and recommendations", clean))
    if not matches:
        return clean
    body = clean[matches[-1].end() :]
    # Prefer Action Taken Report / ATR summary as end boundary
    m2 = re.search(
        r"(?is)\n(?:Action taken report|Action taken summary for previous audit)\b",
        body,
    )
    if m2:
        body = body[: m2.start()]
    return body


def _find_section_start(text: str, aliases: List[str], *, after: int = 0) -> int:
    """Return earliest start index of any alias heading after `after`, or -1."""
    best = -1
    for alias in aliases:
        patterns = (
            rf"(?im)^{re.escape(alias)}\s*$",
            rf"(?im)^{re.escape(alias)}\s*[–\-:]?\s*\d*/\d*\s*$",
            rf"(?i)(?<![A-Za-z]){re.escape(alias)}(?![A-Za-z/])",
        )
        for pattern in patterns:
            match = re.search(pattern, text[after:])
            if not match:
                continue
            pos = after + match.start()
            if best < 0 or pos < best:
                best = pos
            break
    return best


def parse_report_toc_sections(text: str) -> List[Dict[str, Any]]:
    """
    Split the Internal Audit Report into the full Sample-5 Table of Contents sections.
    Each section is editable narrative content (except detailed_observations which is structured).
    """
    clean = _clean_text(text)
    # Skip the TOC page itself
    toc_marker = re.search(
        r"(?is)(?:Table of\s*\n?\s*contents|—\s*Action taken report\s*\n\s*Table of)",
        clean,
    )
    search_from = toc_marker.end() if toc_marker else 0

    # Locate each TOC section heading (after TOC page)
    found: Dict[str, int] = {}
    for entry in REPORT_TOC:
        after = search_from
        if entry["id"] == "action_taken_report":
            # ATR content is near the end of Sample-5 reports
            after = max(search_from, int(len(clean) * 0.7))
        idx = _find_section_start(clean, list(entry["aliases"]), after=after)
        if idx >= 0:
            found[entry["id"]] = idx

    # Background slide titles often sit AFTER the narrative (footer). Use content from
    # end-of-TOC until Risk rating methodology when that yields richer text.
    risk_idx = found.get("risk_rating_methodology", -1)
    bg_idx = found.get("background", -1)
    if risk_idx > search_from:
        intro = clean[search_from:risk_idx].strip()
        if len(intro) > 80 and (bg_idx < 0 or bg_idx >= risk_idx - 20 or len(clean[bg_idx:risk_idx]) < 80):
            found["background"] = search_from

    ordered_ids = [e["id"] for e in REPORT_TOC]
    starts: List[Tuple[int, Dict[str, Any]]] = []
    for entry in REPORT_TOC:
        if entry["id"] in found:
            starts.append((found[entry["id"]], entry))
        else:
            # Keep TOC complete even when extract misses a heading
            approx = starts[-1][0] + 1 if starts else search_from
            starts.append((approx, entry))
    starts.sort(key=lambda x: (x[0], ordered_ids.index(x[1]["id"])))

    sections: List[Dict[str, Any]] = []
    for i, (start, entry) in enumerate(starts):
        end = starts[i + 1][0] if i + 1 < len(starts) else len(clean)
        if end <= start:
            end = min(len(clean), start + 1)
        raw = clean[start:end].strip()
        body = raw
        for alias in entry["aliases"]:
            body = re.sub(rf"(?is)^\s*{re.escape(alias)}\s*:?\s*", "", body, count=1)
        body = _clean_text(body)
        if entry["kind"] == "observations":
            body = (
                "This section contains the detailed audit observations. "
                "Each observation below is editable (Background, Observation, Root Cause, "
                "Implication/Risk, Recommendation)."
            )
        elif not body and entry["id"] == "action_taken_report":
            body = "Action taken report content was not detected in the PDF text extract. Edit this section to add ATR details."
        sections.append({
            "id": entry["id"],
            "title": entry["title"],
            "kind": entry["kind"],
            "order": i + 1,
            "content": body[:50000],
            "editable": True,
        })
    return sections


def default_toc() -> List[Dict[str, str]]:
    return [{"id": e["id"], "title": e["title"], "kind": e["kind"]} for e in REPORT_TOC]


def _is_area_header(line: str) -> Optional[str]:
    s = _safe_str(line)
    if not s:
        return None
    low = s.lower()
    for header in _AREA_HEADERS:
        if low == header.lower():
            return header
    if low.startswith("expenses,") and "payable" in low:
        return "Expenses, vendor management and payables"
    return None


def parse_observation_fields(block: str) -> Dict[str, str]:
    matches = list(_FIELD_HEADING_RE.finditer(block))
    out: Dict[str, str] = {}
    for i, match in enumerate(matches):
        key = _normalize_field_key(match.group(1))
        if not key:
            continue
        start = match.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(block)
        val = _trim_field_value(block[start:end])
        if val and (key not in out or len(val) > len(out[key])):
            out[key] = val
    return out


def extract_report_metadata(text: str, filename: str = "") -> Dict[str, str]:
    clean = _clean_text(text)
    meta: Dict[str, str] = {
        "title": "Internal Audit Report",
        "entity": "",
        "period": "",
        "report_no": "",
        "draft_date": "",
        "final_date": "",
        "location": "",
        "auditor": "",
    }
    m = re.search(r"(?i)Report\s*No\.?\s*([0-9A-Za-z/.\-]+)", clean)
    if m:
        meta["report_no"] = m.group(1).strip()
    m = re.search(r"(?i)(?:Final report issue(?:d)?(?:\s+date)?|Final report issued on)\s*:?\s*([0-9A-Za-z\- /]+)", clean)
    if m:
        meta["final_date"] = m.group(1).strip().split("\n")[0][:40]
    m = re.search(r"(?i)(?:Draft report issue(?:d)?(?:\s+date)?|Draft report issued on)\s*:?\s*([0-9A-Za-z\- /]+)", clean)
    if m:
        meta["draft_date"] = m.group(1).strip().split("\n")[0][:40]
    m = re.search(r"(?i)(?:Audit period|Q[1-4]\s*[-–]\s*FY\s*[0-9]{2,4}(?:\s*-\s*[0-9]{2,4})?)", clean)
    if m:
        meta["period"] = m.group(0).strip()[:80]
    m = re.search(
        r"(?i)Classic Mall Development Company Limited\s*\n?\s*[–-]\s*([^\n]+)",
        clean,
    )
    if m:
        meta["location"] = re.sub(r"\s+", " ", m.group(1)).strip()[:120]
    if not meta["location"]:
        m = re.search(r"(?i)Location\s*[-–:]?\s*([A-Za-z .]+)", clean)
        if m:
            meta["location"] = m.group(1).strip()[:80]
    m = re.search(r"(?i)(N\.?\s*A\.?\s*Shah Associates LLP)", clean)
    if m:
        meta["auditor"] = m.group(1).strip()

    # Entity heuristics from cover / filename
    entity = ""
    for pattern in (
        r"(?im)^(Classic Mall Development Company Limited[^\n]*)",
        r"(?im)^(Palladium Constructions Private Limited[^\n]*)",
        r"(?i)(Phoenix Marketcity[^\n,]*)",
        r"(?i)(Courtyard By Marriott[^\n,]*)",
    ):
        m = re.search(pattern, clean)
        if m:
            entity = re.sub(r"\s+", " ", m.group(1)).strip()[:160]
            break
    if not entity and filename:
        base = re.sub(r"(?i)^Sample\s*\d+\s*-\s*", "", filename)
        base = re.sub(r"(?i)\s*Internal Audit Report\.pdf$", "", base)
        entity = base.strip()[:160]
    meta["entity"] = entity
    if entity:
        meta["title"] = f"Internal Audit Report — {entity}"
    return meta


def parse_observations_from_text(text: str) -> List[Dict[str, Any]]:
    body = _detailed_observations_body(text)
    current_area = ""
    observations: List[Dict[str, Any]] = []
    buffer: List[str] = []

    def flush_buffer() -> None:
        nonlocal buffer, current_area
        if not buffer:
            return
        part = "\n".join(buffer)
        buffer = []
        if not re.search(r"(?i)\bBackground\s*:", part):
            return
        fields = parse_observation_fields(part)
        if not fields.get("observation") and not fields.get("recommendation") and not fields.get("background"):
            return
        risk_meta = _extract_risk_meta(part)
        missing = [k for k in REQUIRED_FIELDS if not _safe_str(fields.get(k))]
        title_bits = [current_area, risk_meta.get("risk_rating"), risk_meta.get("point_type")]
        title = " · ".join(x for x in title_bits if x)
        observations.append({
            "id": _new_id("OBS"),
            "sr_no": len(observations) + 1,
            "title": title,
            "area": current_area,
            "point_type": risk_meta.get("point_type") or "",
            "risk_rating": risk_meta.get("risk_rating") or "",
            "risk_category": "",
            "slide_label": "",
            "layout": "fields",
            "background": fields.get("background", ""),
            "observation": fields.get("observation", ""),
            "root_cause": fields.get("root_cause", ""),
            "implication_risk": fields.get("implication_risk", ""),
            "recommendation": fields.get("recommendation", ""),
            "management_response": {
                "incident_fix": "",
                "systemic_fix": "",
                "person_responsible": "",
                "target_date": "",
                "raw": "",
            },
            "tables": [],
            "continuation_pages": [],
            "page_start": None,
            "page_end": None,
            "missing_fields": missing,
            "complete": len(missing) == 0,
        })

    for line in body.splitlines():
        area = _is_area_header(line)
        if area:
            flush_buffer()
            current_area = area
            continue
        if re.match(r"(?i)^Background\s*:", line.strip()):
            flush_buffer()
            buffer = [line]
            continue
        if buffer:
            buffer.append(line)
    flush_buffer()
    return observations


_SLIDE_TITLE_RE = re.compile(
    r"(?is)^\s*(?:(?:People\s*&\s*Process|People|Process|System|People\s*&\s*System)\s+)?"
    r"(?:High|Medium|Low|Recommendatory|Informative)?\s*"
    r"(?P<title>.+?)"
    r"(?:\s*[–\-]\s*(?P<label>\d+\s*/\s*\d+))?\s*"
    r"(?:Repeat|New point|New)?\s*$"
)

_RISK_CATEGORY_RE = re.compile(
    r"(?i)\b(People\s*&\s*Process|People\s*&\s*System|People|Process|System)\b"
)
_RISK_RATING_RE = re.compile(r"(?i)\b(High|Medium|Low|Recommendatory|Informative)\b")
_POINT_TYPE_RE = re.compile(r"(?i)\b(Repeat|New point|New)\b")
_SLIDE_LABEL_RE = re.compile(r"(?i)(?:^|[–\-\s])(\d+\s*/\s*\d+)\s*(?:Repeat|New|$)")


def _normalize_slide_title_key(title: str) -> str:
    t = _safe_str(title)
    # Drop slide counters and trailing captions (Overview / Annexure…)
    t = re.split(r"(?i)\s*[–\-]\s*\d+\s*/\s*\d+", t, maxsplit=1)[0]
    t = re.split(r"(?i)\b(?:Overview of|Annexure|A\.\s*Overview|B\.\s*Overview)\b", t, maxsplit=1)[0]
    t = re.sub(r"(?i)\bBackground\b.*$", "", t)
    t = re.sub(r"\s+", " ", t).strip().lower()
    t = re.sub(r"[^\w\s]", "", t)
    return t.strip()


def _matrix_to_table_dict(matrix: List[List[Any]], *, page: int) -> Optional[Dict[str, Any]]:
    normalized = normalize_table_matrix(matrix)
    if not normalized:
        return None
    if normalized["row_count"] == 0 and not any(normalized["headers"]):
        return None
    return {
        "page": page,
        "headers": normalized["headers"],
        "rows": normalized["rows"],
        "html": table_to_html(normalized),
    }


def _parse_mid_column_fields(matrix: List[List[Any]]) -> Dict[str, str]:
    fields: Dict[str, str] = {}
    current: Optional[str] = None
    buf: List[str] = []

    def flush() -> None:
        nonlocal current, buf
        if current and buf:
            fields[current] = "\n".join(buf).strip()
        buf = []

    for row in matrix or []:
        cell = _safe_str(row[0] if row else "")
        low = cell.lower()
        if low in ("root cause", "implication", "recommendation"):
            flush()
            if low == "root cause":
                current = "root_cause"
            elif low == "implication":
                current = "implication_risk"
            else:
                current = "recommendation"
            continue
        if not cell:
            continue
        if current:
            buf.append(cell)
    flush()
    return fields


def _parse_management_response(matrix: List[List[Any]]) -> Dict[str, str]:
    parts: List[str] = []
    for row in matrix or []:
        cell = _safe_str(row[0] if row else "")
        if not cell or cell.lower() == "management response":
            continue
        parts.append(cell)
    raw = "\n".join(parts).strip()
    out = {
        "raw": raw,
        "incident_fix": "",
        "systemic_fix": "",
        "person_responsible": "",
        "target_date": "",
    }
    m = re.search(r"(?is)Incident Fix:\s*(.*?)(?=Systemic Fix:|Person Responsible:|$)", raw)
    if m:
        out["incident_fix"] = m.group(1).strip()
    m = re.search(r"(?is)Systemic Fix:\s*(.*?)(?=Person Responsible:|$)", raw)
    if m:
        out["systemic_fix"] = m.group(1).strip()
    m = re.search(r"(?i)Person Responsible:\s*([^\n]+)", raw)
    if m:
        out["person_responsible"] = m.group(1).strip()
    m = re.search(r"(?i)Target date:\s*([^\n]+)", raw)
    if m:
        out["target_date"] = m.group(1).strip()
    return out


def _parse_left_column_fields(text: str) -> Dict[str, str]:
    clean = _safe_str(text)
    # Drop repeated column headers that leak into left crop
    clean = re.sub(r"(?im)^(Background|Observation|Root Cause|Management Response)\s*$", "", clean)
    clean = re.sub(r"(?is)^Background:\s*Root Cause\s*Management Response\s*", "Background:\n", clean)
    bg = ""
    obs = ""
    m = re.search(r"(?is)Background:\s*(.*?)(?=\nObservation:|$)", clean)
    if m:
        bg = m.group(1).strip()
    m = re.search(r"(?is)Observation:\s*(.*)", clean)
    if m:
        obs = m.group(1).strip()
    # Remove footer chrome
    for key, val in (("background", bg), ("observation", obs)):
        val = re.split(r"(?i)\nBack to index\b", val, maxsplit=1)[0].strip()
        if key == "background":
            bg = val
        else:
            obs = val
    return {"background": bg, "observation": obs}


def _extract_slide_meta(title_band: str, full_text: str) -> Dict[str, str]:
    # Prefer the first few lines before column headers appear
    band = _safe_str(title_band)
    band = re.split(r"(?i)\bBackground\s*:", band, maxsplit=1)[0]
    band = re.split(r"(?i)\bOverview of\b", band, maxsplit=1)[0]
    blob = f"{band}\n{(full_text or '')[:350]}"
    risk_category = ""
    m = _RISK_CATEGORY_RE.search(blob)
    if m:
        risk_category = re.sub(r"\s+", " ", m.group(1)).strip()
    risk_rating = ""
    m = _RISK_RATING_RE.search(blob)
    if m:
        raw = m.group(1).strip()
        risk_rating = raw[:1].upper() + raw[1:].lower()
        if risk_rating.lower() == "recommendatory":
            risk_rating = "Recommendatory"
        elif risk_rating.lower() == "informative":
            risk_rating = "Informative"
    point_type = ""
    m = _POINT_TYPE_RE.search(blob)
    if m:
        pt = m.group(1).strip()
        point_type = "New point" if pt.lower() == "new" else ("New point" if pt.lower() == "new point" else pt)
        if pt.lower().startswith("new"):
            point_type = "New point"
        elif pt.lower() == "repeat":
            point_type = "Repeat"

    slide_label = ""
    m = re.search(r"(?i)[–\-]\s*(\d+\s*/\s*\d+)", band) or re.search(r"(?i)[–\-]\s*(\d+\s*/\s*\d+)", blob)
    if m:
        slide_label = re.sub(r"\s+", "", m.group(1))

    title_lines = []
    for ln in band.splitlines():
        s = ln.strip()
        if not s:
            continue
        if re.fullmatch(
            r"(?i)People\s*&\s*Process|People\s*&\s*System|People|Process|System|High|Medium|Low|Recommendatory|Informative|Repeat|New point|New",
            s,
        ):
            continue
        title_lines.append(s)
    title = " ".join(title_lines)
    title = re.sub(
        r"(?i)\b(People\s*&\s*Process|People\s*&\s*System|People|Process|System|High|Medium|Low|Recommendatory|Informative|Repeat|New point)\b",
        " ",
        title,
    )
    title = re.sub(r"\s+", " ", title).strip(" -–")
    title = re.split(r"(?i)\s*[–\-]\s*\d+\s*/\s*\d+", title, maxsplit=1)[0].strip(" -–")
    title = re.split(r"(?i)\bBackground\b", title, maxsplit=1)[0].strip(" -–")
    return {
        "title": title,
        "slide_label": slide_label,
        "risk_category": risk_category,
        "risk_rating": risk_rating,
        "point_type": point_type,
    }


def _classify_page_tables(page, page_no: int) -> Dict[str, Any]:
    """Split pdfplumber tables into mid/right panel tables vs embedded content tables."""
    mid_matrix = None
    right_matrix = None
    embedded: List[Dict[str, Any]] = []
    raw_tables = page.extract_tables() or []
    # Use approximate x positions via words when find_tables is too slow:
    # classify by first-cell labels and column count.
    for matrix in raw_tables:
        if not matrix:
            continue
        first = _safe_str(matrix[0][0] if matrix[0] else "")
        first_low = first.lower()
        col_count = max((len(r or []) for r in matrix), default=0)
        # Single-column panel tables
        if col_count <= 2 and first_low in ("root cause", "implication", "recommendation"):
            mid_matrix = matrix
            continue
        if col_count <= 2 and first_low == "management response":
            right_matrix = matrix
            continue
        # Mid panel sometimes starts with Root Cause but has empty first rows mixed —
        # detect by scanning labels
        labels = {_safe_str(r[0] if r else "").lower() for r in matrix}
        if {"root cause", "implication", "recommendation"} & labels and col_count <= 2:
            mid_matrix = matrix
            continue
        if "management response" in labels and col_count <= 2:
            right_matrix = matrix
            continue
        table = _matrix_to_table_dict(matrix, page=page_no)
        if table:
            embedded.append(table)
    return {"mid": mid_matrix, "right": right_matrix, "embedded": embedded}


def parse_observations_from_pdf(data: bytes) -> List[Dict[str, Any]]:
    """
    Layout-aware Sample-5 detailed observation parser.
    Reconstructs finding slides (page ~19+) as structured webpage objects with:
    title, badges, 3 columns, Management Response, and continuation tables.
    """
    if pdfplumber is None:
        return parse_observations_from_text(extract_pdf_text(data))

    ranges = _section_page_ranges(data)
    start, end = ranges.get("detailed_observations") or (0, 0)
    if not start:
        # Fallback: scan for section title page
        start, end = 17, 0

    observations: List[Dict[str, Any]] = []
    current_area = ""
    open_obs: Optional[Dict[str, Any]] = None

    def close_obs() -> None:
        nonlocal open_obs
        if not open_obs:
            return
        missing = [k for k in REQUIRED_FIELDS if not _safe_str(open_obs.get(k))]
        open_obs["missing_fields"] = missing
        open_obs["complete"] = len(missing) == 0
        open_obs["sr_no"] = len(observations) + 1
        if not open_obs.get("title"):
            bits = [open_obs.get("area"), open_obs.get("risk_rating"), open_obs.get("point_type")]
            open_obs["title"] = " · ".join(x for x in bits if x) or f"Observation {open_obs['sr_no']}"
        observations.append(open_obs)
        open_obs = None

    with pdfplumber.open(io.BytesIO(data)) as pdf:
        n_pages = len(pdf.pages)
        if not end:
            end = n_pages
        # Prefer ATR start if known
        atr = ranges.get("action_taken_report")
        if atr:
            end = min(end, atr[0] - 1)
        end = min(end, n_pages)
        page_start_idx = max(0, start - 1)

        for page_idx in range(page_start_idx, end):
            page = pdf.pages[page_idx]
            page_no = page_idx + 1
            w, h = float(page.width or 960), float(page.height or 540)
            full_text = page.extract_text() or ""
            if not full_text.strip():
                continue

            # Area divider slides (short title pages)
            lines = [ln.strip() for ln in full_text.splitlines() if ln.strip()]
            content_lines = [
                ln for ln in lines
                if not re.search(r"(?i)back to|for internal discussion|^\d+$", ln)
            ]
            if len(content_lines) <= 3:
                area = None
                for ln in content_lines:
                    area = _is_area_header(ln) or (
                        ln if len(ln) < 80 and "observation" not in ln.lower() and "/" not in ln else None
                    )
                    if area and _is_area_header(ln):
                        current_area = _is_area_header(ln) or current_area
                        break
                # Known area headers only
                for ln in content_lines:
                    hit = _is_area_header(ln)
                    if hit:
                        current_area = hit
                        break
                continue

            classified = _classify_page_tables(page, page_no)
            has_background = bool(re.search(r"(?im)^Background\s*:", full_text)) or (
                "Background:" in full_text and "Management Response" in full_text
            )
            is_finding = has_background and (classified["mid"] is not None or classified["right"] is not None or "Root Cause" in full_text)

            title_band = ""
            try:
                title_band = (page.crop((20, 8, w - 20, min(72, h * 0.16))).extract_text() or "").strip()
            except Exception:
                title_band = "\n".join(lines[:4])
            meta = _extract_slide_meta(title_band, full_text)

            if is_finding:
                close_obs()
                # Left column crop: stop before mid panel (~48% or before mid table)
                left_x1 = w * 0.48
                left_text = ""
                try:
                    left_text = page.crop((24, min(70, h * 0.14), left_x1, h - 28)).extract_text() or ""
                except Exception:
                    left_text = full_text
                left_fields = _parse_left_column_fields(left_text)
                mid_fields = _parse_mid_column_fields(classified["mid"] or [])
                # Fallback mid fields from text if table empty
                if not mid_fields.get("root_cause"):
                    text_fields = parse_observation_fields(full_text)
                    for k in ("root_cause", "implication_risk", "recommendation"):
                        if not mid_fields.get(k) and text_fields.get(k):
                            mid_fields[k] = text_fields[k]
                mr = _parse_management_response(classified["right"] or [])
                if not mr.get("raw"):
                    # Try right crop
                    try:
                        right_text = page.crop((w * 0.70, min(70, h * 0.14), w - 16, h - 28)).extract_text() or ""
                        mr = _parse_management_response([["Management Response"], [right_text]])
                    except Exception:
                        pass

                open_obs = {
                    "id": _new_id("OBS"),
                    "sr_no": 0,
                    "title": meta["title"],
                    "area": current_area,
                    "point_type": meta["point_type"],
                    "risk_rating": meta["risk_rating"],
                    "risk_category": meta["risk_category"],
                    "slide_label": meta["slide_label"],
                    "layout": "slide",
                    "background": left_fields.get("background") or "",
                    "observation": left_fields.get("observation") or "",
                    "root_cause": mid_fields.get("root_cause") or "",
                    "implication_risk": mid_fields.get("implication_risk") or "",
                    "recommendation": mid_fields.get("recommendation") or "",
                    "management_response": mr,
                    "tables": list(classified["embedded"]),
                    "continuation_pages": [],
                    "page_start": page_no,
                    "page_end": page_no,
                    "title_key": _normalize_slide_title_key(meta["title"]),
                    "missing_fields": [],
                    "complete": False,
                }
                continue

            # Continuation / annexure slides — attach tables to open observation
            if open_obs is not None:
                key = _normalize_slide_title_key(meta.get("title") or "")
                open_key = open_obs.get("title_key") or ""
                same_family = False
                if key and open_key and (key == open_key or key.startswith(open_key) or open_key.startswith(key)):
                    same_family = True
                elif meta.get("slide_label") and open_obs.get("slide_label"):
                    # Same series if share denominator (e.g. 2/11 with open 1/11)
                    try:
                        a_num, a_den = open_obs["slide_label"].split("/")
                        b_num, b_den = meta["slide_label"].split("/")
                        if a_den == b_den and int(b_num) >= int(a_num):
                            same_family = True
                    except Exception:
                        same_family = False
                elif not key and classified["embedded"]:
                    same_family = True
                if same_family:
                    cont_tables = list(classified["embedded"])
                    # If no classified embedded but page has wide tables, take all
                    if not cont_tables:
                        for matrix in (page.extract_tables() or []):
                            table = _matrix_to_table_dict(matrix, page=page_no)
                            if table and len(table.get("headers") or []) >= 2:
                                cont_tables.append(table)
                    open_obs["continuation_pages"].append({
                        "page": page_no,
                        "title": meta.get("title") or open_obs.get("title"),
                        "slide_label": meta.get("slide_label") or "",
                        "caption": next(
                            (
                                ln for ln in full_text.splitlines()
                                if ln.strip() and re.search(r"(?i)overview|annexure|particulars", ln)
                            ),
                            (full_text.splitlines()[0] if full_text else "")[:160],
                        ),
                        "tables": cont_tables,
                    })
                    open_obs["tables"].extend(cont_tables)
                    open_obs["page_end"] = page_no
                    continue

            # Orphan content page — create lightweight observation from text if Background present
            if has_background:
                close_obs()
                fields = parse_observation_fields(full_text)
                risk_meta = _extract_risk_meta(full_text)
                open_obs = {
                    "id": _new_id("OBS"),
                    "sr_no": 0,
                    "title": meta.get("title") or current_area,
                    "area": current_area,
                    "point_type": meta.get("point_type") or risk_meta.get("point_type") or "",
                    "risk_rating": meta.get("risk_rating") or risk_meta.get("risk_rating") or "",
                    "risk_category": meta.get("risk_category") or "",
                    "slide_label": meta.get("slide_label") or "",
                    "layout": "slide",
                    "background": fields.get("background", ""),
                    "observation": fields.get("observation", ""),
                    "root_cause": fields.get("root_cause", ""),
                    "implication_risk": fields.get("implication_risk", ""),
                    "recommendation": fields.get("recommendation", ""),
                    "management_response": {
                        "incident_fix": "",
                        "systemic_fix": "",
                        "person_responsible": "",
                        "target_date": "",
                        "raw": "",
                    },
                    "tables": list(classified["embedded"]),
                    "continuation_pages": [],
                    "page_start": page_no,
                    "page_end": page_no,
                    "title_key": _normalize_slide_title_key(meta.get("title") or ""),
                    "missing_fields": [],
                    "complete": False,
                }

        close_obs()

    # Strip internal helper key
    for obs in observations:
        obs.pop("title_key", None)

    if not observations:
        return parse_observations_from_text(extract_pdf_text(data))
    return observations


def verify_observations(observations: List[Dict[str, Any]]) -> Dict[str, Any]:
    total = len(observations)
    complete = sum(1 for o in observations if o.get("complete"))
    issues: List[str] = []
    if total == 0:
        issues.append("No observations with Background/Observation/Recommendation structure were detected.")
    elif complete == 0:
        issues.append("Observations were found but none contain all five required pointers.")
    elif complete < total:
        issues.append(f"{total - complete} of {total} observations are missing one or more required pointers.")

    if total == 0:
        status = "failed"
    elif complete == total:
        status = "verified"
    elif complete > 0:
        status = "partial"
    else:
        status = "failed"

    return {
        "status": status,
        "observation_count": total,
        "complete_count": complete,
        "required_fields": [FIELD_LABELS[k] for k in REQUIRED_FIELDS],
        "issues": issues,
        "verified": status in ("verified", "partial"),
    }


def _public_report(doc: Dict[str, Any], *, include_versions: bool = True) -> Dict[str, Any]:
    out = {
        "id": doc.get("id") or doc.get("_id"),
        "title": doc.get("title") or "",
        "entity": doc.get("entity") or "",
        "period": doc.get("period") or "",
        "report_no": doc.get("report_no") or "",
        "location": doc.get("location") or "",
        "auditor": doc.get("auditor") or "",
        "draft_date": doc.get("draft_date") or "",
        "final_date": doc.get("final_date") or "",
        "seed_key": doc.get("seed_key") or "",
        "is_seed": bool(doc.get("is_seed")),
        "source_filename": doc.get("source_filename") or "",
        "source_sha256": doc.get("source_sha256") or "",
        "source_content_type": doc.get("source_content_type") or "application/pdf",
        "has_source_file": bool(doc.get("source_object_key")),
        "verification": doc.get("verification") or {},
        "toc": doc.get("toc") or default_toc(),
        "sections": doc.get("sections") or [],
        "observations": doc.get("observations") or [],
        "version": doc.get("version") or 1,
        "created_at": doc.get("created_at"),
        "updated_at": doc.get("updated_at"),
        "created_by": doc.get("created_by"),
        "updated_by": doc.get("updated_by"),
    }
    if include_versions:
        out["versions"] = doc.get("versions") or []
    return out


async def list_reports(db, *, limit: int = 50) -> List[Dict[str, Any]]:
    cursor = (
        db.audit_observation_reports.find({"seed_key": {"$ne": MANUAL_WORKSPACE_SEED_KEY}})
        .sort("updated_at", -1)
        .limit(min(limit, 200))
    )
    items = []
    async for doc in cursor:
        summary = _public_report(doc, include_versions=False)
        summary["observation_count"] = len(doc.get("observations") or [])
        summary["version_count"] = len(doc.get("versions") or [])
        items.append(summary)
    return items


async def get_report(db, report_id: str) -> Optional[Dict[str, Any]]:
    doc = await db.audit_observation_reports.find_one({"_id": report_id})
    if not doc:
        doc = await db.audit_observation_reports.find_one({"id": report_id})
    if not doc:
        return None
    return _public_report(doc, include_versions=True)


async def upload_report(
    db,
    *,
    filename: str,
    data: bytes,
    content_type: str,
    user: Dict[str, Any],
) -> Dict[str, Any]:
    if not data:
        raise ValueError("Empty file")
    name = _safe_str(filename) or "audit-report.pdf"
    if not name.lower().endswith(".pdf"):
        raise ValueError("Only PDF audit observation reports are supported")

    text = extract_pdf_text(data)
    if len(text.strip()) < 80:
        raise ValueError("Could not extract text from PDF — ensure it is a text-based Internal Audit Report")

    meta = extract_report_metadata(text, name)
    observations = parse_observations_from_pdf(data)
    sections = enrich_sections_with_tables(data, parse_report_toc_sections(text))
    toc = default_toc()
    verification = verify_observations(observations)
    if not verification.get("verified"):
        # Still allow save when partial parse fails hard? User asked for verified upload.
        # Keep document but mark failed — UI can still edit manually after creating empty shells.
        pass

    report_id = _new_id("AOR")
    digest = sha256_bytes(data)
    stored = put_object(
        evidence_id=report_id,
        filename=name,
        data=data,
        content_type=content_type or "application/pdf",
    )

    actor = _safe_str(user.get("email") or user.get("name") or "unknown")
    now = _now_iso()
    version_entry = {
        "version": 1,
        "at": now,
        "by": actor,
        "summary": f"Initial upload of {name}",
        "changes": [
            {
                "scope": "report",
                "field": "source_file",
                "before": None,
                "after": name,
            },
            {
                "scope": "report",
                "field": "observations_parsed",
                "before": None,
                "after": f"{len(observations)} observations ({verification.get('complete_count', 0)} complete)",
            },
        ],
    }

    doc = {
        "_id": report_id,
        "id": report_id,
        "title": meta.get("title") or "Internal Audit Report",
        "entity": meta.get("entity") or "",
        "period": meta.get("period") or "",
        "report_no": meta.get("report_no") or "",
        "location": meta.get("location") or "",
        "auditor": meta.get("auditor") or "",
        "draft_date": meta.get("draft_date") or "",
        "final_date": meta.get("final_date") or "",
        "source_filename": name,
        "source_sha256": stored.get("sha256") or digest,
        "source_content_type": content_type or "application/pdf",
        "source_object_key": stored.get("object_key"),
        "source_storage_backend": stored.get("backend"),
        "source_bucket": stored.get("bucket"),
        "source_size": stored.get("size") or len(data),
        "verification": verification,
        "toc": toc,
        "sections": sections,
        "observations": observations,
        "version": 1,
        "versions": [version_entry],
        "created_at": now,
        "updated_at": now,
        "created_by": actor,
        "updated_by": actor,
    }
    await db.audit_observation_reports.insert_one(doc)
    return _public_report(doc, include_versions=True)


def _diff_observation(
    before: Dict[str, Any],
    after: Dict[str, Any],
) -> List[Dict[str, Any]]:
    changes: List[Dict[str, Any]] = []
    tracked = (
        "title", "area", "point_type", "risk_rating", "risk_category", "slide_label",
        "workflow_status",
        "action_plan_status",
        "action_task_id",
        *REQUIRED_FIELDS,
        "management_response",
    )
    for field in tracked:
        if field == "management_response":
            b = before.get("management_response") or {}
            a = after.get("management_response") or {}
            if b != a:
                changes.append({
                    "scope": "observation",
                    "observation_id": after.get("id") or before.get("id"),
                    "sr_no": after.get("sr_no") or before.get("sr_no"),
                    "field": field,
                    "label": "Management Response",
                    "before": _safe_str((b or {}).get("raw")),
                    "after": _safe_str((a or {}).get("raw")),
                })
            continue
        b = _safe_str(before.get(field))
        a = _safe_str(after.get(field))
        if b != a:
            changes.append({
                "scope": "observation",
                "observation_id": after.get("id") or before.get("id"),
                "sr_no": after.get("sr_no") or before.get("sr_no"),
                "field": field,
                "label": FIELD_LABELS.get(field, field),
                "before": b,
                "after": a,
            })
    # Tables / continuation pages
    if (before.get("tables") or []) != (after.get("tables") or []):
        changes.append({
            "scope": "observation",
            "observation_id": after.get("id") or before.get("id"),
            "sr_no": after.get("sr_no") or before.get("sr_no"),
            "field": "tables",
            "label": "Tables",
            "before": f"{len(before.get('tables') or [])} tables",
            "after": f"{len(after.get('tables') or [])} tables",
        })
    return changes


async def update_observation(
    db,
    *,
    report_id: str,
    observation_id: str,
    patch: Dict[str, Any],
    user: Dict[str, Any],
    change_note: str = "",
    store: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    doc = await db.audit_observation_reports.find_one({"_id": report_id})
    if not doc:
        doc = await db.audit_observation_reports.find_one({"id": report_id})
    if not doc:
        raise ValueError("Report not found")

    observations = list(doc.get("observations") or [])
    idx = next((i for i, o in enumerate(observations) if o.get("id") == observation_id), None)
    if idx is None:
        raise ValueError("Observation not found")

    current = dict(observations[idx])
    ensure_closure_fields(current)
    updated = dict(current)
    prev_status = _normalize_workflow_status(current.get("workflow_status"))
    for field in (
        "title", "area", "point_type", "risk_rating", "risk_category", "slide_label",
        "observation_footnotes", "table_amount_note", "auditor",
        "unique_theme",
        *REQUIRED_FIELDS,
    ):
        if field in patch:
            updated[field] = _safe_str(patch.get(field))
    if "is_unique_candidate" in patch:
        updated["is_unique_candidate"] = bool(patch.get("is_unique_candidate"))
    if "unique_pack_item_id" in patch:
        updated["unique_pack_item_id"] = _safe_str(patch.get("unique_pack_item_id")) or None
    if "workflow_status" in patch or "status" in patch:
        updated["workflow_status"] = _normalize_workflow_status(
            patch.get("workflow_status") if "workflow_status" in patch else patch.get("status")
        )
    if "implication" in patch and "implication_risk" not in patch:
        updated["implication_risk"] = _safe_str(patch.get("implication"))
    if "management_response" in patch and isinstance(patch.get("management_response"), dict):
        mr = dict(updated.get("management_response") or {})
        for key in (
            "incident_fix", "systemic_fix", "person_responsible", "target_date",
            "owner_email", "owner_user_id", "raw",
        ):
            if key in patch["management_response"]:
                val = patch["management_response"].get(key)
                mr[key] = _safe_str(val).lower() if key == "owner_email" else _safe_str(val)
        updated["management_response"] = normalize_management_response(mr)
    if "action_plan_status" in patch:
        new_aps = normalize_action_plan_status(patch.get("action_plan_status"))
        if new_aps == ACTION_PLAN_CLOSED:
            actor_tmp = _safe_str(user.get("email") or user.get("name") or "unknown")
            close_action_plan(updated, actor=actor_tmp)
        else:
            updated["action_plan_status"] = new_aps
            updated["action_plan_closed_at"] = None
            updated["action_plan_closed_by"] = None
    if "include_table" in patch and not patch.get("include_table"):
        updated["tables"] = []
    elif "observation_table" in patch and isinstance(patch.get("observation_table"), dict):
        rebuilt_obs = _build_observation_from_payload(
            {**patch, "include_table": True, "title": updated.get("title") or "Observation"},
            sr_no=int(updated.get("sr_no") or 1),
        )
        updated["tables"] = rebuilt_obs.get("tables") or []
    elif "tables" in patch and isinstance(patch.get("tables"), list):
        rebuilt = []
        for t in patch["tables"]:
            if not isinstance(t, dict):
                continue
            headers = [_safe_str(h) for h in (t.get("headers") or [])]
            rows = [[_safe_str(c) for c in (row or [])] for row in (t.get("rows") or [])]
            payload = {"headers": headers, "rows": rows}
            rebuilt.append({
                "page": t.get("page"),
                "headers": headers,
                "rows": rows,
                "html": table_to_html(payload),
            })
        updated["tables"] = rebuilt
    if "continuation_pages" in patch and isinstance(patch.get("continuation_pages"), list):
        updated["continuation_pages"] = patch["continuation_pages"]
    updated["layout"] = updated.get("layout") or "slide"

    actor = _safe_str(user.get("email") or user.get("name") or "unknown")
    now = _now_iso()
    apply_workflow_timestamps(updated, previous_status=prev_status, now=now)

    task_result = None
    new_status = _normalize_workflow_status(updated.get("workflow_status"))
    if store is not None and new_status in ("returned_to_auditor", "finalized"):
        task_result = ensure_observation_action_task(
            store, updated, doc, actor=actor,
        )

    ensure_closure_fields(updated)
    missing = [k for k in REQUIRED_FIELDS if not _safe_str(updated.get(k))]
    updated["missing_fields"] = missing
    updated["complete"] = len(missing) == 0

    changes = _diff_observation(current, updated)
    if task_result and task_result.get("created"):
        changes = list(changes) + [{
            "scope": "observation",
            "field": "action_task_id",
            "label": "Action task",
            "before": current.get("action_task_id"),
            "after": updated.get("action_task_id"),
        }]
    if not changes:
        return _public_report(doc, include_versions=True)

    observations[idx] = updated
    verification = verify_observations(observations)
    new_version = int(doc.get("version") or 1) + 1
    summary = _safe_str(change_note) or (
        f"Updated observation #{updated.get('sr_no')}: "
        + ", ".join(c["label"] for c in changes)
    )
    version_entry = {
        "version": new_version,
        "at": now,
        "by": actor,
        "summary": summary,
        "changes": changes,
    }
    versions = list(doc.get("versions") or [])
    versions.append(version_entry)

    await db.audit_observation_reports.update_one(
        {"_id": doc["_id"]},
        {
            "$set": {
                "observations": observations,
                "verification": verification,
                "version": new_version,
                "versions": versions,
                "updated_at": now,
                "updated_by": actor,
            }
        },
    )
    try:
        await recompute_key_metrics_score(
            db,
            report_id=str(doc.get("id") or doc.get("_id")),
            user=user,
            force=False,
        )
    except Exception:
        pass
    fresh = await db.audit_observation_reports.find_one({"_id": doc["_id"]})
    return _public_report(fresh or doc, include_versions=True)


async def update_report_meta(
    db,
    *,
    report_id: str,
    patch: Dict[str, Any],
    user: Dict[str, Any],
    change_note: str = "",
) -> Dict[str, Any]:
    doc = await db.audit_observation_reports.find_one({"_id": report_id})
    if not doc:
        doc = await db.audit_observation_reports.find_one({"id": report_id})
    if not doc:
        raise ValueError("Report not found")

    allowed = ("title", "entity", "period", "report_no", "location", "auditor", "draft_date", "final_date")
    changes: List[Dict[str, Any]] = []
    sets: Dict[str, Any] = {}
    for field in allowed:
        if field not in patch:
            continue
        before = _safe_str(doc.get(field))
        after = _safe_str(patch.get(field))
        if before == after:
            continue
        sets[field] = after
        changes.append({
            "scope": "report",
            "field": field,
            "label": field.replace("_", " ").title(),
            "before": before,
            "after": after,
        })
    if not changes:
        return _public_report(doc, include_versions=True)

    actor = _safe_str(user.get("email") or user.get("name") or "unknown")
    now = _now_iso()
    new_version = int(doc.get("version") or 1) + 1
    versions = list(doc.get("versions") or [])
    versions.append({
        "version": new_version,
        "at": now,
        "by": actor,
        "summary": _safe_str(change_note) or f"Updated report metadata: {', '.join(c['field'] for c in changes)}",
        "changes": changes,
    })
    sets.update({
        "version": new_version,
        "versions": versions,
        "updated_at": now,
        "updated_by": actor,
    })
    await db.audit_observation_reports.update_one({"_id": doc["_id"]}, {"$set": sets})
    fresh = await db.audit_observation_reports.find_one({"_id": doc["_id"]})
    return _public_report(fresh or doc, include_versions=True)


async def update_report_section(
    db,
    *,
    report_id: str,
    section_id: str,
    content: str,
    user: Dict[str, Any],
    change_note: str = "",
    tables: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    doc = await db.audit_observation_reports.find_one({"_id": report_id})
    if not doc:
        doc = await db.audit_observation_reports.find_one({"id": report_id})
    if not doc:
        raise ValueError("Report not found")

    sections = list(doc.get("sections") or [])
    if not sections:
        sections = [
            {
                "id": e["id"],
                "title": e["title"],
                "kind": e["kind"],
                "order": i + 1,
                "content": "",
                "editable": True,
            }
            for i, e in enumerate(REPORT_TOC)
        ]

    idx = next((i for i, s in enumerate(sections) if s.get("id") == section_id), None)
    if idx is None:
        raise ValueError("Section not found")

    current = dict(sections[idx])
    before = _safe_str(current.get("content"))
    after = _safe_str(content)

    # Build table blocks from request payload or preserve existing PDF tables
    if tables is not None:
        table_blocks: List[Dict[str, Any]] = []
        for t in tables:
            if not isinstance(t, dict):
                continue
            headers = [ _safe_str(h) for h in (t.get("headers") or []) ]
            rows = [
                [ _safe_str(c) for c in (row or []) ]
                for row in (t.get("rows") or [])
            ]
            # Normalize ragged rows to header width
            width = len(headers) or max((len(r) for r in rows), default=0)
            if width and not headers:
                headers = [f"Column {i + 1}" for i in range(width)]
            normalized_rows: List[List[str]] = []
            for row in rows:
                filled = list(row[:width]) if width else list(row)
                while width and len(filled) < width:
                    filled.append("")
                normalized_rows.append(filled)
            payload = {"headers": headers, "rows": normalized_rows}
            table_blocks.append({
                "type": "table",
                "page": t.get("page"),
                "headers": headers,
                "rows": normalized_rows,
                "html": table_to_html(payload),
            })
    else:
        existing_blocks = list(current.get("blocks") or [])
        table_blocks = [b for b in existing_blocks if b.get("type") == "table"]
        if not table_blocks and current.get("tables"):
            table_blocks = [
                {
                    "type": "table",
                    "page": t.get("page"),
                    "headers": t.get("headers") or [],
                    "rows": t.get("rows") or [],
                    "html": t.get("html") or table_to_html(t),
                }
                for t in (current.get("tables") or [])
            ]

    def _table_sig(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        return [
            {
                "headers": t.get("headers") or [],
                "rows": t.get("rows") or [],
            }
            for t in (items or [])
        ]

    before_tables = current.get("tables") or []
    after_tables = [
        {
            "page": b.get("page"),
            "headers": b.get("headers"),
            "rows": b.get("rows"),
            "html": b.get("html"),
        }
        for b in table_blocks
    ]
    tables_changed = tables is not None and _table_sig(before_tables) != _table_sig(after_tables)
    if before == after and not tables_changed and current.get("content_html"):
        return _public_report(doc, include_versions=True)

    new_blocks = ([{"type": "text", "text": after}] if after else []) + table_blocks

    current["content"] = after
    current["blocks"] = new_blocks
    current["content_html"] = blocks_to_content_html(new_blocks)
    current["tables"] = after_tables
    sections[idx] = current

    actor = _safe_str(user.get("email") or user.get("name") or "unknown")
    now = _now_iso()
    new_version = int(doc.get("version") or 1) + 1
    versions = list(doc.get("versions") or [])
    summary = _safe_str(change_note)
    if not summary:
        parts = []
        if before != after:
            parts.append("narrative")
        if tables_changed:
            parts.append("tables")
        summary = f"Updated section ({', '.join(parts) or 'content'}): {current.get('title') or section_id}"
    versions.append({
        "version": new_version,
        "at": now,
        "by": actor,
        "summary": summary,
        "changes": [{
            "scope": "section",
            "field": section_id,
            "label": current.get("title") or section_id,
            "before": before[:200],
            "after": after[:200],
            "tables_changed": tables_changed,
        }],
    })

    await db.audit_observation_reports.update_one(
        {"_id": doc["_id"]},
        {
            "$set": {
                "sections": sections,
                "toc": doc.get("toc") or default_toc(),
                "version": new_version,
                "versions": versions,
                "updated_at": now,
                "updated_by": actor,
            }
        },
    )
    fresh = await db.audit_observation_reports.find_one({"_id": doc["_id"]})
    return _public_report(fresh or doc, include_versions=True)


async def get_source_file(db, report_id: str) -> Tuple[bytes, str, str]:
    doc = await db.audit_observation_reports.find_one({"_id": report_id})
    if not doc:
        doc = await db.audit_observation_reports.find_one({"id": report_id})
    if not doc:
        raise ValueError("Report not found")
    key = _safe_str(doc.get("source_object_key"))
    if not key:
        raise ValueError("Source PDF is not available")
    data = get_object_bytes(
        key,
        backend=doc.get("source_storage_backend"),
        bucket=doc.get("source_bucket"),
    )
    filename = _safe_str(doc.get("source_filename")) or f"{report_id}.pdf"
    content_type = _safe_str(doc.get("source_content_type")) or "application/pdf"
    return data, filename, content_type


def build_structured_export(report: Dict[str, Any]) -> str:
    """Plain-text export of the current edited observation set (downloadable audit report)."""
    lines = [
        report.get("title") or "Internal Audit Report",
        f"Entity: {report.get('entity') or '—'}",
        f"Period: {report.get('period') or '—'}",
        f"Report No: {report.get('report_no') or '—'}",
        f"Version: {report.get('version') or 1}",
        f"Verification: {(report.get('verification') or {}).get('status') or '—'}",
        "",
        "Table of contents",
    ]
    for item in (report.get("toc") or default_toc()):
        lines.append(f"— {item.get('title')}")
    lines.extend(["", "=" * 72, ""])
    for section in report.get("sections") or []:
        if section.get("kind") == "observations":
            continue
        lines.append(section.get("title") or section.get("id") or "Section")
        lines.append(_safe_str(section.get("content")) or "—")
        lines.append("")
        lines.append("-" * 72)
        lines.append("")
    for obs in report.get("observations") or []:
        lines.append(f"Observation {obs.get('sr_no')}")
        if obs.get("title"):
            lines.append(f"Title: {obs.get('title')}")
        if obs.get("area"):
            lines.append(f"Area: {obs.get('area')}")
        if obs.get("risk_rating"):
            lines.append(f"Risk: {obs.get('risk_rating')}")
        lines.append("")
        for key in REQUIRED_FIELDS:
            lines.append(f"{FIELD_LABELS[key]}:")
            lines.append(_safe_str(obs.get(key)) or "—")
            lines.append("")
        lines.append("-" * 72)
        lines.append("")
    return "\n".join(lines)


async def ensure_cmdcl_sample_report(
    db,
    user: Dict[str, Any],
) -> Optional[Dict[str, Any]]:
    """Seed the CMDCL Sample 5 report as an editable webpage if not already present."""
    existing = await db.audit_observation_reports.find_one({"seed_key": SAMPLE_CMDCL_SEED_KEY})
    if not existing:
        existing = await db.audit_observation_reports.find_one({"source_filename": SAMPLE_CMDCL_FILENAME})
    if not existing:
        existing = await db.audit_observation_reports.find_one({
            "entity": {"$regex": r"Classic Mall Development", "$options": "i"},
        })
    if existing:
        if not existing.get("seed_key"):
            await db.audit_observation_reports.update_one(
                {"_id": existing["_id"]},
                {"$set": {"seed_key": SAMPLE_CMDCL_SEED_KEY, "is_seed": True}},
            )
            existing["seed_key"] = SAMPLE_CMDCL_SEED_KEY
            existing["is_seed"] = True
        toc = existing.get("toc") or []
        sections = existing.get("sections") or []
        dist = next((s for s in sections if s.get("id") == "report_distribution_list"), None)
        bg = next((s for s in sections if s.get("id") == "background"), None)
        dist_tables = len((dist or {}).get("tables") or [])
        bg_tables = len((bg or {}).get("tables") or [])
        has_good_tables = dist_tables >= 1 and bg_tables <= 3
        obs_list = existing.get("observations") or []
        has_slide_layout = any(o.get("layout") == "slide" for o in obs_list[:5])
        needs_toc = (
            len(toc) < len(REPORT_TOC)
            or len(sections) < len(REPORT_TOC)
            or not has_good_tables
            or not has_slide_layout
        )
        if needs_toc and existing.get("source_object_key"):
            return await reparse_report_from_source(
                db,
                report_id=str(existing.get("id") or existing.get("_id")),
                user=user,
                change_note="Restored Sample-5 slide layout for detailed observations (page 19+)",
            )
        return _public_report(existing, include_versions=True)
    if not SAMPLE_CMDCL_PATH.is_file():
        return None
    data = SAMPLE_CMDCL_PATH.read_bytes()
    result = await upload_report(
        db,
        filename=SAMPLE_CMDCL_FILENAME,
        data=data,
        content_type="application/pdf",
        user=user,
    )
    await db.audit_observation_reports.update_one(
        {"_id": result["id"]},
        {"$set": {"seed_key": SAMPLE_CMDCL_SEED_KEY, "is_seed": True}},
    )
    result["seed_key"] = SAMPLE_CMDCL_SEED_KEY
    result["is_seed"] = True
    return result


async def reparse_report_from_source(
    db,
    *,
    report_id: str,
    user: Dict[str, Any],
    change_note: str = "",
) -> Dict[str, Any]:
    """Re-convert stored PDF into editable observation webpage content."""
    doc = await db.audit_observation_reports.find_one({"_id": report_id})
    if not doc:
        doc = await db.audit_observation_reports.find_one({"id": report_id})
    if not doc:
        raise ValueError("Report not found")

    data, filename, _ = await get_source_file(db, report_id)
    text = extract_pdf_text(data)
    meta = extract_report_metadata(text, filename or doc.get("source_filename") or "")
    observations = parse_observations_from_pdf(data)
    sections = enrich_sections_with_tables(data, parse_report_toc_sections(text))
    toc = default_toc()
    verification = verify_observations(observations)

    actor = _safe_str(user.get("email") or user.get("name") or "unknown")
    now = _now_iso()
    new_version = int(doc.get("version") or 1) + 1
    before_count = len(doc.get("observations") or [])
    summary = _safe_str(change_note) or (
        f"Re-converted PDF to editable webpage ({len(observations)} observations, "
        f"{len(sections)} TOC sections)"
    )
    versions = list(doc.get("versions") or [])
    versions.append({
        "version": new_version,
        "at": now,
        "by": actor,
        "summary": summary,
        "changes": [{
            "scope": "report",
            "field": "observations_reparse",
            "before": f"{before_count} observations",
            "after": f"{len(observations)} observations · {len(sections)} TOC sections ({verification.get('status')})",
        }],
    })

    sets = {
        "title": meta.get("title") or doc.get("title"),
        "entity": meta.get("entity") or doc.get("entity"),
        "period": meta.get("period") or doc.get("period"),
        "report_no": meta.get("report_no") or doc.get("report_no"),
        "location": meta.get("location") or doc.get("location"),
        "auditor": meta.get("auditor") or doc.get("auditor"),
        "draft_date": meta.get("draft_date") or doc.get("draft_date"),
        "final_date": meta.get("final_date") or doc.get("final_date"),
        "toc": toc,
        "sections": sections,
        "observations": observations,
        "verification": verification,
        "version": new_version,
        "versions": versions,
        "updated_at": now,
        "updated_by": actor,
    }
    await db.audit_observation_reports.update_one({"_id": doc["_id"]}, {"$set": sets})
    fresh = await db.audit_observation_reports.find_one({"_id": doc["_id"]})
    return _public_report(fresh or doc, include_versions=True)


async def delete_report(
    db,
    *,
    report_id: str,
    user: Dict[str, Any],
) -> Dict[str, Any]:
    """Delete an uploaded audit observation report and its stored source PDF."""
    doc = await db.audit_observation_reports.find_one({"_id": report_id})
    if not doc:
        doc = await db.audit_observation_reports.find_one({"id": report_id})
    if not doc:
        raise ValueError("Report not found")

    object_key = _safe_str(doc.get("source_object_key"))
    storage_deleted = False
    if object_key:
        storage_deleted = delete_object(
            object_key,
            backend=doc.get("source_storage_backend"),
            bucket=doc.get("source_bucket"),
        )

    await db.audit_observation_reports.delete_one({"_id": doc["_id"]})
    actor = _safe_str(user.get("email") or user.get("name") or "unknown")
    return {
        "deleted": True,
        "id": doc.get("id") or doc.get("_id"),
        "entity": doc.get("entity") or "",
        "source_filename": doc.get("source_filename") or "",
        "storage_deleted": storage_deleted,
        "deleted_by": actor,
        "deleted_at": _now_iso(),
    }


MANUAL_WORKSPACE_SEED_KEY = "seed:manual_observations_workspace"

OBS_WORKFLOW_STATUSES = (
    "draft",
    "sent_to_management",
    "returned_to_auditor",
    "finalized",
)

# Legacy aliases kept for older records
OBS_WORKFLOW_ALIASES = {
    "draft": "draft",
    "save": "draft",
    "saved": "finalized",
    "save_observation": "finalized",
    "send_to_management": "sent_to_management",
    "sent_to_management": "sent_to_management",
    "management": "sent_to_management",
    "management_draft": "sent_to_management",
    "send_to_auditor": "returned_to_auditor",
    "returned_to_auditor": "returned_to_auditor",
    "sent_to_auditor": "returned_to_auditor",
    "awaiting_final": "returned_to_auditor",
    "final": "finalized",
    "finalized": "finalized",
}


def _normalize_workflow_status(raw: Any) -> str:
    value = _safe_str(raw).lower().replace(" ", "_").replace("-", "_")
    return OBS_WORKFLOW_ALIASES.get(value, "draft")


def workflow_step(status: Any) -> int:
    s = _normalize_workflow_status(status)
    if s == "sent_to_management":
        return 2
    if s in ("returned_to_auditor", "finalized"):
        return 3
    return 1


def _build_observation_from_payload(payload: Dict[str, Any], *, sr_no: int) -> Dict[str, Any]:
    mr = normalize_management_response(
        payload.get("management_response") if isinstance(payload.get("management_response"), dict) else {}
    )

    tables: List[Dict[str, Any]] = []
    include_table = bool(payload.get("include_table"))
    table_payload = payload.get("observation_table") or payload.get("table")
    if include_table and isinstance(table_payload, dict):
        headers = [_safe_str(h) for h in (table_payload.get("headers") or [])]
        rows = [[_safe_str(c) for c in (row or [])] for row in (table_payload.get("rows") or [])]
        rows = [r for r in rows if any(c.strip() for c in r)]
        if headers or rows:
            width = len(headers) or max((len(r) for r in rows), default=0)
            if width and not headers:
                headers = [f"Column {i + 1}" for i in range(width)]
            normalized = []
            for row in rows:
                filled = list(row[:width])
                while len(filled) < width:
                    filled.append("")
                normalized.append(filled)
            payload_tbl = {"headers": headers, "rows": normalized}
            tables.append({
                "page": None,
                "headers": headers,
                "rows": normalized,
                "html": table_to_html(payload_tbl),
            })

    fields = {
        "background": _safe_str(payload.get("background")),
        "observation": _safe_str(payload.get("observation")),
        "root_cause": _safe_str(payload.get("root_cause")),
        "implication_risk": _safe_str(payload.get("implication_risk") or payload.get("implication")),
        "recommendation": _safe_str(payload.get("recommendation")),
    }
    missing = [k for k in REQUIRED_FIELDS if not fields.get(k)]
    workflow_status = _normalize_workflow_status(payload.get("workflow_status") or payload.get("status") or "draft")
    obs = {
        "id": _new_id("OBS"),
        "sr_no": sr_no,
        "title": _safe_str(payload.get("title")) or f"Observation {sr_no}",
        "area": _safe_str(payload.get("area")),
        "point_type": _safe_str(payload.get("point_type")) or "New",
        "risk_rating": _safe_str(payload.get("risk_rating")) or "Medium",
        "risk_category": _safe_str(payload.get("risk_category")),
        "slide_label": _safe_str(payload.get("slide_label")),
        "layout": "slide",
        "background": fields["background"],
        "observation": fields["observation"],
        "root_cause": fields["root_cause"],
        "implication_risk": fields["implication_risk"],
        "recommendation": fields["recommendation"],
        "observation_footnotes": _safe_str(payload.get("observation_footnotes")),
        "table_amount_note": _safe_str(payload.get("table_amount_note")),
        "auditor": _safe_str(payload.get("auditor")) or "N.A. Shah Associates LLP",
        "management_response": mr,
        "tables": tables,
        "continuation_pages": [],
        "page_start": None,
        "page_end": None,
        "source": "manual",
        "workflow_status": workflow_status,
        "missing_fields": missing,
        "complete": len(missing) == 0,
        "action_plan_status": normalize_action_plan_status(payload.get("action_plan_status") or "open"),
        "action_plan_closed_at": None,
        "action_plan_closed_by": None,
        "action_task_id": _safe_str(payload.get("action_task_id")) or None,
        "sent_to_management_at": None,
        "returned_to_auditor_at": None,
        "unique_theme": _safe_str(payload.get("unique_theme")),
        "is_unique_candidate": bool(payload.get("is_unique_candidate")),
        "unique_pack_item_id": _safe_str(payload.get("unique_pack_item_id")) or None,
    }
    apply_workflow_timestamps(obs, previous_status=None)
    return ensure_closure_fields(obs)


async def ensure_manual_workspace_report(db, user: Dict[str, Any]) -> Dict[str, Any]:
    """Ensure a workspace report exists for manually authored observations."""
    existing = await db.audit_observation_reports.find_one({"seed_key": MANUAL_WORKSPACE_SEED_KEY})
    if existing:
        return existing

    actor = _safe_str(user.get("email") or user.get("name") or "unknown")
    now = _now_iso()
    report_id = _new_id("AOR")
    doc = {
        "_id": report_id,
        "id": report_id,
        "title": "Manual Audit Observations",
        "entity": "Manual Observations Workspace",
        "period": "",
        "report_no": "",
        "location": "",
        "auditor": "N.A. Shah Associates LLP",
        "draft_date": "",
        "final_date": "",
        "seed_key": MANUAL_WORKSPACE_SEED_KEY,
        "is_seed": True,
        "source_filename": "",
        "source_object_key": "",
        "source_sha256": "",
        "source_content_type": "",
        "toc": default_toc(),
        "sections": [],
        "observations": [],
        "verification": verify_observations([]),
        "version": 1,
        "versions": [{
            "version": 1,
            "at": now,
            "by": actor,
            "summary": "Created manual observations workspace",
            "changes": [],
        }],
        "created_at": now,
        "updated_at": now,
        "created_by": actor,
        "updated_by": actor,
    }
    await db.audit_observation_reports.insert_one(doc)
    return doc



async def resolve_section_report(
    db,
    user: Dict[str, Any],
    report_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Resolve the manual workspace or a specific uploaded report for section editors."""
    rid = _safe_str(report_id)
    if not rid:
        return await ensure_manual_workspace_report(db, user)
    doc = await db.audit_observation_reports.find_one({"_id": rid})
    if not doc:
        doc = await db.audit_observation_reports.find_one({"id": rid})
    if not doc:
        raise ValueError("Target report not found")
    if doc.get("seed_key") == MANUAL_WORKSPACE_SEED_KEY:
        raise ValueError("Choose a particular uploaded Internal Audit report, not the manual workspace")
    return doc


async def list_manual_observations(
    db,
    user: Dict[str, Any],
    report_id: Optional[str] = None,
) -> Dict[str, Any]:
    doc = await resolve_section_report(db, user, report_id)
    return {
        "report_id": doc.get("id") or doc.get("_id"),
        "title": doc.get("title") or doc.get("entity") or doc.get("source_filename") or "",
        "entity": doc.get("entity") or "",
        "is_uploaded_edit": bool(_safe_str(report_id)),
        "observations": doc.get("observations") or [],
        "version": doc.get("version") or 1,
    }


async def get_manual_report_preview(
    db,
    user: Dict[str, Any],
    report_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Assemble the full New Audit Report workspace (or uploaded report) for slide preview."""
    background = await get_manual_background(db, user, report_id)
    risk = await get_manual_risk_rating(db, user, report_id)
    distribution = await get_manual_distribution(db, user, report_id)
    sampling = await get_manual_sampling(db, user, report_id)
    key_metrics = await get_manual_key_metrics(db, user, report_id)
    overall = await get_manual_overall_analysis(db, user, report_id)
    area_wise = await get_manual_area_wise_summary(db, user, report_id)
    pio = await get_manual_process_improvement(db, user, report_id)
    outstanding = await get_manual_outstanding_customer(db, user, report_id)
    vendor_advances = await get_manual_vendor_advances(db, user, report_id)
    action_taken = await get_manual_action_taken_summary(db, user, report_id)
    manual = await list_manual_observations(db, user, report_id)
    observations = list(manual.get("observations") or [])
    slides = [
        {
            "id": "background",
            "kind": "background",
            "title": "Background",
            "slide_no": 3,
            "fields": background.get("background_fields") or {},
        },
        {
            "id": "risk_rating_methodology",
            "kind": "risk_rating",
            "title": "Risk rating methodology",
            "slide_no": 4,
            "fields": risk.get("risk_rating_fields") or {},
        },
        {
            "id": "report_distribution_list",
            "kind": "distribution",
            "title": "Report distribution list",
            "slide_no": 5,
            "fields": distribution.get("distribution_fields") or {},
        },
    ]
    sampling_fields = sampling.get("sampling_fields") or {}
    for page in sampling_fields.get("pages") or []:
        slides.append({
            "id": f"sampling_summary_{page.get('label') or page.get('slide_no')}",
            "kind": "sampling",
            "title": f"Audit scope and sampling summary ({page.get('label') or ''})".strip(),
            "slide_no": int(page.get("slide_no") or 6),
            "fields": {
                "note": sampling_fields.get("note") or "",
                "page": page,
            },
            "page_label": page.get("label") or "",
        })
    key_metrics_fields = key_metrics.get("key_metrics_fields") or {}
    slides.append({
        "id": "key_metrics_snapshot",
        "kind": "key_metrics",
        "title": "Key metrics snapshot",
        "slide_no": int(key_metrics_fields.get("slide_no") or 10),
        "fields": key_metrics_fields,
    })
    overall_fields = overall.get("overall_analysis_fields") or {}
    slides.append({
        "id": "overall_analysis",
        "kind": "overall_analysis",
        "title": "Overall analysis",
        "slide_no": int(overall_fields.get("slide_no") or 11),
        "fields": overall_fields,
    })
    area_fields = area_wise.get("area_wise_summary_fields") or {}
    slides.append({
        "id": "area_wise_summary",
        "kind": "area_wise_summary",
        "title": "Area – wise summary of observations & recommendations",
        "slide_no": int(area_fields.get("slide_no") or 12),
        "fields": area_fields,
    })
    pio_fields = pio.get("process_improvement_fields") or {}
    for i, item in enumerate(pio_fields.get("items") or []):
        slides.append({
            "id": f"process_improvement_{i + 1}",
            "kind": "process_improvement",
            "title": item.get("slide_title") or "Process Improvement Opportunities",
            "slide_no": int(item.get("slide_no") or (20 + i)),
            "fields": item,
        })
    outstanding_fields = outstanding.get("outstanding_customer_fields") or {}
    for i, item in enumerate(outstanding_fields.get("items") or []):
        slides.append({
            "id": f"outstanding_customer_{i + 1}",
            "kind": "outstanding_customer",
            "title": item.get("slide_title") or "Outstanding customer due",
            "slide_no": int(item.get("slide_no") or (21 + i)),
            "fields": item,
        })
    vendor_fields = vendor_advances.get("vendor_advances_fields") or {}
    for i, item in enumerate(vendor_fields.get("items") or []):
        slides.append({
            "id": f"vendor_advances_{i + 1}",
            "kind": "vendor_advances",
            "title": item.get("slide_title") or "Unadjusted vendor advances",
            "slide_no": int(item.get("slide_no") or (24 + i)),
            "fields": item,
        })
    action_fields = action_taken.get("action_taken_summary_fields") or {}
    for i, item in enumerate(action_fields.get("items") or []):
        slides.append({
            "id": f"action_taken_summary_{i + 1}",
            "kind": "action_taken_summary",
            "title": item.get("slide_title") or "Action taken summary for previous audit observations",
            "slide_no": int(item.get("slide_no") or (33 + i)),
            "fields": item,
        })
    obs_start = 25
    for i, obs in enumerate(observations):
        slides.append({
            "id": obs.get("id") or f"obs-{i + 1}",
            "kind": "observation",
            "title": obs.get("title") or f"Observation {i + 1}",
            "slide_no": obs_start + i,
            "observation": obs,
            "workflow_status": obs.get("workflow_status") or "draft",
        })
    auditor = (
        background.get("auditor")
        or risk.get("auditor")
        or distribution.get("auditor")
        or sampling.get("auditor")
        or key_metrics.get("auditor")
        or overall.get("auditor")
        or area_wise.get("auditor")
        or pio.get("auditor")
        or outstanding.get("auditor")
        or vendor_advances.get("auditor")
        or action_taken.get("auditor")
        or "N.A. Shah Associates LLP"
    )
    return {
        "report_id": manual.get("report_id"),
        "title": (manual.get("title") and f"Edit report — {manual.get('title')}") if manual.get("is_uploaded_edit") else "New Audit Report — Preview",
        "edit_report_id": _safe_str(report_id) or None,
        "auditor": auditor,
        "version": manual.get("version") or 1,
        "slide_count": len(slides),
        "observation_count": len(observations),
        "slides": slides,
        "background_fields": background.get("background_fields") or {},
        "risk_rating_fields": risk.get("risk_rating_fields") or {},
        "distribution_fields": distribution.get("distribution_fields") or {},
        "sampling_fields": sampling_fields,
        "key_metrics_fields": key_metrics_fields,
        "overall_analysis_fields": overall_fields,
        "area_wise_summary_fields": area_fields,
        "process_improvement_fields": pio_fields,
        "outstanding_customer_fields": outstanding_fields,
        "vendor_advances_fields": vendor_fields,
        "action_taken_summary_fields": action_fields,
        "observations": observations,
    }


def _default_background_fields() -> Dict[str, str]:
    return {
        "scope_of_work": (
            "Pursuant to our appointment as internal auditors of [Company Name] "
            "[hereinafter referred to as the 'Company'], and as per the agreed scope of work, "
            "we have carried out the internal audit for following areas for the period "
            "[Period] (hereinafter referred to as the \"audit period\"):\n"
            "• Revenue\n"
            "• RA bills of contractors\n"
            "• Statutory compliances\n"
            "• Expenses, vendor management and payables\n"
            "• Finance and accounts\n"
            "Our scope of work involves reporting on weakness in internal controls, risk management, "
            "governance framework, highlighting any exceptions and suggest or recommend improvements "
            "in the design and operations of controls based on the internal audit of aforesaid areas "
            "with respect to the site operations."
        ),
        "objectives_of_audit": (
            "• Test the effectiveness of controls and SOP / authority matrix\n"
            "• Evaluate the risk of errors & omission\n"
            "• Assess vulnerability of the system towards fraud risk\n"
            "• Ensure compliance with specific management guidelines & instructions for transactions"
        ),
        "management_responsibility": (
            "The operations of the systems, procedures and controls are the responsibility of the management"
        ),
    }


def _compose_background_content(fields: Dict[str, str]) -> str:
    scope = _safe_str(fields.get("scope_of_work"))
    objectives = _safe_str(fields.get("objectives_of_audit"))
    management = _safe_str(fields.get("management_responsibility"))
    parts = []
    if scope:
        parts.append(f"Scope of work\n{scope}")
    if objectives:
        parts.append(f"Objectives of audit\n{objectives}")
    if management:
        parts.append(f"Management responsibility\n{management}")
    return "\n\n".join(parts)




def _merge_section_payload(sections: List[Dict[str, Any]], idx: int, payload: Dict[str, Any]) -> None:
    """Update section in place without wiping PDF tables or blanking existing content."""
    merged = dict(sections[idx])
    prev_tables = list(merged.get("tables") or [])
    prev_content = _safe_str(merged.get("content"))
    merged.update(payload)
    if not payload.get("tables") and prev_tables:
        merged["tables"] = prev_tables
    if not _safe_str(merged.get("content")) and prev_content:
        merged["content"] = prev_content
        merged["blocks"] = sections[idx].get("blocks") or merged.get("blocks") or []
    sections[idx] = merged


def _hydrate_background_fields_from_section(sec: Dict[str, Any], defaults: Dict[str, str]) -> Dict[str, str]:
    """Prefer structured fields; else split narrative content; else Sample-5 defaults."""
    fields = dict(sec.get("background_fields") or {})
    if any(_safe_str(fields.get(k)) for k in defaults):
        for key in defaults:
            fields.setdefault(key, "")
        return {
            "scope_of_work": _safe_str(fields.get("scope_of_work")),
            "objectives_of_audit": _safe_str(fields.get("objectives_of_audit")),
            "management_responsibility": _safe_str(fields.get("management_responsibility")),
        }

    content = _safe_str(sec.get("content"))
    if not content:
        return dict(defaults)

    patterns = [
        ("scope_of_work", r"(?is)scope\s+of\s+work\s*[:\-]?\s*(.*?)(?=objectives?\s+of\s+audit|management\s+responsibility|\Z)"),
        ("objectives_of_audit", r"(?is)objectives?\s+of\s+audit\s*[:\-]?\s*(.*?)(?=management\s+responsibility|\Z)"),
        ("management_responsibility", r"(?is)management\s+responsibility\s*[:\-]?\s*(.*)\Z"),
    ]
    split: Dict[str, str] = {}
    for key, pat in patterns:
        m = re.search(pat, content)
        if m:
            split[key] = _safe_str(m.group(1))
    if any(split.values()):
        return {
            "scope_of_work": split.get("scope_of_work") or "",
            "objectives_of_audit": split.get("objectives_of_audit") or "",
            "management_responsibility": split.get("management_responsibility") or "",
        }
    # Keep full narrative in Scope so Edit sections does not look blank / lose PDF text
    return {
        "scope_of_work": content,
        "objectives_of_audit": "",
        "management_responsibility": "",
    }


def _ensure_report_sections(doc: Dict[str, Any]) -> List[Dict[str, Any]]:
    sections = list(doc.get("sections") or [])
    if sections:
        return sections
    return [
        {
            "id": e["id"],
            "title": e["title"],
            "kind": e["kind"],
            "order": i + 1,
            "content": "",
            "editable": True,
        }
        for i, e in enumerate(REPORT_TOC)
    ]


def _upsert_background_section(
    sections: List[Dict[str, Any]],
    fields: Dict[str, str],
    *,
    auditor: str = "N.A. Shah Associates LLP",
) -> List[Dict[str, Any]]:
    content = _compose_background_content(fields)
    payload = {
        "id": "background",
        "title": "Background",
        "kind": "background_slide",
        "order": 1,
        "content": content,
        "editable": True,
        "background_fields": {
            "scope_of_work": _safe_str(fields.get("scope_of_work")),
            "objectives_of_audit": _safe_str(fields.get("objectives_of_audit")),
            "management_responsibility": _safe_str(fields.get("management_responsibility")),
        },
        "auditor": auditor,
        "blocks": [{"type": "text", "text": content}] if content else [],
        "content_html": "",
        "tables": [],
    }
    if content:
        payload["content_html"] = f"<div class='aor-background-slide'>{_html_escape(content).replace(chr(10), '<br/>')}</div>"
    idx = next((i for i, s in enumerate(sections) if s.get("id") == "background"), None)
    if idx is None:
        sections.insert(0, payload)
    else:
        _merge_section_payload(sections, idx, payload)
    return sections


async def get_manual_background(db, user: Dict[str, Any], report_id: Optional[str] = None) -> Dict[str, Any]:
    doc = await resolve_section_report(db, user, report_id)
    sections = _ensure_report_sections(doc)
    bg = next((s for s in sections if s.get("id") == "background"), None) or {}
    defaults = _default_background_fields()
    fields = _hydrate_background_fields_from_section(bg, defaults)
    return {
        "report_id": doc.get("id") or doc.get("_id"),
        "section_id": "background",
        "background_fields": fields,
        "auditor": _safe_str(bg.get("auditor") or doc.get("auditor") or "N.A. Shah Associates LLP"),
        "version": doc.get("version") or 1,
    }


async def save_manual_background(
    db,
    *,
    payload: Dict[str, Any],
    user: Dict[str, Any],
    report_id: Optional[str] = None,
) -> Dict[str, Any]:
    doc = await resolve_section_report(db, user, report_id or payload.get("report_id"))
    fields = {
        "scope_of_work": _safe_str((payload.get("background_fields") or payload).get("scope_of_work")),
        "objectives_of_audit": _safe_str((payload.get("background_fields") or payload).get("objectives_of_audit")),
        "management_responsibility": _safe_str(
            (payload.get("background_fields") or payload).get("management_responsibility")
        ),
    }
    if not any(fields.values()):
        raise ValueError("Provide at least one of Scope of work, Objectives of audit, or Management responsibility")

    actor = _safe_str(user.get("email") or user.get("name") or "unknown")
    now = _now_iso()
    auditor = _safe_str(payload.get("auditor") or doc.get("auditor") or "N.A. Shah Associates LLP")
    sections = _upsert_background_section(_ensure_report_sections(doc), fields, auditor=auditor)
    new_version = int(doc.get("version") or 1) + 1
    versions = list(doc.get("versions") or [])
    versions.append({
        "version": new_version,
        "at": now,
        "by": actor,
        "summary": "Saved Background section (Scope / Objectives / Management responsibility)",
        "changes": [{"scope": "section", "field": "background", "after": "background_fields"}],
    })
    await db.audit_observation_reports.update_one(
        {"_id": doc["_id"]},
        {
            "$set": {
                "sections": sections,
                "version": new_version,
                "versions": versions,
                "updated_at": now,
                "updated_by": actor,
                "auditor": auditor,
            }
        },
    )
    bg = next(s for s in sections if s.get("id") == "background")
    return {
        "saved": True,
        "report_id": doc.get("id") or doc.get("_id"),
        "section": bg,
        "background_fields": bg.get("background_fields"),
        "version": new_version,
    }


async def apply_background_to_report(
    db,
    *,
    target_report_id: str,
    payload: Dict[str, Any],
    user: Dict[str, Any],
) -> Dict[str, Any]:
    """Save background fields into a particular uploaded report library."""
    # Persist on manual workspace first
    await save_manual_background(db, payload=payload, user=user)

    target = await db.audit_observation_reports.find_one({"_id": target_report_id})
    if not target:
        target = await db.audit_observation_reports.find_one({"id": target_report_id})
    if not target:
        raise ValueError("Target report not found")
    if target.get("seed_key") == MANUAL_WORKSPACE_SEED_KEY:
        raise ValueError("Choose a particular uploaded Internal Audit report, not the manual workspace")

    fields = {
        "scope_of_work": _safe_str((payload.get("background_fields") or payload).get("scope_of_work")),
        "objectives_of_audit": _safe_str((payload.get("background_fields") or payload).get("objectives_of_audit")),
        "management_responsibility": _safe_str(
            (payload.get("background_fields") or payload).get("management_responsibility")
        ),
    }
    actor = _safe_str(user.get("email") or user.get("name") or "unknown")
    now = _now_iso()
    auditor = _safe_str(payload.get("auditor") or target.get("auditor") or "N.A. Shah Associates LLP")
    sections = _upsert_background_section(_ensure_report_sections(target), fields, auditor=auditor)
    new_version = int(target.get("version") or 1) + 1
    versions = list(target.get("versions") or [])
    versions.append({
        "version": new_version,
        "at": now,
        "by": actor,
        "summary": "Applied Background section from New Audit Report workspace",
        "changes": [{"scope": "section", "field": "background", "after": "background_fields"}],
    })
    await db.audit_observation_reports.update_one(
        {"_id": target["_id"]},
        {
            "$set": {
                "sections": sections,
                "version": new_version,
                "versions": versions,
                "updated_at": now,
                "updated_by": actor,
            }
        },
    )
    bg = next(s for s in sections if s.get("id") == "background")
    return {
        "applied": True,
        "target_report_id": target.get("id") or target.get("_id"),
        "section": bg,
        "background_fields": bg.get("background_fields"),
        "version": new_version,
    }



def _default_risk_rating_fields() -> Dict[str, Any]:
    return {
        "ratings_intro": (
            "The points reported in this report have been classified into the following ratings:"
        ),
        "ratings": [
            {"rating": "High risk", "indicator": "High", "tone": "high"},
            {"rating": "Medium risk", "indicator": "Medium", "tone": "medium"},
            {"rating": "Low risk", "indicator": "Low", "tone": "low"},
            {"rating": "Recommendation", "indicator": "Recommendatory", "tone": "recommendatory"},
            {"rating": "Information", "indicator": "Informative", "tone": "informative"},
        ],
        "legends_intro": (
            "Further, they have also been segregated between new point and carried forward point "
            "based on the previous internal audit reports shared with The Phoenix Group."
        ),
        "legends": [
            {"label": "New point", "indicator": "New"},
            {"label": "Carried forward point", "indicator": "Repeat"},
        ],
        "methodology_note": (
            "The methodology for classification of points into above categories is based on methodology "
            "specified in The Phoenix Group Internal Audit (IA) Charter and guidelines shared by the "
            "Group IA team of the Company."
        ),
        "categories_intro": (
            "Further audit points reported in this report have been classified into the following categories:"
        ),
        "categories": [
            {"category": "People", "description": "Human errors in transactions"},
            {"category": "Process", "description": "Process not adhered/Absent"},
            {"category": "System", "description": "Not automated/system not being used"},
        ],
    }


def _normalize_risk_rating_fields(raw: Any) -> Dict[str, Any]:
    defaults = _default_risk_rating_fields()
    src = raw if isinstance(raw, dict) else {}
    ratings = []
    for i, row in enumerate(src.get("ratings") or defaults["ratings"]):
        if not isinstance(row, dict):
            continue
        base = defaults["ratings"][i] if i < len(defaults["ratings"]) else {"tone": "low"}
        ratings.append({
            "rating": _safe_str(row.get("rating")),
            "indicator": _safe_str(row.get("indicator")),
            "tone": _safe_str(row.get("tone") or base.get("tone") or "low").lower(),
        })
    legends = []
    for row in (src.get("legends") or defaults["legends"]):
        if not isinstance(row, dict):
            continue
        legends.append({
            "label": _safe_str(row.get("label")),
            "indicator": _safe_str(row.get("indicator")),
        })
    categories = []
    for row in (src.get("categories") or defaults["categories"]):
        if not isinstance(row, dict):
            continue
        categories.append({
            "category": _safe_str(row.get("category")),
            "description": _safe_str(row.get("description")),
        })
    return {
        "ratings_intro": _safe_str(src.get("ratings_intro")) or defaults["ratings_intro"],
        "ratings": ratings or defaults["ratings"],
        "legends_intro": _safe_str(src.get("legends_intro")) or defaults["legends_intro"],
        "legends": legends or defaults["legends"],
        "methodology_note": _safe_str(src.get("methodology_note")) or defaults["methodology_note"],
        "categories_intro": _safe_str(src.get("categories_intro")) or defaults["categories_intro"],
        "categories": categories or defaults["categories"],
    }


def _compose_risk_rating_content(fields: Dict[str, Any]) -> str:
    lines = [
        _safe_str(fields.get("ratings_intro")),
        "Rating | Indicator",
    ]
    for row in fields.get("ratings") or []:
        lines.append(f"{row.get('rating')} | {row.get('indicator')}")
    lines.append("")
    lines.append(_safe_str(fields.get("legends_intro")))
    lines.append("Other Legends | Indicator")
    for row in fields.get("legends") or []:
        lines.append(f"{row.get('label')} | {row.get('indicator')}")
    lines.append("")
    lines.append(_safe_str(fields.get("methodology_note")))
    lines.append("")
    lines.append(_safe_str(fields.get("categories_intro")))
    for row in fields.get("categories") or []:
        lines.append(f"{row.get('category')} | {row.get('description')}")
    return "\n".join(lines)


def _upsert_risk_rating_section(
    sections: List[Dict[str, Any]],
    fields: Dict[str, Any],
    *,
    auditor: str = "N.A. Shah Associates LLP",
) -> List[Dict[str, Any]]:
    normalized = _normalize_risk_rating_fields(fields)
    content = _compose_risk_rating_content(normalized)
    payload = {
        "id": "risk_rating_methodology",
        "title": "Risk rating methodology",
        "kind": "risk_rating_slide",
        "order": 2,
        "content": content,
        "editable": True,
        "risk_rating_fields": normalized,
        "auditor": auditor,
        "blocks": [{"type": "text", "text": content}] if content else [],
        "content_html": "",
        "tables": [],
    }
    if content:
        payload["content_html"] = (
            f"<div class='aor-risk-rating-slide'>{_html_escape(content).replace(chr(10), '<br/>')}</div>"
        )
    idx = next((i for i, s in enumerate(sections) if s.get("id") == "risk_rating_methodology"), None)
    if idx is None:
        # place after background if present
        bg_idx = next((i for i, s in enumerate(sections) if s.get("id") == "background"), None)
        insert_at = (bg_idx + 1) if bg_idx is not None else 0
        sections.insert(insert_at, payload)
    else:
        _merge_section_payload(sections, idx, payload)
    return sections


async def get_manual_risk_rating(db, user: Dict[str, Any], report_id: Optional[str] = None) -> Dict[str, Any]:
    doc = await resolve_section_report(db, user, report_id)
    sections = _ensure_report_sections(doc)
    sec = next((s for s in sections if s.get("id") == "risk_rating_methodology"), None) or {}
    fields = _normalize_risk_rating_fields(sec.get("risk_rating_fields") or _default_risk_rating_fields())
    return {
        "report_id": doc.get("id") or doc.get("_id"),
        "section_id": "risk_rating_methodology",
        "risk_rating_fields": fields,
        "auditor": _safe_str(sec.get("auditor") or doc.get("auditor") or "N.A. Shah Associates LLP"),
        "version": doc.get("version") or 1,
    }


async def save_manual_risk_rating(
    db,
    *,
    payload: Dict[str, Any],
    user: Dict[str, Any],
    report_id: Optional[str] = None,
) -> Dict[str, Any]:
    doc = await resolve_section_report(db, user, report_id or payload.get("report_id"))
    fields = _normalize_risk_rating_fields(payload.get("risk_rating_fields") or payload)
    actor = _safe_str(user.get("email") or user.get("name") or "unknown")
    now = _now_iso()
    auditor = _safe_str(payload.get("auditor") or doc.get("auditor") or "N.A. Shah Associates LLP")
    sections = _upsert_risk_rating_section(_ensure_report_sections(doc), fields, auditor=auditor)
    new_version = int(doc.get("version") or 1) + 1
    versions = list(doc.get("versions") or [])
    versions.append({
        "version": new_version,
        "at": now,
        "by": actor,
        "summary": "Saved Risk rating methodology section",
        "changes": [{"scope": "section", "field": "risk_rating_methodology", "after": "risk_rating_fields"}],
    })
    await db.audit_observation_reports.update_one(
        {"_id": doc["_id"]},
        {
            "$set": {
                "sections": sections,
                "version": new_version,
                "versions": versions,
                "updated_at": now,
                "updated_by": actor,
                "auditor": auditor,
            }
        },
    )
    sec = next(s for s in sections if s.get("id") == "risk_rating_methodology")
    return {
        "saved": True,
        "report_id": doc.get("id") or doc.get("_id"),
        "section": sec,
        "risk_rating_fields": sec.get("risk_rating_fields"),
        "version": new_version,
    }


async def apply_risk_rating_to_report(
    db,
    *,
    target_report_id: str,
    payload: Dict[str, Any],
    user: Dict[str, Any],
) -> Dict[str, Any]:
    await save_manual_risk_rating(db, payload=payload, user=user)
    target = await db.audit_observation_reports.find_one({"_id": target_report_id})
    if not target:
        target = await db.audit_observation_reports.find_one({"id": target_report_id})
    if not target:
        raise ValueError("Target report not found")
    if target.get("seed_key") == MANUAL_WORKSPACE_SEED_KEY:
        raise ValueError("Choose a particular uploaded Internal Audit report, not the manual workspace")

    fields = _normalize_risk_rating_fields(payload.get("risk_rating_fields") or payload)
    actor = _safe_str(user.get("email") or user.get("name") or "unknown")
    now = _now_iso()
    auditor = _safe_str(payload.get("auditor") or target.get("auditor") or "N.A. Shah Associates LLP")
    sections = _upsert_risk_rating_section(_ensure_report_sections(target), fields, auditor=auditor)
    new_version = int(target.get("version") or 1) + 1
    versions = list(target.get("versions") or [])
    versions.append({
        "version": new_version,
        "at": now,
        "by": actor,
        "summary": "Applied Risk rating methodology section from New Audit Report workspace",
        "changes": [{"scope": "section", "field": "risk_rating_methodology", "after": "risk_rating_fields"}],
    })
    await db.audit_observation_reports.update_one(
        {"_id": target["_id"]},
        {
            "$set": {
                "sections": sections,
                "version": new_version,
                "versions": versions,
                "updated_at": now,
                "updated_by": actor,
            }
        },
    )
    sec = next(s for s in sections if s.get("id") == "risk_rating_methodology")
    return {
        "applied": True,
        "target_report_id": target.get("id") or target.get("_id"),
        "section": sec,
        "risk_rating_fields": sec.get("risk_rating_fields"),
        "version": new_version,
    }



def _default_distribution_fields() -> Dict[str, Any]:
    return {
        "rows": [
            {
                "report_type": "Draft & Final Report",
                "recipient": "Rammohan Gupta",
                "designation": "Vice President - Finance & Accounts – Site",
            },
            {
                "report_type": "",
                "recipient": "Amit Rathi",
                "designation": "Senior General Manager – Finance & Accounts",
            },
            {
                "report_type": "",
                "recipient": "Kaushal Hemani",
                "designation": "Vice President - Internal Audit",
            },
            {
                "report_type": "",
                "recipient": "Pavithra Rodrigues",
                "designation": "General Manager - Internal Audit",
            },
            {
                "report_type": "Final report",
                "recipient": "Raghav Bajoria",
                "designation": "Chief Business Officer – South and East, Resi and Development",
            },
            {
                "report_type": "",
                "recipient": "Kailash Gupta",
                "designation": "Group Chief Financial Officer",
            },
            {
                "report_type": "",
                "recipient": "Varun Parwal",
                "designation": "Executive Director – Corporate, IR and Strategy",
            },
            {
                "report_type": "",
                "recipient": "Rajesh Patil",
                "designation": "Development Director",
            },
            {
                "report_type": "",
                "recipient": "Lalit Jain",
                "designation": "Group Finance Controller & Senior Vice President",
            },
        ],
        "note": "Note: Report may be further circulated to stakeholders as deemed necessary by Group IA Team.",
    }


def _normalize_distribution_fields(raw: Any) -> Dict[str, Any]:
    defaults = _default_distribution_fields()
    src = raw if isinstance(raw, dict) else {}
    rows = []
    for row in (src.get("rows") or defaults["rows"]):
        if not isinstance(row, dict):
            continue
        rows.append({
            "report_type": _safe_str(row.get("report_type")),
            "recipient": _safe_str(row.get("recipient")),
            "designation": _safe_str(row.get("designation")),
        })
    note = _safe_str(src.get("note"))
    if not note and not rows:
        return defaults
    return {
        "rows": rows or defaults["rows"],
        "note": note or defaults["note"],
    }


def _compose_distribution_content(fields: Dict[str, Any]) -> str:
    lines = ["Report type | Name of recipient | Designation"]
    for row in fields.get("rows") or []:
        lines.append(
            f"{row.get('report_type') or ''} | {row.get('recipient') or ''} | {row.get('designation') or ''}"
        )
    note = _safe_str(fields.get("note"))
    if note:
        lines.append("")
        lines.append(note)
    return "\n".join(lines)


def _upsert_distribution_section(
    sections: List[Dict[str, Any]],
    fields: Dict[str, Any],
    *,
    auditor: str = "N.A. Shah Associates LLP",
) -> List[Dict[str, Any]]:
    normalized = _normalize_distribution_fields(fields)
    content = _compose_distribution_content(normalized)
    payload = {
        "id": "report_distribution_list",
        "title": "Report distribution list",
        "kind": "distribution_slide",
        "order": 3,
        "content": content,
        "editable": True,
        "distribution_fields": normalized,
        "auditor": auditor,
        "blocks": [{"type": "text", "text": content}] if content else [],
        "content_html": "",
        "tables": [],
    }
    if content:
        payload["content_html"] = (
            f"<div class='aor-distribution-slide'>{_html_escape(content).replace(chr(10), '<br/>')}</div>"
        )
    idx = next((i for i, s in enumerate(sections) if s.get("id") == "report_distribution_list"), None)
    if idx is None:
        # after risk rating if present, else after background, else start
        risk_idx = next((i for i, s in enumerate(sections) if s.get("id") == "risk_rating_methodology"), None)
        bg_idx = next((i for i, s in enumerate(sections) if s.get("id") == "background"), None)
        if risk_idx is not None:
            insert_at = risk_idx + 1
        elif bg_idx is not None:
            insert_at = bg_idx + 1
        else:
            insert_at = 0
        sections.insert(insert_at, payload)
    else:
        _merge_section_payload(sections, idx, payload)
    return sections


async def get_manual_distribution(db, user: Dict[str, Any], report_id: Optional[str] = None) -> Dict[str, Any]:
    doc = await resolve_section_report(db, user, report_id)
    sections = _ensure_report_sections(doc)
    sec = next((s for s in sections if s.get("id") == "report_distribution_list"), None) or {}
    fields = _normalize_distribution_fields(sec.get("distribution_fields") or _default_distribution_fields())
    return {
        "report_id": doc.get("id") or doc.get("_id"),
        "section_id": "report_distribution_list",
        "distribution_fields": fields,
        "auditor": _safe_str(sec.get("auditor") or doc.get("auditor") or "N.A. Shah Associates LLP"),
        "version": doc.get("version") or 1,
    }


async def save_manual_distribution(
    db,
    *,
    payload: Dict[str, Any],
    user: Dict[str, Any],
    report_id: Optional[str] = None,
) -> Dict[str, Any]:
    doc = await resolve_section_report(db, user, report_id or payload.get("report_id"))
    fields = _normalize_distribution_fields(payload.get("distribution_fields") or payload)
    actor = _safe_str(user.get("email") or user.get("name") or "unknown")
    now = _now_iso()
    auditor = _safe_str(payload.get("auditor") or doc.get("auditor") or "N.A. Shah Associates LLP")
    sections = _upsert_distribution_section(_ensure_report_sections(doc), fields, auditor=auditor)
    new_version = int(doc.get("version") or 1) + 1
    versions = list(doc.get("versions") or [])
    versions.append({
        "version": new_version,
        "at": now,
        "by": actor,
        "summary": "Saved Report distribution list section",
        "changes": [{"scope": "section", "field": "report_distribution_list", "after": "distribution_fields"}],
    })
    await db.audit_observation_reports.update_one(
        {"_id": doc["_id"]},
        {
            "$set": {
                "sections": sections,
                "version": new_version,
                "versions": versions,
                "updated_at": now,
                "updated_by": actor,
                "auditor": auditor,
            }
        },
    )
    sec = next(s for s in sections if s.get("id") == "report_distribution_list")
    return {
        "saved": True,
        "report_id": doc.get("id") or doc.get("_id"),
        "section": sec,
        "distribution_fields": sec.get("distribution_fields"),
        "version": new_version,
    }


async def apply_distribution_to_report(
    db,
    *,
    target_report_id: str,
    payload: Dict[str, Any],
    user: Dict[str, Any],
) -> Dict[str, Any]:
    await save_manual_distribution(db, payload=payload, user=user)
    target = await db.audit_observation_reports.find_one({"_id": target_report_id})
    if not target:
        target = await db.audit_observation_reports.find_one({"id": target_report_id})
    if not target:
        raise ValueError("Target report not found")
    if target.get("seed_key") == MANUAL_WORKSPACE_SEED_KEY:
        raise ValueError("Choose a particular uploaded Internal Audit report, not the manual workspace")

    fields = _normalize_distribution_fields(payload.get("distribution_fields") or payload)
    actor = _safe_str(user.get("email") or user.get("name") or "unknown")
    now = _now_iso()
    auditor = _safe_str(payload.get("auditor") or target.get("auditor") or "N.A. Shah Associates LLP")
    sections = _upsert_distribution_section(_ensure_report_sections(target), fields, auditor=auditor)
    new_version = int(target.get("version") or 1) + 1
    versions = list(target.get("versions") or [])
    versions.append({
        "version": new_version,
        "at": now,
        "by": actor,
        "summary": "Applied Report distribution list from New Audit Report workspace",
        "changes": [{"scope": "section", "field": "report_distribution_list", "after": "distribution_fields"}],
    })
    await db.audit_observation_reports.update_one(
        {"_id": target["_id"]},
        {
            "$set": {
                "sections": sections,
                "version": new_version,
                "versions": versions,
                "updated_at": now,
                "updated_by": actor,
            }
        },
    )
    sec = next(s for s in sections if s.get("id") == "report_distribution_list")
    return {
        "applied": True,
        "target_report_id": target.get("id") or target.get("_id"),
        "section": sec,
        "distribution_fields": sec.get("distribution_fields"),
        "version": new_version,
    }



def _default_sampling_fields() -> Dict[str, Any]:
    return default_sampling_fields()


def _normalize_sampling_fields(raw: Any) -> Dict[str, Any]:
    defaults = _default_sampling_fields()
    src = raw if isinstance(raw, dict) else {}
    pages_in = src.get("pages") if isinstance(src.get("pages"), list) else None
    pages = []
    for i, page in enumerate(pages_in or defaults["pages"]):
        if not isinstance(page, dict):
            continue
        base = defaults["pages"][i] if i < len(defaults["pages"]) else {"label": f"{i+1}/?", "slide_no": 6 + i}
        rows = []
        for row in (page.get("rows") or []):
            if not isinstance(row, dict):
                continue
            rows.append({
                "sr_no": _safe_str(row.get("sr_no")),
                "area": _safe_str(row.get("area")),
                "checkpoint": _safe_str(row.get("checkpoint")),
                "pop_count": _safe_str(row.get("pop_count")) or "-",
                "pop_value": _safe_str(row.get("pop_value")) or "-",
                "sample_count": _safe_str(row.get("sample_count")) or "-",
                "sample_value": _safe_str(row.get("sample_value")) or "-",
                "cov_count": _safe_str(row.get("cov_count")) or "-",
                "cov_value": _safe_str(row.get("cov_value")) or "-",
            })
        pages.append({
            "label": _safe_str(page.get("label")) or base.get("label") or f"{i+1}/{len(pages_in or defaults['pages'])}",
            "slide_no": int(page.get("slide_no") or base.get("slide_no") or (6 + i)),
            "rows": rows,
        })
    note = _safe_str(src.get("note")) or defaults["note"]
    if not pages:
        return defaults
    return {"note": note, "pages": pages}


def _compose_sampling_content(fields: Dict[str, Any]) -> str:
    lines = ["Sr. No. | Area | Checkpoints | Pop Count | Pop Value | Sample Count | Sample Value | Cov Count | Cov Value"]
    for page in fields.get("pages") or []:
        lines.append(f"--- Page {page.get('label')} ---")
        for row in page.get("rows") or []:
            lines.append(
                f"{row.get('sr_no')} | {row.get('area')} | {row.get('checkpoint')} | "
                f"{row.get('pop_count')} | {row.get('pop_value')} | {row.get('sample_count')} | "
                f"{row.get('sample_value')} | {row.get('cov_count')} | {row.get('cov_value')}"
            )
    note = _safe_str(fields.get("note"))
    if note:
        lines.append("")
        lines.append(note)
    return "\n".join(lines)


def _upsert_sampling_section(
    sections: List[Dict[str, Any]],
    fields: Dict[str, Any],
    *,
    auditor: str = "N.A. Shah Associates LLP",
) -> List[Dict[str, Any]]:
    normalized = _normalize_sampling_fields(fields)
    content = _compose_sampling_content(normalized)
    payload = {
        "id": "sampling_summary",
        "title": "Audit scope and sampling summary",
        "kind": "sampling_slide",
        "order": 4,
        "content": content,
        "editable": True,
        "sampling_fields": normalized,
        "auditor": auditor,
        "blocks": [{"type": "text", "text": content}] if content else [],
        "content_html": "",
        "tables": [],
    }
    if content:
        payload["content_html"] = (
            f"<div class='aor-sampling-slide'>{_html_escape(content).replace(chr(10), '<br/>')}</div>"
        )
    idx = next((i for i, s in enumerate(sections) if s.get("id") == "sampling_summary"), None)
    if idx is None:
        dist_idx = next((i for i, s in enumerate(sections) if s.get("id") == "report_distribution_list"), None)
        risk_idx = next((i for i, s in enumerate(sections) if s.get("id") == "risk_rating_methodology"), None)
        bg_idx = next((i for i, s in enumerate(sections) if s.get("id") == "background"), None)
        if dist_idx is not None:
            insert_at = dist_idx + 1
        elif risk_idx is not None:
            insert_at = risk_idx + 1
        elif bg_idx is not None:
            insert_at = bg_idx + 1
        else:
            insert_at = 0
        sections.insert(insert_at, payload)
    else:
        _merge_section_payload(sections, idx, payload)
    return sections


async def get_manual_sampling(db, user: Dict[str, Any], report_id: Optional[str] = None) -> Dict[str, Any]:
    doc = await resolve_section_report(db, user, report_id)
    sections = _ensure_report_sections(doc)
    sec = next((s for s in sections if s.get("id") == "sampling_summary"), None) or {}
    fields = _normalize_sampling_fields(sec.get("sampling_fields") or _default_sampling_fields())
    return {
        "report_id": doc.get("id") or doc.get("_id"),
        "section_id": "sampling_summary",
        "sampling_fields": fields,
        "auditor": _safe_str(sec.get("auditor") or doc.get("auditor") or "N.A. Shah Associates LLP"),
        "version": doc.get("version") or 1,
    }


async def save_manual_sampling(
    db,
    *,
    payload: Dict[str, Any],
    user: Dict[str, Any],
    report_id: Optional[str] = None,
) -> Dict[str, Any]:
    doc = await resolve_section_report(db, user, report_id or payload.get("report_id"))
    fields = _normalize_sampling_fields(payload.get("sampling_fields") or payload)
    actor = _safe_str(user.get("email") or user.get("name") or "unknown")
    now = _now_iso()
    auditor = _safe_str(payload.get("auditor") or doc.get("auditor") or "N.A. Shah Associates LLP")
    sections = _upsert_sampling_section(_ensure_report_sections(doc), fields, auditor=auditor)
    new_version = int(doc.get("version") or 1) + 1
    versions = list(doc.get("versions") or [])
    versions.append({
        "version": new_version,
        "at": now,
        "by": actor,
        "summary": "Saved Audit scope and sampling summary section",
        "changes": [{"scope": "section", "field": "sampling_summary", "after": "sampling_fields"}],
    })
    await db.audit_observation_reports.update_one(
        {"_id": doc["_id"]},
        {
            "$set": {
                "sections": sections,
                "version": new_version,
                "versions": versions,
                "updated_at": now,
                "updated_by": actor,
                "auditor": auditor,
            }
        },
    )
    sec = next(s for s in sections if s.get("id") == "sampling_summary")
    return {
        "saved": True,
        "report_id": doc.get("id") or doc.get("_id"),
        "section": sec,
        "sampling_fields": sec.get("sampling_fields"),
        "version": new_version,
    }


async def apply_sampling_to_report(
    db,
    *,
    target_report_id: str,
    payload: Dict[str, Any],
    user: Dict[str, Any],
) -> Dict[str, Any]:
    await save_manual_sampling(db, payload=payload, user=user)
    target = await db.audit_observation_reports.find_one({"_id": target_report_id})
    if not target:
        target = await db.audit_observation_reports.find_one({"id": target_report_id})
    if not target:
        raise ValueError("Target report not found")
    if target.get("seed_key") == MANUAL_WORKSPACE_SEED_KEY:
        raise ValueError("Choose a particular uploaded Internal Audit report, not the manual workspace")

    fields = _normalize_sampling_fields(payload.get("sampling_fields") or payload)
    actor = _safe_str(user.get("email") or user.get("name") or "unknown")
    now = _now_iso()
    auditor = _safe_str(payload.get("auditor") or target.get("auditor") or "N.A. Shah Associates LLP")
    sections = _upsert_sampling_section(_ensure_report_sections(target), fields, auditor=auditor)
    new_version = int(target.get("version") or 1) + 1
    versions = list(target.get("versions") or [])
    versions.append({
        "version": new_version,
        "at": now,
        "by": actor,
        "summary": "Applied Audit scope and sampling summary from New Audit Report workspace",
        "changes": [{"scope": "section", "field": "sampling_summary", "after": "sampling_fields"}],
    })
    await db.audit_observation_reports.update_one(
        {"_id": target["_id"]},
        {
            "$set": {
                "sections": sections,
                "version": new_version,
                "versions": versions,
                "updated_at": now,
                "updated_by": actor,
            }
        },
    )
    sec = next(s for s in sections if s.get("id") == "sampling_summary")
    return {
        "applied": True,
        "target_report_id": target.get("id") or target.get("_id"),
        "section": sec,
        "sampling_fields": sec.get("sampling_fields"),
        "version": new_version,
    }



def _default_key_metrics_fields() -> Dict[str, Any]:
    return {
        "section_title": "Audit score",
        "period_a_label": "2025-26 / Q1 & Q2",
        "period_b_label": "2025-26 / Q3 & Q4",
        "slide_no": 10,
        "note": (
            "Note: The audit tier rating provided above is in line with the guidelines "
            "specified in The Phoenix Group IA Charter."
        ),
        "rows": [
            {"particulars": "Process audit score", "period_a": "62", "period_b": "72", "emphasis": False},
            {"particulars": "Action taken score", "period_a": "14", "period_b": "15", "emphasis": False},
            {"particulars": "Total score [out of 100]", "period_a": "76", "period_b": "87", "emphasis": True},
            {"particulars": "Audit tier rating", "period_a": "Tier 3", "period_b": "Tier 2", "emphasis": True},
        ],
    }


def _normalize_key_metrics_fields(raw: Any) -> Dict[str, Any]:
    defaults = _default_key_metrics_fields()
    src = raw if isinstance(raw, dict) else {}
    rows_in = src.get("rows") if isinstance(src.get("rows"), list) else None
    rows = []
    for row in (rows_in if rows_in is not None else defaults["rows"]):
        if not isinstance(row, dict):
            continue
        rows.append({
            "particulars": _safe_str(row.get("particulars")),
            "period_a": _safe_str(row.get("period_a")),
            "period_b": _safe_str(row.get("period_b")),
            "emphasis": bool(row.get("emphasis")),
        })
    if not rows:
        rows = list(defaults["rows"])
    slide_no = src.get("slide_no")
    try:
        slide_no = int(slide_no) if slide_no not in (None, "") else defaults["slide_no"]
    except (TypeError, ValueError):
        slide_no = defaults["slide_no"]
    out = {
        "section_title": _safe_str(src.get("section_title")) or defaults["section_title"],
        "period_a_label": _safe_str(src.get("period_a_label")) or defaults["period_a_label"],
        "period_b_label": _safe_str(src.get("period_b_label")) or defaults["period_b_label"],
        "slide_no": slide_no,
        "note": _safe_str(src.get("note")) if "note" in src else defaults["note"],
        "rows": rows,
    }
    # Preserve auto-score metadata when present
    if "score_source" in src:
        out["score_source"] = _safe_str(src.get("score_source")) or "unknown"
    if "score_computed_at" in src:
        out["score_computed_at"] = src.get("score_computed_at")
    if "score_overridden_at" in src:
        out["score_overridden_at"] = src.get("score_overridden_at")
    if "score_breakdown" in src and isinstance(src.get("score_breakdown"), dict):
        out["score_breakdown"] = src.get("score_breakdown")
    for key in ("score_process", "score_action", "score_total", "score_tier"):
        if key in src:
            out[key] = src.get(key)
    return out


def _prior_action_from_fields(fields: Dict[str, Any], slot: str = "period_b") -> Optional[float]:
    for row in fields.get("rows") or []:
        particulars = _safe_str(row.get("particulars")).lower()
        if "action" not in particulars:
            continue
        raw = _safe_str(row.get(slot) or row.get("period_a") or row.get("period_b"))
        try:
            return float(raw)
        except (TypeError, ValueError):
            return None
    return None


async def _atr_items_for_entity(db, entity: str) -> List[Dict[str, Any]]:
    """Best-effort: gather ATR items matching report entity across packs."""
    entity_l = _safe_str(entity).lower()
    if not entity_l:
        return []
    items: List[Dict[str, Any]] = []
    seen = set()
    cursor = db.atr_packs.find({}).sort("updated_at", -1)
    async for pack in cursor:
        pack_entity = _safe_str(pack.get("entity")).lower()
        if not pack_entity:
            continue
        if entity_l not in pack_entity and pack_entity not in entity_l:
            continue
        for raw in pack.get("items") or []:
            if not isinstance(raw, dict):
                continue
            key = _safe_str(raw.get("id")) or _safe_str(raw.get("sr_no")) + "|" + _safe_str(raw.get("recommendation"))[:80]
            if key and key in seen:
                continue
            if key:
                seen.add(key)
            items.append(raw)
    return items


async def recompute_key_metrics_score(
    db,
    *,
    report_id: str,
    user: Dict[str, Any],
    force: bool = True,
    period_slot: str = "period_b",
) -> Dict[str, Any]:
    """Recompute Process/Action/Total/Tier into key_metrics_snapshot.

    When force=False and score_source is manual, skip overwrite.
    Empty observation set leaves existing defaults unchanged.
    """
    doc = await db.audit_observation_reports.find_one({"_id": report_id})
    if not doc:
        doc = await db.audit_observation_reports.find_one({"id": report_id})
    if not doc:
        raise ValueError("Report not found")

    sections = _ensure_report_sections(doc)
    sec = next((s for s in sections if s.get("id") == "key_metrics_snapshot"), None) or {}
    fields = _normalize_key_metrics_fields(sec.get("key_metrics_fields") or _default_key_metrics_fields())
    if not force and score_source_of(fields) == "manual":
        return {
            "skipped": True,
            "reason": "manual_override",
            "report_id": doc.get("id") or doc.get("_id"),
            "key_metrics_fields": fields,
        }

    observations = list(doc.get("observations") or [])
    # Skip wipe when no rated observations
    rated = [o for o in observations if _safe_str((o or {}).get("risk_rating"))]
    if not rated:
        return {
            "skipped": True,
            "reason": "no_observations",
            "report_id": doc.get("id") or doc.get("_id"),
            "key_metrics_fields": fields,
        }

    atr_items = await _atr_items_for_entity(db, doc.get("entity") or "")
    prior_action = _prior_action_from_fields(fields, period_slot)
    score = compute_audit_score(
        observations=observations,
        atr_items=atr_items,
        prior_action=prior_action if not atr_items else None,
    )
    if score.get("process") is None:
        return {
            "skipped": True,
            "reason": "no_process_score",
            "report_id": doc.get("id") or doc.get("_id"),
            "key_metrics_fields": fields,
        }

    updated_fields = apply_computed_to_key_metrics_fields(
        fields, score, period_slot=period_slot, fill_empty_other_slot=True,
    )
    actor = _safe_str(user.get("email") or user.get("name") or "system")
    now = _now_iso()
    auditor = _safe_str(sec.get("auditor") or doc.get("auditor") or "N.A. Shah Associates LLP")
    sections = _upsert_key_metrics_section(sections, updated_fields, auditor=auditor)
    new_version = int(doc.get("version") or 1) + 1
    versions = list(doc.get("versions") or [])
    versions.append({
        "version": new_version,
        "at": now,
        "by": actor,
        "summary": (
            f"Recomputed audit score: process={score.get('process')} "
            f"action={score.get('action')} total={score.get('total')} {score.get('tier')}"
        ),
        "changes": [{"scope": "section", "field": "key_metrics_score", "after": score.get("total")}],
    })
    await db.audit_observation_reports.update_one(
        {"_id": doc["_id"]},
        {
            "$set": {
                "sections": sections,
                "version": new_version,
                "versions": versions,
                "updated_at": now,
                "updated_by": actor,
            }
        },
    )
    return {
        "skipped": False,
        "report_id": doc.get("id") or doc.get("_id"),
        "key_metrics_fields": updated_fields,
        "score": score,
        "version": new_version,
    }


def _compose_key_metrics_content(fields: Dict[str, Any]) -> str:
    lines = [
        fields.get("section_title") or "Audit score",
        f"Particulars | {fields.get('period_a_label')} | {fields.get('period_b_label')}",
    ]
    for row in fields.get("rows") or []:
        lines.append(f"{row.get('particulars')} | {row.get('period_a')} | {row.get('period_b')}")
    note = _safe_str(fields.get("note"))
    if note:
        lines.append("")
        lines.append(note)
    return "\n".join(lines)


def _upsert_key_metrics_section(
    sections: List[Dict[str, Any]],
    fields: Dict[str, Any],
    *,
    auditor: str = "N.A. Shah Associates LLP",
) -> List[Dict[str, Any]]:
    normalized = _normalize_key_metrics_fields(fields)
    content = _compose_key_metrics_content(normalized)
    payload = {
        "id": "key_metrics_snapshot",
        "title": "Key metrics snapshot",
        "kind": "key_metrics_slide",
        "order": 5,
        "content": content,
        "editable": True,
        "key_metrics_fields": normalized,
        "auditor": auditor,
        "blocks": [{"type": "text", "text": content}] if content else [],
        "content_html": "",
        "tables": [],
    }
    if content:
        payload["content_html"] = (
            f"<div class='aor-key-metrics-slide'>{_html_escape(content).replace(chr(10), '<br/>')}</div>"
        )
    idx = next((i for i, s in enumerate(sections) if s.get("id") == "key_metrics_snapshot"), None)
    if idx is None:
        samp_idx = next((i for i, s in enumerate(sections) if s.get("id") == "sampling_summary"), None)
        dist_idx = next((i for i, s in enumerate(sections) if s.get("id") == "report_distribution_list"), None)
        risk_idx = next((i for i, s in enumerate(sections) if s.get("id") == "risk_rating_methodology"), None)
        bg_idx = next((i for i, s in enumerate(sections) if s.get("id") == "background"), None)
        if samp_idx is not None:
            insert_at = samp_idx + 1
        elif dist_idx is not None:
            insert_at = dist_idx + 1
        elif risk_idx is not None:
            insert_at = risk_idx + 1
        elif bg_idx is not None:
            insert_at = bg_idx + 1
        else:
            insert_at = 0
        sections.insert(insert_at, payload)
    else:
        _merge_section_payload(sections, idx, payload)
    return sections


async def get_manual_key_metrics(db, user: Dict[str, Any], report_id: Optional[str] = None) -> Dict[str, Any]:
    doc = await resolve_section_report(db, user, report_id)
    sections = _ensure_report_sections(doc)
    sec = next((s for s in sections if s.get("id") == "key_metrics_snapshot"), None) or {}
    fields = _normalize_key_metrics_fields(sec.get("key_metrics_fields") or _default_key_metrics_fields())
    return {
        "report_id": doc.get("id") or doc.get("_id"),
        "section_id": "key_metrics_snapshot",
        "key_metrics_fields": fields,
        "auditor": _safe_str(sec.get("auditor") or doc.get("auditor") or "N.A. Shah Associates LLP"),
        "version": doc.get("version") or 1,
    }


async def save_manual_key_metrics(
    db,
    *,
    payload: Dict[str, Any],
    user: Dict[str, Any],
    report_id: Optional[str] = None,
) -> Dict[str, Any]:
    doc = await resolve_section_report(db, user, report_id or payload.get("report_id"))
    fields = _normalize_key_metrics_fields(payload.get("key_metrics_fields") or payload)
    # User-edited scores become a manual override until Recalculate
    if payload.get("mark_manual") is not False:
        fields = mark_key_metrics_manual(fields)
    actor = _safe_str(user.get("email") or user.get("name") or "unknown")
    now = _now_iso()
    auditor = _safe_str(payload.get("auditor") or doc.get("auditor") or "N.A. Shah Associates LLP")
    sections = _upsert_key_metrics_section(_ensure_report_sections(doc), fields, auditor=auditor)
    new_version = int(doc.get("version") or 1) + 1
    versions = list(doc.get("versions") or [])
    versions.append({
        "version": new_version,
        "at": now,
        "by": actor,
        "summary": "Saved Key metrics snapshot section",
        "changes": [{"scope": "section", "field": "key_metrics_snapshot", "after": "key_metrics_fields"}],
    })
    await db.audit_observation_reports.update_one(
        {"_id": doc["_id"]},
        {
            "$set": {
                "sections": sections,
                "version": new_version,
                "versions": versions,
                "updated_at": now,
                "updated_by": actor,
                "auditor": auditor,
            }
        },
    )
    sec = next(s for s in sections if s.get("id") == "key_metrics_snapshot")
    return {
        "saved": True,
        "report_id": doc.get("id") or doc.get("_id"),
        "section": sec,
        "key_metrics_fields": sec.get("key_metrics_fields"),
        "version": new_version,
    }


async def apply_key_metrics_to_report(
    db,
    *,
    target_report_id: str,
    payload: Dict[str, Any],
    user: Dict[str, Any],
) -> Dict[str, Any]:
    await save_manual_key_metrics(db, payload=payload, user=user)
    target = await db.audit_observation_reports.find_one({"_id": target_report_id})
    if not target:
        target = await db.audit_observation_reports.find_one({"id": target_report_id})
    if not target:
        raise ValueError("Target report not found")
    if target.get("seed_key") == MANUAL_WORKSPACE_SEED_KEY:
        raise ValueError("Choose a particular uploaded Internal Audit report, not the manual workspace")

    fields = _normalize_key_metrics_fields(payload.get("key_metrics_fields") or payload)
    if payload.get("mark_manual") is not False:
        fields = mark_key_metrics_manual(fields)
    actor = _safe_str(user.get("email") or user.get("name") or "unknown")
    now = _now_iso()
    auditor = _safe_str(payload.get("auditor") or target.get("auditor") or "N.A. Shah Associates LLP")
    sections = _upsert_key_metrics_section(_ensure_report_sections(target), fields, auditor=auditor)
    new_version = int(target.get("version") or 1) + 1
    versions = list(target.get("versions") or [])
    versions.append({
        "version": new_version,
        "at": now,
        "by": actor,
        "summary": "Applied Key metrics snapshot from New Audit Report workspace",
        "changes": [{"scope": "section", "field": "key_metrics_snapshot", "after": "key_metrics_fields"}],
    })
    await db.audit_observation_reports.update_one(
        {"_id": target["_id"]},
        {
            "$set": {
                "sections": sections,
                "version": new_version,
                "versions": versions,
                "updated_at": now,
                "updated_by": actor,
            }
        },
    )
    sec = next(s for s in sections if s.get("id") == "key_metrics_snapshot")
    return {
        "applied": True,
        "target_report_id": target.get("id") or target.get("_id"),
        "section": sec,
        "key_metrics_fields": sec.get("key_metrics_fields"),
        "version": new_version,
    }



def _default_overall_analysis_fields() -> Dict[str, Any]:
    return {
        "slide_no": 11,
        "note": (
            "Note: Risk rating provided above is in line with the guidelines specified "
            "in Phoenix Group IA Charter and guidelines provided by the Group IA team."
        ),
        "rows": [
            {
                "area": "Revenue",
                "high": "-",
                "medium": "3",
                "low": "2",
                "recommendatory": "1",
                "informative": "1",
                "people": "4",
                "process": "-",
                "system": "3",
                "slide_ref": "14-21",
            },
            {
                "area": "Expenses, vendor management and payables",
                "high": "-",
                "medium": "-",
                "low": "5",
                "recommendatory": "1",
                "informative": "-",
                "people": "5",
                "process": "3",
                "system": "-",
                "slide_ref": "22-31",
            },
        ],
    }


def _metric_cell(value: Any) -> str:
    s = _safe_str(value).strip()
    return s if s else "-"


def _normalize_overall_analysis_fields(raw: Any) -> Dict[str, Any]:
    defaults = _default_overall_analysis_fields()
    src = raw if isinstance(raw, dict) else {}
    rows_in = src.get("rows") if isinstance(src.get("rows"), list) else None
    rows = []
    for row in (rows_in if rows_in is not None else defaults["rows"]):
        if not isinstance(row, dict):
            continue
        rows.append({
            "area": _safe_str(row.get("area")),
            "high": _metric_cell(row.get("high")),
            "medium": _metric_cell(row.get("medium")),
            "low": _metric_cell(row.get("low")),
            "recommendatory": _metric_cell(row.get("recommendatory")),
            "informative": _metric_cell(row.get("informative")),
            "people": _metric_cell(row.get("people")),
            "process": _metric_cell(row.get("process")),
            "system": _metric_cell(row.get("system")),
            "slide_ref": _safe_str(row.get("slide_ref")),
        })
    if not rows:
        rows = list(defaults["rows"])
    slide_no = src.get("slide_no")
    try:
        slide_no = int(slide_no) if slide_no not in (None, "") else defaults["slide_no"]
    except (TypeError, ValueError):
        slide_no = defaults["slide_no"]
    return {
        "slide_no": slide_no,
        "note": _safe_str(src.get("note")) if "note" in src else defaults["note"],
        "rows": rows,
    }


def _compose_overall_analysis_content(fields: Dict[str, Any]) -> str:
    lines = [
        "Area | High | Medium | Low | Recommendatory | Informative | People | Process | System | Slide No."
    ]
    for row in fields.get("rows") or []:
        lines.append(
            f"{row.get('area')} | {row.get('high')} | {row.get('medium')} | {row.get('low')} | "
            f"{row.get('recommendatory')} | {row.get('informative')} | {row.get('people')} | "
            f"{row.get('process')} | {row.get('system')} | {row.get('slide_ref')}"
        )
    note = _safe_str(fields.get("note"))
    if note:
        lines.append("")
        lines.append(note)
    return "\n".join(lines)


def _upsert_overall_analysis_section(
    sections: List[Dict[str, Any]],
    fields: Dict[str, Any],
    *,
    auditor: str = "N.A. Shah Associates LLP",
) -> List[Dict[str, Any]]:
    normalized = _normalize_overall_analysis_fields(fields)
    content = _compose_overall_analysis_content(normalized)
    payload = {
        "id": "overall_analysis",
        "title": "Overall analysis",
        "kind": "overall_analysis_slide",
        "order": 6,
        "content": content,
        "editable": True,
        "overall_analysis_fields": normalized,
        "auditor": auditor,
        "blocks": [{"type": "text", "text": content}] if content else [],
        "content_html": "",
        "tables": [],
    }
    if content:
        payload["content_html"] = (
            f"<div class='aor-overall-analysis-slide'>{_html_escape(content).replace(chr(10), '<br/>')}</div>"
        )
    idx = next((i for i, s in enumerate(sections) if s.get("id") == "overall_analysis"), None)
    if idx is None:
        km_idx = next((i for i, s in enumerate(sections) if s.get("id") == "key_metrics_snapshot"), None)
        samp_idx = next((i for i, s in enumerate(sections) if s.get("id") == "sampling_summary"), None)
        dist_idx = next((i for i, s in enumerate(sections) if s.get("id") == "report_distribution_list"), None)
        if km_idx is not None:
            insert_at = km_idx + 1
        elif samp_idx is not None:
            insert_at = samp_idx + 1
        elif dist_idx is not None:
            insert_at = dist_idx + 1
        else:
            insert_at = 0
        sections.insert(insert_at, payload)
    else:
        _merge_section_payload(sections, idx, payload)
    return sections


async def get_manual_overall_analysis(db, user: Dict[str, Any], report_id: Optional[str] = None) -> Dict[str, Any]:
    doc = await resolve_section_report(db, user, report_id)
    sections = _ensure_report_sections(doc)
    sec = next((s for s in sections if s.get("id") == "overall_analysis"), None) or {}
    fields = _normalize_overall_analysis_fields(
        sec.get("overall_analysis_fields") or _default_overall_analysis_fields()
    )
    return {
        "report_id": doc.get("id") or doc.get("_id"),
        "section_id": "overall_analysis",
        "overall_analysis_fields": fields,
        "auditor": _safe_str(sec.get("auditor") or doc.get("auditor") or "N.A. Shah Associates LLP"),
        "version": doc.get("version") or 1,
    }


async def save_manual_overall_analysis(
    db,
    *,
    payload: Dict[str, Any],
    user: Dict[str, Any],
    report_id: Optional[str] = None,
) -> Dict[str, Any]:
    doc = await resolve_section_report(db, user, report_id or payload.get("report_id"))
    fields = _normalize_overall_analysis_fields(payload.get("overall_analysis_fields") or payload)
    actor = _safe_str(user.get("email") or user.get("name") or "unknown")
    now = _now_iso()
    auditor = _safe_str(payload.get("auditor") or doc.get("auditor") or "N.A. Shah Associates LLP")
    sections = _upsert_overall_analysis_section(_ensure_report_sections(doc), fields, auditor=auditor)
    new_version = int(doc.get("version") or 1) + 1
    versions = list(doc.get("versions") or [])
    versions.append({
        "version": new_version,
        "at": now,
        "by": actor,
        "summary": "Saved Overall analysis section",
        "changes": [{"scope": "section", "field": "overall_analysis", "after": "overall_analysis_fields"}],
    })
    await db.audit_observation_reports.update_one(
        {"_id": doc["_id"]},
        {
            "$set": {
                "sections": sections,
                "version": new_version,
                "versions": versions,
                "updated_at": now,
                "updated_by": actor,
                "auditor": auditor,
            }
        },
    )
    sec = next(s for s in sections if s.get("id") == "overall_analysis")
    return {
        "saved": True,
        "report_id": doc.get("id") or doc.get("_id"),
        "section": sec,
        "overall_analysis_fields": sec.get("overall_analysis_fields"),
        "version": new_version,
    }


async def apply_overall_analysis_to_report(
    db,
    *,
    target_report_id: str,
    payload: Dict[str, Any],
    user: Dict[str, Any],
) -> Dict[str, Any]:
    await save_manual_overall_analysis(db, payload=payload, user=user)
    target = await db.audit_observation_reports.find_one({"_id": target_report_id})
    if not target:
        target = await db.audit_observation_reports.find_one({"id": target_report_id})
    if not target:
        raise ValueError("Target report not found")
    if target.get("seed_key") == MANUAL_WORKSPACE_SEED_KEY:
        raise ValueError("Choose a particular uploaded Internal Audit report, not the manual workspace")

    fields = _normalize_overall_analysis_fields(payload.get("overall_analysis_fields") or payload)
    actor = _safe_str(user.get("email") or user.get("name") or "unknown")
    now = _now_iso()
    auditor = _safe_str(payload.get("auditor") or target.get("auditor") or "N.A. Shah Associates LLP")
    sections = _upsert_overall_analysis_section(_ensure_report_sections(target), fields, auditor=auditor)
    new_version = int(target.get("version") or 1) + 1
    versions = list(target.get("versions") or [])
    versions.append({
        "version": new_version,
        "at": now,
        "by": actor,
        "summary": "Applied Overall analysis from New Audit Report workspace",
        "changes": [{"scope": "section", "field": "overall_analysis", "after": "overall_analysis_fields"}],
    })
    await db.audit_observation_reports.update_one(
        {"_id": target["_id"]},
        {
            "$set": {
                "sections": sections,
                "version": new_version,
                "versions": versions,
                "updated_at": now,
                "updated_by": actor,
            }
        },
    )
    sec = next(s for s in sections if s.get("id") == "overall_analysis")
    return {
        "applied": True,
        "target_report_id": target.get("id") or target.get("_id"),
        "section": sec,
        "overall_analysis_fields": sec.get("overall_analysis_fields"),
        "version": new_version,
    }



def _default_area_wise_summary_fields() -> Dict[str, Any]:
    return {
        "slide_no": 12,
        "rows": [
            {
                "sr_no": "1",
                "area": "Revenue",
                "observation": "Delay of 2 to 71 days in raising of demand of ₹ 6,575 lakhs",
                "root_cause": "People & System",
                "risk_rating": "Medium",
                "new_repeat": "New",
                "slide_ref": "15",
            },
            {
                "sr_no": "2",
                "area": "",
                "observation": "Mismatch in customer balances as per SAP and SFDC due to system integration issues and incomplete entries",
                "root_cause": "People & System",
                "risk_rating": "Medium",
                "new_repeat": "New",
                "slide_ref": "16-17",
            },
            {
                "sr_no": "3",
                "area": "",
                "observation": "Cancellation of unit amounting to ₹ 799.98 lakhs not approved in SFDC",
                "root_cause": "People",
                "risk_rating": "Low",
                "new_repeat": "New",
                "slide_ref": "18",
            },
            {
                "sr_no": "4",
                "area": "",
                "observation": 'Units booked in the name of customer shown as "Available for Sale" in SFDC',
                "root_cause": "People & System",
                "risk_rating": "Low",
                "new_repeat": "New",
                "slide_ref": "19",
            },
            {
                "sr_no": "5",
                "area": "",
                "observation": "Explore the feasibility of implementing a payment gateway for improved customer receipt identification",
                "root_cause": "-",
                "risk_rating": "Recommendatory",
                "new_repeat": "New",
                "slide_ref": "20",
            },
            {
                "sr_no": "6",
                "area": "",
                "observation": "Outstanding customer due as on 05-Mar-26",
                "root_cause": "-",
                "risk_rating": "Informative",
                "new_repeat": "Repeat",
                "slide_ref": "21",
            },
            {
                "sr_no": "7",
                "area": "Expenses, vendor management and payables",
                "observation": "Unadjusted vendor advances of ₹ 34.79 lakhs",
                "root_cause": "People & Process",
                "risk_rating": "Medium",
                "new_repeat": "Repeat",
                "slide_ref": "23-24",
            },
            {
                "sr_no": "8",
                "area": "",
                "observation": "Furniture and fixtures of ₹ 0.67 lakhs expensed out in SAP",
                "root_cause": "People",
                "risk_rating": "Low",
                "new_repeat": "New",
                "slide_ref": "25",
            },
            {
                "sr_no": "9",
                "area": "",
                "observation": "No process to review open POs and unapproved POs in SAP",
                "root_cause": "People & Process",
                "risk_rating": "Low",
                "new_repeat": "New",
                "slide_ref": "26-27",
            },
            {
                "sr_no": "10",
                "area": "",
                "observation": "Time lag of 2 to 446 days in accounting of expenses amounting to ₹ 82.99 lakhs",
                "root_cause": "People",
                "risk_rating": "Low",
                "new_repeat": "Repeat",
                "slide_ref": "28",
            },
            {
                "sr_no": "11",
                "area": "",
                "observation": "Knocking off entries not passed against vendor advances and GST kept on hold",
                "root_cause": "People & Process",
                "risk_rating": "Low",
                "new_repeat": "Repeat",
                "slide_ref": "29-30",
            },
            {
                "sr_no": "12",
                "area": "",
                "observation": "Need to utilize existing SAP budget control features for effective budget monitoring",
                "root_cause": "-",
                "risk_rating": "Recommendatory",
                "new_repeat": "New",
                "slide_ref": "31",
            },
        ],
    }


def _normalize_area_wise_summary_fields(raw: Any) -> Dict[str, Any]:
    defaults = _default_area_wise_summary_fields()
    src = raw if isinstance(raw, dict) else {}
    rows_in = src.get("rows") if isinstance(src.get("rows"), list) else None
    rows = []
    for i, row in enumerate(rows_in if rows_in is not None else defaults["rows"]):
        if not isinstance(row, dict):
            continue
        rows.append({
            "sr_no": _safe_str(row.get("sr_no")) or str(i + 1),
            "area": _safe_str(row.get("area")),
            "observation": _safe_str(row.get("observation")),
            "root_cause": _safe_str(row.get("root_cause")) or "-",
            "risk_rating": _safe_str(row.get("risk_rating")),
            "new_repeat": _safe_str(row.get("new_repeat")),
            "slide_ref": _safe_str(row.get("slide_ref")),
        })
    if not rows:
        rows = list(defaults["rows"])
    slide_no = src.get("slide_no")
    try:
        slide_no = int(slide_no) if slide_no not in (None, "") else defaults["slide_no"]
    except (TypeError, ValueError):
        slide_no = defaults["slide_no"]
    return {"slide_no": slide_no, "rows": rows}


def _compose_area_wise_summary_content(fields: Dict[str, Any]) -> str:
    lines = ["Sr. No. | Area | Audit Observation | Root Cause | Risk Rating | New/Repeat | Slide No."]
    for row in fields.get("rows") or []:
        lines.append(
            f"{row.get('sr_no')} | {row.get('area')} | {row.get('observation')} | "
            f"{row.get('root_cause')} | {row.get('risk_rating')} | {row.get('new_repeat')} | {row.get('slide_ref')}"
        )
    return "\n".join(lines)


def _upsert_area_wise_summary_section(
    sections: List[Dict[str, Any]],
    fields: Dict[str, Any],
    *,
    auditor: str = "N.A. Shah Associates LLP",
) -> List[Dict[str, Any]]:
    normalized = _normalize_area_wise_summary_fields(fields)
    content = _compose_area_wise_summary_content(normalized)
    payload = {
        "id": "area_wise_summary",
        "title": "Area – wise summary of observations & recommendations",
        "kind": "area_wise_summary_slide",
        "order": 7,
        "content": content,
        "editable": True,
        "area_wise_summary_fields": normalized,
        "auditor": auditor,
        "blocks": [{"type": "text", "text": content}] if content else [],
        "content_html": "",
        "tables": [],
    }
    if content:
        payload["content_html"] = (
            f"<div class='aor-area-wise-summary-slide'>{_html_escape(content).replace(chr(10), '<br/>')}</div>"
        )
    idx = next((i for i, s in enumerate(sections) if s.get("id") == "area_wise_summary"), None)
    if idx is None:
        oa_idx = next((i for i, s in enumerate(sections) if s.get("id") == "overall_analysis"), None)
        km_idx = next((i for i, s in enumerate(sections) if s.get("id") == "key_metrics_snapshot"), None)
        if oa_idx is not None:
            insert_at = oa_idx + 1
        elif km_idx is not None:
            insert_at = km_idx + 1
        else:
            insert_at = 0
        sections.insert(insert_at, payload)
    else:
        _merge_section_payload(sections, idx, payload)
    return sections


async def get_manual_area_wise_summary(db, user: Dict[str, Any], report_id: Optional[str] = None) -> Dict[str, Any]:
    doc = await resolve_section_report(db, user, report_id)
    sections = _ensure_report_sections(doc)
    sec = next((s for s in sections if s.get("id") == "area_wise_summary"), None) or {}
    fields = _normalize_area_wise_summary_fields(
        sec.get("area_wise_summary_fields") or _default_area_wise_summary_fields()
    )
    return {
        "report_id": doc.get("id") or doc.get("_id"),
        "section_id": "area_wise_summary",
        "area_wise_summary_fields": fields,
        "auditor": _safe_str(sec.get("auditor") or doc.get("auditor") or "N.A. Shah Associates LLP"),
        "version": doc.get("version") or 1,
    }


async def save_manual_area_wise_summary(
    db,
    *,
    payload: Dict[str, Any],
    user: Dict[str, Any],
    report_id: Optional[str] = None,
) -> Dict[str, Any]:
    doc = await resolve_section_report(db, user, report_id or payload.get("report_id"))
    fields = _normalize_area_wise_summary_fields(payload.get("area_wise_summary_fields") or payload)
    actor = _safe_str(user.get("email") or user.get("name") or "unknown")
    now = _now_iso()
    auditor = _safe_str(payload.get("auditor") or doc.get("auditor") or "N.A. Shah Associates LLP")
    sections = _upsert_area_wise_summary_section(_ensure_report_sections(doc), fields, auditor=auditor)
    new_version = int(doc.get("version") or 1) + 1
    versions = list(doc.get("versions") or [])
    versions.append({
        "version": new_version,
        "at": now,
        "by": actor,
        "summary": "Saved Area-wise summary of observations & recommendations section",
        "changes": [{"scope": "section", "field": "area_wise_summary", "after": "area_wise_summary_fields"}],
    })
    await db.audit_observation_reports.update_one(
        {"_id": doc["_id"]},
        {
            "$set": {
                "sections": sections,
                "version": new_version,
                "versions": versions,
                "updated_at": now,
                "updated_by": actor,
                "auditor": auditor,
            }
        },
    )
    sec = next(s for s in sections if s.get("id") == "area_wise_summary")
    return {
        "saved": True,
        "report_id": doc.get("id") or doc.get("_id"),
        "section": sec,
        "area_wise_summary_fields": sec.get("area_wise_summary_fields"),
        "version": new_version,
    }


async def apply_area_wise_summary_to_report(
    db,
    *,
    target_report_id: str,
    payload: Dict[str, Any],
    user: Dict[str, Any],
) -> Dict[str, Any]:
    await save_manual_area_wise_summary(db, payload=payload, user=user)
    target = await db.audit_observation_reports.find_one({"_id": target_report_id})
    if not target:
        target = await db.audit_observation_reports.find_one({"id": target_report_id})
    if not target:
        raise ValueError("Target report not found")
    if target.get("seed_key") == MANUAL_WORKSPACE_SEED_KEY:
        raise ValueError("Choose a particular uploaded Internal Audit report, not the manual workspace")

    fields = _normalize_area_wise_summary_fields(payload.get("area_wise_summary_fields") or payload)
    actor = _safe_str(user.get("email") or user.get("name") or "unknown")
    now = _now_iso()
    auditor = _safe_str(payload.get("auditor") or target.get("auditor") or "N.A. Shah Associates LLP")
    sections = _upsert_area_wise_summary_section(_ensure_report_sections(target), fields, auditor=auditor)
    new_version = int(target.get("version") or 1) + 1
    versions = list(target.get("versions") or [])
    versions.append({
        "version": new_version,
        "at": now,
        "by": actor,
        "summary": "Applied Area-wise summary from New Audit Report workspace",
        "changes": [{"scope": "section", "field": "area_wise_summary", "after": "area_wise_summary_fields"}],
    })
    await db.audit_observation_reports.update_one(
        {"_id": target["_id"]},
        {
            "$set": {
                "sections": sections,
                "version": new_version,
                "versions": versions,
                "updated_at": now,
                "updated_by": actor,
            }
        },
    )
    sec = next(s for s in sections if s.get("id") == "area_wise_summary")
    return {
        "applied": True,
        "target_report_id": target.get("id") or target.get("_id"),
        "section": sec,
        "area_wise_summary_fields": sec.get("area_wise_summary_fields"),
        "version": new_version,
    }



def _default_process_improvement_fields() -> Dict[str, Any]:
    return {
        "items": [
            {
                "slide_title": "Process Improvement Opportunities",
                "slide_no": 20,
                "area": "Revenue",
                "risk_rating": "Recommendatory",
                "new_repeat": "New",
                "headline": (
                    "Explore the feasibility of implementing a payment gateway for "
                    "improved customer receipt identification"
                ),
                "background": (
                    "Presently, bank account details are provided to the customer while raising "
                    "the demands/ invoices for making payment in the designated bank accounts of "
                    "the Company. The receipts are identified by the accounts team manually and "
                    "accounted in the respective customer ledgers in SAP.\n"
                    "The Company has unidentified customer receipts amounting to ₹ 338.21 lakhs "
                    "in SAP as on 28-Feb-26. Also refer slide 16."
                ),
                "recommendation": (
                    "We recommend that the Company implement a structured and centralized payment "
                    "gateway or tool that requires customers to mandatorily provide key transaction "
                    "details such as customer name, project / unit reference, amount, payment date "
                    "and transaction reference prior to making any payment.\n"
                    "This will ensure that customer receipts are identifiable at the point of "
                    "collection, enable accurate and timely mapping of receipts to respective "
                    "customer accounts in SAP, reduce dependency on manual reconciliation."
                ),
                "management_response": (
                    "Customer portal was taken from In4velocity, and payment gateway services were "
                    "tied up with Easebuzz. However, since company has migrated from In4velocity to "
                    "SAP with respect to CAM invoicing and recording of receipts, it is to be "
                    "explored with SAP if they offer customer portal services if any."
                ),
                "person_responsible": "Rammohan",
                "target_date": "30-06-26",
            }
        ]
    }


def _normalize_process_improvement_fields(raw: Any) -> Dict[str, Any]:
    defaults = _default_process_improvement_fields()
    src = raw if isinstance(raw, dict) else {}
    items_in = src.get("items") if isinstance(src.get("items"), list) else None
    items = []
    for i, item in enumerate(items_in if items_in is not None else defaults["items"]):
        if not isinstance(item, dict):
            continue
        base = defaults["items"][0] if defaults["items"] else {}
        slide_no = item.get("slide_no")
        try:
            slide_no = int(slide_no) if slide_no not in (None, "") else int(base.get("slide_no") or (20 + i))
        except (TypeError, ValueError):
            slide_no = 20 + i
        items.append({
            "slide_title": _safe_str(item.get("slide_title")) or "Process Improvement Opportunities",
            "slide_no": slide_no,
            "area": _safe_str(item.get("area")),
            "risk_rating": _safe_str(item.get("risk_rating")) or "Recommendatory",
            "new_repeat": _safe_str(item.get("new_repeat")) or "New",
            "headline": _safe_str(item.get("headline")),
            "background": _safe_str(item.get("background")),
            "recommendation": _safe_str(item.get("recommendation")),
            "management_response": _safe_str(item.get("management_response")),
            "person_responsible": _safe_str(item.get("person_responsible")),
            "target_date": _safe_str(item.get("target_date")),
        })
    if not items:
        items = list(defaults["items"])
    return {"items": items}


def _compose_process_improvement_content(fields: Dict[str, Any]) -> str:
    lines = []
    for item in fields.get("items") or []:
        lines.append(f"=== {item.get('slide_title')} (Slide {item.get('slide_no')}) ===")
        lines.append(f"Area: {item.get('area')}")
        lines.append(f"Risk: {item.get('risk_rating')} | {item.get('new_repeat')}")
        lines.append(item.get("headline") or "")
        lines.append("Background:")
        lines.append(item.get("background") or "")
        lines.append("Recommendation:")
        lines.append(item.get("recommendation") or "")
        lines.append("Management response:")
        lines.append(item.get("management_response") or "")
        lines.append(f"Person Responsible: {item.get('person_responsible')}")
        lines.append(f"Target date: {item.get('target_date')}")
        lines.append("")
    return "\n".join(lines).strip()


def _upsert_process_improvement_section(
    sections: List[Dict[str, Any]],
    fields: Dict[str, Any],
    *,
    auditor: str = "N.A. Shah Associates LLP",
) -> List[Dict[str, Any]]:
    normalized = _normalize_process_improvement_fields(fields)
    content = _compose_process_improvement_content(normalized)
    payload = {
        "id": "process_improvement_opportunities",
        "title": "Process Improvement Opportunities",
        "kind": "process_improvement_slide",
        "order": 8,
        "content": content,
        "editable": True,
        "process_improvement_fields": normalized,
        "auditor": auditor,
        "blocks": [{"type": "text", "text": content}] if content else [],
        "content_html": "",
        "tables": [],
    }
    if content:
        payload["content_html"] = (
            f"<div class='aor-pio-slide'>{_html_escape(content).replace(chr(10), '<br/>')}</div>"
        )
    idx = next((i for i, s in enumerate(sections) if s.get("id") == "process_improvement_opportunities"), None)
    if idx is None:
        aws_idx = next((i for i, s in enumerate(sections) if s.get("id") == "area_wise_summary"), None)
        oa_idx = next((i for i, s in enumerate(sections) if s.get("id") == "overall_analysis"), None)
        if aws_idx is not None:
            insert_at = aws_idx + 1
        elif oa_idx is not None:
            insert_at = oa_idx + 1
        else:
            insert_at = 0
        sections.insert(insert_at, payload)
    else:
        _merge_section_payload(sections, idx, payload)
    return sections


async def get_manual_process_improvement(db, user: Dict[str, Any], report_id: Optional[str] = None) -> Dict[str, Any]:
    doc = await resolve_section_report(db, user, report_id)
    sections = _ensure_report_sections(doc)
    sec = next((s for s in sections if s.get("id") == "process_improvement_opportunities"), None) or {}
    fields = _normalize_process_improvement_fields(
        sec.get("process_improvement_fields") or _default_process_improvement_fields()
    )
    return {
        "report_id": doc.get("id") or doc.get("_id"),
        "section_id": "process_improvement_opportunities",
        "process_improvement_fields": fields,
        "auditor": _safe_str(sec.get("auditor") or doc.get("auditor") or "N.A. Shah Associates LLP"),
        "version": doc.get("version") or 1,
    }


async def save_manual_process_improvement(
    db,
    *,
    payload: Dict[str, Any],
    user: Dict[str, Any],
    report_id: Optional[str] = None,
) -> Dict[str, Any]:
    doc = await resolve_section_report(db, user, report_id or payload.get("report_id"))
    fields = _normalize_process_improvement_fields(payload.get("process_improvement_fields") or payload)
    actor = _safe_str(user.get("email") or user.get("name") or "unknown")
    now = _now_iso()
    auditor = _safe_str(payload.get("auditor") or doc.get("auditor") or "N.A. Shah Associates LLP")
    sections = _upsert_process_improvement_section(_ensure_report_sections(doc), fields, auditor=auditor)
    new_version = int(doc.get("version") or 1) + 1
    versions = list(doc.get("versions") or [])
    versions.append({
        "version": new_version,
        "at": now,
        "by": actor,
        "summary": "Saved Process Improvement Opportunities section",
        "changes": [{"scope": "section", "field": "process_improvement_opportunities", "after": "process_improvement_fields"}],
    })
    await db.audit_observation_reports.update_one(
        {"_id": doc["_id"]},
        {
            "$set": {
                "sections": sections,
                "version": new_version,
                "versions": versions,
                "updated_at": now,
                "updated_by": actor,
                "auditor": auditor,
            }
        },
    )
    sec = next(s for s in sections if s.get("id") == "process_improvement_opportunities")
    return {
        "saved": True,
        "report_id": doc.get("id") or doc.get("_id"),
        "section": sec,
        "process_improvement_fields": sec.get("process_improvement_fields"),
        "version": new_version,
    }


async def apply_process_improvement_to_report(
    db,
    *,
    target_report_id: str,
    payload: Dict[str, Any],
    user: Dict[str, Any],
) -> Dict[str, Any]:
    await save_manual_process_improvement(db, payload=payload, user=user)
    target = await db.audit_observation_reports.find_one({"_id": target_report_id})
    if not target:
        target = await db.audit_observation_reports.find_one({"id": target_report_id})
    if not target:
        raise ValueError("Target report not found")
    if target.get("seed_key") == MANUAL_WORKSPACE_SEED_KEY:
        raise ValueError("Choose a particular uploaded Internal Audit report, not the manual workspace")

    fields = _normalize_process_improvement_fields(payload.get("process_improvement_fields") or payload)
    actor = _safe_str(user.get("email") or user.get("name") or "unknown")
    now = _now_iso()
    auditor = _safe_str(payload.get("auditor") or target.get("auditor") or "N.A. Shah Associates LLP")
    sections = _upsert_process_improvement_section(_ensure_report_sections(target), fields, auditor=auditor)
    new_version = int(target.get("version") or 1) + 1
    versions = list(target.get("versions") or [])
    versions.append({
        "version": new_version,
        "at": now,
        "by": actor,
        "summary": "Applied Process Improvement Opportunities from New Audit Report workspace",
        "changes": [{"scope": "section", "field": "process_improvement_opportunities", "after": "process_improvement_fields"}],
    })
    await db.audit_observation_reports.update_one(
        {"_id": target["_id"]},
        {
            "$set": {
                "sections": sections,
                "version": new_version,
                "versions": versions,
                "updated_at": now,
                "updated_by": actor,
            }
        },
    )
    sec = next(s for s in sections if s.get("id") == "process_improvement_opportunities")
    return {
        "applied": True,
        "target_report_id": target.get("id") or target.get("_id"),
        "section": sec,
        "process_improvement_fields": sec.get("process_improvement_fields"),
        "version": new_version,
    }



def _default_outstanding_customer_fields() -> Dict[str, Any]:
    return {
        "items": [
            {
                "slide_title": "Outstanding customer due as on 05-Mar-26",
                "slide_no": 21,
                "risk_rating": "Informative",
                "new_repeat": "Repeat",
                "background": (
                    "The Company raises demand for sales consideration upon allotment of the unit "
                    "and ATS registration. Also, the CRM team shares a weekly MIS with the "
                    "management highlighting the outstanding dues."
                ),
                "information": (
                    "Total outstanding customer dues amounts to ₹ 67.99 crores (Status as on "
                    "05-Mar-26). Ageing analysis of the same is as under:"
                ),
                "ageing_unit": "(₹ in crores)",
                "ageing_rows": [
                    {"ageing": "0-365", "amount": "67.24", "pct": "98.90"},
                    {"ageing": "More than 365", "amount": "0.75", "pct": "1.10"},
                    {"ageing": "Total", "amount": "67.99", "pct": "100.00", "emphasis": True},
                ],
                "notes": [
                    "We have considered customer ageing data based on the outstanding excel tracker prepared by the CRM team since ageing report is not being generated correctly from SFDC. Further, rental income of Rs. 2.13 lakhs is outstanding as on 18-Mar-26.",
                    "The above figure of customer outstanding is only related to flat consideration due along with GST.",
                    "Below mentioned are details of top 3 customer outstanding:",
                ],
                "top_customers": [
                    {
                        "unit_no": "NIWA-L2",
                        "customer_name": "Mr. Krupesh Chidambara",
                        "amount": "22.66",
                        "remarks": (
                            "Agreement registration completed for the week, bank loan documents have been shared. "
                            "Due to pending e-Aasthi number, payment process was delayed. Registration is proposed "
                            "before 10-Mar-26, subject to banker's readiness for disbursement."
                        ),
                    },
                    {
                        "unit_no": "MIZU-L12",
                        "customer_name": "JKS and Sons Share Holding",
                        "amount": "19.81",
                        "remarks": (
                            "E-Aasthi number is pending for agreement registration. Agreement handed over to "
                            "customer for signature and upon e-aasthi no will complete the registration. The "
                            "banker is awaiting the registered agreement copy to issue the sanction letter."
                        ),
                    },
                    {
                        "unit_no": "MIZU-L22",
                        "customer_name": "Deepthi G",
                        "amount": "16.97",
                        "remarks": (
                            "Defaulter: A pre-cancellation letter was sent. The customer has now confirmed that "
                            "they will complete the registration process soon after filing their ITR as required. "
                            "The customer has been requested to clear the pending dues with interest before the "
                            "15th of this month"
                        ),
                    },
                ],
                "annexure_note": "For details, refer Annexure 3.",
            }
        ]
    }


def _normalize_outstanding_customer_fields(raw: Any) -> Dict[str, Any]:
    defaults = _default_outstanding_customer_fields()
    src = raw if isinstance(raw, dict) else {}
    items_in = src.get("items") if isinstance(src.get("items"), list) else None
    items = []
    for i, item in enumerate(items_in if items_in is not None else defaults["items"]):
        if not isinstance(item, dict):
            continue
        base = defaults["items"][0] if defaults["items"] else {}
        slide_no = item.get("slide_no")
        try:
            slide_no = int(slide_no) if slide_no not in (None, "") else int(base.get("slide_no") or (21 + i))
        except (TypeError, ValueError):
            slide_no = 21 + i
        ageing_rows = []
        for row in (item.get("ageing_rows") or []):
            if not isinstance(row, dict):
                continue
            ageing_rows.append({
                "ageing": _safe_str(row.get("ageing")),
                "amount": _safe_str(row.get("amount")),
                "pct": _safe_str(row.get("pct")),
                "emphasis": bool(row.get("emphasis")) or _safe_str(row.get("ageing")).lower() == "total",
            })
        notes = []
        for n in (item.get("notes") or []):
            s = _safe_str(n)
            if s:
                notes.append(s)
        top_customers = []
        for row in (item.get("top_customers") or []):
            if not isinstance(row, dict):
                continue
            top_customers.append({
                "unit_no": _safe_str(row.get("unit_no")),
                "customer_name": _safe_str(row.get("customer_name")),
                "amount": _safe_str(row.get("amount")),
                "remarks": _safe_str(row.get("remarks")),
            })
        items.append({
            "slide_title": _safe_str(item.get("slide_title")) or base.get("slide_title") or "Outstanding customer due",
            "slide_no": slide_no,
            "risk_rating": _safe_str(item.get("risk_rating")) or "Informative",
            "new_repeat": _safe_str(item.get("new_repeat")) or "Repeat",
            "background": _safe_str(item.get("background")),
            "information": _safe_str(item.get("information")),
            "ageing_unit": _safe_str(item.get("ageing_unit")) or "(₹ in crores)",
            "ageing_rows": ageing_rows or list(base.get("ageing_rows") or []),
            "notes": notes if notes else list(base.get("notes") or []),
            "top_customers": top_customers if top_customers else list(base.get("top_customers") or []),
            "annexure_note": _safe_str(item.get("annexure_note")) if "annexure_note" in item else (base.get("annexure_note") or ""),
        })
    if not items:
        items = list(defaults["items"])
    return {"items": items}


def _compose_outstanding_customer_content(fields: Dict[str, Any]) -> str:
    lines = []
    for item in fields.get("items") or []:
        lines.append(f"=== {item.get('slide_title')} (Slide {item.get('slide_no')}) ===")
        lines.append(f"Risk: {item.get('risk_rating')} | {item.get('new_repeat')}")
        lines.append("Background:")
        lines.append(item.get("background") or "")
        lines.append("Information:")
        lines.append(item.get("information") or "")
        lines.append(item.get("ageing_unit") or "")
        lines.append("Ageing | Amount | %")
        for row in item.get("ageing_rows") or []:
            lines.append(f"{row.get('ageing')} | {row.get('amount')} | {row.get('pct')}")
        lines.append("Note:")
        for n in item.get("notes") or []:
            lines.append(f"• {n}")
        lines.append("Unit | Customer | Amount | Remarks")
        for row in item.get("top_customers") or []:
            lines.append(
                f"{row.get('unit_no')} | {row.get('customer_name')} | {row.get('amount')} | {row.get('remarks')}"
            )
        if item.get("annexure_note"):
            lines.append(item.get("annexure_note"))
        lines.append("")
    return "\n".join(lines).strip()


def _upsert_outstanding_customer_section(
    sections: List[Dict[str, Any]],
    fields: Dict[str, Any],
    *,
    auditor: str = "N.A. Shah Associates LLP",
) -> List[Dict[str, Any]]:
    normalized = _normalize_outstanding_customer_fields(fields)
    content = _compose_outstanding_customer_content(normalized)
    payload = {
        "id": "outstanding_customer_due",
        "title": "Outstanding customer due",
        "kind": "outstanding_customer_slide",
        "order": 9,
        "content": content,
        "editable": True,
        "outstanding_customer_fields": normalized,
        "auditor": auditor,
        "blocks": [{"type": "text", "text": content}] if content else [],
        "content_html": "",
        "tables": [],
    }
    if content:
        payload["content_html"] = (
            f"<div class='aor-outstanding-customer-slide'>{_html_escape(content).replace(chr(10), '<br/>')}</div>"
        )
    idx = next((i for i, s in enumerate(sections) if s.get("id") == "outstanding_customer_due"), None)
    if idx is None:
        pio_idx = next((i for i, s in enumerate(sections) if s.get("id") == "process_improvement_opportunities"), None)
        aws_idx = next((i for i, s in enumerate(sections) if s.get("id") == "area_wise_summary"), None)
        if pio_idx is not None:
            insert_at = pio_idx + 1
        elif aws_idx is not None:
            insert_at = aws_idx + 1
        else:
            insert_at = 0
        sections.insert(insert_at, payload)
    else:
        _merge_section_payload(sections, idx, payload)
    return sections


async def get_manual_outstanding_customer(db, user: Dict[str, Any], report_id: Optional[str] = None) -> Dict[str, Any]:
    doc = await resolve_section_report(db, user, report_id)
    sections = _ensure_report_sections(doc)
    sec = next((s for s in sections if s.get("id") == "outstanding_customer_due"), None) or {}
    fields = _normalize_outstanding_customer_fields(
        sec.get("outstanding_customer_fields") or _default_outstanding_customer_fields()
    )
    return {
        "report_id": doc.get("id") or doc.get("_id"),
        "section_id": "outstanding_customer_due",
        "outstanding_customer_fields": fields,
        "auditor": _safe_str(sec.get("auditor") or doc.get("auditor") or "N.A. Shah Associates LLP"),
        "version": doc.get("version") or 1,
    }


async def save_manual_outstanding_customer(
    db,
    *,
    payload: Dict[str, Any],
    user: Dict[str, Any],
    report_id: Optional[str] = None,
) -> Dict[str, Any]:
    doc = await resolve_section_report(db, user, report_id or payload.get("report_id"))
    fields = _normalize_outstanding_customer_fields(payload.get("outstanding_customer_fields") or payload)
    actor = _safe_str(user.get("email") or user.get("name") or "unknown")
    now = _now_iso()
    auditor = _safe_str(payload.get("auditor") or doc.get("auditor") or "N.A. Shah Associates LLP")
    sections = _upsert_outstanding_customer_section(_ensure_report_sections(doc), fields, auditor=auditor)
    new_version = int(doc.get("version") or 1) + 1
    versions = list(doc.get("versions") or [])
    versions.append({
        "version": new_version,
        "at": now,
        "by": actor,
        "summary": "Saved Outstanding customer due section",
        "changes": [{"scope": "section", "field": "outstanding_customer_due", "after": "outstanding_customer_fields"}],
    })
    await db.audit_observation_reports.update_one(
        {"_id": doc["_id"]},
        {
            "$set": {
                "sections": sections,
                "version": new_version,
                "versions": versions,
                "updated_at": now,
                "updated_by": actor,
                "auditor": auditor,
            }
        },
    )
    sec = next(s for s in sections if s.get("id") == "outstanding_customer_due")
    return {
        "saved": True,
        "report_id": doc.get("id") or doc.get("_id"),
        "section": sec,
        "outstanding_customer_fields": sec.get("outstanding_customer_fields"),
        "version": new_version,
    }


async def apply_outstanding_customer_to_report(
    db,
    *,
    target_report_id: str,
    payload: Dict[str, Any],
    user: Dict[str, Any],
) -> Dict[str, Any]:
    await save_manual_outstanding_customer(db, payload=payload, user=user)
    target = await db.audit_observation_reports.find_one({"_id": target_report_id})
    if not target:
        target = await db.audit_observation_reports.find_one({"id": target_report_id})
    if not target:
        raise ValueError("Target report not found")
    if target.get("seed_key") == MANUAL_WORKSPACE_SEED_KEY:
        raise ValueError("Choose a particular uploaded Internal Audit report, not the manual workspace")

    fields = _normalize_outstanding_customer_fields(payload.get("outstanding_customer_fields") or payload)
    actor = _safe_str(user.get("email") or user.get("name") or "unknown")
    now = _now_iso()
    auditor = _safe_str(payload.get("auditor") or target.get("auditor") or "N.A. Shah Associates LLP")
    sections = _upsert_outstanding_customer_section(_ensure_report_sections(target), fields, auditor=auditor)
    new_version = int(target.get("version") or 1) + 1
    versions = list(target.get("versions") or [])
    versions.append({
        "version": new_version,
        "at": now,
        "by": actor,
        "summary": "Applied Outstanding customer due from New Audit Report workspace",
        "changes": [{"scope": "section", "field": "outstanding_customer_due", "after": "outstanding_customer_fields"}],
    })
    await db.audit_observation_reports.update_one(
        {"_id": target["_id"]},
        {
            "$set": {
                "sections": sections,
                "version": new_version,
                "versions": versions,
                "updated_at": now,
                "updated_by": actor,
            }
        },
    )
    sec = next(s for s in sections if s.get("id") == "outstanding_customer_due")
    return {
        "applied": True,
        "target_report_id": target.get("id") or target.get("_id"),
        "section": sec,
        "outstanding_customer_fields": sec.get("outstanding_customer_fields"),
        "version": new_version,
    }



def _default_vendor_advances_fields() -> Dict[str, Any]:
    return {
        "items": [
            {
                "slide_title": "Unadjusted vendor advances of ₹ 34.79 lakhs (2/2)",
                "slide_no": 24,
                "risk_category": "People & Process",
                "risk_rating": "Medium",
                "new_repeat": "Repeat",
                "amount_unit": "(₹ in lakhs)",
                "tables": [
                    {
                        "heading": (
                            "As informed, below are the instances where work is done & bill sent to HO "
                            "for accounting, however, accounting is pending in books. Also, provision "
                            "for expenses is also not created"
                        ),
                        "rows": [
                            {
                                "vendor_name": "Jaipur Rugs Company Private Limited",
                                "ageing": "181 days to 1 year",
                                "amount": "4.65",
                                "amount_last": "4.65",
                                "nature": "Material advance for installation of rugs.",
                            },
                            {
                                "vendor_name": "Hatsu India LLP",
                                "ageing": "181 days to more than 1 year",
                                "amount": "2.25",
                                "amount_last": "2.25",
                                "nature": "Advance towards supply of furniture at kessaku FAIA 26 for mockup flat.",
                            },
                            {
                                "vendor_name": "Inspired Lifestyles Private Limited",
                                "ageing": "More than 1 year",
                                "amount": "1.66",
                                "amount_last": "1.66",
                                "nature": "Advance for Supply of furniture.",
                            },
                            {
                                "vendor_name": "Pure Home & Living Private Limited",
                                "ageing": "More than 1 year",
                                "amount": "1.25",
                                "amount_last": "1.25",
                                "nature": "Advance for supply of home decor item for Mock flat.",
                            },
                        ],
                        "total_amount": "9.81",
                        "total_amount_last": "9.81",
                    },
                    {
                        "heading": "Instances where follow up is ongoing with the vendor for the invoice",
                        "rows": [
                            {
                                "vendor_name": "Maverik Facility Management Private Limited",
                                "ageing": "More than 1 year",
                                "amount": "3.75",
                                "amount_last": "3.75",
                                "nature": (
                                    "Advance towards professional service for obtaining refund from "
                                    "BESCOM on security deposit."
                                ),
                            },
                            {
                                "vendor_name": "Swajal Water Private Limited",
                                "ageing": "181 days to more than 1 year",
                                "amount": "1.15",
                                "amount_last": "1.15",
                                "nature": "Advance for supply of water bottle at site.",
                            },
                        ],
                        "total_amount": "4.90",
                        "total_amount_last": "4.90",
                    },
                ],
            }
        ]
    }


def _normalize_vendor_advances_fields(raw: Any) -> Dict[str, Any]:
    defaults = _default_vendor_advances_fields()
    src = raw if isinstance(raw, dict) else {}
    items_in = src.get("items") if isinstance(src.get("items"), list) else None
    items = []
    for i, item in enumerate(items_in if items_in is not None else defaults["items"]):
        if not isinstance(item, dict):
            continue
        base = defaults["items"][0] if defaults["items"] else {}
        slide_no = item.get("slide_no")
        try:
            slide_no = int(slide_no) if slide_no not in (None, "") else int(base.get("slide_no") or (24 + i))
        except (TypeError, ValueError):
            slide_no = 24 + i
        tables = []
        for table in (item.get("tables") or []):
            if not isinstance(table, dict):
                continue
            rows = []
            for row in (table.get("rows") or []):
                if not isinstance(row, dict):
                    continue
                rows.append({
                    "vendor_name": _safe_str(row.get("vendor_name")),
                    "ageing": _safe_str(row.get("ageing")),
                    "amount": _safe_str(row.get("amount")),
                    "amount_last": _safe_str(row.get("amount_last")),
                    "nature": _safe_str(row.get("nature")),
                })
            tables.append({
                "heading": _safe_str(table.get("heading")),
                "rows": rows,
                "total_amount": _safe_str(table.get("total_amount")),
                "total_amount_last": _safe_str(table.get("total_amount_last")),
            })
        items.append({
            "slide_title": _safe_str(item.get("slide_title")) or base.get("slide_title") or "Unadjusted vendor advances",
            "slide_no": slide_no,
            "risk_category": _safe_str(item.get("risk_category")) or "People & Process",
            "risk_rating": _safe_str(item.get("risk_rating")) or "Medium",
            "new_repeat": _safe_str(item.get("new_repeat")) or "Repeat",
            "amount_unit": _safe_str(item.get("amount_unit")) or "(₹ in lakhs)",
            "tables": tables if tables else list(base.get("tables") or []),
        })
    if not items:
        items = list(defaults["items"])
    return {"items": items}


def _compose_vendor_advances_content(fields: Dict[str, Any]) -> str:
    lines = []
    for item in fields.get("items") or []:
        lines.append(f"=== {item.get('slide_title')} (Slide {item.get('slide_no')}) ===")
        lines.append(
            f"{item.get('risk_category')} | {item.get('risk_rating')} | {item.get('new_repeat')}"
        )
        lines.append(item.get("amount_unit") or "")
        for table in item.get("tables") or []:
            lines.append(table.get("heading") or "")
            lines.append("Vendor | Ageing | Amount | Amount last | Nature")
            for row in table.get("rows") or []:
                lines.append(
                    f"{row.get('vendor_name')} | {row.get('ageing')} | {row.get('amount')} | "
                    f"{row.get('amount_last')} | {row.get('nature')}"
                )
            lines.append(
                f"Total | | {table.get('total_amount')} | {table.get('total_amount_last')} |"
            )
            lines.append("")
    return "\n".join(lines).strip()


def _upsert_vendor_advances_section(
    sections: List[Dict[str, Any]],
    fields: Dict[str, Any],
    *,
    auditor: str = "N.A. Shah Associates LLP",
) -> List[Dict[str, Any]]:
    normalized = _normalize_vendor_advances_fields(fields)
    content = _compose_vendor_advances_content(normalized)
    payload = {
        "id": "unadjusted_vendor_advances",
        "title": "Unadjusted vendor advances",
        "kind": "vendor_advances_slide",
        "order": 10,
        "content": content,
        "editable": True,
        "vendor_advances_fields": normalized,
        "auditor": auditor,
        "blocks": [{"type": "text", "text": content}] if content else [],
        "content_html": "",
        "tables": [],
    }
    if content:
        payload["content_html"] = (
            f"<div class='aor-vendor-advances-slide'>{_html_escape(content).replace(chr(10), '<br/>')}</div>"
        )
    idx = next((i for i, s in enumerate(sections) if s.get("id") == "unadjusted_vendor_advances"), None)
    if idx is None:
        odue_idx = next((i for i, s in enumerate(sections) if s.get("id") == "outstanding_customer_due"), None)
        pio_idx = next((i for i, s in enumerate(sections) if s.get("id") == "process_improvement_opportunities"), None)
        if odue_idx is not None:
            insert_at = odue_idx + 1
        elif pio_idx is not None:
            insert_at = pio_idx + 1
        else:
            insert_at = 0
        sections.insert(insert_at, payload)
    else:
        _merge_section_payload(sections, idx, payload)
    return sections


async def get_manual_vendor_advances(db, user: Dict[str, Any], report_id: Optional[str] = None) -> Dict[str, Any]:
    doc = await resolve_section_report(db, user, report_id)
    sections = _ensure_report_sections(doc)
    sec = next((s for s in sections if s.get("id") == "unadjusted_vendor_advances"), None) or {}
    fields = _normalize_vendor_advances_fields(
        sec.get("vendor_advances_fields") or _default_vendor_advances_fields()
    )
    return {
        "report_id": doc.get("id") or doc.get("_id"),
        "section_id": "unadjusted_vendor_advances",
        "vendor_advances_fields": fields,
        "auditor": _safe_str(sec.get("auditor") or doc.get("auditor") or "N.A. Shah Associates LLP"),
        "version": doc.get("version") or 1,
    }


async def save_manual_vendor_advances(
    db,
    *,
    payload: Dict[str, Any],
    user: Dict[str, Any],
    report_id: Optional[str] = None,
) -> Dict[str, Any]:
    doc = await resolve_section_report(db, user, report_id or payload.get("report_id"))
    fields = _normalize_vendor_advances_fields(payload.get("vendor_advances_fields") or payload)
    actor = _safe_str(user.get("email") or user.get("name") or "unknown")
    now = _now_iso()
    auditor = _safe_str(payload.get("auditor") or doc.get("auditor") or "N.A. Shah Associates LLP")
    sections = _upsert_vendor_advances_section(_ensure_report_sections(doc), fields, auditor=auditor)
    new_version = int(doc.get("version") or 1) + 1
    versions = list(doc.get("versions") or [])
    versions.append({
        "version": new_version,
        "at": now,
        "by": actor,
        "summary": "Saved Unadjusted vendor advances section",
        "changes": [{"scope": "section", "field": "unadjusted_vendor_advances", "after": "vendor_advances_fields"}],
    })
    await db.audit_observation_reports.update_one(
        {"_id": doc["_id"]},
        {
            "$set": {
                "sections": sections,
                "version": new_version,
                "versions": versions,
                "updated_at": now,
                "updated_by": actor,
                "auditor": auditor,
            }
        },
    )
    sec = next(s for s in sections if s.get("id") == "unadjusted_vendor_advances")
    return {
        "saved": True,
        "report_id": doc.get("id") or doc.get("_id"),
        "section": sec,
        "vendor_advances_fields": sec.get("vendor_advances_fields"),
        "version": new_version,
    }


async def apply_vendor_advances_to_report(
    db,
    *,
    target_report_id: str,
    payload: Dict[str, Any],
    user: Dict[str, Any],
) -> Dict[str, Any]:
    await save_manual_vendor_advances(db, payload=payload, user=user)
    target = await db.audit_observation_reports.find_one({"_id": target_report_id})
    if not target:
        target = await db.audit_observation_reports.find_one({"id": target_report_id})
    if not target:
        raise ValueError("Target report not found")
    if target.get("seed_key") == MANUAL_WORKSPACE_SEED_KEY:
        raise ValueError("Choose a particular uploaded Internal Audit report, not the manual workspace")

    fields = _normalize_vendor_advances_fields(payload.get("vendor_advances_fields") or payload)
    actor = _safe_str(user.get("email") or user.get("name") or "unknown")
    now = _now_iso()
    auditor = _safe_str(payload.get("auditor") or target.get("auditor") or "N.A. Shah Associates LLP")
    sections = _upsert_vendor_advances_section(_ensure_report_sections(target), fields, auditor=auditor)
    new_version = int(target.get("version") or 1) + 1
    versions = list(target.get("versions") or [])
    versions.append({
        "version": new_version,
        "at": now,
        "by": actor,
        "summary": "Applied Unadjusted vendor advances from New Audit Report workspace",
        "changes": [{"scope": "section", "field": "unadjusted_vendor_advances", "after": "vendor_advances_fields"}],
    })
    await db.audit_observation_reports.update_one(
        {"_id": target["_id"]},
        {
            "$set": {
                "sections": sections,
                "version": new_version,
                "versions": versions,
                "updated_at": now,
                "updated_by": actor,
            }
        },
    )
    sec = next(s for s in sections if s.get("id") == "unadjusted_vendor_advances")
    return {
        "applied": True,
        "target_report_id": target.get("id") or target.get("_id"),
        "section": sec,
        "vendor_advances_fields": sec.get("vendor_advances_fields"),
        "version": new_version,
    }


def _default_action_taken_summary_fields() -> Dict[str, Any]:
    return {
        "items": [
            {
                "slide_title": (
                    "Action taken summary for previous audit observations "
                    "(Status as on 30-Mar-26)"
                ),
                "slide_no": 33,
                "status_as_on": "30-Mar-26",
                "group_header": "Total Observations",
                "open_as_on_header": "Open as on 30-Mar-26\n(A-B-C+D)",
                "rows": [
                    {
                        "area": "Revenue",
                        "open_prior": "3",
                        "implemented": "2",
                        "not_due": "-",
                        "added_current": "4",
                        "open_as_on": "5",
                        "emphasis": False,
                    },
                    {
                        "area": "RA bills of contractors",
                        "open_prior": "2",
                        "implemented": "1",
                        "not_due": "1",
                        "added_current": "-",
                        "open_as_on": "-",
                        "emphasis": False,
                    },
                    {
                        "area": "Finance and accounts",
                        "open_prior": "2",
                        "implemented": "2",
                        "not_due": "-",
                        "added_current": "-",
                        "open_as_on": "-",
                        "emphasis": False,
                    },
                    {
                        "area": "Expenses, vendor management and payables",
                        "open_prior": "-",
                        "implemented": "-",
                        "not_due": "-",
                        "added_current": "5",
                        "open_as_on": "5",
                        "emphasis": False,
                    },
                    {
                        "area": "Statutory compliances",
                        "open_prior": "1",
                        "implemented": "1",
                        "not_due": "-",
                        "added_current": "-",
                        "open_as_on": "-",
                        "emphasis": False,
                    },
                    {
                        "area": "Total",
                        "open_prior": "8",
                        "implemented": "6",
                        "not_due": "1",
                        "added_current": "9",
                        "open_as_on": "10",
                        "emphasis": True,
                    },
                ],
                "annexure_note": "Refer Annexure 7A for details",
                "implemented_heading": "Points which are implemented",
                "implemented_points": [
                    "Inventory issued to ISML without raising of tax invoice and payment of GST",
                    "Inadequate control over preparation of customer reconciliations",
                    (
                        "Action not taken for resolution of excess amount of Rs. 10.57 lakhs "
                        "collected from the customers"
                    ),
                    "CG released without recovery of advance of ₹ 5.93 lakhs from contractors",
                    "Mismatch in books balance as per BRS vis-a-vis general ledger as per Yardi",
                    (
                        "Non clearing of items in BRS for 91 to 244 days resulting into in "
                        "open items in BRS"
                    ),
                ],
                "not_implemented_heading": "Points which are not implemented",
                "not_implemented_points": [
                    "Review of credit balance in CAM customer ledger",
                    (
                        "Exceptional approval not obtained before issuing WO exceeding "
                        "budgeted amount"
                    ),
                ],
            }
        ]
    }


def _normalize_action_taken_summary_fields(raw: Any) -> Dict[str, Any]:
    defaults = _default_action_taken_summary_fields()
    src = raw if isinstance(raw, dict) else {}
    items_in = src.get("items") if isinstance(src.get("items"), list) else None
    items = []
    for i, item in enumerate(items_in if items_in is not None else defaults["items"]):
        if not isinstance(item, dict):
            continue
        base = defaults["items"][0] if defaults["items"] else {}
        slide_no = item.get("slide_no")
        try:
            slide_no = int(slide_no) if slide_no not in (None, "") else int(base.get("slide_no") or (33 + i))
        except (TypeError, ValueError):
            slide_no = 33 + i
        status_as_on = _safe_str(item.get("status_as_on")) or _safe_str(base.get("status_as_on")) or "30-Mar-26"
        rows = []
        for row in (item.get("rows") or []):
            if not isinstance(row, dict):
                continue
            area = _safe_str(row.get("area"))
            rows.append({
                "area": area,
                "open_prior": _safe_str(row.get("open_prior")) or "-",
                "implemented": _safe_str(row.get("implemented")) or "-",
                "not_due": _safe_str(row.get("not_due")) or "-",
                "added_current": _safe_str(row.get("added_current")) or "-",
                "open_as_on": _safe_str(row.get("open_as_on")) or "-",
                "emphasis": bool(row.get("emphasis")) or area.strip().lower() == "total",
            })
        implemented = [
            _safe_str(p) for p in (item.get("implemented_points") or []) if _safe_str(p)
        ]
        not_implemented = [
            _safe_str(p) for p in (item.get("not_implemented_points") or []) if _safe_str(p)
        ]
        open_header = _safe_str(item.get("open_as_on_header"))
        if not open_header:
            open_header = f"Open as on {status_as_on}\n(A-B-C+D)"
        items.append({
            "slide_title": (
                _safe_str(item.get("slide_title"))
                or base.get("slide_title")
                or "Action taken summary for previous audit observations"
            ),
            "slide_no": slide_no,
            "status_as_on": status_as_on,
            "group_header": _safe_str(item.get("group_header")) or "Total Observations",
            "open_as_on_header": open_header,
            "rows": rows if rows else list(base.get("rows") or []),
            "annexure_note": _safe_str(item.get("annexure_note")) or _safe_str(base.get("annexure_note")),
            "implemented_heading": (
                _safe_str(item.get("implemented_heading")) or "Points which are implemented"
            ),
            "implemented_points": implemented if implemented else list(base.get("implemented_points") or []),
            "not_implemented_heading": (
                _safe_str(item.get("not_implemented_heading")) or "Points which are not implemented"
            ),
            "not_implemented_points": (
                not_implemented if not_implemented else list(base.get("not_implemented_points") or [])
            ),
        })
    if not items:
        items = list(defaults["items"])
    return {"items": items}


def _compose_action_taken_summary_content(fields: Dict[str, Any]) -> str:
    lines = []
    for item in fields.get("items") or []:
        lines.append(f"=== {item.get('slide_title')} (Slide {item.get('slide_no')}) ===")
        lines.append(
            "Area | Open prior (A) | Implemented (B) | Not Due (C) | "
            "Added current (D) | Open as on"
        )
        for row in item.get("rows") or []:
            lines.append(
                f"{row.get('area')} | {row.get('open_prior')} | {row.get('implemented')} | "
                f"{row.get('not_due')} | {row.get('added_current')} | {row.get('open_as_on')}"
            )
        if item.get("annexure_note"):
            lines.append(item.get("annexure_note"))
        lines.append(item.get("implemented_heading") or "Points which are implemented")
        for i, point in enumerate(item.get("implemented_points") or [], start=1):
            lines.append(f"{i}. {point}")
        lines.append(item.get("not_implemented_heading") or "Points which are not implemented")
        for i, point in enumerate(item.get("not_implemented_points") or [], start=1):
            lines.append(f"{i}. {point}")
        lines.append("")
    return "\n".join(lines).strip()


def _upsert_action_taken_summary_section(
    sections: List[Dict[str, Any]],
    fields: Dict[str, Any],
    *,
    auditor: str = "N.A. Shah Associates LLP",
) -> List[Dict[str, Any]]:
    normalized = _normalize_action_taken_summary_fields(fields)
    content = _compose_action_taken_summary_content(normalized)
    payload = {
        "id": "action_taken_report",
        "title": "Action taken summary for previous audit observations",
        "kind": "action_taken_summary_slide",
        "order": 11,
        "content": content,
        "editable": True,
        "action_taken_summary_fields": normalized,
        "auditor": auditor,
        "blocks": [{"type": "text", "text": content}] if content else [],
        "content_html": "",
        "tables": [],
    }
    if content:
        payload["content_html"] = (
            f"<div class='aor-action-taken-summary-slide'>{_html_escape(content).replace(chr(10), '<br/>')}</div>"
        )
    idx = next((i for i, s in enumerate(sections) if s.get("id") == "action_taken_report"), None)
    if idx is None:
        vendor_idx = next(
            (i for i, s in enumerate(sections) if s.get("id") == "unadjusted_vendor_advances"), None
        )
        if vendor_idx is not None:
            insert_at = vendor_idx + 1
        else:
            insert_at = len(sections)
        sections.insert(insert_at, payload)
    else:
        _merge_section_payload(sections, idx, payload)
    return sections


async def get_manual_action_taken_summary(db, user: Dict[str, Any], report_id: Optional[str] = None) -> Dict[str, Any]:
    doc = await resolve_section_report(db, user, report_id)
    sections = _ensure_report_sections(doc)
    sec = next((s for s in sections if s.get("id") == "action_taken_report"), None) or {}
    fields = _normalize_action_taken_summary_fields(
        sec.get("action_taken_summary_fields") or _default_action_taken_summary_fields()
    )
    return {
        "report_id": doc.get("id") or doc.get("_id"),
        "section_id": "action_taken_report",
        "action_taken_summary_fields": fields,
        "auditor": _safe_str(sec.get("auditor") or doc.get("auditor") or "N.A. Shah Associates LLP"),
        "version": doc.get("version") or 1,
    }


async def save_manual_action_taken_summary(
    db,
    *,
    payload: Dict[str, Any],
    user: Dict[str, Any],
    report_id: Optional[str] = None,
) -> Dict[str, Any]:
    doc = await resolve_section_report(db, user, report_id or payload.get("report_id"))
    fields = _normalize_action_taken_summary_fields(payload.get("action_taken_summary_fields") or payload)
    actor = _safe_str(user.get("email") or user.get("name") or "unknown")
    now = _now_iso()
    auditor = _safe_str(payload.get("auditor") or doc.get("auditor") or "N.A. Shah Associates LLP")
    sections = _upsert_action_taken_summary_section(_ensure_report_sections(doc), fields, auditor=auditor)
    new_version = int(doc.get("version") or 1) + 1
    versions = list(doc.get("versions") or [])
    versions.append({
        "version": new_version,
        "at": now,
        "by": actor,
        "summary": "Saved Action taken summary section",
        "changes": [{"scope": "section", "field": "action_taken_report", "after": "action_taken_summary_fields"}],
    })
    await db.audit_observation_reports.update_one(
        {"_id": doc["_id"]},
        {
            "$set": {
                "sections": sections,
                "version": new_version,
                "versions": versions,
                "updated_at": now,
                "updated_by": actor,
                "auditor": auditor,
            }
        },
    )
    sec = next(s for s in sections if s.get("id") == "action_taken_report")
    return {
        "saved": True,
        "report_id": doc.get("id") or doc.get("_id"),
        "section": sec,
        "action_taken_summary_fields": sec.get("action_taken_summary_fields"),
        "version": new_version,
    }


async def apply_action_taken_summary_to_report(
    db,
    *,
    target_report_id: str,
    payload: Dict[str, Any],
    user: Dict[str, Any],
) -> Dict[str, Any]:
    await save_manual_action_taken_summary(db, payload=payload, user=user)
    target = await db.audit_observation_reports.find_one({"_id": target_report_id})
    if not target:
        target = await db.audit_observation_reports.find_one({"id": target_report_id})
    if not target:
        raise ValueError("Target report not found")
    if target.get("seed_key") == MANUAL_WORKSPACE_SEED_KEY:
        raise ValueError("Choose a particular uploaded Internal Audit report, not the manual workspace")

    fields = _normalize_action_taken_summary_fields(payload.get("action_taken_summary_fields") or payload)
    actor = _safe_str(user.get("email") or user.get("name") or "unknown")
    now = _now_iso()
    auditor = _safe_str(payload.get("auditor") or target.get("auditor") or "N.A. Shah Associates LLP")
    sections = _upsert_action_taken_summary_section(_ensure_report_sections(target), fields, auditor=auditor)
    new_version = int(target.get("version") or 1) + 1
    versions = list(target.get("versions") or [])
    versions.append({
        "version": new_version,
        "at": now,
        "by": actor,
        "summary": "Applied Action taken summary from New Audit Report workspace",
        "changes": [{"scope": "section", "field": "action_taken_report", "after": "action_taken_summary_fields"}],
    })
    await db.audit_observation_reports.update_one(
        {"_id": target["_id"]},
        {
            "$set": {
                "sections": sections,
                "version": new_version,
                "versions": versions,
                "updated_at": now,
                "updated_by": actor,
            }
        },
    )
    sec = next(s for s in sections if s.get("id") == "action_taken_report")
    return {
        "applied": True,
        "target_report_id": target.get("id") or target.get("_id"),
        "section": sec,
        "action_taken_summary_fields": sec.get("action_taken_summary_fields"),
        "version": new_version,
    }


async def create_manual_observation(
    db,
    *,
    payload: Dict[str, Any],
    user: Dict[str, Any],
    report_id: Optional[str] = None,
    store: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    doc = await resolve_section_report(db, user, report_id or payload.get("report_id"))
    observations = list(doc.get("observations") or [])
    obs = _build_observation_from_payload(payload, sr_no=len(observations) + 1)
    status = obs.get("workflow_status") or "draft"
    if not _safe_str(payload.get("title")) and status == "draft":
        obs["title"] = f"Draft observation {len(observations) + 1}"
    elif not _safe_str(payload.get("title")):
        raise ValueError("Title is required")
    # Step 1 send / step 3 final require core auditor fields
    if status in ("sent_to_management", "returned_to_auditor", "finalized"):
        if not obs.get("background") or not obs.get("observation"):
            raise ValueError("Background and Observation are required")
    if status == "sent_to_management" and not obs.get("recommendation") and not obs.get("root_cause"):
        # soft: allow send with partial but prefer having content
        pass

    actor = _safe_str(user.get("email") or user.get("name") or "unknown")
    now = _now_iso()
    apply_workflow_timestamps(obs, previous_status=None, now=now)
    if store is not None and status in ("returned_to_auditor", "finalized"):
        ensure_observation_action_task(store, obs, doc, actor=actor)
    ensure_closure_fields(obs)

    observations.append(obs)
    # renumber
    for i, item in enumerate(observations, start=1):
        item["sr_no"] = i

    new_version = int(doc.get("version") or 1) + 1
    versions = list(doc.get("versions") or [])
    status_label = {
        "draft": "Saved draft (Step 1)",
        "sent_to_management": "Sent to management (Step 2)",
        "returned_to_auditor": "Returned to auditor (Step 3)",
        "finalized": "Finalized observation",
    }.get(status, "Saved observation")
    versions.append({
        "version": new_version,
        "at": now,
        "by": actor,
        "summary": f"{status_label}: {obs.get('title')}",
        "changes": [{
            "scope": "observation",
            "field": "create",
            "label": obs.get("title"),
            "after": obs.get("id"),
            "workflow_status": status,
            "action_task_id": obs.get("action_task_id"),
        }],
    })
    verification = verify_observations(observations)
    await db.audit_observation_reports.update_one(
        {"_id": doc["_id"]},
        {
            "$set": {
                "observations": observations,
                "verification": verification,
                "version": new_version,
                "versions": versions,
                "updated_at": now,
                "updated_by": actor,
            }
        },
    )
    try:
        await recompute_key_metrics_score(
            db,
            report_id=str(doc.get("id") or doc.get("_id")),
            user=user,
            force=False,
        )
    except Exception:
        pass
    return {
        "report_id": doc.get("id") or doc.get("_id"),
        "observation": obs,
        "observations": observations,
        "version": new_version,
        "verification": verification,
    }


async def delete_observation(
    db,
    *,
    report_id: str,
    observation_id: str,
    user: Dict[str, Any],
) -> Dict[str, Any]:
    doc = await db.audit_observation_reports.find_one({"_id": report_id})
    if not doc:
        doc = await db.audit_observation_reports.find_one({"id": report_id})
    if not doc:
        raise ValueError("Report not found")

    observations = list(doc.get("observations") or [])
    idx = next((i for i, o in enumerate(observations) if o.get("id") == observation_id), None)
    if idx is None:
        raise ValueError("Observation not found")

    removed = observations.pop(idx)
    for i, item in enumerate(observations, start=1):
        item["sr_no"] = i

    actor = _safe_str(user.get("email") or user.get("name") or "unknown")
    now = _now_iso()
    new_version = int(doc.get("version") or 1) + 1
    versions = list(doc.get("versions") or [])
    versions.append({
        "version": new_version,
        "at": now,
        "by": actor,
        "summary": f"Deleted observation: {removed.get('title') or observation_id}",
        "changes": [{
            "scope": "observation",
            "field": "delete",
            "label": removed.get("title") or observation_id,
            "before": observation_id,
        }],
    })
    verification = verify_observations(observations)
    await db.audit_observation_reports.update_one(
        {"_id": doc["_id"]},
        {
            "$set": {
                "observations": observations,
                "verification": verification,
                "version": new_version,
                "versions": versions,
                "updated_at": now,
                "updated_by": actor,
            }
        },
    )
    try:
        await recompute_key_metrics_score(
            db,
            report_id=str(doc.get("id") or doc.get("_id")),
            user=user,
            force=False,
        )
    except Exception:
        pass
    return {
        "deleted": True,
        "report_id": doc.get("id") or doc.get("_id"),
        "observation_id": observation_id,
        "observations": observations,
        "version": new_version,
    }


async def finalize_observation_to_report(
    db,
    *,
    source_report_id: str,
    observation_id: str,
    target_report_id: str,
    user: Dict[str, Any],
    store: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Step 3: mark observation finalized and copy it into a particular report library.

    When source and target are the same uploaded report (in-place edit), finalize on that
    report only — no workspace copy step.
    """
    source = await db.audit_observation_reports.find_one({"_id": source_report_id})
    if not source:
        source = await db.audit_observation_reports.find_one({"id": source_report_id})
    if not source:
        raise ValueError("Source workspace report not found")

    target = await db.audit_observation_reports.find_one({"_id": target_report_id})
    if not target:
        target = await db.audit_observation_reports.find_one({"id": target_report_id})
    if not target:
        raise ValueError("Target report not found")
    if target.get("seed_key") == MANUAL_WORKSPACE_SEED_KEY:
        raise ValueError("Choose a particular uploaded Internal Audit report, not the manual workspace")

    source_obs = list(source.get("observations") or [])
    idx = next((i for i, o in enumerate(source_obs) if o.get("id") == observation_id), None)
    if idx is None:
        raise ValueError("Observation not found")

    current = dict(source_obs[idx])
    ensure_closure_fields(current)
    status = _normalize_workflow_status(current.get("workflow_status"))
    if status not in ("returned_to_auditor", "finalized"):
        raise ValueError("Observation must be returned to auditor (Step 3) before final save")
    if not current.get("background") or not current.get("observation"):
        raise ValueError("Background and Observation are required for final save")

    actor = _safe_str(user.get("email") or user.get("name") or "unknown")
    now = _now_iso()
    same_report = str(source.get("id") or source.get("_id")) == str(target.get("id") or target.get("_id"))
    current["workflow_status"] = "finalized"
    current["finalized_at"] = now
    current["finalized_by"] = actor
    current["target_report_id"] = str(target.get("id") or target.get("_id"))
    apply_workflow_timestamps(current, previous_status=status, now=now)
    if store is not None:
        ensure_observation_action_task(store, current, target, actor=actor)
    ensure_closure_fields(current)
    missing = [k for k in REQUIRED_FIELDS if not _safe_str(current.get(k))]
    current["missing_fields"] = missing
    current["complete"] = len(missing) == 0
    source_obs[idx] = current

    if same_report:
        source_version = int(source.get("version") or 1) + 1
        source_versions = list(source.get("versions") or [])
        source_versions.append({
            "version": source_version,
            "at": now,
            "by": actor,
            "summary": f"Finalized observation in place: {current.get('title')}",
            "changes": [{
                "scope": "observation",
                "field": "finalize",
                "after": observation_id,
                "action_task_id": current.get("action_task_id"),
            }],
        })
        await db.audit_observation_reports.update_one(
            {"_id": source["_id"]},
            {
                "$set": {
                    "observations": source_obs,
                    "verification": verify_observations(source_obs),
                    "version": source_version,
                    "versions": source_versions,
                    "updated_at": now,
                    "updated_by": actor,
                }
            },
        )
        try:
            await recompute_key_metrics_score(
                db,
                report_id=str(source.get("id") or source.get("_id")),
                user=user,
                force=False,
            )
        except Exception:
            pass
        return {
            "finalized": True,
            "in_place": True,
            "observation": current,
            "source_report_id": source.get("id") or source.get("_id"),
            "target_report_id": target.get("id") or target.get("_id"),
            "version": source_version,
        }

    # Copy into target report library
    target_obs = list(target.get("observations") or [])
    existing_idx = next((i for i, o in enumerate(target_obs) if o.get("id") == observation_id), None)
    copy = dict(current)
    copy["sr_no"] = (existing_idx + 1) if existing_idx is not None else (len(target_obs) + 1)
    copy["source"] = copy.get("source") or "manual"
    if existing_idx is None:
        target_obs.append(copy)
    else:
        target_obs[existing_idx] = copy
    for i, item in enumerate(target_obs, start=1):
        item["sr_no"] = i

    source_version = int(source.get("version") or 1) + 1
    target_version = int(target.get("version") or 1) + 1
    source_versions = list(source.get("versions") or [])
    target_versions = list(target.get("versions") or [])
    source_versions.append({
        "version": source_version,
        "at": now,
        "by": actor,
        "summary": f"Finalized and added to report library: {current.get('title')}",
        "changes": [{
            "scope": "observation",
            "field": "finalize",
            "after": observation_id,
            "action_task_id": current.get("action_task_id"),
        }],
    })
    target_versions.append({
        "version": target_version,
        "at": now,
        "by": actor,
        "summary": f"Added observation from New Observation workflow: {current.get('title')}",
        "changes": [{"scope": "observation", "field": "import", "after": observation_id}],
    })

    await db.audit_observation_reports.update_one(
        {"_id": source["_id"]},
        {
            "$set": {
                "observations": source_obs,
                "verification": verify_observations(source_obs),
                "version": source_version,
                "versions": source_versions,
                "updated_at": now,
                "updated_by": actor,
            }
        },
    )
    await db.audit_observation_reports.update_one(
        {"_id": target["_id"]},
        {
            "$set": {
                "observations": target_obs,
                "verification": verify_observations(target_obs),
                "version": target_version,
                "versions": target_versions,
                "updated_at": now,
                "updated_by": actor,
            }
        },
    )
    try:
        await recompute_key_metrics_score(
            db,
            report_id=str(target.get("id") or target.get("_id")),
            user=user,
            force=False,
        )
    except Exception:
        pass
    return {
        "finalized": True,
        "observation": current,
        "source_report_id": source.get("id") or source.get("_id"),
        "target_report_id": target.get("id") or target.get("_id"),
        "observations": source_obs,
        "target_observation_count": len(target_obs),
    }


def _ascii(text: Any) -> str:
    return (
        _safe_str(text)
        .replace("₹", "Rs.")
        .replace("–", "-")
        .replace("—", "-")
        .encode("ascii", "replace")
        .decode("ascii")
    )


def _parse_numeric_cell(value: Any) -> Optional[float]:
    raw = _safe_str(value).replace(",", "")
    cleaned = "".join(ch for ch in raw if ch.isdigit() or ch in ".-")
    if not cleaned or cleaned in ("-", ".", "-."):
        return None
    try:
        return float(cleaned)
    except ValueError:
        return None


def _format_total_number(n: float) -> str:
    rounded = round(n * 100) / 100
    if float(rounded).is_integer():
        return str(int(rounded))
    return f"{rounded:.2f}"


def with_observation_table_total(table: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Append Total row summing Amount and GST on other charges columns."""
    if not table or not isinstance(table, dict):
        return table
    headers = [_safe_str(h) for h in (table.get("headers") or [])]
    rows = [
        [_safe_str(c) for c in (row or [])]
        for row in (table.get("rows") or [])
        if _safe_str((row or [None])[0]).lower() != "total"
    ]
    if not headers:
        return table

    norms = [h.strip().lower() for h in headers]
    amount_idx = next((i for i, h in enumerate(norms) if h == "amount"), -1)
    if amount_idx < 0:
        amount_idx = next((i for i, h in enumerate(norms) if "amount" in h and "gst" not in h), -1)
    gst_idx = next((i for i, h in enumerate(norms) if "gst" in h), -1)
    if amount_idx < 0 and gst_idx < 0:
        return table

    amount_sum = 0.0
    gst_sum = 0.0
    has_amount = False
    has_gst = False
    for row in rows:
        if amount_idx >= 0 and amount_idx < len(row):
            n = _parse_numeric_cell(row[amount_idx])
            if n is not None:
                amount_sum += n
                has_amount = True
        if gst_idx >= 0 and gst_idx < len(row):
            n = _parse_numeric_cell(row[gst_idx])
            if n is not None:
                gst_sum += n
                has_gst = True

    if not has_amount and not has_gst:
        return {**table, "headers": headers, "rows": rows}

    width = max(len(headers), max((len(r) for r in rows), default=0), 1)
    total = [""] * width
    total[0] = "Total"
    if amount_idx >= 0 and has_amount:
        total[amount_idx] = _format_total_number(amount_sum)
    if gst_idx >= 0 and has_gst:
        total[gst_idx] = _format_total_number(gst_sum)
    out_rows = rows + [total]
    payload = {"headers": headers, "rows": out_rows}
    result = {
        **table,
        "headers": headers,
        "rows": out_rows,
    }
    try:
        result["html"] = table_to_html(payload)
    except Exception:
        pass
    return result


def export_observation_pdf(observation: Dict[str, Any]) -> bytes:
    from io import BytesIO
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas
    from reportlab.lib.utils import simpleSplit

    buf = BytesIO()
    page = landscape(A4)
    c = canvas.Canvas(buf, pagesize=page)
    width, height = page
    margin = 12 * mm
    y = height - margin

    mr = observation.get("management_response") or {}
    title = _ascii(observation.get("title") or "Observation")
    c.setFont("Helvetica-Bold", 14)
    for line in simpleSplit(title, "Helvetica-Bold", 14, width * 0.62):
        c.drawString(margin, y, line)
        y -= 16

    badge = " | ".join(
        _ascii(x)
        for x in (
            observation.get("risk_category"),
            observation.get("risk_rating"),
            observation.get("point_type"),
        )
        if x
    )
    c.setFont("Helvetica", 9)
    c.drawRightString(width - margin, height - margin, badge)

    col_w = (width - 2 * margin) / 3
    sections = [
        [
            ("Background", observation.get("background")),
            ("Observation", observation.get("observation")),
        ],
        [
            ("Root Cause", observation.get("root_cause")),
            ("Implication", observation.get("implication_risk")),
            ("Recommendation", observation.get("recommendation")),
        ],
        [
            ("Incident Fix", mr.get("incident_fix")),
            ("Systemic Fix", mr.get("systemic_fix")),
            ("Person Responsible", mr.get("person_responsible")),
            ("Target date", mr.get("target_date")),
        ],
    ]
    base_y = height - 35 * mm
    for ci, blocks in enumerate(sections):
        x = margin + ci * col_w
        yy = base_y
        c.setStrokeColorRGB(0.7, 0.7, 0.7)
        if ci > 0:
            c.line(x, margin, x, base_y + 8)
        for label, value in blocks:
            c.setFont("Helvetica-Bold", 9)
            c.drawString(x + 4, yy, _ascii(label))
            yy -= 12
            c.setFont("Helvetica", 8)
            for line in simpleSplit(_ascii(value) or "-", "Helvetica", 8, col_w - 10):
                if yy < margin + 20:
                    break
                c.drawString(x + 4, yy, line)
                yy -= 10
            yy -= 8

    # Table if present
    table = with_observation_table_total((observation.get("tables") or [None])[0])
    if table:
        headers = table.get("headers") or []
        rows = table.get("rows") or []
        if headers:
            ty = margin + 28
            c.setFont("Helvetica", 7)
            cell_w = (width - 2 * margin) / max(len(headers), 1)
            for hi, h in enumerate(headers):
                c.drawString(margin + hi * cell_w, ty + 10, _ascii(h)[:28])
            for ri, row in enumerate(rows[:8]):
                for ci, cell in enumerate(row or []):
                    c.drawString(margin + ci * cell_w, ty - (ri + 1) * 9, _ascii(cell)[:28])

    c.setFont("Helvetica-Oblique", 8)
    c.drawCentredString(width / 2, 8 * mm, "For Internal Discussion Only")
    c.showPage()
    c.save()
    return buf.getvalue()


def export_observation_docx(observation: Dict[str, Any]) -> bytes:
    """Minimal Word-compatible HTML document (.doc)."""
    mr = observation.get("management_response") or {}
    table = with_observation_table_total((observation.get("tables") or [None])[0])
    table_html = ""
    if table and (table.get("headers") or table.get("rows")):
        th = "".join(f"<th>{_html_escape(_safe_str(h))}</th>" for h in (table.get("headers") or []))
        trs = []
        for row in table.get("rows") or []:
            tds = "".join(f"<td>{_html_escape(_safe_str(c))}</td>" for c in (row or []))
            trs.append(f"<tr>{tds}</tr>")
        table_html = f"<table border='1' cellspacing='0' cellpadding='4'><thead><tr>{th}</tr></thead><tbody>{''.join(trs)}</tbody></table>"

    def he(value: Any) -> str:
        return _html_escape(_safe_str(value)).replace("\n", "<br/>")

    html = f"""<html xmlns:o='urn:schemas-microsoft-com:office:office'
 xmlns:w='urn:schemas-microsoft-com:office:word'>
<head><meta charset='utf-8'><title>{he(observation.get('title') or 'Observation')}</title></head>
<body>
<h2>{he(observation.get('title') or 'Observation')}</h2>
<p><b>{he(observation.get('risk_category'))}</b>
 &nbsp; {he(observation.get('risk_rating'))}
 &nbsp; {he(observation.get('point_type'))}</p>
<h3>Background</h3><p>{he(observation.get('background'))}</p>
<h3>Observation</h3><p>{he(observation.get('observation'))}</p>
{table_html}
<p><i>{he(observation.get('observation_footnotes'))}</i></p>
<h3>Root Cause</h3><p>{he(observation.get('root_cause'))}</p>
<h3>Implication</h3><p>{he(observation.get('implication_risk'))}</p>
<h3>Recommendation</h3><p>{he(observation.get('recommendation'))}</p>
<h3>Management Response</h3>
<p><b>Incident Fix:</b><br/>{he(mr.get('incident_fix'))}</p>
<p><b>Systemic Fix:</b><br/>{he(mr.get('systemic_fix'))}</p>
<p><b>Person Responsible:</b> {he(mr.get('person_responsible'))}<br/>
<b>Target date:</b> {he(mr.get('target_date'))}</p>
<p><i>For Internal Discussion Only</i></p>
</body></html>"""
    return html.encode("utf-8")


def export_observation_png(observation: Dict[str, Any]) -> bytes:
    """Render a simple slide-like PNG using Pillow."""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError as exc:  # pragma: no cover
        raise ValueError("PNG export requires Pillow") from exc

    w, h = 1400, 820
    img = Image.new("RGB", (w, h), "white")
    draw = ImageDraw.Draw(img)
    try:
        font_b = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 22)
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 14)
        font_s = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 12)
    except Exception:
        font_b = font = font_s = ImageFont.load_default()

    def wrap(text, max_chars=48):
        words = _safe_str(text).replace("\n", " ").split()
        lines, cur = [], ""
        for word in words:
            trial = f"{cur} {word}".strip()
            if len(trial) > max_chars:
                if cur:
                    lines.append(cur)
                cur = word
            else:
                cur = trial
        if cur:
            lines.append(cur)
        return lines or ["—"]

    title = _safe_str(observation.get("title") or "Observation")
    draw.text((24, 20), title[:90], fill=(20, 20, 20), font=font_b)
    badge = " · ".join(
        x for x in (
            _safe_str(observation.get("risk_category")),
            _safe_str(observation.get("risk_rating")),
            _safe_str(observation.get("point_type")),
        ) if x
    )
    draw.text((w - 360, 24), badge, fill=(60, 60, 60), font=font_s)
    draw.line((20, 60, w - 20, 60), fill=(200, 200, 200), width=1)

    cols = [
        [
            ("Background", observation.get("background")),
            ("Observation", observation.get("observation")),
        ],
        [
            ("Root Cause", observation.get("root_cause")),
            ("Implication", observation.get("implication_risk")),
            ("Recommendation", observation.get("recommendation")),
        ],
        [
            ("Incident Fix", (observation.get("management_response") or {}).get("incident_fix")),
            ("Systemic Fix", (observation.get("management_response") or {}).get("systemic_fix")),
            ("Person Responsible", (observation.get("management_response") or {}).get("person_responsible")),
            ("Target date", (observation.get("management_response") or {}).get("target_date")),
        ],
    ]
    col_w = (w - 60) // 3
    for ci, blocks in enumerate(cols):
        x = 24 + ci * (col_w + 10)
        y = 80
        if ci:
            draw.line((x - 6, 70, x - 6, h - 40), fill=(210, 210, 210), width=1)
        for label, value in blocks:
            draw.text((x, y), label, fill=(0, 0, 0), font=font_b)
            y += 22
            for line in wrap(value, 42)[:10]:
                draw.text((x, y), line, fill=(40, 40, 40), font=font_s)
                y += 16
            y += 12

    draw.line((20, h - 28, w - 20, h - 28), fill=(20, 20, 20), width=2)
    draw.text((24, h - 22), _safe_str(observation.get("auditor") or "N.A. Shah Associates LLP"), fill=(80, 80, 80), font=font_s)
    draw.text((w // 2 - 80, h - 22), "For Internal Discussion Only", fill=(80, 80, 80), font=font_s)

    out = io.BytesIO()
    img.save(out, format="PNG")
    return out.getvalue()


async def get_observation_for_export(db, report_id: str, observation_id: str) -> Dict[str, Any]:
    doc = await db.audit_observation_reports.find_one({"_id": report_id})
    if not doc:
        doc = await db.audit_observation_reports.find_one({"id": report_id})
    if not doc:
        raise ValueError("Report not found")
    obs = next((o for o in (doc.get("observations") or []) if o.get("id") == observation_id), None)
    if not obs:
        raise ValueError("Observation not found")
    return obs
