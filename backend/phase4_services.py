"""Phase 4 — Provision recommendation, cash-recovery forecast (rules), recon stubs."""
from __future__ import annotations

import os
import uuid
from datetime import datetime, timezone, date
from typing import Any, Dict, List, Optional, Tuple

from recon_services import seed_recon

FEATURE_FLAG_DEFAULTS = {
    "domain.provisions": True,
    "domain.forecast": True,  # rules v1 + demo backtest
    "domain.recon": True,  # demo synthetic invoices/receipts; set false → 501
    "domain.invoice_extract": True,  # upload → Mistral/fallback extract → HITL
    "agents.provision": True,
    "agents.forecast": True,
    "agents.recon": True,
    "agents.invoice_extract": True,
}

# Midpoint rates from band table in docs/06 Agent 13
BAND_RATES: List[Tuple[str, float, str]] = [
    # (dominant_bucket_key_match, rate, label)
    ("Above 730", 0.875, ">730"),
    ("361-730", 0.625, "361-730"),
    ("181-360", 0.375, "181-360"),
    ("91-180", 0.175, "91-180"),
    ("0-90", 0.025, "0-90"),
]

# Expected recovery fractions of net_os by dominant band (rules forecast v1)
RECOVERY_CURVE = {
    "0-90": 0.85,
    "91-180": 0.55,
    "181-360": 0.35,
    "361-730": 0.18,
    ">730": 0.08,
}

SCENARIO_SCALARS = {
    "best": 1.15,
    "base": 1.0,
    "downside": 0.70,
}


def get_phase4_flags() -> Dict[str, bool]:
    flags = dict(FEATURE_FLAG_DEFAULTS)
    for key in list(flags.keys()):
        env_key = "OTA_FF_" + key.replace(".", "_").upper()
        raw = os.environ.get(env_key)
        if raw is None:
            continue
        flags[key] = str(raw).strip().lower() in ("1", "true", "yes", "on")
    return flags


def feature_enabled(name: str) -> bool:
    return bool(get_phase4_flags().get(name, False))


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8].upper()}"


def _f(x: Any) -> float:
    try:
        return float(x or 0)
    except (TypeError, ValueError):
        return 0.0


def seed_phase4(store: Dict[str, Any]) -> None:
    store.setdefault("provision_recommendations", [])
    store.setdefault("forecasts", [])
    store.setdefault("recovery_actuals", [])
    store.setdefault("invoice_extracts", [])
    store.setdefault("invoice_upload_blobs", {})
    ensure_demo_recovery_actuals(store)
    seed_recon(store)


def ensure_demo_recovery_actuals(store: Dict[str, Any]) -> None:
    """
    Seed 12 months of portfolio recovery actuals for demo/backtest when empty.
    Marked source=demo_synthetic so ERP can replace later without inventing MAPE from nothing.
    """
    if store.get("recovery_actuals"):
        return
    # Portfolio base ~ sum of positive net_os × mid recovery curve approx
    parties = store.get("parties") or []
    base = 0.0
    for p in parties:
        net = max(_f(p.get("net_os")), 0.0)
        if net <= 0:
            continue
        base += net * 0.25
    if base <= 0:
        base = 50_000_000.0
    actuals: List[Dict[str, Any]] = []
    # Ending month aligned to LIVE reporting (2026-02) → go back 12 months
    end = date(2026, 2, 1)
    for i in range(11, -1, -1):
        y = end.year
        m = end.month - i
        while m <= 0:
            m += 12
            y -= 1
        month = f"{y:04d}-{m:02d}"
        # Seasonal wobble + slight trend; actual ~ predicted ± noise band
        season = 1.0 + 0.04 * ((i % 4) - 1.5)
        predicted = round(base * season * (0.97 + 0.005 * (11 - i)), 2)
        # Deterministic "actual" so MAPE is stable across restarts
        bias = 0.92 + (i % 5) * 0.02
        actual = round(predicted * bias, 2)
        actuals.append({
            "month": month,
            "predicted_cash": predicted,
            "actual_cash": actual,
            "source": "demo_synthetic",
        })
    store["recovery_actuals"] = actuals


