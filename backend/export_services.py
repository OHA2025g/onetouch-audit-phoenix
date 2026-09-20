"""
CFO / reporting exports — real XLSX + PDF binaries (Loop 18 / Gate 9).
Financial figures are taken from already-computed KPI dicts (no LLM math).
"""
from __future__ import annotations

import io
import json
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from openpyxl import Workbook
from openpyxl.styles import Font


def _now_stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _excel_cell(value: Any) -> Any:
    """Coerce values openpyxl cannot serialize (list/dict/tuple/set) to JSON text."""
    if value is None:
        return ""
    if isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, datetime):
        return value.isoformat()
    try:
        return json.dumps(value, default=str, ensure_ascii=False)
    except TypeError:
        return str(value)


def _pdf_safe(text: Any) -> str:
    """Helvetica-safe ASCII for reportlab canvas (no ₹ / en-dash)."""
    s = "" if text is None else str(text)
    s = s.replace("₹", "Rs.").replace("–", "-").replace("—", "-").replace("·", "-")
    s = s.replace("×", "x").replace("…", "...")
    return re.sub(r"[^\x09\x0a\x0d\x20-\x7e]", "?", s)


def build_cfo_xlsx(
    *,
    kpis: Dict[str, Any],
    top_parties: Optional[List[Dict[str, Any]]] = None,
    lineage: Optional[Dict[str, Any]] = None,
    filters: Optional[Dict[str, Any]] = None,
) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "CFO KPIs"
    ws.append(["Metric", "Value"])
    ws["A1"].font = Font(bold=True)
    ws["B1"].font = Font(bold=True)
    for key in sorted((kpis or {}).keys()):
        ws.append([key, _excel_cell(kpis.get(key))])

    ws2 = wb.create_sheet("Top Parties")
    ws2.append(["Party", "Entity", "Risk", "Net after provision", "IA remark"])
    for cell in ws2[1]:
        cell.font = Font(bold=True)
    for p in (top_parties or [])[:50]:
        nap = p.get("net_after_provision") if "net_after_provision" in p else p.get("net_after_provision_fmt")
        ws2.append([
            p.get("party") or p.get("name") or "",
            p.get("entity") or "",
            p.get("risk_band") or "",
            _excel_cell(nap),
            str(p.get("ia_remark") or "")[:200],
        ])

    ws3 = wb.create_sheet("Export Meta")
    ws3.append(["Field", "Value"])
    ws3["A1"].font = Font(bold=True)
    ws3.append(["exported_at", datetime.now(timezone.utc).isoformat()])
    ws3.append(["format", "xlsx"])
    for k, v in (filters or {}).items():
        ws3.append([f"filter.{k}", _excel_cell(v)])
    for k, v in (lineage or {}).items():
        ws3.append([f"lineage.{k}", _excel_cell(v)])

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def build_cfo_pdf(
    *,
    kpis: Dict[str, Any],
    title: str = "OneTouch Audit - CFO Export",
    filters: Optional[Dict[str, Any]] = None,
    lineage: Optional[Dict[str, Any]] = None,
    top_parties: Optional[List[Dict[str, Any]]] = None,
    kpi_tiles: Optional[List[Dict[str, Any]]] = None,
    insights: Optional[Dict[str, Any]] = None,
    priority_actions: Optional[List[Dict[str, Any]]] = None,
) -> bytes:
    """CFO Audit Readiness PDF: KPI tiles, AI insights, action queue (UI parity)."""
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas

    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    width, height = A4
    left = 16 * mm
    right = width - 16 * mm
    y = height - 16 * mm

    def ensure(space: float = 14 * mm):
        nonlocal y
        if y < space:
            c.showPage()
            y = height - 16 * mm

    def heading(text: str, size: int = 14, gap: float = 7 * mm):
        nonlocal y
        ensure(20 * mm)
        c.setFont("Helvetica-Bold", size)
        c.drawString(left, y, _pdf_safe(text)[:95])
        y -= gap

    def section(text: str):
        nonlocal y
        ensure(18 * mm)
        y -= 2 * mm
        c.setStrokeColorRGB(0.12, 0.18, 0.28)
        c.setLineWidth(0.8)
        c.line(left, y + 3, right, y + 3)
        y -= 5 * mm
        c.setFont("Helvetica-Bold", 11)
        c.drawString(left, y, _pdf_safe(text)[:90])
        y -= 6 * mm

    def body(text: str, size: int = 9, gap: float = 4.2 * mm, indent: float = 0):
        nonlocal y
        max_chars = max(40, int((right - left - indent) / (size * 0.48)))
        raw = _pdf_safe(text)
        while raw:
            ensure(14 * mm)
            chunk, raw = raw[:max_chars], raw[max_chars:]
            c.setFont("Helvetica", size)
            c.drawString(left + indent, y, chunk)
            y -= gap

    # ---- Header ----
    heading(title, size=15, gap=6 * mm)
    body(f"Exported: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}", size=8, gap=4 * mm)
    if filters:
        filt_bits = [f"{k}={v}" for k, v in filters.items() if v]
        if filt_bits:
            body("Filters: " + ", ".join(filt_bits), size=8, gap=4 * mm)
    if lineage:
        bits = [f"{k}={_excel_cell(v)}" for k, v in lineage.items() if v is not None and v != ""]
        if bits:
            body("Lineage: " + ", ".join(bits)[:200], size=8, gap=4 * mm)

    # ---- KPI tiles (UI order) ----
    section("KPI Tiles")
    tiles = list(kpi_tiles or [])
    if not tiles and kpis:
        for key in sorted(kpis.keys()):
            tiles.append({"label": key.replace("_", " ").title(), "value": kpis.get(key), "sub": ""})

    col_w = (right - left - 4 * mm) / 2
    i = 0
    while i < len(tiles):
        ensure(22 * mm)
        row = tiles[i : i + 2]
        row_h = 16 * mm
        for col, tile in enumerate(row):
            x0 = left + col * (col_w + 4 * mm)
            c.setStrokeColorRGB(0.75, 0.78, 0.82)
            c.setFillColorRGB(0.98, 0.98, 0.97)
            c.rect(x0, y - row_h + 3 * mm, col_w, row_h, stroke=1, fill=1)
            c.setFillColorRGB(0, 0, 0)
            c.setFont("Helvetica", 7)
            c.drawString(x0 + 2.5 * mm, y - 1 * mm, _pdf_safe(tile.get("label") or "")[:42].upper())
            c.setFont("Helvetica-Bold", 11)
            c.drawString(x0 + 2.5 * mm, y - 6.5 * mm, _pdf_safe(tile.get("value"))[:28])
            sub = tile.get("sub") or ""
            if sub:
                c.setFont("Helvetica", 7)
                c.drawString(x0 + 2.5 * mm, y - 10.5 * mm, _pdf_safe(sub)[:48])
        y -= row_h + 2 * mm
        i += 2

    # ---- CFO AI Insights ----
    section("CFO AI Insights")
    if insights:
        if insights.get("headline"):
            body(insights.get("headline"), size=9, gap=4.5 * mm)
        if insights.get("generated_at"):
            body(f"Generated at: {insights.get('generated_at')}", size=8, gap=4 * mm)

        exp = insights.get("exposure") or {}
        if exp:
            body("Exposure snapshot", size=9)
            for label, key in (
                ("Net after provision", "net_after_provision"),
                ("Net exposure", "net_exposure"),
                ("Provision", "provision"),
                ("Total debtor ageing", "total_debtor_ageing"),
                ("Exposure >360d", "exposure_360_plus"),
                ("Parties", "parties"),
            ):
                if key in exp and exp.get(key) is not None:
                    body(f"{label}: {exp.get(key)}", size=8, gap=3.8 * mm, indent=3 * mm)

        wf = insights.get("workflow_status") or {}
        if wf:
            body("Workflow status", size=9)
            for label, key in (
                ("Open exceptions", "open_exceptions"),
                ("Open tasks", "open_tasks"),
                ("SLA breached", "sla_breached"),
                ("CFO escalations", "cfo_escalations"),
                ("Evidence pending", "evidence_pending"),
            ):
                if key in wf and wf.get(key) is not None:
                    body(f"{label}: {wf.get(key)}", size=8, gap=3.8 * mm, indent=3 * mm)

        findings = insights.get("key_findings") or []
        if findings:
            body("Key findings", size=9)
            for f in findings[:8]:
                title_f = f.get("title") or f.get("id") or "Finding"
                detail = f.get("detail") or ""
                metric = f.get("metric")
                line = f"- {title_f}"
                if metric not in (None, ""):
                    line += f" ({metric})"
                body(line, size=8, gap=3.6 * mm, indent=2 * mm)
                if detail:
                    body(detail, size=8, gap=3.6 * mm, indent=5 * mm)

        gaps = insights.get("control_gaps") or []
        if gaps:
            body("Control gaps", size=9)
            for g in gaps[:6]:
                body(
                    f"- {g.get('gap') or g.get('control_id')}: count={g.get('count')} "
                    f"sev={g.get('severity')} exposure={g.get('exposure_fmt') or g.get('exposure')}",
                    size=8,
                    gap=3.6 * mm,
                    indent=2 * mm,
                )

        conc = insights.get("concentration") or []
        if conc:
            body("Entity concentration", size=9)
            for row in conc[:5]:
                body(
                    f"- {row.get('entity_name') or row.get('entity')}: "
                    f"{row.get('net_after_fmt') or row.get('net_after')} "
                    f"({row.get('share_pct')}% share, {row.get('high_risk_cases')} high-risk)",
                    size=8,
                    gap=3.6 * mm,
                    indent=2 * mm,
                )
    else:
        body("No AI insights available for this export.", size=9)

    # ---- Action queue ----
    section("Action Queue")
    actions = list(priority_actions or [])
    if not actions and insights:
        actions = list(insights.get("priority_actions") or [])
    if actions:
        for a in actions[:8]:
            pri = a.get("priority") or ""
            act = a.get("action") or a.get("label") or "Action"
            owner = a.get("owner") or ""
            metric = a.get("metric") or ""
            line = f"[{pri}] {act}" if pri else act
            if owner:
                line += f" | Owner: {owner}"
            if metric:
                line += f" | {metric}"
            body(line, size=8, gap=4 * mm, indent=1 * mm)
    else:
        # Mirror UI fallback queue from KPI counts
        fallback = [
            ("CFO escalations pending", kpis.get("cfo_escalations")),
            ("SLA breached tasks", kpis.get("sla_breached")),
            ("Open exceptions to triage", kpis.get("open_exceptions")),
            ("Evidence pending upload", kpis.get("evidence_pending")),
        ]
        for label, count in fallback:
            body(f"- {count if count is not None else '-'}  {label}", size=8, gap=4 * mm)

    # ---- Top parties (compact) ----
    if top_parties:
        section("Top Parties by Net Exposure")
        for p in (top_parties or [])[:12]:
            name = p.get("party") or p.get("name") or "-"
            ent = p.get("entity") or ""
            nap = p.get("net_after_provision_fmt") or p.get("net_after_provision") or ""
            risk = p.get("risk_band") or ""
            body(f"- {name} | {ent} | {risk} | {nap}", size=8, gap=3.6 * mm)

    c.showPage()
    c.save()
    return buf.getvalue()


def export_filename(kind: str, ext: str) -> str:
    return f"onetouch-cfo-{kind}-{_now_stamp()}.{ext}"
