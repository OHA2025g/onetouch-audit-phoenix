"""Entity × Risk Band heatmap deep-dive analytics."""
from __future__ import annotations

from collections import defaultdict
from typing import Any, Callable, Dict, List, Optional
from urllib.parse import quote

from kpi_drilldown import (
    RISK_BANDS,
    _ageing_bucket_chart,
    _entity_label,
    _match_entity,
    _party_driver,
    _party_entity_code,
    _risk_factors,
    _share,
    _sum,
)

DRIVER_LIMIT = 100


def _resolve_entity_code(entity: Optional[str], entity_names: Dict[str, str], parties: List[Dict[str, Any]]) -> Optional[str]:
    if not entity:
        return None
    if entity in entity_names:
        return entity
    for code, name in entity_names.items():
        if name == entity:
            return code
    # Fall back to whatever parties use
    for p in parties:
        if p.get("entity") == entity or p.get("entity_name") == entity:
            return _party_entity_code(p, entity_names)
    return entity


def _parties_in_scope(
    parties: List[Dict[str, Any]],
    entity_code: Optional[str],
    band: Optional[str],
    entity_names: Dict[str, str],
) -> List[Dict[str, Any]]:
    out = parties
    if entity_code:
        out = [p for p in out if _match_entity(p, entity_code, entity_names)]
    if band:
        out = [p for p in out if (p.get("risk_band") or "") == band]
    return out


def _entity_row(
    parties: List[Dict[str, Any]],
    entity_code: str,
    entity_names: Dict[str, str],
) -> Dict[str, Any]:
    ent_parties = [p for p in parties if _match_entity(p, entity_code, entity_names)]
    row = {
        "key": entity_code,
        "entity": entity_code,
        "entity_name": _entity_label(entity_code, entity_names),
    }
    for b in RISK_BANDS:
        row[b] = len([p for p in ent_parties if p.get("risk_band") == b])
    return row


def _band_mix_chart(parties: List[Dict[str, Any]]) -> Dict[str, Any]:
    series = []
    for b in RISK_BANDS:
        c = len([p for p in parties if p.get("risk_band") == b])
        if c:
            series.append({"key": b, "name": b, "value": c})
    return {
        "id": "band_mix",
        "type": "donut",
        "title": "Risk band mix in scope",
        "series": series,
    }


def _entity_mix_chart(
    parties: List[Dict[str, Any]],
    entity_names: Dict[str, str],
    amount_fn: Optional[Callable[[Dict[str, Any]], float]] = None,
) -> Dict[str, Any]:
    buckets: Dict[str, Dict[str, Any]] = {}
    for p in parties:
        code = _party_entity_code(p, entity_names)
        buckets.setdefault(code, {
            "key": code,
            "name": _entity_label(code, entity_names),
            "value": 0,
            "count": 0,
        })
        buckets[code]["count"] += 1
        if amount_fn:
            buckets[code]["value"] += amount_fn(p) or 0
        else:
            buckets[code]["value"] += 1
    series = sorted(buckets.values(), key=lambda x: -x["value"])
    for s in series:
        s["value"] = round(s["value"], 2)
    return {
        "id": "entity_mix",
        "type": "hbar",
        "title": "Entity concentration in scope",
        "series": series[:15],
    }


def _exposure_by_entity(
    parties: List[Dict[str, Any]],
    entity_names: Dict[str, str],
) -> Dict[str, Any]:
    chart = _entity_mix_chart(
        parties,
        entity_names,
        amount_fn=lambda p: p.get("net_after_provision", 0) or 0,
    )
    chart["id"] = "entity_exposure"
    chart["title"] = "Net after provision by entity"
    return chart


