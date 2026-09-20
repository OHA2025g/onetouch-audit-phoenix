"""Group consolidated presentation composer (HTML/PDF slide models)."""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from unique_observation_services import (
    build_unique_dashboard,
    drill_unique_items,
    normalize_rating,
)
from atr_services import build_atr_dashboard
from analytical_dataset_services import build_dataset_dashboard

logger = logging.getLogger(__name__)

SLIDE_CATALOG = [
    {"id": "exec_summary", "title": "Executive Summary", "default_for": ["audit_committee", "management_review", "internal_audit"]},
    {"id": "coverage", "title": "Audit Coverage Overview", "default_for": ["audit_committee", "internal_audit"]},
    {"id": "business_rating", "title": "Business-wise Audit Rating Summary", "default_for": ["audit_committee", "management_review", "internal_audit"]},
    {"id": "high_risk", "title": "High-Risk Observations", "default_for": ["audit_committee", "management_review", "internal_audit"]},
    {"id": "unique_analysis", "title": "Unique Observation Analysis", "default_for": ["audit_committee", "management_review", "internal_audit"]},
    {"id": "trend", "title": "Trend Analysis", "default_for": ["audit_committee", "management_review"]},
    {"id": "open_actions", "title": "Open Action Items", "default_for": ["audit_committee", "management_review"]},
    {"id": "regulatory", "title": "Regulatory and Compliance Matters", "default_for": ["audit_committee"]},
    {"id": "mgmt_focus", "title": "Key Management Focus Areas", "default_for": ["management_review", "audit_committee"]},
    {"id": "unique_detail", "title": "Unique Observation Deep-Dive", "default_for": ["management_review", "internal_audit"]},
    {"id": "annex_dataset", "title": "Annex — Open Exposure", "default_for": ["management_review", "internal_audit"]},
]

PACK_TYPES = ("audit_committee", "management_review", "internal_audit")


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_str(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:10].upper()}"


def list_slide_catalog(pack_type: Optional[str] = None) -> List[Dict[str, Any]]:
    pt = _safe_str(pack_type).lower()
    out = []
    for s in SLIDE_CATALOG:
        selected = (not pt) or (pt in (s.get("default_for") or []))
        out.append({**s, "selected_by_default": selected})
    return out


async def compose_presentation(
    db,
    *,
    user: Dict[str, Any],
    pack_type: str = "audit_committee",
    slide_ids: Optional[List[str]] = None,
    unique_pack_id: Optional[str] = None,
    period: Optional[str] = None,
    unit: Optional[str] = None,
    entity: Optional[str] = None,
    area: Optional[str] = None,
    rating: Optional[str] = None,
    themes: Optional[List[str]] = None,
    max_detail_themes: int = 5,
) -> Dict[str, Any]:
    pt = _safe_str(pack_type).lower() or "audit_committee"
    if pt not in PACK_TYPES:
        pt = "audit_committee"

    catalog = list_slide_catalog(pt)
    if slide_ids:
        wanted = set(slide_ids)
        selected = [s["id"] for s in catalog if s["id"] in wanted]
    else:
        selected = [s["id"] for s in catalog if s.get("selected_by_default")]

    unique_dash = await build_unique_dashboard(
        db, pack_id=unique_pack_id, period=period, unit=unit, entity=entity,
    )
    atr_dash = await build_atr_dashboard(db)
    dataset_dash = await build_dataset_dashboard(db, dataset_type="open_exposure")

    filters = {
        "pack_type": pt,
        "period": period,
        "unit": unit,
        "entity": entity,
        "area": area,
        "rating": rating,
        "themes": themes or [],
        "unique_pack_id": unique_pack_id,
    }

    slides: List[Dict[str, Any]] = []
    for sid in selected:
        slide = await _build_slide(
            db,
            slide_id=sid,
            unique_dash=unique_dash,
            atr_dash=atr_dash,
            dataset_dash=dataset_dash,
            filters=filters,
            max_detail_themes=max_detail_themes,
        )
        if slide:
            if isinstance(slide, list):
                slides.extend(slide)
            else:
                slides.append(slide)

    run = {
        "id": _new_id("PRES"),
        "pack_type": pt,
        "pack_type_label": {
            "audit_committee": "Audit Committee",
            "management_review": "Management Review",
            "internal_audit": "Internal Audit",
        }.get(pt, pt),
        "filters": filters,
        "slide_ids": selected,
        "slides": slides,
        "slide_count": len(slides),
        "generated_at": _now_iso(),
        "generated_by": _safe_str(user.get("email") or user.get("name") or "unknown"),
        "unique_totals": unique_dash.get("totals"),
        "atr_totals": atr_dash.get("totals"),
    }

    # Persist run for audit trail
    await db.presentation_runs.insert_one({**run, "_id": run["id"]})
    return run


