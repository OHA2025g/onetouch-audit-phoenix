"""KPI deep-dive analytics for CFO Command Center tiles — rich charts + archetypes."""
from __future__ import annotations

from collections import defaultdict
from typing import Any, Callable, Dict, List, Optional, Tuple


def _is_considered(party: Dict[str, Any]) -> bool:
    return str(party.get("consider") or "").strip().lower() == "consider"


KPI_METHODOLOGY: Dict[str, Dict[str, str]] = {
    "total_debtor_ageing": {
        "label": "Total Debtor Ageing",
        "source": "Partywise.xlsx Total (= Main.xlsx Total) — all party rows",
        "fields": "Total (gross outstanding per party)",
        "formula": "SUM(total) across ALL party rows (including 'Not consider')",
        "meaning": "Gross debtor balance before SD, prepayment, or provision — matches Main.xlsx total",
    },
    "net_exposure": {
        "label": "Net Exposure",
        "source": "Partywise.xlsx / PPT.xlsx — rows where Consider/No consider = Consider",
        "fields": "Net O/S (typically Total − Prepayment − Security Deposit)",
        "formula": "SUM(net_os) across Consider rows only",
        "meaning": "Managed net exposure after SD/prepayment. Excludes rows Excel marks Not consider (e.g. Net Os NIL)",
    },
    "provision": {
        "label": "Provision",
        "source": "Partywise.xlsx / PPT.xlsx — Consider rows only",
        "fields": "Provision",
        "formula": "SUM(provision) across Consider rows only",
        "meaning": "Provision on the managed portfolio (same population as PPT)",
    },
    "net_after_provision": {
        "label": "Net After Provision",
        "source": "Partywise.xlsx / PPT.xlsx — Consider rows only",
        "fields": "Net off Provision (typically Net O/S − Provision)",
        "formula": "SUM(net_after_provision) across Consider rows only",
        "meaning": "Residual managed exposure after provisioning",
    },
    "exposure_360": {
        "label": "Exposure > 360d",
        "source": "Partywise.xlsx ageing buckets — all party rows",
        "fields": "361 to 730 + Above 730  |  subtitle uses Above 730 only",
        "formula": "Main: SUM(b_361_730) + SUM(b_above_730) across ALL parties  ·  Subtitle: SUM(b_above_730)",
        "meaning": "Gross amount aged beyond 360 days across the full register",
    },
    "high_risk_cases": {
        "label": "High-Risk Cases",
        "source": "Derived risk scoring on Consider rows",
        "fields": "net_after_provision, ageing buckets, ia_remark, reason, provision, security_deposit",
        "formula": "Count Consider parties where risk_band ∈ {Very High, Critical} (score > 70)",
        "meaning": "Managed parties with elevated audit risk based on exposure, ageing, and evidence gaps",
    },
    "open_exceptions": {
        "label": "Open Exceptions",
        "source": "System-generated from party data after Excel load (not an Excel column)",
        "fields": "Ageing buckets, reason, ia_remark, provision, net_after_provision",
        "formula": "Count exceptions where status = Open (up to 2 control failures per party)",
        "meaning": "Open control failures such as aged exposure, missing reason/IA remark, litigation/F&F gaps",
    },
    "open_tasks": {
        "label": "Open Tasks",
        "source": "System-generated from Critical/High exceptions",
        "fields": "Exception severity + status",
        "formula": "Count tasks where status ≠ Closed",
        "meaning": "Active remediation tasks created only for Critical or High exceptions",
    },
    "sla_breached": {
        "label": "SLA Breached",
        "source": "Derived from task SLA timelines (P1 = 5 days, P2 = 10 days)",
        "fields": "sla_consumed_pct, status",
        "formula": "Count open tasks where sla_consumed_pct ≥ 100%",
        "meaning": "Remediation tasks that have exceeded their SLA due date",
    },
    "pre_breach_alerts": {
        "label": "Pre-Breach Alerts",
        "source": "Derived from task SLA consumption",
        "fields": "sla_consumed_pct, status",
        "formula": "Count open tasks where 75% ≤ sla_consumed_pct < 100%",
        "meaning": "Tasks approaching SLA breach — early warning for owners",
    },
    "evidence_pending": {
        "label": "Evidence Pending",
        "source": "Task evidence checklist (system)",
        "fields": "evidence_uploaded, status",
        "formula": "Count open tasks with empty evidence_uploaded",
        "meaning": "Open tasks still waiting for supporting evidence upload",
    },
    "cfo_escalations": {
        "label": "CFO Escalations",
        "source": "Escalation ladder from task SLA % consumed",
        "fields": "escalation_level (L3/L4/L5), status",
        "formula": "Count open tasks with escalation_level ∈ {L3, L4, L5} (L3 starts at ≥100% SLA)",
        "meaning": "Cases escalated to CFO attention due to breached or severely overdue SLAs",
    },
}

VALID_KPI_KEYS = set(KPI_METHODOLOGY.keys())
DRIVER_LIMIT = 100
RISK_BANDS = ["Low", "Moderate", "High", "Very High", "Critical"]
AGEING_BUCKETS = [
    ("0-30", "b_0_30"),
    ("31-60", "b_31_60"),
    ("61-90", "b_61_90"),
    ("91-180", "b_91_180"),
    ("181-360", "b_181_360"),
    ("361-730", "b_361_730"),
    ("Above 730", "b_above_730"),
]

ARCHETYPE_MAP = {
    "total_debtor_ageing": "financial_bridge",
    "net_exposure": "financial_bridge",
    "provision": "financial_bridge",
    "net_after_provision": "financial_bridge",
    "exposure_360": "ageing",
    "high_risk_cases": "risk",
    "open_exceptions": "workflow",
    "open_tasks": "workflow",
    "sla_breached": "workflow",
    "pre_breach_alerts": "workflow",
    "evidence_pending": "workflow",
    "cfo_escalations": "workflow",
}