def build_heatmap_drilldown(
    parties: List[Dict[str, Any]],
    entity_names: Dict[str, str],
    fmt_inr: Callable[[float], str],
    entity: Optional[str] = None,
    band: Optional[str] = None,
) -> Dict[str, Any]:
    if not entity and not band:
        raise ValueError("Provide entity and/or band")
    if band and band not in RISK_BANDS:
        raise ValueError(f"Unknown risk band: {band}")

    entity_code = _resolve_entity_code(entity, entity_names, parties)
    scoped = _parties_in_scope(parties, entity_code, band, entity_names)
    entity_all = _parties_in_scope(parties, entity_code, None, entity_names) if entity_code else []
    band_all = _parties_in_scope(parties, None, band, entity_names) if band else []

    value = len(scoped)
    nap = _sum(scoped, "net_after_provision")
    entity_name = _entity_label(entity_code, entity_names) if entity_code else None

    # Labels
    if entity_code and band:
        label = f"{entity_name} · {band}"
    elif entity_code:
        label = f"{entity_name} · All bands"
    else:
        label = f"{band} · All entities"

    share_entity = _share(value, len(entity_all) or 1) if entity_code else None
    share_band = _share(value, len(band_all) or 1) if band else None

    cards = [
        {"label": "Parties in scope", "value": value},
        {"label": "Net after provision", "value": fmt_inr(nap)},
        {"label": "Avg risk score", "value": round(sum((p.get("risk_score") or 0) for p in scoped) / value, 1) if value else 0},
        {"label": "Aged >360 exposure", "value": fmt_inr(_sum(scoped, "b_361_730") + _sum(scoped, "b_above_730"))},
    ]
    if share_entity is not None:
        cards.append({"label": "Share of entity", "value": f"{share_entity}%"})
    if share_band is not None:
        cards.append({"label": "Share of band", "value": f"{share_band}%"})

    charts: List[Dict[str, Any]] = []
    if entity_code and not band:
        # Entity-only: band mix for that entity
        charts.append(_band_mix_chart(entity_all))
        aged_chart = _ageing_bucket_chart(scoped)
        aged_chart["id"] = "ageing_buckets"
        aged_chart["title"] = "Ageing in entity"
        charts.append(aged_chart)
        factors = _risk_factors(scoped)
        factors["id"] = "risk_factors"
        factors["title"] = "Risk factor presence"
        charts.append(factors)
    elif band and not entity_code:
        # Band-only: entity concentration + exposure
        charts.append(_entity_mix_chart(scoped, entity_names))
        charts.append(_exposure_by_entity(scoped, entity_names))
        factors = _risk_factors(scoped)
        factors["id"] = "risk_factors"
        factors["title"] = f"Risk factors · {band}"
        charts.append(factors)
        aged_chart = _ageing_bucket_chart(scoped)
        aged_chart["id"] = "ageing_buckets"
        aged_chart["title"] = f"Ageing · {band}"
        charts.append(aged_chart)
    else:
        # Cell: entity + band
        aged_chart = _ageing_bucket_chart(scoped)
        aged_chart["id"] = "ageing_buckets"
        aged_chart["title"] = "Ageing in cell"
        charts.append(aged_chart)
        factors = _risk_factors(scoped)
        factors["id"] = "risk_factors"
        factors["title"] = "Risk factor presence"
        charts.append(factors)
        # Band mix within entity for orientation
        charts.append(_band_mix_chart(entity_all))

    drivers = sorted(scoped, key=lambda p: -(p.get("risk_score", 0) or 0))
    driver_items = [
        _party_driver(p, entity_names, "net_after_provision")
        for p in drivers[:DRIVER_LIMIT]
    ]

    insights = [
        f"{value} parties match this heatmap scope.",
        f"Residual exposure (net after provision): {fmt_inr(nap)}.",
    ]
    if entity_code and band:
        insights.append(
            f"This cell is {share_entity}% of {entity_name} and {share_band}% of all {band} parties."
        )
    elif band:
        counts: Dict[str, int] = defaultdict(int)
        for p in scoped:
            counts[_party_entity_code(p, entity_names)] += 1
        if counts:
            top_ent = max(counts.items(), key=lambda x: x[1])
            insights.append(
                f"Largest concentration: {_entity_label(top_ent[0], entity_names)} with {top_ent[1]} parties."
            )
    elif entity_code:
        highish = len([p for p in scoped if p.get("risk_band") in ("High", "Very High", "Critical")])
        insights.append(f"{highish} parties are High / Very High / Critical within this entity.")

    # Related links
    qs_parts = []
    if entity_code:
        qs_parts.append(f"entity={quote(entity_code)}")
    if band:
        qs_parts.append(f"risk={quote(band)}")
    register_path = "/parties" + (("?" + "&".join(qs_parts)) if qs_parts else "")
    related = [
        {"label": "Party Register (filtered)", "path": register_path},
        {"label": "Full Risk Heatmap", "path": "/risk-heatmap"},
        {"label": "High-risk KPI", "path": "/kpi/high_risk_cases"},
        {"label": "Entity Exposure", "path": "/entities"},
    ]

    heatmap_context: Dict[str, Any] = {}
    if entity_code:
        heatmap_context["row"] = _entity_row(parties, entity_code, entity_names)
    if band:
        # Light matrix slice: counts per entity for this band
        mix = _entity_mix_chart(band_all or scoped, entity_names)
        heatmap_context["matrix_slice"] = [
            {"entity": s["key"], "entity_name": s["name"], "count": s["count"], band: s["count"]}
            for s in mix["series"]
        ]

    columns = [
        {"key": "party", "label": "Party"},
        {"key": "entity_name", "label": "Entity"},
        {"key": "tcode", "label": "T-Code"},
        {"key": "risk_band", "label": "Risk"},
        {"key": "risk_score", "label": "Score", "align": "right"},
        {"key": "net_after_provision", "label": "Net After Prov.", "align": "right", "format": "inr"},
        {"key": "b_361_730", "label": "361-730", "align": "right", "format": "inr"},
        {"key": "b_above_730", "label": ">730", "align": "right", "format": "inr"},
        {"key": "ia_remark_missing", "label": "IA gap"},
    ]

    return {
        "scope": {
            "entity": entity_code,
            "entity_name": entity_name,
            "band": band,
        },
        "label": label,
        "value": value,
        "formatted_value": f"{value} parties",
        "summary_cards": cards,
        "charts": charts,
        "insight_bullets": insights,
        "drivers": {
            "row_type": "party",
            "columns": columns,
            "items": driver_items,
            "total_matching": value,
        },
        "related_links": related,
        "heatmap_context": heatmap_context,
        "bands": RISK_BANDS,
    }