async def _build_slide(
    db,
    *,
    slide_id: str,
    unique_dash: Dict[str, Any],
    atr_dash: Dict[str, Any],
    dataset_dash: Dict[str, Any],
    filters: Dict[str, Any],
    max_detail_themes: int,
) -> Any:
    totals = unique_dash.get("totals") or {}
    title_map = {s["id"]: s["title"] for s in SLIDE_CATALOG}
    base = {"id": slide_id, "title": title_map.get(slide_id, slide_id)}

    if slide_id == "exec_summary":
        return {
            **base,
            "kind": "kpis",
            "kpis": [
                {"label": "Unique observations", "value": totals.get("observations", 0)},
                {"label": "Unique themes", "value": totals.get("themes", 0)},
                {"label": "Cross-entity themes", "value": totals.get("cross_entity_themes", 0)},
                {"label": "ATR open", "value": (atr_dash.get("totals") or {}).get("open", 0)},
                {"label": "ATR overdue", "value": (atr_dash.get("totals") or {}).get("overdue", 0)},
            ],
            "narrative": (
                f"Consolidated view across {totals.get('units', 0)} business unit(s) and "
                f"{totals.get('entities', 0)} entit(ies). "
                f"{totals.get('cross_entity_themes', 0)} theme(s) span multiple entities."
            ),
        }

    if slide_id == "coverage":
        return {
            **base,
            "kind": "table",
            "columns": ["Unit", "Observations", "High", "Medium", "Low"],
            "rows": [
                [r.get("unit"), r.get("total"), r.get("High"), r.get("Medium"), r.get("Low")]
                for r in (unique_dash.get("by_unit") or [])
            ],
        }

    if slide_id == "business_rating":
        return {
            **base,
            "kind": "charts",
            "charts": [
                {
                    "type": "donut",
                    "title": "Risk rating distribution",
                    "series": [
                        {"name": r["rating"], "value": r["total"], "key": r["rating"]}
                        for r in (unique_dash.get("by_rating") or [])
                    ],
                },
                {
                    "type": "hbar",
                    "title": "Observations by business unit",
                    "series": [
                        {"name": r["unit"], "value": r["total"], "key": r["unit"]}
                        for r in (unique_dash.get("by_unit") or [])
                    ],
                },
            ],
            "entity_scores": atr_dash.get("entity_scores") or [],
        }

    if slide_id == "high_risk":
        drill = await drill_unique_items(
            db,
            pack_id=filters.get("unique_pack_id"),
            unit=filters.get("unit"),
            entity=filters.get("entity"),
            area=filters.get("area"),
            limit=100,
        )
        items = [
            i for i in (drill.get("items") or [])
            if normalize_rating(i.get("rating")) in ("High", "Medium")
        ]
        items.sort(key=lambda x: 0 if normalize_rating(x.get("rating")) == "High" else 1)
        return {
            **base,
            "kind": "observation_list",
            "items": [
                {
                    "theme": i.get("unique_theme"),
                    "entity": i.get("entity"),
                    "unit": i.get("unit"),
                    "area": i.get("area"),
                    "rating": i.get("rating"),
                    "title": i.get("title"),
                    "status": i.get("current_status"),
                }
                for i in items[:20]
            ],
        }

    if slide_id == "unique_analysis":
        return {
            **base,
            "kind": "charts",
            "charts": [
                {
                    "type": "pareto",
                    "title": "Themes by observation count",
                    "series": [
                        {"name": t["theme"][:40], "value": t["observation_count"], "key": t["theme"]}
                        for t in (unique_dash.get("by_theme") or [])[:15]
                    ],
                },
            ],
            "cross_entity_themes": unique_dash.get("cross_entity_themes") or [],
            "heatmap": unique_dash.get("heatmap_matrix"),
        }

    if slide_id == "trend":
        return {
            **base,
            "kind": "table",
            "columns": ["Theme", "Periods", "Period count"],
            "rows": [
                [r["theme"], ", ".join(r.get("periods") or []), r.get("period_count")]
                for r in (unique_dash.get("recurring_themes") or [])[:20]
            ],
            "note": "Recurring themes across consolidation packs (requires multi-period history)."
            if not (unique_dash.get("recurring_themes"))
            else "",
        }

    if slide_id == "open_actions":
        return {
            **base,
            "kind": "table",
            "columns": ["Entity", "Open", "Closed", "Overdue", "Process", "Action", "Total", "Tier"],
            "rows": [
                [
                    r.get("entity"), r.get("open"), r.get("closed"), r.get("overdue"),
                    r.get("process"), r.get("action"), r.get("total"), r.get("tier"),
                ]
                for r in (atr_dash.get("entity_scores") or atr_dash.get("by_entity") or [])
            ],
            "overdue_samples": (atr_dash.get("overdue_samples") or [])[:10],
        }

    if slide_id == "regulatory":
        drill = await drill_unique_items(
            db, pack_id=filters.get("unique_pack_id"), area="Statutory", limit=50,
        )
        return {
            **base,
            "kind": "observation_list",
            "items": [
                {
                    "theme": i.get("unique_theme"),
                    "entity": i.get("entity"),
                    "area": i.get("area"),
                    "rating": i.get("rating"),
                    "title": i.get("title"),
                }
                for i in (drill.get("items") or [])
            ],
        }

    if slide_id == "mgmt_focus":
        drill = await drill_unique_items(db, pack_id=filters.get("unique_pack_id"), limit=200)
        focus = [i for i in (drill.get("items") or []) if i.get("mgmt_focus") or i.get("validation_status") == "confirmed"]
        if not focus:
            # fallback: top cross-entity + high/medium
            focus = []
            for t in (unique_dash.get("cross_entity_themes") or [])[:5]:
                focus.append({
                    "theme": t.get("theme"),
                    "entity": ", ".join(t.get("entities") or []),
                    "rating": t.get("max_rating"),
                    "title": f"Cross-entity theme ({t.get('observation_count')} observations)",
                })
        return {
            **base,
            "kind": "observation_list",
            "items": [
                {
                    "theme": i.get("unique_theme") or i.get("theme"),
                    "entity": i.get("entity"),
                    "unit": i.get("unit"),
                    "rating": i.get("rating") or i.get("max_rating"),
                    "title": i.get("title"),
                    "status": i.get("current_status"),
                    "target_closure_date": i.get("target_closure_date"),
                }
                for i in focus[:15]
            ],
        }

    if slide_id == "unique_detail":
        themes = filters.get("themes") or []
        theme_rows = unique_dash.get("by_theme") or []
        if themes:
            selected_themes = [t for t in theme_rows if t["theme"] in themes][:max_detail_themes]
        else:
            selected_themes = (unique_dash.get("cross_entity_themes") or theme_rows)[:max_detail_themes]
        detail_slides = []
        for t in selected_themes:
            drill = await drill_unique_items(
                db, pack_id=filters.get("unique_pack_id"), theme=t["theme"], limit=20,
            )
            items = drill.get("items") or []
            first = items[0] if items else {}
            detail_slides.append({
                "id": f"unique_detail:{t['theme']}",
                "title": f"Unique theme — {t['theme']}",
                "kind": "unique_detail",
                "theme": t["theme"],
                "entities": t.get("entities"),
                "max_rating": t.get("max_rating"),
                "observation_count": t.get("observation_count"),
                "summary": first.get("observation_text") or first.get("title") or "",
                "implication": first.get("implication") or "",
                "root_cause_theme": first.get("root_cause_theme") or "",
                "corrective_action": first.get("corrective_action") or "",
                "current_status": first.get("current_status") or "",
                "target_closure_date": first.get("target_closure_date") or "",
                "items": [
                    {
                        "entity": i.get("entity"),
                        "unit": i.get("unit"),
                        "rating": i.get("rating"),
                        "title": i.get("title"),
                    }
                    for i in items[:8]
                ],
            })
        return detail_slides

    if slide_id == "annex_dataset":
        latest = (dataset_dash or {}).get("latest") or {}
        return {
            **base,
            "kind": "annex_open_exposure",
            "dataset": {
                "id": latest.get("id"),
                "title": latest.get("title"),
                "period": latest.get("period"),
                "consider_count": latest.get("consider_count"),
                "row_count": latest.get("row_count"),
                "by_mall": (latest.get("by_mall") or [])[:12],
                "top_retailers": (latest.get("top_retailers") or [])[:15],
            },
            "note": "Consider-flagged party exposures (Sample 8 Open Exposure).",
        }

    return {**base, "kind": "placeholder", "note": f"Slide '{slide_id}' not implemented"}