def _sum(items: List[Dict[str, Any]], key: str) -> float:
    return sum((i.get(key, 0) or 0) for i in items)


def _share(part: float, whole: float) -> float:
    if not whole:
        return 0.0
    return round(part / whole * 100, 1)


def _entity_label(code: str, entity_names: Dict[str, str]) -> str:
    return entity_names.get(code, code)


def _party_entity_code(p: Dict[str, Any], entity_names: Dict[str, str]) -> str:
    raw = p.get("entity") or ""
    if raw in entity_names:
        return raw
    for code, name in entity_names.items():
        if name == raw:
            return code
    return raw


def _match_entity(item: Dict[str, Any], entity: str, entity_names: Dict[str, str]) -> bool:
    if not entity:
        return True
    code = item.get("entity") or ""
    if code == entity:
        return True
    if _party_entity_code(item, entity_names) == entity:
        return True
    if entity_names.get(entity) and code == entity_names.get(entity):
        return True
    return False


def _filter_entity(
    items: List[Dict[str, Any]], entity: Optional[str], entity_names: Dict[str, str]
) -> List[Dict[str, Any]]:
    if not entity:
        return items
    return [i for i in items if _match_entity(i, entity, entity_names)]


def _entity_filter_list(
    parties: List[Dict[str, Any]], entity_names: Dict[str, str]
) -> List[Dict[str, str]]:
    codes = sorted({_party_entity_code(p, entity_names) for p in parties})
    return [{"key": c, "label": _entity_label(c, entity_names)} for c in codes if c]


def _breakdown_by_entity(
    items: List[Dict[str, Any]],
    amount_fn: Callable[[Dict[str, Any]], float],
    entity_names: Dict[str, str],
    code_fn: Optional[Callable[[Dict[str, Any]], str]] = None,
) -> List[Dict[str, Any]]:
    buckets: Dict[str, Dict[str, Any]] = {}
    for item in items:
        code = code_fn(item) if code_fn else (item.get("entity") or "—")
        amt = amount_fn(item) or 0
        buckets.setdefault(code, {"key": code, "label": _entity_label(code, entity_names), "amount": 0.0, "count": 0})
        buckets[code]["amount"] += amt
        buckets[code]["count"] += 1
    total = sum(b["amount"] for b in buckets.values()) or 1
    rows = sorted(buckets.values(), key=lambda x: -x["amount"])
    for r in rows:
        r["amount"] = round(r["amount"], 2)
        r["share_pct"] = _share(r["amount"], total)
    return rows


def _breakdown_counts(
    items: List[Dict[str, Any]],
    key_fn: Callable[[Dict[str, Any]], str],
    label_map: Optional[Dict[str, str]] = None,
) -> List[Dict[str, Any]]:
    counts: Dict[str, int] = defaultdict(int)
    for item in items:
        k = key_fn(item) or "—"
        counts[k] += 1
    total = sum(counts.values()) or 1
    rows = []
    for k, c in sorted(counts.items(), key=lambda x: -x[1]):
        rows.append({
            "key": k,
            "label": (label_map or {}).get(k, k),
            "amount": c,
            "count": c,
            "share_pct": _share(c, total),
        })
    return rows