def dominant_ageing_band(party: Dict[str, Any]) -> Tuple[str, float]:
    """Return (band_label, rate) using largest ageing bucket."""
    buckets = [
        ("0-90", _f(party.get("b_0_30")) + _f(party.get("b_31_60")) + _f(party.get("b_61_90")), 0.025),
        ("91-180", _f(party.get("b_91_180")), 0.175),
        ("181-360", _f(party.get("b_181_360")), 0.375),
        ("361-730", _f(party.get("b_361_730")), 0.625),
        (">730", _f(party.get("b_above_730")), 0.875),
    ]
    # Prefer older band if material litigation/dispute keywords
    rem = f"{party.get('ia_remark') or ''} {party.get('reason') or ''}".lower()
    if any(k in rem for k in ("litigation", "suit", "court", "legal notice")):
        return ">730 / litigation", 0.90
    if any(k in rem for k in ("dispute", "disputed", "contested")):
        # bump one notch toward higher cover
        label, amt, rate = max(buckets, key=lambda x: x[1])
        bumped = min(rate + 0.10, 1.0)
        return f"{label} (+dispute)", bumped
    label, amt, rate = max(buckets, key=lambda x: x[1])
    if amt <= 0 and _f(party.get("net_os")) <= 0:
        return "0-90", 0.0
    return label, rate


def recommend_provision_for_party(party: Dict[str, Any]) -> Dict[str, Any]:
    """Deterministic provision recommendation; never mutates party.provision."""
    net_os = max(_f(party.get("net_os")), 0.0)
    actual = max(_f(party.get("provision")), 0.0)
    band, rate = dominant_ageing_band(party)
    # Deposit eligibility haircut on recommended rate (not negative)
    sd = max(_f(party.get("security_deposit")), 0.0)
    deposit_adj = 0.0
    if net_os > 0 and sd > 0:
        # Up to 10pp reduction when SD covers part of net
        coverage = min(sd / net_os, 1.0)
        deposit_adj = round(min(0.10, coverage * 0.10), 4)
    adj_rate = max(0.0, min(rate - deposit_adj, 1.0))
    recommended = round(adj_rate * net_os, 2)
    gap = round(recommended - actual, 2)
    rationale = (
        f"Dominant band {band} → policy rate {rate:.0%}"
        + (f" − deposit adj {deposit_adj:.0%}" if deposit_adj else "")
        + f" ⇒ recommended {adj_rate:.0%} × net_os {net_os:,.0f}"
    )
    return {
        "party_id": party.get("id"),
        "party": party.get("party"),
        "entity": party.get("entity"),
        "band": band,
        "recommended_pct": round(adj_rate, 4),
        "recommended_amt": recommended,
        "actual_provision": actual,
        "gap": gap,
        "net_os": net_os,
        "security_deposit": sd,
        "rationale": rationale,
    }


def generate_recommendations(
    store: Dict[str, Any],
    party_id: Optional[str] = None,
    limit: int = 50,
    min_gap: float = 1.0,
    created_by: str = "system",
) -> List[Dict[str, Any]]:
    """Create/replace proposed recommendations (idempotent per party while proposed)."""
    seed_phase4(store)
    parties = store.get("parties") or []
    if party_id:
        parties = [p for p in parties if p.get("id") == party_id]
    else:
        parties = sorted(parties, key=lambda p: -max(_f(p.get("net_os")), 0))[: limit * 3]

    created: List[Dict[str, Any]] = []
    for p in parties:
        calc = recommend_provision_for_party(p)
        if abs(calc["gap"]) < min_gap and not party_id:
            continue
        # Drop prior proposed for same party
        store["provision_recommendations"] = [
            r for r in store["provision_recommendations"]
            if not (r.get("party_id") == p.get("id") and r.get("status") == "proposed")
        ]
        rec = {
            "id": _new_id("PRV"),
            **calc,
            "status": "proposed",
            "created_at": _now(),
            "created_by": created_by or "system",
            "approved_by": None,
            "approved_at": None,
            "applied": False,  # never auto-applies to party.provision
            "apply_note": "HITL Finance approval only — does not mutate ledger/party.provision in OneTouch",
        }
        store["provision_recommendations"].insert(0, rec)
        created.append(rec)
        if len(created) >= limit:
            break
    store["provision_recommendations"] = store["provision_recommendations"][:400]
    return created


PROVISION_APPROVER_ROLES = {
    "Finance Controller", "CFO", "Admin", "Group IA Head",
}


def can_approve_provision(user: Dict[str, Any], rec: Dict[str, Any]) -> Tuple[bool, str]:
    role = user.get("role") or ""
    email = user.get("email") or ""
    if role not in PROVISION_APPROVER_ROLES and user.get("department") != "Finance":
        return False, "Finance Controller / CFO required to approve provision recommendation"
    if email and rec.get("created_by") == email and role not in ("CFO", "Admin"):
        return False, "Maker cannot approve own provision recommendation (SoD)"
    return True, ""


