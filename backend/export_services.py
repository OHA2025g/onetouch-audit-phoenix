"""
CFO / reporting exports — real XLSX + PDF binaries (Loop 18 / Gate 9).
Financial figures are taken from already-computed KPI dicts (no LLM math).
"""
from __future__ import annotations

import io
import json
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
    title: str = "OneTouch Audit — CFO Export",
    filters: Optional[Dict[str, Any]] = None,
    lineage: Optional[Dict[str, Any]] = None,
    top_parties: Optional[List[Dict[str, Any]]] = None,
) -> bytes:
    """Minimal PDF via reportlab — KPI table + top parties."""
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas

    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    width, height = A4
    y = height - 20 * mm

    def line(text: str, size: int = 10, gap: float = 5 * mm):
        nonlocal y
        if y < 20 * mm:
            c.showPage()
            y = height - 20 * mm
        c.setFont("Helvetica", size)
        c.drawString(18 * mm, y, text[:110])
        y -= gap

    c.setFont("Helvetica-Bold", 14)
    c.drawString(18 * mm, y, title[:80])
    y -= 8 * mm
    line(f"Exported: {datetime.now(timezone.utc).isoformat()}", size=9)
    if filters:
        line("Filters: " + ", ".join(f"{k}={v}" for k, v in filters.items() if v), size=9)
    if lineage:
        bits = [f"{k}={_excel_cell(v)}" for k, v in lineage.items() if v is not None and v != ""]
        if bits:
            line("Lineage: " + ", ".join(bits), size=9)
    y -= 3 * mm
    line("Key KPIs", size=12, gap=6 * mm)
    for key in sorted((kpis or {}).keys()):
        line(f"  {key}: {_excel_cell(kpis.get(key))}", size=9, gap=4.5 * mm)
    y -= 3 * mm
    line("Top parties", size=12, gap=6 * mm)
    for p in (top_parties or [])[:15]:
        name = p.get("party") or p.get("name") or "—"
        ent = p.get("entity") or ""
        nap = p.get("net_after_provision_fmt") or p.get("net_after_provision") or ""
        line(f"  {name} · {ent} · {nap}", size=9, gap=4.5 * mm)

    c.showPage()
    c.save()
    return buf.getvalue()


def export_filename(kind: str, ext: str) -> str:
    return f"onetouch-cfo-{kind}-{_now_stamp()}.{ext}"