async def get_presentation_run(db, run_id: str) -> Optional[Dict[str, Any]]:
    doc = await db.presentation_runs.find_one({"_id": run_id})
    if not doc:
        doc = await db.presentation_runs.find_one({"id": run_id})
    if not doc:
        return None
    doc.pop("_id", None)
    return doc


def build_presentation_pptx_bytes(run: Dict[str, Any]) -> bytes:
    """Export composed slides to PowerPoint via python-pptx."""
    try:
        from pptx import Presentation
        from pptx.util import Inches, Pt
        from pptx.dml.color import RGBColor
        from pptx.enum.text import PP_ALIGN
        from pptx.enum.shapes import MSO_SHAPE
    except ImportError as e:
        raise RuntimeError("python-pptx is required for PPTX export") from e

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    for slide in run.get("slides") or []:
        s = prs.slides.add_slide(blank)
        # Header bar
        shape = s.shapes.add_shape(
            MSO_SHAPE.RECTANGLE,
            Inches(0), Inches(0), prs.slide_width, Inches(0.7),
        )
        shape.fill.solid()
        shape.fill.fore_color.rgb = RGBColor(0x0C, 0x27, 0x44)
        shape.line.fill.background()
        tf = shape.text_frame
        tf.clear()
        p = tf.paragraphs[0]
        p.text = _safe_str(slide.get("title")) or "Slide"
        p.font.size = Pt(18)
        p.font.bold = True
        p.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        p.alignment = PP_ALIGN.LEFT

        box = s.shapes.add_textbox(Inches(0.5), Inches(1.0), Inches(12.3), Inches(6.0))
        body = box.text_frame
        body.word_wrap = True
        kind = slide.get("kind")
        lines: List[str] = []
        if kind == "kpis":
            for kpi in slide.get("kpis") or []:
                lines.append(f"{kpi.get('label')}: {kpi.get('value')}")
            if slide.get("narrative"):
                lines.append("")
                lines.append(_safe_str(slide.get("narrative")))
        elif kind == "table":
            cols = slide.get("columns") or []
            lines.append(" | ".join(str(c) for c in cols))
            for row in (slide.get("rows") or [])[:20]:
                lines.append(" | ".join(_safe_str(x)[:40] for x in (row or [])))
        elif kind in ("observation_list", "unique_detail"):
            if slide.get("summary"):
                lines.append(f"Summary: {_safe_str(slide.get('summary'))}")
            for field in ("implication", "root_cause_theme", "corrective_action", "current_status", "target_closure_date"):
                if slide.get(field):
                    lines.append(f"{field.replace('_', ' ').title()}: {_safe_str(slide.get(field))}")
            for it in (slide.get("items") or [])[:15]:
                lines.append(
                    f"[{it.get('rating') or ''}] {it.get('entity') or ''} — {it.get('title') or it.get('theme') or ''}"
                )
        elif kind == "annex_open_exposure":
            ds = slide.get("dataset") or {}
            lines.append(f"Consider rows: {ds.get('consider_count')} / {ds.get('row_count')}")
            for r in (ds.get("top_retailers") or [])[:15]:
                lines.append(
                    f"{_safe_str(r.get('entity'))[:25]} | {_safe_str(r.get('brand'))[:40]} | {r.get('net_os')}"
                )
        elif kind == "charts":
            for ch in slide.get("charts") or []:
                lines.append(_safe_str(ch.get("title")))
                for pt in (ch.get("series") or [])[:10]:
                    lines.append(f"  · {pt.get('name')}: {pt.get('value')}")
        else:
            lines.append(_safe_str(slide.get("note") or kind))

        first = True
        for line in lines:
            if first:
                body.paragraphs[0].text = line
                body.paragraphs[0].font.size = Pt(12)
                first = False
            else:
                p = body.add_paragraph()
                p.text = line
                p.font.size = Pt(12)

    buf = io_bytes()
    prs.save(buf)
    return buf.getvalue()