def _party_driver(
    p: Dict[str, Any],
    entity_names: Dict[str, str],
    amount_key: str,
    amount: Optional[float] = None,
    extra: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    code = _party_entity_code(p, entity_names)
    amt = amount if amount is not None else (p.get(amount_key, 0) or 0)
    aged = (p.get("b_361_730", 0) or 0) + (p.get("b_above_730", 0) or 0)
    tot = p.get("total", 0) or 0
    row = {
        "id": p["id"],
        "href": f"/parties/{p['id']}",
        "party": p.get("party"),
        "entity": code,
        "entity_name": p.get("entity_name") or _entity_label(code, entity_names),
        "tcode": p.get("tcode"),
        "risk_band": p.get("risk_band"),
        "risk_score": p.get("risk_score"),
        "total": tot,
        "prepayment": p.get("prepayment", 0) or 0,
        "security_deposit": p.get("security_deposit", 0) or 0,
        "net_os": p.get("net_os", 0) or 0,
        "provision": p.get("provision", 0) or 0,
        "net_after_provision": p.get("net_after_provision", 0) or 0,
        "b_361_730": p.get("b_361_730", 0) or 0,
        "b_above_730": p.get("b_above_730", 0) or 0,
        "ia_remark": p.get("ia_remark") or "",
        "ia_remark_missing": not bool((p.get("ia_remark") or "").strip()),
        "aged_pct": _share(aged, tot) if tot else 0,
        "amount": amt,
    }
    if extra:
        row.update(extra)
    return row


def _exc_driver(e: Dict[str, Any], entity_names: Dict[str, str]) -> Dict[str, Any]:
    code = e.get("entity") or ""
    return {
        "id": e["id"],
        "href": f"/exceptions/{e['id']}",
        "party": e.get("party"),
        "entity": code,
        "entity_name": e.get("entity_name") or _entity_label(code, entity_names),
        "control_title": e.get("control_title"),
        "severity": e.get("severity"),
        "status": e.get("status"),
        "net_after_provision": e.get("net_after_provision", 0) or 0,
        "amount": e.get("net_after_provision", 0) or 0,
    }


def _task_driver(t: Dict[str, Any], entity_names: Dict[str, str]) -> Dict[str, Any]:
    code = t.get("entity") or ""
    req = t.get("evidence_required") or []
    up = t.get("evidence_uploaded") or []
    return {
        "id": t["id"],
        "href": f"/tasks/{t['id']}",
        "title": t.get("title"),
        "party": t.get("party"),
        "entity": code,
        "entity_name": t.get("entity_name") or _entity_label(code, entity_names),
        "department": t.get("department"),
        "priority": t.get("priority"),
        "status": t.get("status"),
        "severity": t.get("severity"),
        "sla_consumed_pct": t.get("sla_consumed_pct", 0) or 0,
        "escalation_level": t.get("escalation_level"),
        "evidence_uploaded": up,
        "evidence_required_count": len(req),
        "evidence_uploaded_count": len(up),
        "amount": (t.get("financial") or {}).get("net_after_provision", 0) or 0,
    }


PARTY_COLUMNS = [
    {"key": "party", "label": "Party"},
    {"key": "entity_name", "label": "Entity"},
    {"key": "tcode", "label": "T-Code"},
    {"key": "risk_band", "label": "Risk"},
    {"key": "amount", "label": "Amount", "align": "right", "format": "inr"},
]

FINANCIAL_PARTY_COLUMNS = PARTY_COLUMNS + [
    {"key": "prepayment", "label": "Prepay", "align": "right", "format": "inr"},
    {"key": "security_deposit", "label": "SD", "align": "right", "format": "inr"},
    {"key": "provision", "label": "Provision", "align": "right", "format": "inr"},
]

EXCEPTION_COLUMNS = [
    {"key": "id", "label": "Exception"},
    {"key": "party", "label": "Party"},
    {"key": "entity_name", "label": "Entity"},
    {"key": "control_title", "label": "Control"},
    {"key": "severity", "label": "Severity"},
    {"key": "amount", "label": "Net After Prov.", "align": "right", "format": "inr"},
]

TASK_COLUMNS = [
    {"key": "id", "label": "Task"},
    {"key": "party", "label": "Party"},
    {"key": "entity_name", "label": "Entity"},
    {"key": "department", "label": "Dept"},
    {"key": "priority", "label": "Pri"},
    {"key": "sla_consumed_pct", "label": "SLA %", "align": "right"},
    {"key": "escalation_level", "label": "Esc"},
    {"key": "amount", "label": "Linked ₹", "align": "right", "format": "inr"},
]


def _financial_bridge(parties: List[Dict[str, Any]], highlight_key: str) -> Dict[str, Any]:
    total = _sum(parties, "total")
    prepay = _sum(parties, "prepayment")
    sd = _sum(parties, "security_deposit")
    net_os = _sum(parties, "net_os")
    prov = _sum(parties, "provision")
    nap = _sum(parties, "net_after_provision")
    steps = [
        ("total", "Gross Total", total, "total"),
        ("prepayment", "− Prepayment", -prepay, "decrease"),
        ("security_deposit", "− Security Deposit", -sd, "decrease"),
        ("net_os", "Net O/S", net_os, "subtotal"),
        ("provision", "− Provision", -prov, "decrease"),
        ("net_after_provision", "Net After Provision", nap, "result"),
    ]
    series = []
    for key, label, value, step_type in steps:
        series.append({
            "key": key,
            "name": label,
            "value": round(abs(value), 2),
            "signed_value": round(value, 2),
            "step_type": step_type,
            "highlight": key == highlight_key,
        })
    return {
        "id": "bridge",
        "type": "waterfall",
        "title": "Exposure Bridge",
        "series": series,
    }


def _entity_hbar(rows: List[Dict[str, Any]], title: str = "Entity Concentration", limit: int = 12) -> Dict[str, Any]:
    return {
        "id": "entity_hbar",
        "type": "hbar",
        "title": title,
        "series": [
            {
                "key": r["key"],
                "name": r["label"],
                "value": r["amount"],
                "count": r.get("count", 0),
                "share_pct": r.get("share_pct", 0),
            }
            for r in rows[:limit]
        ],
    }


def _ageing_bucket_chart(parties: List[Dict[str, Any]]) -> Dict[str, Any]:
    series = []
    for label, field in AGEING_BUCKETS:
        amt = _sum(parties, field)
        series.append({
            "key": field,
            "name": label,
            "bucket": label,
            "value": round(amt, 2),
            "count": sum(1 for p in parties if (p.get(field, 0) or 0) > 0),
        })
    return {
        "id": "bucket_waterfall",
        "type": "waterfall",
        "title": "Ageing Bucket Waterfall",
        "variant": "ageing",
        "series": series,
    }


def _provision_gap_pareto(parties: List[Dict[str, Any]], entity_names: Dict[str, str], limit: int = 15) -> Dict[str, Any]:
    gaps = []
    for p in parties:
        old = (p.get("b_361_730", 0) or 0) + (p.get("b_above_730", 0) or 0)
        prov = p.get("provision", 0) or 0
        gap = max(0, old - prov)
        if gap > 0:
            gaps.append({
                "key": p["id"],
                "name": (p.get("party") or "")[:36],
                "value": round(gap, 2),
                "entity": _party_entity_code(p, entity_names),
            })
    gaps.sort(key=lambda x: -x["value"])
    return {
        "id": "provision_gap_pareto",
        "type": "pareto",
        "title": "Largest Provision Gaps (aged − provision)",
        "series": gaps[:limit],
    }


def _risk_factors(parties: List[Dict[str, Any]]) -> Dict[str, Any]:
    factors = {
        "Aged ≥ 91d": 0,
        "Missing reason": 0,
        "Missing IA remark": 0,
        "Zero provision (material)": 0,
        "Litigation / F&F / Dispute": 0,
        "No SD (large total)": 0,
    }
    for p in parties:
        aged91 = (
            (p.get("b_91_180", 0) or 0)
            + (p.get("b_181_360", 0) or 0)
            + (p.get("b_361_730", 0) or 0)
            + (p.get("b_above_730", 0) or 0)
        )
        if aged91 > 0:
            factors["Aged ≥ 91d"] += 1
        if not (p.get("reason") or "").strip():
            factors["Missing reason"] += 1
        if not (p.get("ia_remark") or "").strip():
            factors["Missing IA remark"] += 1
        net = p.get("net_after_provision", 0) or 0
        if (p.get("provision", 0) or 0) == 0 and net > 1_000_000:
            factors["Zero provision (material)"] += 1
        rem = (p.get("ia_remark") or "").lower()
        if any(k in rem for k in ("litigation", "dispute", "f&f", "waiver")):
            factors["Litigation / F&F / Dispute"] += 1
        if (p.get("security_deposit", 0) or 0) == 0 and (p.get("total", 0) or 0) > 5_000_000:
            factors["No SD (large total)"] += 1
    series = [
        {"key": k, "name": k, "value": v}
        for k, v in sorted(factors.items(), key=lambda x: -x[1])
    ]
    return {
        "id": "risk_factor_pareto",
        "type": "pareto",
        "title": "Risk Factor Presence (high-risk parties)",
        "series": series,
    }


def _heatmap(parties: List[Dict[str, Any]], entity_names: Dict[str, str]) -> Dict[str, Any]:
    by_ent: Dict[str, Dict[str, int]] = defaultdict(lambda: {b: 0 for b in RISK_BANDS})
    for p in parties:
        code = _party_entity_code(p, entity_names)
        band = p.get("risk_band") or "Low"
        if band not in by_ent[code]:
            by_ent[code][band] = 0
        by_ent[code][band] = by_ent[code].get(band, 0) + 1
    rows = []
    for code, bands in sorted(by_ent.items(), key=lambda x: -sum(x[1].values())):
        row = {"key": code, "entity": code, "entity_name": _entity_label(code, entity_names)}
        for b in RISK_BANDS:
            row[b] = bands.get(b, 0)
        rows.append(row)
    return {
        "id": "risk_heatmap",
        "type": "heatmap",
        "title": "Entity × Risk Band",
        "bands": RISK_BANDS,
        "series": rows,
    }


def _sla_funnel(tasks: List[Dict[str, Any]], highlight_stage: Optional[str] = None) -> Dict[str, Any]:
    open_t = [t for t in tasks if t.get("status") != "Closed"]
    stages = [
        ("on_track", "On track", lambda t: (t.get("sla_consumed_pct", 0) or 0) < 50),
        ("warning", "Warning", lambda t: 50 <= (t.get("sla_consumed_pct", 0) or 0) < 75),
        ("pre_breach", "Pre-breach", lambda t: 75 <= (t.get("sla_consumed_pct", 0) or 0) < 100),
        ("breached", "Breached", lambda t: 100 <= (t.get("sla_consumed_pct", 0) or 0) < 150),
        ("critical", "Critical breach", lambda t: (t.get("sla_consumed_pct", 0) or 0) >= 150),
    ]
    series = []
    for key, name, pred in stages:
        series.append({
            "key": key,
            "name": name,
            "value": len([t for t in open_t if pred(t)]),
            "highlight": key == highlight_stage,
        })
    return {
        "id": "sla_funnel",
        "type": "funnel",
        "title": "SLA Funnel (open tasks)",
        "series": series,
    }


def _dept_load(matched: List[Dict[str, Any]]) -> Dict[str, Any]:
    groups: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for t in matched:
        groups[t.get("department") or "—"].append(t)
    series = []
    for dept, items in sorted(groups.items(), key=lambda x: -len(x[1])):
        avg_sla = sum((t.get("sla_consumed_pct", 0) or 0) for t in items) / len(items) if items else 0
        exposure = sum((t.get("financial") or {}).get("net_after_provision", 0) or 0 for t in items)
        series.append({
            "key": dept,
            "name": dept,
            "value": len(items),
            "avg_sla_pct": round(avg_sla, 1),
            "exposure": round(exposure, 2),
        })
    return {
        "id": "dept_load",
        "type": "hbar",
        "title": "Department Load",
        "series": series,
        "secondary_key": "avg_sla_pct",
    }


def _escalation_ladder(matched: List[Dict[str, Any]]) -> Dict[str, Any]:
    levels = ["L0", "L1", "L2", "L3", "L4", "L5"]
    series = []
    for lv in levels:
        series.append({
            "key": lv,
            "name": lv,
            "value": len([t for t in matched if t.get("escalation_level") == lv]),
            "highlight": lv in ("L3", "L4", "L5"),
        })
    return {
        "id": "escalation_ladder",
        "type": "hbar",
        "title": "Escalation Ladder",
        "series": series,
    }


def _wrap(
    base: Dict[str, Any],
    archetype: str,
    charts: List[Dict[str, Any]],
    insight_bullets: List[str],
    reconciliation: Optional[Dict[str, Any]],
    entity_options: List[Dict[str, str]],
    entity_filter: Optional[str],
    filtered_total: Optional[int] = None,
) -> Dict[str, Any]:
    out = {
        **base,
        "archetype": archetype,
        "charts": charts,
        "insight_bullets": insight_bullets,
        "reconciliation": reconciliation,
        "filters": {
            "entities": entity_options,
            "default_entity": entity_filter,
            "active_entity": entity_filter,
        },
    }
    if filtered_total is not None and out.get("drivers"):
        out["drivers"] = {**out["drivers"], "filtered_total": filtered_total}
    return out


def build_kpi_drilldown(
    kpi_key: str,
    parties: List[Dict[str, Any]],
    exceptions: List[Dict[str, Any]],
    tasks: List[Dict[str, Any]],
    entity_names: Dict[str, str],
    fmt_inr: Callable[[float], str],
    entity: Optional[str] = None,
) -> Dict[str, Any]:
    if kpi_key not in VALID_KPI_KEYS:
        raise ValueError(f"Unknown KPI key: {kpi_key}")

    all_parties = parties
    entity_options = _entity_filter_list(all_parties, entity_names)
    parties = _filter_entity(parties, entity, entity_names)
    exceptions = _filter_entity(exceptions, entity, entity_names)
    tasks = _filter_entity(tasks, entity, entity_names)

    # Net / provision / high-risk KPIs use Excel "Consider" portfolio only.
    if kpi_key in ("net_exposure", "provision", "net_after_provision", "high_risk_cases"):
        parties = [p for p in parties if _is_considered(p)]

    meta = KPI_METHODOLOGY[kpi_key]
    methodology = {k: meta[k] for k in ("source", "fields", "formula", "meaning")}
    archetype = ARCHETYPE_MAP[kpi_key]

    def party_code(p: Dict[str, Any]) -> str:
        return _party_entity_code(p, entity_names)

    # ---- Financial Bridge ----
    if kpi_key in ("total_debtor_ageing", "net_exposure", "provision", "net_after_provision"):
        amount_key = {
            "total_debtor_ageing": "total",
            "net_exposure": "net_os",
            "provision": "provision",
            "net_after_provision": "net_after_provision",
        }[kpi_key]
        related = {
            "total_debtor_ageing": [
                {"label": "Ageing Control Tower", "path": "/ageing"},
                {"label": "Party Register", "path": "/parties"},
            ],
            "net_exposure": [
                {"label": "Net Exposure Analysis", "path": "/net-exposure"},
                {"label": "Party Register", "path": "/parties"},
            ],
            "provision": [
                {"label": "Provision Adequacy", "path": "/provision"},
                {"label": "Party Register", "path": "/parties"},
            ],
            "net_after_provision": [
                {"label": "Net Exposure Analysis", "path": "/net-exposure"},
                {"label": "Entity Exposure", "path": "/entities"},
            ],
        }[kpi_key]

        value = _sum(parties, amount_key)
        drivers = sorted(parties, key=lambda p: -(p.get(amount_key, 0) or 0))
        by_entity = _breakdown_by_entity(parties, lambda p: p.get(amount_key, 0) or 0, entity_names, party_code)
        gross = _sum(parties, "total") or 1
        sd = _sum(parties, "security_deposit")
        aged = _sum(parties, "b_361_730") + _sum(parties, "b_above_730")
        prov = _sum(parties, "provision")
        sd_cov = _share(sd, gross)
        prov_cov = _share(prov, aged) if aged else 0.0
        top5_share = sum(r["share_pct"] for r in by_entity[:5])

        cards = [
            {"label": meta["label"], "value": fmt_inr(value)},
            {"label": "Parties", "value": len(parties)},
            {"label": "SD coverage", "value": f"{sd_cov}%"},
            {"label": "Prov. vs aged", "value": f"{prov_cov}%"},
        ]
        if kpi_key == "net_exposure":
            cards.extend([
                {"label": "Total Prepayment", "value": fmt_inr(_sum(parties, "prepayment"))},
                {"label": "Total Security Deposit", "value": fmt_inr(sd)},
            ])

        breakdowns = [{"id": "by_entity", "title": "By Entity", "rows": by_entity}]
        charts = [
            _financial_bridge(parties, amount_key if amount_key != "total" else "total"),
            _entity_hbar(by_entity, f"Entity concentration — {meta['label']}"),
            _ageing_bucket_chart(parties),
        ]
        if kpi_key in ("provision", "net_after_provision"):
            charts.append(_provision_gap_pareto(parties, entity_names))

        if kpi_key == "total_debtor_ageing":
            breakdowns.append(_ageing_bucket_breakdown(parties))

        reconciliation = {
            "headline": "Gross → net bridge",
            "lines": [
                {"label": "Gross Total", "value": _sum(parties, "total"), "signed": "start"},
                {"label": "Prepayment", "value": -_sum(parties, "prepayment"), "signed": "minus"},
                {"label": "Security Deposit", "value": -_sum(parties, "security_deposit"), "signed": "minus"},
                {"label": "Net O/S", "value": _sum(parties, "net_os"), "signed": "subtotal"},
                {"label": "Provision", "value": -_sum(parties, "provision"), "signed": "minus"},
                {"label": "Net After Provision", "value": _sum(parties, "net_after_provision"), "signed": "result"},
            ],
        }
        insights = [
            f"Top 5 entities hold {top5_share:.1f}% of this KPI.",
            f"Security deposit covers {sd_cov}% of gross; provision covers {prov_cov}% of >360d aged exposure.",
            f"Average per party: {fmt_inr(value / len(parties) if parties else 0)}.",
        ]

        base = {
            "kpi_key": kpi_key,
            "label": meta["label"],
            "value": value,
            "formatted_value": fmt_inr(value),
            "subtitle": None,
            "methodology": methodology,
            "summary_cards": cards,
            "breakdowns": breakdowns,
            "drivers": {
                "row_type": "party",
                "columns": FINANCIAL_PARTY_COLUMNS,
                "items": [_party_driver(p, entity_names, amount_key) for p in drivers[:DRIVER_LIMIT]],
                "total_matching": len(drivers),
            },
            "related_links": related,
        }
        return _wrap(base, archetype, charts, insights, reconciliation, entity_options, entity, len(drivers))

    # ---- Ageing ----
    if kpi_key == "exposure_360":
        value = _sum(parties, "b_361_730") + _sum(parties, "b_above_730")
        exp_730 = _sum(parties, "b_above_730")
        gross = _sum(parties, "total") or 1
        aged = [p for p in parties if ((p.get("b_361_730", 0) or 0) + (p.get("b_above_730", 0) or 0)) > 0]
        drivers = sorted(
            aged,
            key=lambda p: -((p.get("b_361_730", 0) or 0) + (p.get("b_above_730", 0) or 0)),
        )
        by_entity = _breakdown_by_entity(
            aged,
            lambda p: (p.get("b_361_730", 0) or 0) + (p.get("b_above_730", 0) or 0),
            entity_names,
            party_code,
        )
        # Stacked entity series 361-730 vs >730
        stacked: Dict[str, Dict[str, Any]] = {}
        for p in aged:
            code = party_code(p)
            stacked.setdefault(code, {
                "key": code,
                "name": _entity_label(code, entity_names),
                "b_361_730": 0.0,
                "b_above_730": 0.0,
            })
            stacked[code]["b_361_730"] += p.get("b_361_730", 0) or 0
            stacked[code]["b_above_730"] += p.get("b_above_730", 0) or 0
        stacked_series = sorted(stacked.values(), key=lambda x: -(x["b_361_730"] + x["b_above_730"]))[:12]
        for s in stacked_series:
            s["b_361_730"] = round(s["b_361_730"], 2)
            s["b_above_730"] = round(s["b_above_730"], 2)

        top5 = sum(r["share_pct"] for r in by_entity[:5])
        pct_gross = _share(value, gross)
        insights = [
            f"{pct_gross}% of gross debtor balance is aged beyond 360 days.",
            f"Top 5 entities concentrate {top5:.1f}% of >360d exposure.",
            f"{fmt_inr(exp_730)} ({_share(exp_730, value or 1)}%) sits above 730 days.",
        ]
        base = {
            "kpi_key": kpi_key,
            "label": meta["label"],
            "value": value,
            "formatted_value": fmt_inr(value),
            "subtitle": f"{fmt_inr(exp_730)} > 730d",
            "methodology": methodology,
            "summary_cards": [
                {"label": "Exposure > 360d", "value": fmt_inr(value)},
                {"label": "Exposure > 730d", "value": fmt_inr(exp_730)},
                {"label": "% of gross", "value": f"{pct_gross}%"},
                {"label": "Top-5 entity share", "value": f"{top5:.1f}%"},
            ],
            "breakdowns": [
                {"id": "by_entity", "title": "By Entity", "rows": by_entity},
                {"id": "by_bucket", "title": "Ageing Split (>360)", "rows": [
                    {"key": "361-730", "label": "361-730", "amount": round(_sum(parties, "b_361_730"), 2),
                     "count": sum(1 for p in parties if (p.get("b_361_730", 0) or 0) > 0),
                     "share_pct": _share(_sum(parties, "b_361_730"), value or 1)},
                    {"key": "above_730", "label": "Above 730", "amount": round(exp_730, 2),
                     "count": sum(1 for p in parties if (p.get("b_above_730", 0) or 0) > 0),
                     "share_pct": _share(exp_730, value or 1)},
                ]},
            ],
            "drivers": {
                "row_type": "party",
                "columns": PARTY_COLUMNS + [
                    {"key": "b_361_730", "label": "361-730", "align": "right", "format": "inr"},
                    {"key": "b_above_730", "label": ">730", "align": "right", "format": "inr"},
                    {"key": "aged_pct", "label": "% >360", "align": "right"},
                ],
                "items": [
                    _party_driver(
                        p, entity_names, "amount",
                        amount=((p.get("b_361_730", 0) or 0) + (p.get("b_above_730", 0) or 0)),
                    )
                    for p in drivers[:DRIVER_LIMIT]
                ],
                "total_matching": len(aged),
            },
            "related_links": [
                {"label": "Ageing Control Tower", "path": "/ageing"},
                {"label": "Party Register", "path": "/parties"},
            ],
        }
        charts = [
            _ageing_bucket_chart(parties),
            {
                "id": "stacked_360",
                "type": "stacked_bar",
                "title": "Entity stack: 361–730 vs Above 730",
                "keys": ["b_361_730", "b_above_730"],
                "labels": {"b_361_730": "361-730", "b_above_730": "Above 730"},
                "series": stacked_series,
            },
            _entity_hbar(by_entity, ">360d by entity"),
        ]
        recon = {
            "headline": ">360 day composition",
            "lines": [
                {"label": "361-730", "value": _sum(parties, "b_361_730"), "signed": "part"},
                {"label": "Above 730", "value": exp_730, "signed": "part"},
                {"label": "Total >360", "value": value, "signed": "result"},
            ],
        }
        return _wrap(base, archetype, charts, insights, recon, entity_options, entity, len(aged))

    # ---- Risk ----
    if kpi_key == "high_risk_cases":
        high = [p for p in parties if p.get("risk_band") in ("Very High", "Critical")]
        value = len(high)
        band_rows = []
        band_money = []
        for b in RISK_BANDS:
            subset = [p for p in parties if p.get("risk_band") == b]
            band_rows.append({
                "key": b,
                "label": b,
                "amount": len(subset),
                "count": len(subset),
                "share_pct": _share(len(subset), len(parties) or 1),
            })
            band_money.append({
                "key": b,
                "name": b,
                "value": round(_sum(subset, "net_after_provision"), 2),
                "count": len(subset),
            })
        drivers = sorted(high, key=lambda p: -(p.get("risk_score", 0) or 0))
        by_entity = _breakdown_by_entity(high, lambda p: 1, entity_names, party_code)
        missing_ia = sum(1 for p in high if not (p.get("ia_remark") or "").strip())
        insights = [
            f"{value} parties in Very High / Critical ({_share(value, len(parties) or 1)}% of register).",
            f"High-risk residual exposure: {fmt_inr(_sum(high, 'net_after_provision'))}.",
            f"{missing_ia} high-risk parties lack an IA remark.",
        ]
        base = {
            "kpi_key": kpi_key,
            "label": meta["label"],
            "value": value,
            "formatted_value": str(value),
            "subtitle": "Very High + Critical",
            "methodology": methodology,
            "summary_cards": [
                {"label": "High-risk cases", "value": value},
                {"label": "Critical", "value": len([p for p in high if p.get("risk_band") == "Critical"])},
                {"label": "Very High", "value": len([p for p in high if p.get("risk_band") == "Very High"])},
                {"label": "Net after prov.", "value": fmt_inr(_sum(high, "net_after_provision"))},
            ],
            "breakdowns": [
                {"id": "by_band", "title": "Risk Band Distribution", "rows": band_rows},
                {"id": "by_entity", "title": "High-Risk by Entity", "rows": by_entity},
            ],
            "drivers": {
                "row_type": "party",
                "columns": PARTY_COLUMNS + [
                    {"key": "risk_score", "label": "Score", "align": "right"},
                    {"key": "net_after_provision", "label": "Net After Prov.", "align": "right", "format": "inr"},
                    {"key": "ia_remark_missing", "label": "IA gap"},
                ],
                "items": [
                    _party_driver(p, entity_names, "net_after_provision")
                    for p in drivers[:DRIVER_LIMIT]
                ],
                "total_matching": len(high),
            },
            "related_links": [
                {"label": "Risk Heatmap", "path": "/risk-heatmap"},
                {"label": "Party Register", "path": "/parties?risk_high=1"},
            ],
        }
        charts = [
            {
                "id": "band_donut",
                "type": "donut",
                "title": "Risk band mix (count)",
                "series": [{"key": r["key"], "name": r["label"], "value": r["count"]} for r in band_rows if r["count"]],
            },
            {
                "id": "band_money",
                "type": "hbar",
                "title": "Net after provision by risk band",
                "series": band_money,
            },
            _heatmap(parties, entity_names),
            _risk_factors(high or parties),
            _entity_hbar(by_entity, "High-risk count by entity"),
        ]
        return _wrap(base, archetype, charts, insights, None, entity_options, entity, len(high))

    # ---- Exceptions workflow ----
    if kpi_key == "open_exceptions":
        open_excs = [e for e in exceptions if e.get("status") == "Open"]
        value = len(open_excs)
        drivers = sorted(open_excs, key=lambda e: -(e.get("net_after_provision", 0) or 0))
        by_sev = _breakdown_counts(open_excs, lambda e: e.get("severity") or "—")
        by_ctrl = _breakdown_counts(open_excs, lambda e: e.get("control_title") or "—")[:15]
        by_entity = _breakdown_by_entity(
            open_excs, lambda e: e.get("net_after_provision", 0) or 0, entity_names
        )
        # Linked ₹ by control
        ctrl_exp: Dict[str, float] = defaultdict(float)
        for e in open_excs:
            ctrl_exp[e.get("control_title") or "—"] += e.get("net_after_provision", 0) or 0
        ctrl_money = [
            {"key": k, "name": k[:40], "value": round(v, 2)}
            for k, v in sorted(ctrl_exp.items(), key=lambda x: -x[1])[:12]
        ]
        insights = [
            f"{value} open exceptions; Critical={len([e for e in open_excs if e.get('severity')=='Critical'])}.",
            f"Linked residual exposure: {fmt_inr(_sum(open_excs, 'net_after_provision'))}.",
            f"Top control: {(by_ctrl[0]['label'] if by_ctrl else '—')} ({by_ctrl[0]['count'] if by_ctrl else 0}).",
        ]
        base = {
            "kpi_key": kpi_key,
            "label": meta["label"],
            "value": value,
            "formatted_value": str(value),
            "subtitle": "Open control failures",
            "methodology": methodology,
            "summary_cards": [
                {"label": "Open exceptions", "value": value},
                {"label": "Critical", "value": len([e for e in open_excs if e.get("severity") == "Critical"])},
                {"label": "High", "value": len([e for e in open_excs if e.get("severity") == "High"])},
                {"label": "Exposure (open)", "value": fmt_inr(_sum(open_excs, "net_after_provision"))},
            ],
            "breakdowns": [
                {"id": "by_severity", "title": "By Severity", "rows": by_sev},
                {"id": "by_control", "title": "By Control", "rows": by_ctrl},
                {"id": "by_entity", "title": "By Entity", "rows": by_entity},
            ],
            "drivers": {
                "row_type": "exception",
                "columns": EXCEPTION_COLUMNS,
                "items": [_exc_driver(e, entity_names) for e in drivers[:DRIVER_LIMIT]],
                "total_matching": len(open_excs),
            },
            "related_links": [
                {"label": "Exceptions", "path": "/exceptions?status=Open"},
                {"label": "Failed Controls", "path": "/controls/failed"},
            ],
        }
        charts = [
            {
                "id": "severity_donut",
                "type": "donut",
                "title": "Severity mix",
                "series": [{"key": r["key"], "name": r["label"], "value": r["count"]} for r in by_sev],
            },
            {
                "id": "control_pareto",
                "type": "pareto",
                "title": "Open exceptions by control",
                "series": [{"key": r["key"], "name": r["label"][:36], "value": r["count"]} for r in by_ctrl],
            },
            {
                "id": "control_exposure",
                "type": "hbar",
                "title": "Linked ₹ by control",
                "series": ctrl_money,
            },
            _entity_hbar(by_entity, "Open exception exposure by entity"),
        ]
        return _wrap(base, archetype, charts, insights, None, entity_options, entity, len(open_excs))

    # ---- Task workflow KPIs ----
    open_tasks = [t for t in tasks if t.get("status") != "Closed"]
    task_configs: Dict[str, Tuple[List[Dict[str, Any]], str, Optional[str], List[Dict[str, str]]]] = {
        "open_tasks": (
            open_tasks,
            "Status ≠ Closed",
            None,
            [{"label": "My Tasks", "path": "/tasks/my"}, {"label": "Department Tasks", "path": "/tasks/department"}],
        ),
        "sla_breached": (
            [t for t in open_tasks if (t.get("sla_consumed_pct", 0) or 0) >= 100],
            "SLA ≥ 100% and open",
            "breached",
            [{"label": "Overdue Tasks", "path": "/tasks/overdue"}, {"label": "SLA Tracker", "path": "/sla"}],
        ),
        "pre_breach_alerts": (
            [t for t in open_tasks if 75 <= (t.get("sla_consumed_pct", 0) or 0) < 100],
            "75% ≤ SLA < 100%",
            "pre_breach",
            [{"label": "SLA Tracker", "path": "/sla"}, {"label": "Tasks (pre-breach)", "path": "/tasks?sla=pre_breach"}],
        ),
        "evidence_pending": (
            [t for t in open_tasks if not (t.get("evidence_uploaded") or [])],
            "Open tasks with no evidence uploaded",
            None,
            [
                {"label": "Evidence Hub", "path": "/evidence"},
                {"label": "Evidence Requests", "path": "/evidence/requests"},
                {"label": "Tasks (evidence pending)", "path": "/tasks?evidence=pending"},
            ],
        ),
        "cfo_escalations": (
            [t for t in open_tasks if t.get("escalation_level") in ("L3", "L4", "L5")],
            "Escalation L3 / L4 / L5",
            "breached",
            [
                {"label": "Escalation Center", "path": "/escalation"},
                {"label": "Tasks (CFO escalations)", "path": "/tasks?escalation=L3+"},
            ],
        ),
    }
    if kpi_key in task_configs:
        matched, subtitle, funnel_hl, related = task_configs[kpi_key]
        value = len(matched)
        drivers = sorted(matched, key=lambda t: -(t.get("sla_consumed_pct", 0) or 0))
        exposure = sum((t.get("financial") or {}).get("net_after_provision", 0) or 0 for t in matched)
        by_entity = _breakdown_by_entity(matched, lambda t: 1, entity_names)

        # Evidence completion for evidence_pending / open_tasks
        req_total = sum(len(t.get("evidence_required") or []) for t in matched)
        up_total = sum(len(t.get("evidence_uploaded") or []) for t in matched)
        evidence_chart = {
            "id": "evidence_gap",
            "type": "donut",
            "title": "Evidence items",
            "series": [
                {"key": "uploaded", "name": "Uploaded", "value": up_total},
                {"key": "pending", "name": "Pending", "value": max(0, req_total - up_total)},
            ],
        }

        # Linked ₹ by dept
        dept_exp: Dict[str, float] = defaultdict(float)
        for t in matched:
            dept_exp[t.get("department") or "—"] += (t.get("financial") or {}).get("net_after_provision", 0) or 0
        linked_hbar = {
            "id": "linked_exposure",
            "type": "hbar",
            "title": "Linked ₹ by department",
            "series": [
                {"key": k, "name": k, "value": round(v, 2)}
                for k, v in sorted(dept_exp.items(), key=lambda x: -x[1])
            ],
        }

        charts = [
            _sla_funnel(tasks, funnel_hl),
            _dept_load(matched),
            linked_hbar,
        ]
        if kpi_key in ("cfo_escalations", "sla_breached"):
            charts.insert(1, _escalation_ladder(matched))
        if kpi_key in ("evidence_pending", "open_tasks"):
            charts.append(evidence_chart)
        charts.append(_entity_hbar(by_entity, "Task count by entity"))

        insights = [
            f"{value} matching tasks across {len({t.get('department') for t in matched})} departments.",
            f"Linked residual exposure: {fmt_inr(exposure)}.",
            f"P1 share: {_share(len([t for t in matched if t.get('priority')=='P1']), value or 1)}%.",
        ]
        if kpi_key == "evidence_pending":
            insights.append(f"Evidence checklist: {up_total}/{req_total} items uploaded.")

        base = {
            "kpi_key": kpi_key,
            "label": meta["label"],
            "value": value,
            "formatted_value": str(value),
            "subtitle": subtitle,
            "methodology": methodology,
            "summary_cards": [
                {"label": meta["label"], "value": value},
                {"label": "P1 tasks", "value": len([t for t in matched if t.get("priority") == "P1"])},
                {"label": "Departments", "value": len({t.get("department") for t in matched})},
                {"label": "Linked exposure", "value": fmt_inr(exposure)},
            ],
            "breakdowns": [
                {"id": "by_department", "title": "By Department", "rows": _breakdown_counts(matched, lambda t: t.get("department") or "—")},
                {"id": "by_priority", "title": "By Priority", "rows": _breakdown_counts(matched, lambda t: t.get("priority") or "—")},
                {"id": "by_entity", "title": "By Entity", "rows": by_entity},
            ],
            "drivers": {
                "row_type": "task",
                "columns": TASK_COLUMNS,
                "items": [_task_driver(t, entity_names) for t in drivers[:DRIVER_LIMIT]],
                "total_matching": len(matched),
            },
            "related_links": related,
        }
        return _wrap(base, archetype, charts, insights, None, entity_options, entity, len(matched))

    raise ValueError(f"Unhandled KPI key: {kpi_key}")


def _ageing_bucket_breakdown(parties: List[Dict[str, Any]]) -> Dict[str, Any]:
    total = sum(_sum(parties, f) for _, f in AGEING_BUCKETS) or 1
    rows = []
    for label, field in AGEING_BUCKETS:
        amt = _sum(parties, field)
        rows.append({
            "key": field,
            "label": label,
            "amount": round(amt, 2),
            "count": sum(1 for p in parties if (p.get(field, 0) or 0) > 0),
            "share_pct": _share(amt, total),
        })
    return {"id": "by_bucket", "title": "Ageing Bucket Split", "rows": rows}