def approve_provision(rec: Dict[str, Any], user: Dict[str, Any]) -> Dict[str, Any]:
    ok, reason = can_approve_provision(user, rec)
    if not ok:
        raise ValueError(reason)
    if rec.get("status") == "approved":
        raise ValueError("Already approved")
    rec["status"] = "approved"
    rec["approved_by"] = user.get("email")
    rec["approved_at"] = _now()
    rec["applied"] = False  # still never mutates party.provision
    rec["apply_note"] = (
        "Approved HITL — record change in ERP/ledger outside OneTouch "
        "(party.provision not auto-updated)"
    )
    return rec


def run_forecast_rules(store: Dict[str, Any], as_of: Optional[str] = None) -> Dict[str, Any]:
    """
    Rules-based cash recovery forecast (best / base / downside).
    No ML / no backtest — uses ageing recovery curve × net_os.
    """
    seed_phase4(store)
    as_of = as_of or date.today().isoformat()
    components: List[Dict[str, Any]] = []
    base_total = 0.0
    for p in store.get("parties") or []:
        net = max(_f(p.get("net_os")), 0.0)
        if net <= 0:
            continue
        band, _ = dominant_ageing_band(p)
        # Map band label to curve key
        curve_key = "0-90"
        for k in ("0-90", "91-180", "181-360", "361-730", ">730"):
            if k in band:
                curve_key = k
                break
        if "litigation" in band.lower():
            curve_key = ">730"
        rate = RECOVERY_CURVE.get(curve_key, 0.25)
        expected = round(net * rate, 2)
        if expected <= 0:
            continue
        base_total += expected
        components.append({
            "party_id": p.get("id"),
            "party": p.get("party"),
            "entity": p.get("entity"),
            "band": band,
            "curve_key": curve_key,
            "net_os": net,
            "recovery_rate": rate,
            "base_expected": expected,
        })
    components.sort(key=lambda c: -c["base_expected"])
    scenarios = []
    for name, scalar in SCENARIO_SCALARS.items():
        scenarios.append({
            "name": name,
            "scalar": scalar,
            "expected_cash": round(base_total * scalar, 2),
        })
    forecast = {
        "id": _new_id("FCT"),
        "as_of": as_of,
        "method": "ageing_recovery_curve_v1",
        "backtest": None,
        "backtest_note": "Backtest available via GET /forecasts/backtest when ≥12 months actuals exist",
        "scenarios": scenarios,
        "components_total": round(base_total, 2),
        "component_count": len(components),
        "top_components": components[:40],
        "created_at": _now(),
    }
    store["forecasts"].insert(0, forecast)
    store["forecasts"] = store["forecasts"][:20]
    return forecast


def run_forecast_backtest(store: Dict[str, Any]) -> Dict[str, Any]:
    """
    Compute MAE / MAPE / bias on recovery_actuals (month-level predicted vs actual).
    Never invents rows — requires ≥12 months already present (demo seed or ERP).
    """
    seed_phase4(store)
    actuals = list(store.get("recovery_actuals") or [])
    latest = (store.get("forecasts") or [None])[0]
    if len(actuals) < 12:
        return {
            "status": "skipped",
            "months_available": len(actuals),
            "months_required": 12,
            "latest_forecast_id": (latest or {}).get("id"),
            "message": (
                "Backtest skipped — capture ≥12 months of party/month recovery actuals "
                "in STORE.recovery_actuals (or ERP feed) before enabling."
            ),
            "metrics": None,
            "series": [],
        }

    abs_errs: List[float] = []
    pct_errs: List[float] = []
    bias_sum = 0.0
    series: List[Dict[str, Any]] = []
    for row in sorted(actuals, key=lambda r: r.get("month") or ""):
        pred = _f(row.get("predicted_cash"))
        act = _f(row.get("actual_cash"))
        err = act - pred
        abs_errs.append(abs(err))
        bias_sum += err
        mape_i = abs(err) / act if act > 0 else (0.0 if abs(err) < 1e-9 else 1.0)
        pct_errs.append(mape_i)
        series.append({
            "month": row.get("month"),
            "predicted_cash": pred,
            "actual_cash": act,
            "error": round(err, 2),
            "ape": round(mape_i, 4),
            "source": row.get("source"),
        })

    n = len(abs_errs)
    mae = round(sum(abs_errs) / n, 2)
    mape = round(sum(pct_errs) / n, 4)
    bias = round(bias_sum / n, 2)
    sources = {r.get("source") for r in actuals if r.get("source")}
    return {
        "status": "ok",
        "months_available": n,
        "months_required": 12,
        "latest_forecast_id": (latest or {}).get("id"),
        "message": (
            f"Backtest over {n} months"
            + (" (demo synthetic actuals — replace with ERP feed for production MAPE)"
               if "demo_synthetic" in sources else "")
        ),
        "metrics": {
            "mae": mae,
            "mape": mape,
            "mape_pct": round(mape * 100, 2),
            "bias": bias,
            "n": n,
            "demo_synthetic": "demo_synthetic" in sources,
        },
        "series": series,
    }


