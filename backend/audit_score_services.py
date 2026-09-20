"""Audit Process / Action taken / Total / Tier score calculator.

Derives scores from observation risk ratings and ATR closure rates.
Values can be written into Key Metrics fields and ATR entity dashboards;
manual edits set score_source=manual and are preserved until Recalculate.
"""
from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

CLASS_CLOSED = "implemented_closed"

RISK_WEIGHTS = {
    "high": 5.0,
    "medium": 3.0,
    "low": 1.0,
    "recommendatory": 0.5,
    "recommendation": 0.5,
    "informative": 0.5,
}


def _env_float(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name, str(default)))
    except (TypeError, ValueError):
        return default


def process_max() -> float:
    return max(0.0, _env_float("OTA_AUDIT_PROCESS_MAX", 85.0))


def action_max() -> float:
    return max(0.0, _env_float("OTA_AUDIT_ACTION_MAX", 15.0))


def tier_cutoffs() -> Dict[str, float]:
    return {
        "tier1": _env_float("OTA_AUDIT_TIER1_MIN", 90.0),
        "tier2": _env_float("OTA_AUDIT_TIER2_MIN", 80.0),
        "tier3": _env_float("OTA_AUDIT_TIER3_MIN", 70.0),
    }


def _safe_str(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def normalize_risk_rating(raw: Any) -> str:
    return _safe_str(raw).lower().replace("_", " ")


def risk_weight(rating: Any) -> float:
    key = normalize_risk_rating(rating)
    if key in RISK_WEIGHTS:
        return RISK_WEIGHTS[key]
    for alias, weight in RISK_WEIGHTS.items():
        if alias in key:
            return weight
    return 0.5


def tier_from_total(total: Optional[float]) -> Optional[str]:
    if total is None:
        return None
    cuts = tier_cutoffs()
    if total >= cuts["tier1"]:
        return "Tier 1"
    if total >= cuts["tier2"]:
        return "Tier 2"
    if total >= cuts["tier3"]:
        return "Tier 3"
    return "Tier 4"


def compute_process_score(observations: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Process score 0..process_max from risk ratings (higher severity → lower score)."""
    counts: Dict[str, int] = {
        "High": 0,
        "Medium": 0,
        "Low": 0,
        "Recommendatory": 0,
        "Informative": 0,
        "Other": 0,
    }
    items = [o for o in (observations or []) if isinstance(o, dict)]
    n = 0
    raw = 0.0
    for obs in items:
        rating = normalize_risk_rating(obs.get("risk_rating"))
        if not rating:
            continue
        n += 1
        w = risk_weight(rating)
        raw += w
        if "high" in rating:
            counts["High"] += 1
        elif "medium" in rating:
            counts["Medium"] += 1
        elif "low" in rating:
            counts["Low"] += 1
        elif "recommend" in rating:
            counts["Recommendatory"] += 1
        elif "inform" in rating:
            counts["Informative"] += 1
        else:
            counts["Other"] += 1

    pmax = process_max()
    if n <= 0:
        return {
            "process_score": None,
            "counts_by_rating": counts,
            "n": 0,
            "raw_weight": 0.0,
            "worst_weight": 0.0,
            "process_max": pmax,
        }
    worst = 5.0 * n
    process = round(pmax * (1.0 - (raw / worst)), 1)
    process = max(0.0, min(pmax, process))
    return {
        "process_score": process,
        "counts_by_rating": counts,
        "n": n,
        "raw_weight": round(raw, 2),
        "worst_weight": worst,
        "process_max": pmax,
    }


def _is_closed_item(item: Dict[str, Any]) -> bool:
    classification = _safe_str(item.get("classification")).lower().replace(" ", "_").replace("/", "_")
    if classification in (CLASS_CLOSED, "closed", "implemented", "implemented_closed"):
        return True
    if "implemented" in classification and "closed" in classification:
        return True
    for key in ("auditor_status", "owner_status", "status_label", "implementation_due"):
        text = _safe_str(item.get(key)).lower()
        if not text:
            continue
        if "not" in text or "partial" in text:
            continue
        if any(k in text for k in ("implemented", "closed", "completed", "complete")):
            return True
    # Period updates may carry closed classification
    for upd in item.get("period_updates") or []:
        if not isinstance(upd, dict):
            continue
        if _is_closed_item({k: upd.get(k) for k in ("classification", "auditor_status", "owner_status", "status_label")}):
            return True
    return False


def compute_action_taken_score(atr_items: Optional[List[Dict[str, Any]]]) -> Dict[str, Any]:
    """Action taken score 0..action_max from ATR closed/total ratio."""
    amax = action_max()
    items = [i for i in (atr_items or []) if isinstance(i, dict)]
    total = len(items)
    if total <= 0:
        return {
            "action_score": 0.0,
            "closed": 0,
            "open": 0,
            "total": 0,
            "action_max": amax,
            "atr_available": False,
        }
    closed = sum(1 for i in items if _is_closed_item(i))
    open_n = total - closed
    action = round(amax * (closed / total), 1)
    action = max(0.0, min(amax, action))
    return {
        "action_score": action,
        "closed": closed,
        "open": open_n,
        "total": total,
        "action_max": amax,
        "atr_available": True,
    }


def compute_audit_score(
    *,
    observations: Optional[List[Dict[str, Any]]] = None,
    atr_items: Optional[List[Dict[str, Any]]] = None,
    prior_action: Optional[float] = None,
) -> Dict[str, Any]:
    """Full score: process + action → total → tier."""
    proc = compute_process_score(observations or [])
    act = compute_action_taken_score(atr_items)
    process = proc.get("process_score")
    action = act.get("action_score")
    if not act.get("atr_available") and prior_action is not None:
        try:
            action = float(prior_action)
        except (TypeError, ValueError):
            action = action if action is not None else 0.0

    total = None
    if process is not None:
        total = round(min(100.0, float(process) + float(action or 0.0)), 1)
    tier = tier_from_total(total)

    return {
        "process": process,
        "action": action,
        "total": total,
        "tier": tier,
        "breakdown": {
            "process": proc,
            "action": act,
            "process_max": process_max(),
            "action_max": action_max(),
            "tier_cutoffs": tier_cutoffs(),
        },
        "computed_at": _now_iso(),
    }


def _fmt_score(value: Optional[float]) -> str:
    if value is None:
        return ""
    if float(value).is_integer():
        return str(int(value))
    return f"{value:.1f}".rstrip("0").rstrip(".")


def _row_key(particulars: str) -> str:
    p = particulars.lower()
    if "process" in p:
        return "process"
    if "action" in p:
        return "action"
    if "total" in p:
        return "total"
    if "tier" in p:
        return "tier"
    return "other"


def apply_computed_to_key_metrics_fields(
    fields: Dict[str, Any],
    score: Dict[str, Any],
    *,
    period_slot: str = "period_b",
    fill_empty_other_slot: bool = True,
) -> Dict[str, Any]:
    """Write computed process/action/total/tier into key_metrics rows for period_slot."""
    out = dict(fields or {})
    rows = [dict(r) for r in (out.get("rows") or [])]
    slot = period_slot if period_slot in ("period_a", "period_b") else "period_b"
    other = "period_a" if slot == "period_b" else "period_b"

    values = {
        "process": _fmt_score(score.get("process")),
        "action": _fmt_score(score.get("action")),
        "total": _fmt_score(score.get("total")),
        "tier": _safe_str(score.get("tier")),
    }

    # Ensure canonical four rows exist
    needed = [
        ("process", "Process audit score", False),
        ("action", "Action taken score", False),
        ("total", "Total score [out of 100]", True),
        ("tier", "Audit tier rating", True),
    ]
    by_key = {_row_key(_safe_str(r.get("particulars"))): r for r in rows}
    new_rows: List[Dict[str, Any]] = []
    for key, label, emphasis in needed:
        row = by_key.get(key) or {
            "particulars": label,
            "period_a": "",
            "period_b": "",
            "emphasis": emphasis,
        }
        row = dict(row)
        row["particulars"] = row.get("particulars") or label
        if values.get(key) != "":
            row[slot] = values[key]
            if fill_empty_other_slot and not _safe_str(row.get(other)):
                # leave other period untouched if already set; only fill when empty — skip
                pass
        new_rows.append(row)
    # Preserve any extra custom rows
    for r in rows:
        if _row_key(_safe_str(r.get("particulars"))) == "other":
            new_rows.append(dict(r))

    out["rows"] = new_rows
    out["score_source"] = "computed"
    out["score_computed_at"] = score.get("computed_at") or _now_iso()
    out["score_breakdown"] = score.get("breakdown") or {}
    out["score_process"] = score.get("process")
    out["score_action"] = score.get("action")
    out["score_total"] = score.get("total")
    out["score_tier"] = score.get("tier")
    return out


def mark_key_metrics_manual(fields: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(fields or {})
    out["score_source"] = "manual"
    out["score_overridden_at"] = _now_iso()
    return out


def score_source_of(fields: Optional[Dict[str, Any]]) -> str:
    src = _safe_str((fields or {}).get("score_source")).lower()
    if src == "manual":
        return "manual"
    if src == "computed":
        return "computed"
    return "unknown"
