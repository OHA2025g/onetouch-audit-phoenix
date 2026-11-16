"""Automated overall audit rating and score by mall, entity, and business unit.

Uses observation risk ratings (process score) and ATR closure (action score)
via audit_score_services. Recalculated on each read from live reports.
"""
from __future__ import annotations

from collections import defaultdict
from typing import Any, Dict, List, Optional, Tuple

from audit_score_services import compute_audit_score, process_max, action_max, tier_cutoffs
from entity_unit_config import infer_unit_from_config

MANUAL_WORKSPACE_SEED_KEY = "seed:manual_observations_workspace"


def _safe_str(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _names_match(left: str, right: str) -> bool:
    a = _safe_str(left).lower()
    b = _safe_str(right).lower()
    if not a or not b:
        return False
    return a == b or a in b or b in a


def _atr_for_entity(entity: str, mall: str, atr_by_entity: Dict[str, List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
    matched: List[Dict[str, Any]] = []
    seen = set()
    for name, items in atr_by_entity.items():
        if _names_match(entity, name) or _names_match(mall, name):
            for item in items:
                key = id(item)
                if key in seen:
                    continue
                seen.add(key)
                matched.append(item)
    return matched


def score_observation_group(
    observations: List[Dict[str, Any]],
    *,
    entity: str,
    mall: str,
    unit: str,
    period: str,
    source: str,
    atr_items: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    score = compute_audit_score(observations=observations, atr_items=atr_items or [])
    breakdown = (score.get("breakdown") or {}).get("process") or {}
    counts = breakdown.get("counts_by_rating") or {}
    action = (score.get("breakdown") or {}).get("action") or {}
    return {
        "entity": entity or "Unspecified",
        "mall": mall or entity or "Unspecified",
        "unit": unit or "Unassigned",
        "period": period or "",
        "source": source,
        "observation_count": int(breakdown.get("n") or 0),
        "counts_by_rating": counts,
        "process_score": score.get("process"),
        "action_score": score.get("action"),
        "total_score": score.get("total"),
        "overall_rating": score.get("tier") or "",
        "atr_items": int(action.get("total") or 0),
        "atr_closed": int(action.get("closed") or 0),
        "atr_available": bool(action.get("atr_available")),
    }


async def _load_atr_by_entity(db) -> Dict[str, List[Dict[str, Any]]]:
    grouped: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    cursor = db.atr_packs.find({}, {"entity": 1, "items": 1})
    async for doc in cursor:
        entity = _safe_str(doc.get("entity")) or "Unknown"
        for item in doc.get("items") or []:
            if isinstance(item, dict):
                grouped[entity].append(item)
    return grouped


async def _collect_observations(db) -> List[Dict[str, Any]]:
    """Flat observation rows tagged with entity, mall, unit, and period."""
    config_unit = None
    out: List[Dict[str, Any]] = []

    cursor = db.audit_observation_reports.find(
        {"seed_key": {"$ne": MANUAL_WORKSPACE_SEED_KEY}},
        {
            "entity": 1,
            "location": 1,
            "period": 1,
            "title": 1,
            "id": 1,
            "observations": 1,
            "seed_key": 1,
        },
    )
    async for doc in cursor:
        entity = _safe_str(doc.get("entity")) or "Unspecified"
        mall = _safe_str(doc.get("location")) or entity
        unit = infer_unit_from_config(entity, "", config_unit) or infer_unit_from_config(mall, "", config_unit) or "Unassigned"
        period = _safe_str(doc.get("period"))
        report_id = doc.get("id") or doc.get("_id")
        for obs in doc.get("observations") or []:
            if not isinstance(obs, dict):
                continue
            if not _safe_str(obs.get("risk_rating")):
                continue
            out.append({
                "risk_rating": obs.get("risk_rating"),
                "entity": entity,
                "mall": mall,
                "unit": unit,
                "period": period,
                "source": "current_report",
                "report_id": report_id,
            })

    prior = db.prior_audit_reports.find(
        {"status": {"$ne": "archived"}},
        {"entity": 1, "location": 1, "unit": 1, "period": 1, "id": 1, "findings": 1},
    )
    async for doc in prior:
        entity = _safe_str(doc.get("entity")) or "Unspecified"
        mall = _safe_str(doc.get("location")) or entity
        unit = _safe_str(doc.get("unit")) or infer_unit_from_config(entity, "", config_unit) or infer_unit_from_config(mall, "", config_unit) or "Unassigned"
        period = _safe_str(doc.get("period"))
        report_id = doc.get("id") or doc.get("_id")
        for finding in doc.get("findings") or []:
            if not isinstance(finding, dict):
                continue
            if not _safe_str(finding.get("risk_rating")):
                continue
            out.append({
                "risk_rating": finding.get("risk_rating"),
                "entity": entity,
                "mall": mall,
                "unit": unit,
                "period": period,
                "source": "prior_report",
                "report_id": report_id,
            })
    return out


def _group(observations: List[Dict[str, Any]], fields: Tuple[str, ...]) -> Dict[Tuple, List[Dict[str, Any]]]:
    grouped: Dict[Tuple, List[Dict[str, Any]]] = defaultdict(list)
    for row in observations:
        grouped[tuple(row.get(field) or "" for field in fields)].append(row)
    return grouped


def _score_groups(
    grouped: Dict[Tuple, List[Dict[str, Any]]],
    fields: Tuple[str, ...],
    atr_by_entity: Dict[str, List[Dict[str, Any]]],
) -> List[Dict[str, Any]]:
    scored: List[Dict[str, Any]] = []
    for key, obs in grouped.items():
        meta = dict(zip(fields, key))
        entity = str(meta.get("entity") or "")
        mall = str(meta.get("mall") or "")
        unit = str(meta.get("unit") or "")
        period = str(meta.get("period") or "")
        source = str(meta.get("source") or "")
        if "entity" in fields or "mall" in fields:
            atr_items = _atr_for_entity(entity, mall, atr_by_entity)
        elif unit and unit != "Unassigned":
            atr_items = []
            for name, items in atr_by_entity.items():
                if infer_unit_from_config(name) == unit:
                    atr_items.extend(items)
        else:
            atr_items = []
        row = score_observation_group(
            obs,
            entity=entity,
            mall=mall or entity,
            unit=str(unit),
            period=str(period),
            source=str(source),
            atr_items=atr_items,
        )
        if "entity" not in fields:
            row["entity"] = ""
        if "mall" not in fields:
            row["mall"] = ""
        if "period" not in fields:
            row["period"] = ""
        if "source" not in fields:
            row["source"] = "rollup"
        scored.append(row)
    scored.sort(key=lambda row: (-(row.get("total_score") or 0), row.get("entity") or row.get("unit") or ""))
    return scored


async def build_risk_rating_board(db) -> Dict[str, Any]:
    observations = await _collect_observations(db)
    atr_by_entity = await _load_atr_by_entity(db)

    by_entity = _score_groups(
        _group(observations, ("entity", "mall", "unit", "period", "source")),
        ("entity", "mall", "unit", "period", "source"),
        atr_by_entity,
    )
    by_unit = _score_groups(
        _group(observations, ("unit",)),
        ("unit",),
        atr_by_entity,
    )
    by_mall = _score_groups(
        _group(observations, ("mall", "unit")),
        ("mall", "unit"),
        atr_by_entity,
    )

    rated = [row for row in by_entity if row.get("total_score") is not None]
    avg = round(sum(row["total_score"] for row in rated) / len(rated), 1) if rated else None
    tier_counts: Dict[str, int] = defaultdict(int)
    for row in by_entity:
        tier_counts[row.get("overall_rating") or "Unscored"] += 1

    return {
        "method": {
            "process_max": process_max(),
            "action_max": action_max(),
            "weights": {"High": 5, "Medium": 3, "Low": 1, "Recommendatory": 0.5, "Informative": 0.5},
            "tier_cutoffs": tier_cutoffs(),
            "summary": (
                "Process score falls as High and Medium observations increase. "
                "Action score rises with ATR items marked implemented/closed. "
                "Total = process + action (out of 100). Overall audit rating is the tier."
            ),
        },
        "observation_count": len(observations),
        "entity_count": len(by_entity),
        "average_total": avg,
        "tier_counts": [
            {"name": name, "value": count, "key": name}
            for name, count in sorted(tier_counts.items())
            if count
        ],
        "by_entity": by_entity,
        "by_mall": by_mall,
        "by_unit": by_unit,
    }
