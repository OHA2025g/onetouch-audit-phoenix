"""Phase 3 — Dispute/Waiver, Exit/F&F, Litigation cases, Security Deposit review."""
from __future__ import annotations

import os
import uuid
from datetime import datetime, timezone, timedelta, date
from typing import Any, Dict, List, Optional, Tuple

FEATURE_FLAG_DEFAULTS = {
    "domain.disputes": True,
    "domain.exits": True,
    "domain.litigation": True,
    "domain.sd_adjust": True,
    "agents.dispute_waiver": True,
    "agents.exit_fnf": True,
    "agents.litigation_mgmt": True,
    "agents.lease_sd": True,
}


def get_phase3_flags() -> Dict[str, bool]:
    flags = dict(FEATURE_FLAG_DEFAULTS)
    for key in list(flags.keys()):
        env_key = "OTA_FF_" + key.replace(".", "_").upper()
        raw = os.environ.get(env_key)
        if raw is None:
            continue
        flags[key] = str(raw).strip().lower() in ("1", "true", "yes", "on")
    return flags


def feature_enabled(name: str) -> bool:
    return bool(get_phase3_flags().get(name, False))


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _today() -> date:
    return datetime.now(timezone.utc).date()


def _new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8].upper()}"


def _f(x: Any) -> float:
    try:
        return float(x or 0)
    except (TypeError, ValueError):
        return 0.0


def _parse_date(s: Any) -> Optional[date]:
    if not s:
        return None
    try:
        return datetime.fromisoformat(str(s).replace("Z", "+00:00")).date()
    except Exception:
        try:
            return datetime.strptime(str(s)[:10], "%Y-%m-%d").date()
        except Exception:
            return None


def seed_phase3(store: Dict[str, Any]) -> None:
    store.setdefault("dispute_cases", [])
    store.setdefault("waiver_requests", [])
    store.setdefault("exit_cases", [])
    store.setdefault("litigation_cases", [])
    store.setdefault("sd_adjustments", [])
    # Repair legacy promotes that used signed net_os (credit balances → negative disputed)
    for d in store["dispute_cases"]:
        if _f(d.get("disputed_amt")) < 0:
            d["disputed_amt"] = abs(_f(d.get("disputed_amt")))
        if _f(d.get("undisputed_amt")) < 0:
            d["undisputed_amt"] = abs(_f(d.get("undisputed_amt")))


def exposure_snapshot(party: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "party_id": party.get("id"),
        "party": party.get("party"),
        "entity": party.get("entity"),
        "total": _f(party.get("total")),
        "prepayment": _f(party.get("prepayment")),
        "security_deposit": _f(party.get("security_deposit")),
        "net_os": _f(party.get("net_os")),
        "provision": _f(party.get("provision")),
        "net_after_provision": _f(party.get("net_after_provision")),
        "snapshot_at": _now(),
    }


def _remark(p: Dict[str, Any]) -> str:
    return f"{p.get('ia_remark') or ''} {p.get('reason') or ''}".lower()


def promote_disputes_from_keywords(store: Dict[str, Any], limit: int = 40) -> List[Dict[str, Any]]:
    """Promote keyword dispute/waiver parties into draft dispute_cases (idempotent by party)."""
    seed_phase3(store)
    existing = {d.get("party_id") for d in store["dispute_cases"]}
    created = []
    parties = sorted(store.get("parties") or [], key=lambda p: -_f(p.get("net_after_provision")))
    for p in parties:
        rem = _remark(p)
        if not any(k in rem for k in ("dispute", "waiver", "contested", "disputed")):
            continue
        if p.get("id") in existing:
            continue
        # Use positive exposure bases only (credit/net-cr parties get zero disputed draft)
        net = max(_f(p.get("net_os")), 0.0)
        nap = max(_f(p.get("net_after_provision")), 0.0)
        base = net or nap or max(_f(p.get("total")), 0.0)
        disputed = round(base * 0.6, 2) if base else 0.0
        undisputed = round(max(base - disputed, 0), 2)
        category = "waiver" if "waiver" in rem else "commercial_dispute"
        # Link evidence + task FKs (G8-02)
        evidence_ids = []
        task_ids = []
        for t in store.get("tasks") or []:
            if t.get("party_id") == p.get("id") or t.get("party") == p.get("party"):
                task_ids.append(t.get("id"))
                ev = t.get("evidence_uploaded")
                if isinstance(ev, list):
                    evidence_ids.extend(e.get("id") for e in ev if isinstance(e, dict) and e.get("id"))
                elif ev:
                    pass
        case_id = _new_id("DSP")
        rec = {
            "id": case_id,
            "party_id": p.get("id"),
            "party": p.get("party"),
            "entity": p.get("entity"),
            "disputed_amt": disputed,
            "undisputed_amt": undisputed,
            "category": category,
            "status": "draft",
            "sla_due": (_today() + timedelta(days=15)).isoformat(),
            "evidence_ids": list(set(evidence_ids))[:10],
            "task_ids": [tid for tid in task_ids if tid][:20],
            "approvals": [],
            "_version": 1,
            "source": "keyword_promote",
            "note": (p.get("ia_remark") or p.get("reason") or "")[:240],
            "created_at": _now(),
            "created_by": "system",
        }
        store["dispute_cases"].insert(0, rec)
        for t in store.get("tasks") or []:
            if t.get("id") in rec["task_ids"]:
                t["dispute_case_id"] = case_id
        existing.add(p.get("id"))
        created.append(rec)
        if len(created) >= limit:
            break
    store["dispute_cases"] = store["dispute_cases"][:300]
    return created