def build_presentation_pdf_bytes(run: Dict[str, Any]) -> bytes:
    """Lightweight multi-page PDF via reportlab (text-forward)."""
    try:
        from reportlab.lib.pagesizes import A4, landscape
        from reportlab.lib.units import mm
        from reportlab.pdfgen import canvas
    except ImportError as e:
        raise RuntimeError("reportlab is required for PDF export") from e

    buf = io_bytes()
    c = canvas.Canvas(buf, pagesize=landscape(A4))
    width, height = landscape(A4)

    def header(title: str):
        c.setFillColorRGB(0.05, 0.15, 0.35)
        c.rect(0, height - 18 * mm, width, 18 * mm, fill=1, stroke=0)
        c.setFillColorRGB(1, 1, 1)
        c.setFont("Helvetica-Bold", 14)
        c.drawString(15 * mm, height - 11 * mm, title)
        c.setFont("Helvetica", 9)
        c.drawRightString(width - 15 * mm, height - 11 * mm, run.get("pack_type_label") or "")

    for slide in run.get("slides") or []:
        header(_safe_str(slide.get("title")) or "Slide")
        y = height - 30 * mm
        c.setFillColorRGB(0.1, 0.1, 0.1)
        c.setFont("Helvetica", 10)
        kind = slide.get("kind")
        if kind == "kpis":
            for kpi in slide.get("kpis") or []:
                c.drawString(20 * mm, y, f"{kpi.get('label')}: {kpi.get('value')}")
                y -= 7 * mm
            if slide.get("narrative"):
                y -= 4 * mm
                c.setFont("Helvetica-Oblique", 9)
                for line in _wrap(slide["narrative"], 100):
                    c.drawString(20 * mm, y, line)
                    y -= 5 * mm
        elif kind in ("table",):
            cols = slide.get("columns") or []
            c.setFont("Helvetica-Bold", 9)
            c.drawString(20 * mm, y, " | ".join(str(x) for x in cols))
            y -= 6 * mm
            c.setFont("Helvetica", 8)
            for row in (slide.get("rows") or [])[:18]:
                c.drawString(20 * mm, y, " | ".join(_safe_str(x)[:40] for x in row))
                y -= 5 * mm
                if y < 20 * mm:
                    break
        elif kind in ("observation_list", "unique_detail"):
            if slide.get("summary"):
                c.setFont("Helvetica-Bold", 10)
                c.drawString(20 * mm, y, "Summary")
                y -= 6 * mm
                c.setFont("Helvetica", 9)
                for line in _wrap(slide.get("summary") or "", 110):
                    c.drawString(20 * mm, y, line)
                    y -= 5 * mm
            for field in ("implication", "root_cause_theme", "corrective_action", "current_status", "target_closure_date"):
                val = slide.get(field)
                if val:
                    c.setFont("Helvetica-Bold", 9)
                    c.drawString(20 * mm, y, field.replace("_", " ").title())
                    y -= 5 * mm
                    c.setFont("Helvetica", 9)
                    for line in _wrap(_safe_str(val), 110):
                        c.drawString(20 * mm, y, line)
                        y -= 5 * mm
            for it in (slide.get("items") or [])[:12]:
                c.setFont("Helvetica", 8)
                line = f"[{it.get('rating') or ''}] {it.get('entity') or ''} — {it.get('title') or it.get('theme') or ''}"
                c.drawString(20 * mm, y, line[:120])
                y -= 5 * mm
                if y < 18 * mm:
                    break
        elif kind == "annex_open_exposure":
            ds = slide.get("dataset") or {}
            c.drawString(20 * mm, y, f"Consider rows: {ds.get('consider_count')} / {ds.get('row_count')}")
            y -= 7 * mm
            c.setFont("Helvetica-Bold", 9)
            c.drawString(20 * mm, y, "Top retailers (Net O/s)")
            y -= 6 * mm
            c.setFont("Helvetica", 8)
            for r in (ds.get("top_retailers") or [])[:12]:
                c.drawString(
                    20 * mm, y,
                    f"{_safe_str(r.get('entity'))[:25]} | {_safe_str(r.get('brand'))[:40]} | {r.get('net_os')}",
                )
                y -= 5 * mm
        else:
            c.drawString(20 * mm, y, _safe_str(slide.get("note") or kind))
        c.showPage()

    c.save()
    return buf.getvalue()


def io_bytes():
    import io
    return io.BytesIO()


def _wrap(text: str, width: int) -> List[str]:
    words = _safe_str(text).split()
    lines: List[str] = []
    cur: List[str] = []
    for w in words:
        trial = " ".join(cur + [w])
        if len(trial) > width and cur:
            lines.append(" ".join(cur))
            cur = [w]
        else:
            cur.append(w)
    if cur:
        lines.append(" ".join(cur))
    return lines or [""]
