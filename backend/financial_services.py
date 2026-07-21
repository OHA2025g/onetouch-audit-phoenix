"""Deterministic financial calculations and scoring — never use LLM for money math."""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from money import as_float, money, q2

BUCKETS = [
    "b_0_30", "b_31_60", "b_61_90", "b_91_180",
    "b_181_360", "b_361_730", "b_above_730",
]

BAND_WEIGHT = {
    "Low": 1, "Medium": 2, "High": 3, "Very High": 4, "Critical": 5,
}

REASON_KEYWORDS: List[Tuple[str, List[str]]] = [
    ("litigation", ["litigation", "suit", "court", "legal notice", "arbitration"]),
    ("dispute", ["dispute", "disputed", "contested", "claim"]),
    ("fnf", ["f&f", "full and final", "full & final"]),
    ("exit", ["exit", "exited", "terminated", "vacation", "handover"]),
    ("waiver", ["waiver", "waive", "write-off", "write off", "writeoff"]),
    ("reconciliation", ["reconcil", "mismatch", "unallocated", "unapplied"]),
    ("security_deposit", ["security deposit", " sd ", "sd adjustment", "deposit refund"]),
    ("gst_tax", [" gst", "gst ", "tds", "withholding", "tax credit"]),
    ("cam_charges", [" cam", "cam ", "common area", "maintenance charge"]),
    ("force_majeure", ["covid", "force majeure", "lockdown", "pandemic"]),
    ("leasing", ["lease", "licence", "license", "rent free", "fit-out", "fit out"]),
    ("accounting_adjustment", ["provision", "adjustment", "credit note", "debit note"]),
    ("collection", ["follow-up", "follow up", "collection", "ptp", "promise", "payment pending", "dunning"]),
]

REASON_RULE_PACK_VERSION = "1.1.0"


def _f(x: Any) -> float:
    """Legacy float bridge — uses Decimal under the hood (invalid → 0 for aggregation)."""
    return as_float(money(x))


def calc_party_exposure(party: Dict[str, Any]) -> Dict[str, Any]:
    buckets = {k: _f(party.get(k)) for k in BUCKETS}
    bucket_sum = sum(buckets.values())
    total = money(party.get("total"))
    prepayment = money(party.get("prepayment"))
    sd = money(party.get("security_deposit"))
    net_os = money(party.get("net_os"))
    provision = money(party.get("provision"))
    nap = money(party.get("net_after_provision"))
    calc_net = total - prepayment - sd
    calc_nap = net_os - provision
    exposure_360 = money(buckets["b_361_730"]) + money(buckets["b_above_730"])
    return {
        "party_id": party.get("id"),
        "party": party.get("party"),
        "entity": party.get("entity"),
        "buckets": buckets,
        "bucket_sum": float(q2(bucket_sum)),
        "gross": float(q2(total)),
        "prepayment": float(q2(prepayment)),
        "security_deposit": float(q2(sd)),
        "net_os": float(q2(net_os)),
        "calc_net_os": float(q2(calc_net)),
        "provision": float(q2(provision)),
        "net_after_provision": float(q2(nap)),
        "calc_net_after_provision": float(q2(calc_nap)),
        "exposure_360": float(q2(exposure_360)),
        "provision_coverage": float(q2((provision / net_os) if net_os else 0)),
        "deposit_coverage": float(q2((sd / total) if total else 0)),
    }


def calc_entity_exposure(parties: List[Dict[str, Any]], entity: str) -> Dict[str, Any]:
    subset = [p for p in parties if str(p.get("entity")) == str(entity)]
    gross = sum(_f(p.get("total")) for p in subset)
    net = sum(_f(p.get("net_os")) for p in subset)
    nap = sum(_f(p.get("net_after_provision")) for p in subset)
    exp360 = sum(_f(p.get("b_361_730")) + _f(p.get("b_above_730")) for p in subset)
    return {
        "entity": entity,
        "party_count": len(subset),
        "gross": round(gross, 2),
        "net_os": round(net, 2),
        "net_after_provision": round(nap, 2),
        "exposure_360": round(exp360, 2),
    }