def promote_exits_from_keywords(store: Dict[str, Any], limit: int = 40) -> List[Dict[str, Any]]:
    seed_phase3(store)
    existing = {e.get("party_id") for e in store["exit_cases"]}
    created = []
    parties = sorted(store.get("parties") or [], key=lambda p: -_f(p.get("net_after_provision")))
    for p in parties:
        rem = _remark(p)
        if not any(k in rem for k in ("f&f", "full and final", "exit", "exited", "terminated")):
            continue
        if p.get("id") in existing:
            continue
        snap = exposure_snapshot(p)
        exit_date = _today().isoformat() if any(k in rem for k in ("exited", "terminated")) else None
        task_ids = [
            t.get("id") for t in (store.get("tasks") or [])
            if (t.get("party_id") == p.get("id") or t.get("party") == p.get("party")) and t.get("id")
        ][:20]
        case_id = _new_id("EXT")
        rec = {
            "id": case_id,
            "party_id": p.get("id"),
            "party": p.get("party"),
            "entity": p.get("entity"),
            "exit_date": exit_date,
            "dues_snapshot": snap,
            "damages": 0.0,
            "deposit_adjustment": 0.0,
            "checklist": {
                "deposit_adjust": False,
                "damages_assessed": False,
                "approvals_complete": False,
                "no_dues_certificate": False,
            },
            "approvals": [],
            "task_ids": task_ids,
            "_version": 1,
            "status": "open",
            "source": "keyword_promote",
            "note": (p.get("ia_remark") or "")[:240],
            "created_at": _now(),
            "created_by": "system",
            "closed_at": None,
        }
        store["exit_cases"].insert(0, rec)
        for t in store.get("tasks") or []:
            if t.get("id") in task_ids:
                t["exit_case_id"] = case_id
        existing.add(p.get("id"))
        created.append(rec)
        if len(created) >= limit:
            break
    store["exit_cases"] = store["exit_cases"][:300]
    return created


def promote_litigation_from_keywords(store: Dict[str, Any], limit: int = 40) -> List[Dict[str, Any]]:
    seed_phase3(store)
    existing = {c.get("party_id") for c in store["litigation_cases"]}
    created = []
    parties = sorted(store.get("parties") or [], key=lambda p: -_f(p.get("net_after_provision")))
    for p in parties:
        rem = _remark(p)
        if not any(k in rem for k in ("litigation", "suit", "court", "legal notice")):
            continue
        if p.get("id") in existing:
            continue
        hearing = _today() + timedelta(days=5 if "notice" in rem else 21)
        task_ids = [
            t.get("id") for t in (store.get("tasks") or [])
            if (t.get("party_id") == p.get("id") or t.get("party") == p.get("party")) and t.get("id")
        ][:20]
        case_id = _new_id("LIT")
        rec = {
            "id": case_id,
            "party_id": p.get("id"),
            "party": p.get("party"),
            "entity": p.get("entity"),
            "case_no": f"DRAFT-{p.get('id', '')[-4:]}",
            "court": "TBD",
            "counsel": "",
            "notice_date": None,
            "next_hearing": hearing.isoformat(),
            "status": "draft",
            "chronology": [{
                "at": _now(),
                "event": "case_opened",
                "note": "Promoted from IA remark keyword match",
            }],
            "documents": [],
            "approvals": [],
            "task_ids": task_ids,
            "_version": 1,
            "exposure_snapshot": exposure_snapshot(p),
            "source": "keyword_promote",
            "created_at": _now(),
            "created_by": "system",
        }
        store["litigation_cases"].insert(0, rec)
        for t in store.get("tasks") or []:
            if t.get("id") in task_ids:
                t["litigation_case_id"] = case_id
        existing.add(p.get("id"))
        created.append(rec)
        if len(created) >= limit:
            break
    store["litigation_cases"] = store["litigation_cases"][:300]
    return created


def validate_dispute_amounts(disputed: float, undisputed: float, net_os: float, tol: float = 1.0) -> Optional[str]:
    if disputed < 0 or undisputed < 0:
        return "Amounts must be ≥ 0"
    if disputed + undisputed > net_os + tol:
        return f"disputed+undisputed ({disputed + undisputed}) exceeds net_os ({net_os})"
    return None


def waiver_scenario(disputed_amt: float, requested_pct: float = 0.5) -> Dict[str, Any]:
    requested_pct = max(0.0, min(float(requested_pct), 1.0))
    requested = round(_f(disputed_amt) * requested_pct, 2)
    return {
        "requested_pct": requested_pct,
        "requested_amt": requested,
        "retain_amt": round(_f(disputed_amt) - requested, 2),
    }


