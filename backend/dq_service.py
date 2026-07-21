"""Data quality audit and gate for STORE parties / ingestion."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from financial_services import BUCKETS, _f
from optimistic_lock import bump_version, check_expected_version, ensure_version

GENERIC_REASON_MARKERS = ("under follow-up", "follow up", "follow-up", "wip", "in process", "na", "n/a")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _new_id() -> str:
    return f"DQX-{uuid.uuid4().hex[:8].upper()}"


def ensure_dq_store(store: Dict[str, Any]) -> None:
    store.setdefault("dq_exceptions", [])
    store.setdefault("dq_gate", {"status": "unknown", "critical": 0, "warn": 0, "updated_at": None})


def _tol(metric: float) -> float:
    return max(1.0, 0.02 * abs(metric)) if metric else 1.0


def audit_parties(parties: List[Dict[str, Any]], source: str = "store") -> Dict[str, Any]:
    exceptions: List[Dict[str, Any]] = []
    for p in parties:
        pid = p.get("id") or f"{p.get('entity')}|{p.get('tcode')}|{p.get('party')}"
        buckets_sum = sum(_f(p.get(k)) for k in BUCKETS)
        total = _f(p.get("total"))
        if abs(buckets_sum - total) > _tol(total):
            exceptions.append({
                "id": _new_id(),
                "source": source,
                "party_id": pid,
                "party": p.get("party"),
                "entity": p.get("entity"),
                "code": "bucket_total_mismatch",
                "severity": "critical",
                "message": f"Σ buckets {buckets_sum:,.2f} ≠ total {total:,.2f}",
                "metrics": {"expected": total, "actual": buckets_sum},
                "status": "open",
                "created_at": _now(),
                "_version": 1,
            })
        calc_net = total - _f(p.get("prepayment")) - _f(p.get("security_deposit"))
        net_os = _f(p.get("net_os"))
        if abs(calc_net - net_os) > _tol(net_os):
            exceptions.append({
                "id": _new_id(),
                "source": source,
                "party_id": pid,
                "party": p.get("party"),
                "entity": p.get("entity"),
                "code": "net_os_mismatch",
                "severity": "critical",
                "message": f"Calc net {calc_net:,.2f} ≠ net_os {net_os:,.2f}",
                "metrics": {"expected": net_os, "actual": calc_net},
                "status": "open",
                "created_at": _now(),
                "_version": 1,
            })
        calc_nap = net_os - _f(p.get("provision"))
        nap = _f(p.get("net_after_provision"))
        if abs(calc_nap - nap) > _tol(nap):
            exceptions.append({
                "id": _new_id(),
                "source": source,
                "party_id": pid,
                "party": p.get("party"),
                "entity": p.get("entity"),
                "code": "provision_identity_mismatch",
                "severity": "critical",
                "message": f"Calc residual {calc_nap:,.2f} ≠ net_after_provision {nap:,.2f}",
                "metrics": {"expected": nap, "actual": calc_nap},
                "status": "open",
                "created_at": _now(),
                "_version": 1,
            })
        if not str(p.get("tcode") or "").strip():
            exceptions.append({
                "id": _new_id(),
                "source": source,
                "party_id": pid,
                "party": p.get("party"),
                "entity": p.get("entity"),
                "code": "missing_tcode",
                "severity": "warn",
                "message": "Missing tenant / T-code",
                "metrics": {},
                "status": "open",
                "created_at": _now(),
                "_version": 1,
            })
        reason = str(p.get("reason") or "").strip()
        if not reason:
            exceptions.append({
                "id": _new_id(),
                "source": source,
                "party_id": pid,
                "party": p.get("party"),
                "entity": p.get("entity"),
                "code": "missing_reason",
                "severity": "warn",
                "message": "Missing management reason for outstanding",
                "metrics": {},
                "status": "open",
                "created_at": _now(),
                "_version": 1,
            })
        elif any(g in reason.lower() for g in GENERIC_REASON_MARKERS):
            exceptions.append({
                "id": _new_id(),
                "source": source,
                "party_id": pid,
                "party": p.get("party"),
                "entity": p.get("entity"),
                "code": "generic_reason",
                "severity": "warn",
                "message": f"Generic reason text: {reason[:80]}",
                "metrics": {},
                "status": "open",
                "created_at": _now(),
                "_version": 1,
            })
        if not str(p.get("ia_remark") or "").strip():
            exceptions.append({
                "id": _new_id(),
                "source": source,
                "party_id": pid,
                "party": p.get("party"),
                "entity": p.get("entity"),
                "code": "missing_ia_remark",
                "severity": "info",
                "message": "Missing Group IA remark",
                "metrics": {},
                "status": "open",
                "created_at": _now(),
                "_version": 1,
            })

    critical = sum(1 for e in exceptions if e["severity"] == "critical")
    warn = sum(1 for e in exceptions if e["severity"] == "warn")
    info = sum(1 for e in exceptions if e["severity"] == "info")
    gate_status = "fail" if critical else ("warn" if warn else "pass")
    return {
        "summary": {
            "parties_audited": len(parties),
            "critical": critical,
            "warn": warn,
            "info": info,
            "total_exceptions": len(exceptions),
            "gate_status": gate_status,
            "blocked": critical > 0,
        },
        "exceptions": exceptions,
    }


def apply_audit_to_store(store: Dict[str, Any], source: str = "store") -> Dict[str, Any]:
    ensure_dq_store(store)
    result = audit_parties(store.get("parties") or [], source=source)
    # Replace open exceptions from same source
    remaining = [
        e for e in store["dq_exceptions"]
        if not (e.get("status") == "open" and e.get("source") == source)
    ]
    store["dq_exceptions"] = result["exceptions"] + remaining
    s = result["summary"]
    store["dq_gate"] = {
        "status": s["gate_status"],
        "critical": s["critical"],
        "warn": s["warn"],
        "info": s["info"],
        "blocked": s["blocked"],
        "updated_at": _now(),
        "parties_audited": s["parties_audited"],
    }
    return {"summary": s, "exceptions": result["exceptions"][:100], "gate": store["dq_gate"]}


def gate_blocks_writes(store: Dict[str, Any]) -> bool:
    ensure_dq_store(store)
    gate = store.get("dq_gate") or {}
    if gate.get("updated_at") is None:
        # Lazy audit once
        apply_audit_to_store(store)
        gate = store["dq_gate"]
    return bool(gate.get("blocked"))


def list_exceptions(
    store: Dict[str, Any],
    severity: Optional[str] = None,
    status: str = "open",
    limit: int = 200,
) -> List[Dict[str, Any]]:
    ensure_dq_store(store)
    items = store["dq_exceptions"]
    if status:
        items = [e for e in items if e.get("status") == status]
    if severity:
        items = [e for e in items if e.get("severity") == severity]
    return items[:limit]


def resolve_exception(
    store: Dict[str, Any],
    eid: str,
    status: str,
    note: str = "",
    *,
    expected_version: Optional[int] = None,
) -> Optional[Dict[str, Any]]:
    ensure_dq_store(store)
    for e in store["dq_exceptions"]:
        if e["id"] == eid:
            ensure_version(e)
            check_expected_version(e, expected_version)
            e["status"] = status
            e["resolved_at"] = _now()
            e["resolve_note"] = note
            bump_version(e)
            # refresh gate counts for open items
            open_ex = [x for x in store["dq_exceptions"] if x.get("status") == "open"]
            critical = sum(1 for x in open_ex if x["severity"] == "critical")
            warn = sum(1 for x in open_ex if x["severity"] == "warn")
            store["dq_gate"] = {
                **(store.get("dq_gate") or {}),
                "critical": critical,
                "warn": warn,
                "blocked": critical > 0,
                "status": "fail" if critical else ("warn" if warn else "pass"),
                "updated_at": _now(),
            }
            return e
    return None