def ageing_weight(party: Dict[str, Any]) -> float:
    """Higher weight for older buckets."""
    weights = [0.5, 1, 1.5, 2.5, 4, 7, 10]
    return sum(_f(party.get(b)) * w for b, w in zip(BUCKETS, weights))


def priority_score(party: Dict[str, Any], task: Optional[Dict[str, Any]] = None,
                   broken_promises: int = 0,
                   weights: Optional[Dict[str, float]] = None) -> Dict[str, Any]:
    w = {
        "exposure": 0.35,
        "ageing": 0.20,
        "risk": 0.15,
        "sla": 0.20,
        "broken_promise": 0.05,
        "litigation": 0.10,
        "provision_cover": -0.08,
        "deposit_cover": -0.05,
    }
    if weights:
        w.update(weights)

    nap = _f(party.get("net_after_provision"))
    # normalise roughly vs 1 Cr
    exp_n = min(nap / 10_000_000, 5.0)
    age_n = min(ageing_weight(party) / 50_000_000, 5.0)
    risk_n = BAND_WEIGHT.get(party.get("risk_band") or "Low", 1)
    sla_pct = _f((task or {}).get("sla_consumed_pct"))
    sla_n = min(sla_pct / 100.0, 2.0)
    rem = ((party.get("ia_remark") or "") + " " + (party.get("reason") or "")).lower()
    lit_n = 1.0 if any(k in rem for k in ("litigation", "dispute")) else 0.0
    prov_c = (_f(party.get("provision")) / nap) if nap else 0
    dep_c = (_f(party.get("security_deposit")) / _f(party.get("total"))) if _f(party.get("total")) else 0

    score = (
        w["exposure"] * exp_n * 20
        + w["ageing"] * age_n * 20
        + w["risk"] * risk_n * 10
        + w["sla"] * sla_n * 20
        + w["broken_promise"] * broken_promises * 15
        + w["litigation"] * lit_n * 25
        + w["provision_cover"] * min(prov_c, 1.5) * 20
        + w["deposit_cover"] * min(dep_c, 1.5) * 20
    )
    return {
        "score": round(max(score, 0), 2),
        "components": {
            "exposure_norm": round(exp_n, 3),
            "ageing_norm": round(age_n, 3),
            "risk": risk_n,
            "sla_norm": round(sla_n, 3),
            "broken_promises": broken_promises,
            "litigation_flag": lit_n,
            "provision_coverage": round(prov_c, 3),
            "deposit_coverage": round(dep_c, 3),
        },
    }