WAIVER_APPROVER_ROLES = {
    "Leasing Manager", "Finance Controller", "Legal Manager",
    "CFO", "Admin", "Department Head", "Group IA Head",
}
WAIVER_REQUIRED_DISTINCT_ROLES = 2  # leasing + finance (legal optional)


def can_approve_waiver(user: Dict[str, Any], waiver: Dict[str, Any]) -> Tuple[bool, str]:
    role = user.get("role") or ""
    email = user.get("email") or ""
    if role not in WAIVER_APPROVER_ROLES and user.get("department") not in ("Leasing", "Finance", "Legal"):
        return False, "Role not permitted to approve waivers"
    # maker cannot self-approve if they created it
    if email and waiver.get("created_by") == email and role not in ("CFO", "Admin"):
        return False, "Maker cannot approve own waiver (SoD)"
    prior = waiver.get("approvals") or []
    if any(a.get("user") == email for a in prior):
        return False, "Already approved by this user"
    return True, ""


def apply_waiver_approval(waiver: Dict[str, Any], user: Dict[str, Any]) -> Dict[str, Any]:
    ok, reason = can_approve_waiver(user, waiver)
    if not ok:
        raise ValueError(reason)
    role = user.get("role") or "Approver"
    waiver.setdefault("approvals", []).append({
        "role": role,
        "user": user.get("email"),
        "at": _now(),
        "decision": "approved",
    })
    roles = {a.get("role") for a in waiver["approvals"]}
    # Need at least 2 distinct role families: Leasing-ish and Finance-ish
    leasing_ok = any(r in roles for r in ("Leasing Manager", "Department Head", "Admin", "CFO"))
    finance_ok = any(r in roles for r in ("Finance Controller", "CFO", "Admin", "Group IA Head"))
    # Also accept Team Lead/Legal as second role when one of leasing/finance present
    if len(waiver["approvals"]) >= WAIVER_REQUIRED_DISTINCT_ROLES and (leasing_ok or finance_ok):
        # Strict: distinct roles ≥ 2
        distinct = len({a.get("role") for a in waiver["approvals"]})
        if distinct >= 2 and (leasing_ok and finance_ok or (distinct >= 2 and "CFO" in roles) or ("Admin" in roles and distinct >= 2)):
            waiver["status"] = "approved"
            waiver["approved_at"] = _now()
        elif distinct >= 2:
            # Leasing + Legal or Finance + Legal enough for MVP with warning
            waiver["status"] = "pending_second_approval" if distinct < 2 else "approved"
            if distinct >= 2:
                waiver["status"] = "approved"
                waiver["approved_at"] = _now()
    else:
        waiver["status"] = "pending_second_approval"
    return waiver


def exit_checklist_complete(case: Dict[str, Any]) -> bool:
    cl = case.get("checklist") or {}
    return all(bool(cl.get(k)) for k in ("deposit_adjust", "damages_assessed", "approvals_complete", "no_dues_certificate"))


def hearings_within_days(store: Dict[str, Any], days: int = 7) -> List[Dict[str, Any]]:
    seed_phase3(store)
    cutoff = _today() + timedelta(days=days)
    out = []
    for c in store["litigation_cases"]:
        if c.get("status") in ("closed", "dismissed"):
            continue
        hd = _parse_date(c.get("next_hearing"))
        if hd and _today() <= hd <= cutoff:
            out.append(c)
    return out


def sd_overcoverage_list(parties: List[Dict[str, Any]], limit: int = 100) -> List[Dict[str, Any]]:
    """Parties where security_deposit > net_os (review candidates)."""
    items = []
    for p in parties or []:
        sd = _f(p.get("security_deposit"))
        net = _f(p.get("net_os"))
        if sd <= 0:
            continue
        if sd > net:
            items.append({
                "party_id": p.get("id"),
                "party": p.get("party"),
                "entity": p.get("entity"),
                "security_deposit": sd,
                "net_os": net,
                "excess": round(sd - net, 2),
                "total": _f(p.get("total")),
                "href": f"/parties/{p.get('id')}",
            })
    items.sort(key=lambda x: -x["excess"])
    return items[:limit]


def phase3_snapshot(store: Dict[str, Any]) -> Dict[str, Any]:
    seed_phase3(store)
    return {
        "_id": "phase3_singleton",
        "updated_at": _now(),
        "dispute_cases": list(store.get("dispute_cases") or []),
        "waiver_requests": list(store.get("waiver_requests") or []),
        "exit_cases": list(store.get("exit_cases") or []),
        "litigation_cases": list(store.get("litigation_cases") or []),
        "sd_adjustments": list(store.get("sd_adjustments") or []),
    }


def apply_phase3_snapshot(store: Dict[str, Any], snap: Dict[str, Any]) -> None:
    seed_phase3(store)
    if not snap:
        return
    for key in ("dispute_cases", "waiver_requests", "exit_cases", "litigation_cases", "sd_adjustments"):
        if key in snap:
            store[key] = list(snap.get(key) or [])