def forecast_backtest_status(store: Dict[str, Any]) -> Dict[str, Any]:
    """Run backtest when ≥12 months exist; otherwise return skipped (never invents MAPE)."""
    return run_forecast_backtest(store)


def phase4_snapshot(store: Dict[str, Any]) -> Dict[str, Any]:
    seed_phase4(store)
    return {
        "_id": "phase4_singleton",
        "updated_at": _now(),
        "provision_recommendations": list(store.get("provision_recommendations") or []),
        "forecasts": list(store.get("forecasts") or []),
        "recovery_actuals": list(store.get("recovery_actuals") or []),
        "recon_invoices": list(store.get("recon_invoices") or []),
        "recon_receipts": list(store.get("recon_receipts") or []),
        "recon_matches": list(store.get("recon_matches") or []),
        "invoice_extracts": list(store.get("invoice_extracts") or []),
        # blobs stay in-memory only (not persisted to Mongo)
    }


def apply_phase4_snapshot(store: Dict[str, Any], snap: Dict[str, Any]) -> None:
    seed_phase4(store)
    if not snap:
        ensure_demo_recovery_actuals(store)
        seed_recon(store)
        return
    for key in (
        "provision_recommendations", "forecasts", "recovery_actuals",
        "recon_invoices", "recon_receipts", "recon_matches",
        "invoice_extracts",
    ):
        if key in snap and snap.get(key) is not None:
            store[key] = list(snap.get(key) or [])
    store.setdefault("invoice_upload_blobs", {})
    ensure_demo_recovery_actuals(store)
    seed_recon(store)


def golden_provision_checks() -> Dict[str, Any]:
    """Reproducible fixtures for band engine."""
    fixtures = [
        {
            "id": "G1", "party": "Young", "net_os": 100_000, "provision": 0,
            "b_0_30": 100_000, "b_31_60": 0, "b_61_90": 0,
            "b_91_180": 0, "b_181_360": 0, "b_361_730": 0, "b_above_730": 0,
            "security_deposit": 0, "ia_remark": "", "reason": "",
            "expect_pct_max": 0.06,
        },
        {
            "id": "G2", "party": "Old", "net_os": 100_000, "provision": 10_000,
            "b_0_30": 0, "b_31_60": 0, "b_61_90": 0,
            "b_91_180": 0, "b_181_360": 0, "b_361_730": 0, "b_above_730": 100_000,
            "security_deposit": 0, "ia_remark": "", "reason": "",
            "expect_pct_min": 0.75,
        },
        {
            "id": "G3", "party": "Lit", "net_os": 100_000, "provision": 0,
            "b_0_30": 100_000, "b_31_60": 0, "b_61_90": 0,
            "b_91_180": 0, "b_181_360": 0, "b_361_730": 0, "b_above_730": 0,
            "security_deposit": 0, "ia_remark": "Under litigation", "reason": "",
            "expect_pct_min": 0.85,
        },
    ]
    failed = []
    results = []
    for fx in fixtures:
        r = recommend_provision_for_party(fx)
        results.append(r)
        if "expect_pct_max" in fx and r["recommended_pct"] > fx["expect_pct_max"] + 1e-6:
            failed.append(f"{fx['id']} pct too high {r['recommended_pct']}")
        if "expect_pct_min" in fx and r["recommended_pct"] < fx["expect_pct_min"] - 1e-6:
            failed.append(f"{fx['id']} pct too low {r['recommended_pct']}")
        if abs((r["recommended_amt"] - r["actual_provision"]) - r["gap"]) > 0.02:
            failed.append(f"{fx['id']} gap inconsistent")
    return {"ok": not failed, "failed": failed, "results": results}