def build_collection_queue(
    parties: List[Dict[str, Any]],
    tasks: List[Dict[str, Any]],
    top_n: int = 15,
    horizon: str = "daily",
    store: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    by_party_task: Dict[str, Dict[str, Any]] = {}
    for t in tasks:
        if t.get("status") == "Closed":
            continue
        # map via party name+entity rough match using financial snapshot party field
        key = t.get("party_id") or f"{t.get('entity')}|{t.get('party')}"
        cur = by_party_task.get(key)
        if not cur or _f(t.get("sla_consumed_pct")) > _f(cur.get("sla_consumed_pct")):
            by_party_task[key] = t

    party_by_name = {(p.get("entity"), p.get("party")): p for p in parties}
    broken_fn = None
    if store is not None:
        try:
            from phase2_services import broken_promise_count
            broken_fn = broken_promise_count
        except Exception:
            broken_fn = None

    items = []
    open_tasks = [t for t in tasks if t.get("status") != "Closed"]
    for t in open_tasks:
        p = next(
            (x for x in parties if x.get("id") == t.get("party_id")),
            None,
        )
        if not p:
            p = party_by_name.get((t.get("entity"), t.get("party")))
        if not p:
            # attach minimal from task financial
            fin = t.get("financial") or {}
            p = {
                "id": t.get("party_id") or t["id"],
                "party": t.get("party"),
                "entity": t.get("entity"),
                "net_after_provision": fin.get("net_after_provision") or 0,
                "total": fin.get("total") or 0,
                "provision": fin.get("provision") or 0,
                "security_deposit": fin.get("security_deposit") or 0,
                "risk_band": t.get("risk_level") or "High",
                "b_0_30": 0, "b_31_60": 0, "b_61_90": 0, "b_91_180": 0,
                "b_181_360": 0, "b_361_730": 0, "b_above_730": 0,
                "ia_remark": "", "reason": "",
            }
        broken = 0
        if broken_fn and store is not None:
            broken = broken_fn(store, party_id=p.get("id"), party_name=p.get("party") or t.get("party"))
        scored = priority_score(p, t, broken_promises=broken)
        items.append({
            "rank": 0,
            "score": scored["score"],
            "components": scored["components"],
            "party_id": p.get("id"),
            "party": p.get("party"),
            "entity": p.get("entity"),
            "task_id": t["id"],
            "sla_consumed_pct": t.get("sla_consumed_pct"),
            "escalation_level": t.get("escalation_level"),
            "department": t.get("department"),
            "net_after_provision": _f(p.get("net_after_provision")),
            "risk_band": p.get("risk_band"),
            "broken_promises": broken,
            "href": f"/tasks/{t['id']}",
        })

    items.sort(key=lambda x: (-x["score"], -x["net_after_provision"]))
    items = items[: max(1, top_n)]
    for i, it in enumerate(items, 1):
        it["rank"] = i
    return {
        "horizon": horizon,
        "top_n": top_n,
        "count": len(items),
        "items": items,
    }


def classify_reason(text: str, ia_remark: str = "") -> Dict[str, Any]:
    blob = f"{text or ''} {ia_remark or ''}".strip().lower()
    base_meta = {
        "method": "keyword_rules",
        "rule_pack_version": REASON_RULE_PACK_VERSION,
        "prompt_id": "rules.reason_classify",
    }
    if not blob:
        return {
            "code": "unknown",
            "proposed_reason": "Missing management reason — needs review",
            "confidence": 0.2,
            "status": "needs_review",
            "matched_keywords": [],
            **base_meta,
        }
    generic = any(g in blob for g in ("under follow-up", "follow up", "follow-up", "wip", "in process"))
    hits = []
    for code, kws in REASON_KEYWORDS:
        matched = [k for k in kws if k in blob]
        if matched:
            hits.append((code, matched))
    if not hits:
        if generic:
            return {
                "code": "collection",
                "proposed_reason": "Generic follow-up language — replace with specific outstanding reason",
                "confidence": 0.35,
                "status": "needs_review",
                "matched_keywords": ["follow-up"],
                **base_meta,
            }
        return {
            "code": "unknown",
            "proposed_reason": (text or ia_remark or "")[:180],
            "confidence": 0.4,
            "status": "needs_review",
            "matched_keywords": [],
            **base_meta,
        }
    # strongest by first keyword list order priority (litigation first)
    code, matched = hits[0]
    conf = 0.92 if len(matched) > 1 else 0.78
    if generic:
        conf = min(conf, 0.55)
    status = "proposed" if conf >= 0.7 else "needs_review"
    return {
        "code": code,
        "proposed_reason": f"Classified as {code} based on remarks ({', '.join(matched)})",
        "confidence": conf,
        "status": status,
        "matched_keywords": matched,
        **base_meta,
    }


def recommend_provision_pct(party: Dict[str, Any]) -> Dict[str, Any]:
    """Phase-1 band table (deterministic). Full agent in Phase 4 can wrap this."""
    b730 = _f(party.get("b_above_730"))
    b361 = _f(party.get("b_361_730"))
    b181 = _f(party.get("b_181_360"))
    b91 = _f(party.get("b_91_180"))
    rem = ((party.get("ia_remark") or "") + " " + (party.get("reason") or "")).lower()
    if "litigation" in rem or "dispute" in rem:
        rate = 0.90
        band = "litigation/dispute"
    elif b730 > 0 and b730 >= b361:
        rate = 0.85
        band = ">730"
    elif b361 > 0:
        rate = 0.65
        band = "361-730"
    elif b181 > 0:
        rate = 0.40
        band = "181-360"
    elif b91 > 0:
        rate = 0.20
        band = "91-180"
    else:
        rate = 0.05
        band = "0-90"
    net = _f(party.get("net_os"))
    recommended = round(rate * net, 2)
    actual = _f(party.get("provision"))
    return {
        "band": band,
        "recommended_pct": rate,
        "recommended_amt": recommended,
        "actual_provision": actual,
        "gap": round(recommended - actual, 2),
    }
