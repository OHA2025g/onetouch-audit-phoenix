"""
Versioned, deterministic control execution engine.

LLMs must never calculate control results. Each executable control has:
- id, version, population, formula description, tolerance, severity
- A pure Python evaluator over party (and optional task) rows
"""
from __future__ import annotations

import hashlib
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Tuple

from excel_ingestion import ENTITY_CODES, considered_parties
from money import money, q2

BUCKETS = (
    "b_0_30", "b_31_60", "b_61_90", "b_91_180",
    "b_181_360", "b_361_730", "b_above_730",
)

EvalFn = Callable[[Dict[str, Any], Dict[str, Any]], Optional[Dict[str, Any]]]
# Returns None if pass; else failure record dict


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _input_hash(parties: List[Dict[str, Any]]) -> str:
    h = hashlib.sha256()
    for p in parties:
        h.update(str(p.get("id", "")).encode())
        h.update(str(p.get("total", "")).encode())
        h.update(str(p.get("net_os", "")).encode())
        h.update(str(p.get("net_after_provision", "")).encode())
    return h.hexdigest()[:16]


def _pop_all(parties: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return list(parties or [])


def _pop_consider(parties: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return considered_parties(parties or [])


def _fail(party: Dict[str, Any], reason: str, exposure: Any = 0) -> Dict[str, Any]:
    return {
        "party_id": party.get("id"),
        "party": party.get("party"),
        "entity": party.get("entity"),
        "reason": reason,
        "exposure": float(q2(money(exposure))),
    }


def eval_acc_001(party: Dict[str, Any], _ctx: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Ageing bucket total equals total (tolerance ₹1)."""
    bucket_sum = sum(money(party.get(k)) for k in BUCKETS)
    total = money(party.get("total"))
    diff = abs(bucket_sum - total)
    if diff > money("1"):
        return _fail(party, f"bucket_sum={bucket_sum} total={total} diff={diff}", total)
    return None


def eval_acc_002(party: Dict[str, Any], _ctx: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Net O/s = Total − Prepayment − SD (tolerance ₹1)."""
    calc = money(party.get("total")) - money(party.get("prepayment")) - money(party.get("security_deposit"))
    net = money(party.get("net_os"))
    if abs(calc - net) > money("1"):
        return _fail(party, f"calc_net_os={calc} net_os={net}", net)
    return None


def eval_acc_003(party: Dict[str, Any], _ctx: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Net after provision = Net O/s − Provision (tolerance ₹1)."""
    calc = money(party.get("net_os")) - money(party.get("provision"))
    nap = money(party.get("net_after_provision"))
    if abs(calc - nap) > money("1"):
        return _fail(party, f"calc_nap={calc} net_after_provision={nap}", nap)
    return None


def eval_comp_004(party: Dict[str, Any], _ctx: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    if not str(party.get("entity") or "").strip():
        return _fail(party, "blank entity", party.get("total"))
    return None


def eval_comp_005(party: Dict[str, Any], _ctx: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    if not str(party.get("party") or "").strip():
        return _fail(party, "blank party", party.get("total"))
    return None


def eval_comp_006(party: Dict[str, Any], _ctx: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """No blank ageing total — total missing or negative."""
    raw = party.get("total")
    if raw is None or raw == "":
        return _fail(party, "blank total", 0)
    if money(raw) < 0:
        return _fail(party, "negative total", raw)
    return None


def eval_evd_001(party: Dict[str, Any], _ctx: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    if not (party.get("reason") or "").strip():
        return _fail(party, "missing reason", party.get("net_after_provision"))
    return None


def eval_evd_002(party: Dict[str, Any], _ctx: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    if not (party.get("ia_remark") or "").strip():
        return _fail(party, "missing IA remark", party.get("net_after_provision"))
    return None


def eval_age_002(party: Dict[str, Any], _ctx: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    amt = money(party.get("b_181_360"))
    if amt > 0:
        return _fail(party, "exposure in 181-360 bucket", amt)
    return None


def eval_age_003(party: Dict[str, Any], _ctx: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    amt = money(party.get("b_361_730"))
    if amt > 0:
        return _fail(party, "exposure in 361-730 bucket", amt)
    return None


def eval_age_004(party: Dict[str, Any], _ctx: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    amt = money(party.get("b_above_730"))
    if amt > 0:
        return _fail(party, "exposure above 730 days", amt)
    return None


def eval_prov_001(party: Dict[str, Any], _ctx: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    net = money(party.get("net_after_provision"))
    prov = money(party.get("provision"))
    if prov == 0 and net > money("1000000"):
        return _fail(party, "material net after provision with zero provision", net)
    return None


def _remark(party: Dict[str, Any]) -> str:
    return f"{party.get('ia_remark') or ''} {party.get('reason') or ''}".lower()


def _aged_360(party: Dict[str, Any]):
    return money(party.get("b_361_730")) + money(party.get("b_above_730"))


def eval_acc_004(party: Dict[str, Any], _ctx: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Provision % valid: 0 <= provision <= net_os (tol ₹1). If provision_pct present, match calc."""
    net = money(party.get("net_os"))
    prov = money(party.get("provision"))
    if prov < money("-1"):
        return _fail(party, f"negative provision={prov}", prov)
    if net > 0 and prov > net + money("1"):
        return _fail(party, f"provision {prov} exceeds net_os {net}", prov)
    if party.get("provision_pct") is not None and party.get("provision_pct") != "":
        calc_pct = (prov / net * 100) if net else money("0")
        stored = money(party.get("provision_pct"))
        if abs(calc_pct - stored) > money("0.5"):
            return _fail(party, f"provision_pct stored={stored} calc={calc_pct}", prov)
    return None


def eval_acc_005(party: Dict[str, Any], _ctx: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    sd = money(party.get("security_deposit"))
    if sd < money("-1"):
        return _fail(party, f"negative security_deposit={sd}", sd)
    return None


def eval_acc_006(party: Dict[str, Any], _ctx: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    pre = money(party.get("prepayment"))
    if pre < money("-1"):
        return _fail(party, f"negative prepayment={pre}", pre)
    return None


def eval_acc_007(party: Dict[str, Any], _ctx: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    for k in BUCKETS:
        v = money(party.get(k))
        if v < money("-1"):
            return _fail(party, f"negative bucket {k}={v}", v)
    return None


def eval_acc_008(party: Dict[str, Any], _ctx: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    net = money(party.get("net_os"))
    if net < money("-1"):
        return _fail(party, f"negative net_os={net}", net)
    return None


def eval_comp_003(party: Dict[str, Any], _ctx: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    tcode = str(party.get("tcode") or "").strip()
    if not tcode or tcode.upper() in ("NA", "N/A", "NONE", "-"):
        return _fail(party, "tcode not mapped / blank", party.get("total"))
    return None


def eval_age_001(party: Dict[str, Any], _ctx: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    amt = money(party.get("b_91_180"))
    if amt > 0:
        return _fail(party, "exposure in 91-180 bucket", amt)
    return None


def eval_age_005(party: Dict[str, Any], _ctx: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    aged = _aged_360(party)
    if aged > 0 and money(party.get("provision")) == 0:
        return _fail(party, "aged >360 with zero provision", aged)
    return None


def eval_age_006(party: Dict[str, Any], _ctx: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    aged = _aged_360(party)
    if aged > 0 and not (party.get("ia_remark") or "").strip() and not (party.get("reason") or "").strip():
        return _fail(party, "aged >360 without recovery plan (reason/IA remark)", aged)
    return None


def eval_age_007(party: Dict[str, Any], _ctx: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    aged = _aged_360(party)
    if aged > 0 and not (party.get("reason") or "").strip():
        return _fail(party, "aged >360 without management reason", aged)
    return None


def eval_prov_003(party: Dict[str, Any], _ctx: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Policy floor: provision >= 50% of amount aged >360 (tol ₹1)."""
    aged = _aged_360(party)
    if aged <= 0:
        return None
    floor = aged * money("0.5")
    prov = money(party.get("provision"))
    if prov + money("1") < floor:
        return _fail(party, f"provision {prov} below policy floor 50% of aged360={aged} (floor={floor})", aged)
    return None


def eval_prov_004(party: Dict[str, Any], _ctx: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Fully provided (prov >= net_os) but party still Open."""
    net = money(party.get("net_os"))
    prov = money(party.get("provision"))
    status = str(party.get("status") or "Open").strip().lower()
    if net > money("1") and prov + money("1") >= net and status == "open":
        return _fail(party, "fully provided but still open", net)
    rem = _remark(party)
    if "fully provided" in rem and status == "open" and money(party.get("net_after_provision")) > money("1"):
        return _fail(party, "remark says fully provided but residual net remains / still open", party.get("net_after_provision"))
    return None


def eval_prov_005(party: Dict[str, Any], _ctx: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    nap = money(party.get("net_after_provision"))
    if nap > money("1000000"):
        return _fail(party, "net after provision still material (>₹10L)", nap)
    return None


def eval_age_008(party: Dict[str, Any], ctx: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Repeated old exposure: aged>360 in current AND prior period."""
    aged_current = _aged_360(party)
    if aged_current <= 0:
        return None
    prior_parties = ctx.get("prior_parties") or {}
    pid = party.get("id")
    ent = party.get("entity")
    pname = party.get("party")
    prior = prior_parties.get(pid) or prior_parties.get((ent, pname))
    if not prior:
        return None
    aged_prior = _aged_360(prior)
    if aged_prior > 0:
        return _fail(party, "repeated old exposure: aged >360 in current and prior period", aged_current)
    return None


def eval_prov_002(party: Dict[str, Any], ctx: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Provision created but approval missing."""
    prov = money(party.get("provision"))
    if prov <= money("1"):
        return None
    approvals = ctx.get("provision_approvals") or {}
    pid = party.get("id")
    pname = party.get("party")
    if approvals.get(pid) or approvals.get(pname) or party.get("provision_approved"):
        return None
    return _fail(party, "provision >₹1 without approval record", prov)


def eval_prov_006(party: Dict[str, Any], ctx: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Provision reversal without collection evidence."""
    prior_parties = ctx.get("prior_parties") or {}
    pid = party.get("id")
    ent = party.get("entity")
    pname = party.get("party")
    prior = prior_parties.get(pid) or prior_parties.get((ent, pname))
    if not prior:
        return None
    prov_prior = money(prior.get("provision"))
    prov_current = money(party.get("provision"))
    if prov_prior - prov_current <= money("1"):
        return None
    evidence = ctx.get("evidence") or []
    has_ctx_evidence = any(
        e.get("party_id") == pid or e.get("party_name") == pname
        for e in evidence
    )
    has_party_flag = party.get("collection_evidence") or party.get("evidence_attached")
    if not has_ctx_evidence and not has_party_flag:
        return _fail(party, "provision reversal without collection evidence", prov_prior - prov_current)
    return None


def eval_prov_007(party: Dict[str, Any], ctx: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Provision movement not explained."""
    prior_parties = ctx.get("prior_parties") or {}
    pid = party.get("id")
    ent = party.get("entity")
    pname = party.get("party")
    prior = prior_parties.get(pid) or prior_parties.get((ent, pname))
    if not prior:
        return None
    prov_prior = money(prior.get("provision"))
    prov_current = money(party.get("provision"))
    if abs(prov_prior - prov_current) <= money("1"):
        return None
    reason = (party.get("reason") or "").strip()
    ia_remark = (party.get("ia_remark") or "").strip()
    if not reason and not ia_remark:
        return _fail(party, "provision movement >₹1 without reason/ia_remark", abs(prov_prior - prov_current))
    return None


def _evd_keyword(party: Dict[str, Any], keywords: List[str], label: str) -> Optional[Dict[str, Any]]:
    rem = _remark(party)
    if any(k in rem for k in keywords):
        row = _fail(
            party,
            f"{label} indicated in remarks — evidence required",
            party.get("net_after_provision"),
        )
        row["evaluation_method"] = "keyword_rules"
        row["rule_pack_version"] = "1.1.0"
        return row
    return None


def eval_evd_003(party: Dict[str, Any], _ctx: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    return _evd_keyword(party, ["litigation", "suit", "court", "legal notice", "arbitration"], "litigation")


def eval_evd_004(party: Dict[str, Any], _ctx: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    return _evd_keyword(party, ["f&f", "full and final", "full & final"], "F&F")


def eval_evd_005(party: Dict[str, Any], _ctx: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    return _evd_keyword(party, ["reconcil", "mismatch", "unallocated"], "reconciliation")


def eval_evd_006(party: Dict[str, Any], _ctx: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    return _evd_keyword(party, ["waiver", "waive", "write-off", "write off"], "waiver")


def eval_evd_007(party: Dict[str, Any], _ctx: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    return _evd_keyword(party, ["follow-up", "follow up", "collection", "ptp", "promise", "call", "email"], "follow-up/collection")


def eval_evd_008(party: Dict[str, Any], _ctx: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    return _evd_keyword(party, ["fully provided", "full provision"], "fully provided")


# --- Set-level evaluators (operate on full population) ---
SetEvalFn = Callable[[List[Dict[str, Any]], Dict[str, Any]], List[Dict[str, Any]]]


def eval_comp_001_set(rows: List[Dict[str, Any]], ctx: Dict[str, Any]) -> List[Dict[str, Any]]:
    """All master entities appear at least once in the party register."""
    expected = set(ctx.get("expected_entities") or ENTITY_CODES)
    present = {str(p.get("entity") or "").strip() for p in rows if str(p.get("entity") or "").strip()}
    missing = sorted(expected - present)
    failures = []
    for code in missing:
        failures.append({
            "party_id": None,
            "party": None,
            "entity": code,
            "reason": f"entity {code} missing from ageing upload / party register",
            "exposure": 0.0,
        })
    return failures


def eval_comp_002_set(rows: List[Dict[str, Any]], ctx: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Party-wise sum by entity vs provided entity totals in ctx['entity_totals'].
    If entity_totals absent, use per-party entity_reported_total when present.
    """
    failures: List[Dict[str, Any]] = []
    entity_totals = ctx.get("entity_totals") or {}
    if entity_totals:
        sums: Dict[str, Any] = {}
        for p in rows:
            ent = str(p.get("entity") or "").strip()
            if not ent:
                continue
            sums[ent] = money(sums.get(ent, 0)) + money(p.get("total"))
        for ent, reported in entity_totals.items():
            calc = money(sums.get(ent, 0))
            rep = money(reported)
            if abs(calc - rep) > money("1"):
                failures.append({
                    "party_id": None,
                    "party": None,
                    "entity": ent,
                    "reason": f"party sum {calc} != entity total {rep}",
                    "exposure": float(q2(abs(calc - rep))),
                })
        return failures

    # Fallback: parties carrying their own entity_reported_total
    by_ent: Dict[str, List[Dict[str, Any]]] = {}
    for p in rows:
        if p.get("entity_reported_total") is None or p.get("entity_reported_total") == "":
            continue
        ent = str(p.get("entity") or "").strip()
        by_ent.setdefault(ent, []).append(p)
    for ent, group in by_ent.items():
        calc = sum(money(p.get("total")) for p in group)
        # All rows in group should agree on entity_reported_total
        rep = money(group[0].get("entity_reported_total"))
        if abs(calc - rep) > money("1"):
            failures.append({
                "party_id": None,
                "party": None,
                "entity": ent,
                "reason": f"party sum {calc} != entity_reported_total {rep}",
                "exposure": float(q2(abs(calc - rep))),
            })
    if not entity_totals and not by_ent:
        # No reference totals available — treat as dependency (handled via blocked if we mark not executable)
        # For executable path with empty reference: pass with tested=len(rows) and 0 failures
        # Caller may prefer dependency_blocked definition instead.
        pass
    return failures


def eval_comp_007_set(rows: List[Dict[str, Any]], ctx: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Reporting pack matches source population count."""
    expected = ctx.get("expected_party_count")
    if expected is None:
        return []
    diff = abs(len(rows) - expected)
    if diff > 0:
        return [{
            "party_id": None,
            "party": None,
            "entity": None,
            "reason": f"party count {len(rows)} != expected {expected}",
            "exposure": 0.0,
        }]
    return []


def eval_wf_001_set(rows: List[Dict[str, Any]], ctx: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Open exceptions with no assignee/owner."""
    failures = []
    exceptions = ctx.get("exceptions") or []
    for exc in exceptions:
        status = str(exc.get("status") or "").strip().lower()
        if status in ("closed", "resolved"):
            continue
        if not (exc.get("assignee") or exc.get("owner") or "").strip():
            failures.append({
                "party_id": exc.get("party_id"),
                "party": exc.get("party_name"),
                "entity": exc.get("entity"),
                "reason": f"open exception {exc.get('id')} without assignee/owner",
                "exposure": 0.0,
            })
    return failures


def eval_wf_002_set(rows: List[Dict[str, Any]], ctx: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Open tasks/exceptions missing department."""
    failures = []
    for collection in [ctx.get("tasks") or [], ctx.get("exceptions") or []]:
        for item in collection:
            status = str(item.get("status") or "").strip().lower()
            if status in ("closed", "resolved"):
                continue
            if not (item.get("department") or "").strip():
                failures.append({
                    "party_id": item.get("party_id"),
                    "party": item.get("party_name"),
                    "entity": item.get("entity"),
                    "reason": f"open item {item.get('id')} missing department",
                    "exposure": 0.0,
                })
    return failures


def eval_wf_003_set(rows: List[Dict[str, Any]], ctx: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Open tasks missing team_lead / tl owner field."""
    failures = []
    tasks = ctx.get("tasks") or []
    for task in tasks:
        status = str(task.get("status") or "").strip().lower()
        if status in ("closed", "resolved"):
            continue
        if not (task.get("team_lead") or task.get("tl") or task.get("tl_owner") or "").strip():
            failures.append({
                "party_id": task.get("party_id"),
                "party": task.get("party_name"),
                "entity": task.get("entity"),
                "reason": f"open task {task.get('id')} missing team_lead/tl",
                "exposure": 0.0,
            })
    return failures


def eval_wf_004_set(rows: List[Dict[str, Any]], ctx: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Open tasks missing delegate/assignee."""
    failures = []
    tasks = ctx.get("tasks") or []
    for task in tasks:
        status = str(task.get("status") or "").strip().lower()
        if status in ("closed", "resolved"):
            continue
        if not (task.get("delegate") or task.get("assignee") or "").strip():
            failures.append({
                "party_id": task.get("party_id"),
                "party": task.get("party_name"),
                "entity": task.get("entity"),
                "reason": f"open task {task.get('id')} missing delegate/assignee",
                "exposure": 0.0,
            })
    return failures


def eval_wf_005_set(rows: List[Dict[str, Any]], ctx: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Open tasks with no sla_due / due_at / sla_hours."""
    failures = []
    tasks = ctx.get("tasks") or []
    for task in tasks:
        status = str(task.get("status") or "").strip().lower()
        if status in ("closed", "resolved"):
            continue
        sla = task.get("sla_due") or task.get("due_at") or task.get("sla_hours")
        if not sla:
            failures.append({
                "party_id": task.get("party_id"),
                "party": task.get("party_name"),
                "entity": task.get("entity"),
                "reason": f"open task {task.get('id')} missing sla_due/due_at/sla_hours",
                "exposure": 0.0,
            })
    return failures


def eval_wf_006_set(rows: List[Dict[str, Any]], ctx: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Open tasks with 75<=sla_consumed_pct<100."""
    failures = []
    tasks = ctx.get("tasks") or []
    for task in tasks:
        status = str(task.get("status") or "").strip().lower()
        if status in ("closed", "resolved"):
            continue
        sla_pct = task.get("sla_consumed_pct")
        if sla_pct is not None and 75 <= sla_pct < 100:
            failures.append({
                "party_id": task.get("party_id"),
                "party": task.get("party_name"),
                "entity": task.get("entity"),
                "reason": f"open task {task.get('id')} SLA at risk ({sla_pct}%)",
                "exposure": 0.0,
            })
    return failures


def eval_wf_007_set(rows: List[Dict[str, Any]], ctx: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Open tasks with sla_consumed_pct>=100."""
    failures = []
    tasks = ctx.get("tasks") or []
    for task in tasks:
        status = str(task.get("status") or "").strip().lower()
        if status in ("closed", "resolved"):
            continue
        sla_pct = task.get("sla_consumed_pct")
        if sla_pct is not None and sla_pct >= 100:
            failures.append({
                "party_id": task.get("party_id"),
                "party": task.get("party_name"),
                "entity": task.get("entity"),
                "reason": f"open task {task.get('id')} breached SLA ({sla_pct}%)",
                "exposure": 0.0,
            })
    return failures


def eval_wf_008_set(rows: List[Dict[str, Any]], ctx: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Breached tasks (sla>=100) with escalation_level in (None,"","L0","L1") or missing."""
    failures = []
    tasks = ctx.get("tasks") or []
    for task in tasks:
        sla_pct = task.get("sla_consumed_pct")
        if sla_pct is None or sla_pct < 100:
            continue
        esc = str(task.get("escalation_level") or "").strip().upper()
        if not esc or esc in ("L0", "L1"):
            failures.append({
                "party_id": task.get("party_id"),
                "party": task.get("party_name"),
                "entity": task.get("entity"),
                "reason": f"breached task {task.get('id')} inadequate escalation ({esc or 'None'})",
                "exposure": 0.0,
            })
    return failures


def eval_wf_009_set(rows: List[Dict[str, Any]], ctx: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Closed tasks where risk/severity critical and no cfo_reviewed / escalation L4+."""
    failures = []
    tasks = ctx.get("tasks") or []
    for task in tasks:
        status = str(task.get("status") or "").strip().lower()
        if status not in ("closed", "resolved"):
            continue
        severity = str(task.get("severity") or task.get("risk") or "").strip().lower()
        if severity != "critical":
            continue
        cfo = task.get("cfo_reviewed")
        esc = str(task.get("escalation_level") or "").strip().upper()
        if not cfo and not (esc and esc >= "L4"):
            failures.append({
                "party_id": task.get("party_id"),
                "party": task.get("party_name"),
                "entity": task.get("entity"),
                "reason": f"critical closed task {task.get('id')} without CFO review/L4+ escalation",
                "exposure": 0.0,
            })
    return failures


def eval_wf_010_set(rows: List[Dict[str, Any]], ctx: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Tasks with status Reopened and no assignee."""
    failures = []
    tasks = ctx.get("tasks") or []
    for task in tasks:
        status = str(task.get("status") or "").strip().lower()
        if status != "reopened":
            continue
        if not (task.get("assignee") or task.get("delegate") or "").strip():
            failures.append({
                "party_id": task.get("party_id"),
                "party": task.get("party_name"),
                "entity": task.get("entity"),
                "reason": f"reopened task {task.get('id')} without assignee",
                "exposure": 0.0,
            })
    return failures


def _defn(
    cid: str,
    *,
    group: str,
    title: str,
    severity: str,
    population: str,
    formula: str,
    evaluator: str,
    owner: str = "Finance",
    tolerance: str = "0",
    mode: str = "row",
    version: str = "1.2.0",
) -> Dict[str, Any]:
    return {
        "id": cid,
        "version": version,
        "group": group,
        "title": title,
        "severity": severity,
        "population": population,
        "formula": formula,
        "tolerance": tolerance,
        "owner": owner,
        "executable": True,
        "evaluator": evaluator,
        "mode": mode,
    }


def _blocked(
    cid: str,
    *,
    group: str,
    title: str,
    severity: str,
    reason: str,
) -> Dict[str, Any]:
    return {
        "id": cid,
        "version": "0.0.0",
        "group": group,
        "title": title,
        "severity": severity,
        "population": "none",
        "formula": None,
        "tolerance": None,
        "owner": "Finance",
        "executable": False,
        "blocked_reason": reason,
        "mode": "row",
    }


# Meta: versioned control definitions (Loop 5 + Loop 6)
CONTROL_DEFINITIONS: List[Dict[str, Any]] = [
    # Completeness
    _defn("AR-COMP-001", group="Completeness", title="All entities uploaded ageing file", severity="High",
          population="all_parties", formula="every master entity code present in register", evaluator="eval_comp_001_set", mode="set"),
    _defn("AR-COMP-002", group="Completeness", title="Party-wise total matches entity total", severity="Critical",
          population="all_parties", formula="SUM(party.total by entity) == entity_total (tol ₹1)", evaluator="eval_comp_002_set", mode="set", tolerance="1.00"),
    _defn("AR-COMP-003", group="Completeness", title="All Tcodes mapped to party master", severity="Medium",
          population="all_parties", formula="tcode non-blank / non-placeholder", evaluator="eval_comp_003"),
    _defn("AR-COMP-004", group="Completeness", title="No blank entity", severity="High",
          population="all_parties", formula="entity is non-blank", evaluator="eval_comp_004", version="1.0.0"),
    _defn("AR-COMP-005", group="Completeness", title="No blank party", severity="High",
          population="all_parties", formula="party name is non-blank", evaluator="eval_comp_005", version="1.0.0"),
    _defn("AR-COMP-006", group="Completeness", title="No blank ageing total", severity="High",
          population="all_parties", formula="total present and >= 0", evaluator="eval_comp_006", version="1.0.0"),
    _defn("AR-COMP-007", group="Completeness", title="Reporting pack matches source population", severity="Critical",
          population="all_parties", formula="len(rows) == expected_party_count (if ctx has expected)", evaluator="eval_comp_007_set", mode="set", version="1.2.0"),
    # Accuracy
    _defn("AR-ACC-001", group="Accuracy", title="Ageing bucket total equals total", severity="Critical",
          population="all_parties", formula="SUM(buckets) == total (tol ₹1)", evaluator="eval_acc_001", tolerance="1.00", version="1.0.0"),
    _defn("AR-ACC-002", group="Accuracy", title="Net O/s = Total − Prepayment − SD", severity="Critical",
          population="all_parties", formula="total - prepayment - security_deposit == net_os (tol ₹1)", evaluator="eval_acc_002", tolerance="1.00", version="1.0.0"),
    _defn("AR-ACC-003", group="Accuracy", title="Net after provision = Net O/s − Provision", severity="Critical",
          population="all_parties", formula="net_os - provision == net_after_provision (tol ₹1)", evaluator="eval_acc_003", tolerance="1.00", version="1.0.0"),
    _defn("AR-ACC-004", group="Accuracy", title="Provision % correctly calculated", severity="High",
          population="all_parties", formula="0 <= provision <= net_os; optional provision_pct match", evaluator="eval_acc_004", tolerance="1.00"),
    _defn("AR-ACC-005", group="Accuracy", title="SD adjustment valid", severity="High",
          population="all_parties", formula="security_deposit >= 0", evaluator="eval_acc_005"),
    _defn("AR-ACC-006", group="Accuracy", title="Prepayment adjustment valid", severity="High",
          population="all_parties", formula="prepayment >= 0", evaluator="eval_acc_006"),
    _defn("AR-ACC-007", group="Accuracy", title="Negative ageing bucket reviewed", severity="Medium",
          population="all_parties", formula="all buckets >= 0", evaluator="eval_acc_007"),
    _defn("AR-ACC-008", group="Accuracy", title="Negative net outstanding reviewed", severity="Medium",
          population="all_parties", formula="net_os >= 0", evaluator="eval_acc_008"),
    # Ageing
    _defn("AR-AGE-001", group="Ageing", title="Exposure above 90 days", severity="High",
          population="consider_parties", formula="b_91_180 == 0", evaluator="eval_age_001", owner="Collections"),
    _defn("AR-AGE-002", group="Ageing", title="Exposure above 180 days", severity="High",
          population="consider_parties", formula="b_181_360 == 0", evaluator="eval_age_002", owner="Collections", version="1.0.0"),
    _defn("AR-AGE-003", group="Ageing", title="Exposure above 360 days", severity="Critical",
          population="consider_parties", formula="b_361_730 == 0", evaluator="eval_age_003", owner="Collections", version="1.0.0"),
    _defn("AR-AGE-004", group="Ageing", title="Exposure above 730 days", severity="Critical",
          population="consider_parties", formula="b_above_730 == 0", evaluator="eval_age_004", owner="Collections", version="1.0.0"),
    _defn("AR-AGE-005", group="Ageing", title="Old exposure without provision", severity="Critical",
          population="consider_parties", formula="aged360 > 0 implies provision > 0", evaluator="eval_age_005", owner="Collections"),
    _defn("AR-AGE-006", group="Ageing", title="Old exposure without recovery plan", severity="High",
          population="consider_parties", formula="aged360 > 0 implies reason or ia_remark", evaluator="eval_age_006", owner="Collections"),
    _defn("AR-AGE-007", group="Ageing", title="Old exposure without management reason", severity="High",
          population="consider_parties", formula="aged360 > 0 implies reason", evaluator="eval_age_007", owner="Collections"),
    _defn("AR-AGE-008", group="Ageing", title="Repeated old exposure", severity="High",
          population="consider_parties", formula="aged360>0 in current AND prior period (ctx['prior_parties'])", evaluator="eval_age_008", owner="Collections", version="1.2.0"),
    # Provision
    _defn("AR-PROV-001", group="Provision", title="Provision required as per ageing policy", severity="Critical",
          population="consider_parties", formula="provision > 0 when net_after_provision > 1e6", evaluator="eval_prov_001", version="1.0.0"),
    _defn("AR-PROV-002", group="Provision", title="Provision created but approval missing", severity="High",
          population="consider_parties", formula="provision>₹1 and no approval in ctx['provision_approvals'] or party.provision_approved", evaluator="eval_prov_002", version="1.2.0"),
    _defn("AR-PROV-003", group="Provision", title="Provision lower than policy", severity="Critical",
          population="consider_parties", formula="provision >= 50% of amount aged >360", evaluator="eval_prov_003", tolerance="1.00"),
    _defn("AR-PROV-004", group="Provision", title="Fully provided case still open", severity="Medium",
          population="consider_parties", formula="fully provided implies not Open / no residual", evaluator="eval_prov_004"),
    _defn("AR-PROV-005", group="Provision", title="Net after provision still material", severity="High",
          population="consider_parties", formula="net_after_provision <= 1e6", evaluator="eval_prov_005"),
    _defn("AR-PROV-006", group="Provision", title="Provision reversal without collection evidence", severity="High",
          population="consider_parties", formula="prior.provision > current.provision + ₹1 and no ctx evidence / party flag", evaluator="eval_prov_006", version="1.2.0"),
    _defn("AR-PROV-007", group="Provision", title="Provision movement not explained", severity="Medium",
          population="consider_parties", formula="abs(prior.provision - current.provision)>₹1 and no reason/ia_remark", evaluator="eval_prov_007", version="1.2.0"),
    # Evidence
    _defn("AR-EVD-001", group="Evidence", title="Missing reason for outstanding", severity="High",
          population="consider_parties", formula="reason non-blank", evaluator="eval_evd_001", owner="Internal Audit", version="1.0.0"),
    _defn("AR-EVD-002", group="Evidence", title="Missing IA remark", severity="High",
          population="consider_parties", formula="ia_remark non-blank", evaluator="eval_evd_002", owner="Internal Audit", version="1.0.0"),
    _defn("AR-EVD-003", group="Evidence", title="Litigation remark without legal evidence", severity="Critical",
          population="consider_parties", formula="litigation keywords imply evidence HITL", evaluator="eval_evd_003", owner="Legal"),
    _defn("AR-EVD-004", group="Evidence", title="F&F remark without F&F working", severity="High",
          population="consider_parties", formula="F&F keywords imply working paper HITL", evaluator="eval_evd_004", owner="Leasing"),
    _defn("AR-EVD-005", group="Evidence", title="Reconciliation remark without reconciliation sheet", severity="High",
          population="consider_parties", formula="recon keywords imply sheet HITL", evaluator="eval_evd_005", owner="Finance"),
    _defn("AR-EVD-006", group="Evidence", title="Waiver remark without approval", severity="Critical",
          population="consider_parties", formula="waiver keywords imply approval HITL", evaluator="eval_evd_006", owner="Finance"),
    _defn("AR-EVD-007", group="Evidence", title="Follow-up remark without email/call evidence", severity="Medium",
          population="consider_parties", formula="follow-up keywords imply comms evidence HITL", evaluator="eval_evd_007", owner="Collections"),
    _defn("AR-EVD-008", group="Evidence", title="Fully provided remark without provision approval", severity="High",
          population="consider_parties", formula="fully provided keywords imply approval HITL", evaluator="eval_evd_008", owner="Finance"),
    # Workflow controls
    _defn("AR-WF-001", group="Workflow", title="Open exceptions without assignee", severity="High",
          population="all_parties", formula="open exceptions with no assignee/owner", evaluator="eval_wf_001_set", mode="set", owner="Process", version="1.2.0"),
    _defn("AR-WF-002", group="Workflow", title="Open tasks/exceptions missing department", severity="Medium",
          population="all_parties", formula="open tasks/exceptions without department", evaluator="eval_wf_002_set", mode="set", owner="Process", version="1.2.0"),
    _defn("AR-WF-003", group="Workflow", title="Open tasks missing team lead", severity="Medium",
          population="all_parties", formula="open tasks without team_lead/tl/tl_owner", evaluator="eval_wf_003_set", mode="set", owner="Process", version="1.2.0"),
    _defn("AR-WF-004", group="Workflow", title="Open tasks missing assignee", severity="High",
          population="all_parties", formula="open tasks without delegate/assignee", evaluator="eval_wf_004_set", mode="set", owner="Process", version="1.2.0"),
    _defn("AR-WF-005", group="Workflow", title="Open tasks missing SLA", severity="Medium",
          population="all_parties", formula="open tasks without sla_due/due_at/sla_hours", evaluator="eval_wf_005_set", mode="set", owner="Process", version="1.2.0"),
    _defn("AR-WF-006", group="Workflow", title="Tasks at SLA risk", severity="Medium",
          population="all_parties", formula="open tasks with 75<=sla_consumed_pct<100", evaluator="eval_wf_006_set", mode="set", owner="Process", version="1.2.0"),
    _defn("AR-WF-007", group="Workflow", title="Tasks breached SLA", severity="Critical",
          population="all_parties", formula="open tasks with sla_consumed_pct>=100", evaluator="eval_wf_007_set", mode="set", owner="Process", version="1.2.0"),
    _defn("AR-WF-008", group="Workflow", title="Breached tasks inadequate escalation", severity="Critical",
          population="all_parties", formula="breached tasks (sla>=100) with escalation L0/L1/None", evaluator="eval_wf_008_set", mode="set", owner="Process", version="1.2.0"),
    _defn("AR-WF-009", group="Workflow", title="Critical closed tasks without CFO review", severity="High",
          population="all_parties", formula="closed critical tasks without cfo_reviewed or L4+ escalation", evaluator="eval_wf_009_set", mode="set", owner="Process", version="1.2.0"),
    _defn("AR-WF-010", group="Workflow", title="Reopened tasks without assignee", severity="High",
          population="all_parties", formula="status=Reopened tasks without assignee", evaluator="eval_wf_010_set", mode="set", owner="Process", version="1.2.0"),
]

_EVALUATORS: Dict[str, EvalFn] = {
    "eval_acc_001": eval_acc_001,
    "eval_acc_002": eval_acc_002,
    "eval_acc_003": eval_acc_003,
    "eval_acc_004": eval_acc_004,
    "eval_acc_005": eval_acc_005,
    "eval_acc_006": eval_acc_006,
    "eval_acc_007": eval_acc_007,
    "eval_acc_008": eval_acc_008,
    "eval_comp_003": eval_comp_003,
    "eval_comp_004": eval_comp_004,
    "eval_comp_005": eval_comp_005,
    "eval_comp_006": eval_comp_006,
    "eval_evd_001": eval_evd_001,
    "eval_evd_002": eval_evd_002,
    "eval_evd_003": eval_evd_003,
    "eval_evd_004": eval_evd_004,
    "eval_evd_005": eval_evd_005,
    "eval_evd_006": eval_evd_006,
    "eval_evd_007": eval_evd_007,
    "eval_evd_008": eval_evd_008,
    "eval_age_001": eval_age_001,
    "eval_age_002": eval_age_002,
    "eval_age_003": eval_age_003,
    "eval_age_004": eval_age_004,
    "eval_age_005": eval_age_005,
    "eval_age_006": eval_age_006,
    "eval_age_007": eval_age_007,
    "eval_age_008": eval_age_008,
    "eval_prov_001": eval_prov_001,
    "eval_prov_002": eval_prov_002,
    "eval_prov_003": eval_prov_003,
    "eval_prov_004": eval_prov_004,
    "eval_prov_005": eval_prov_005,
    "eval_prov_006": eval_prov_006,
    "eval_prov_007": eval_prov_007,
}

_SET_EVALUATORS: Dict[str, SetEvalFn] = {
    "eval_comp_001_set": eval_comp_001_set,
    "eval_comp_002_set": eval_comp_002_set,
    "eval_comp_007_set": eval_comp_007_set,
    "eval_wf_001_set": eval_wf_001_set,
    "eval_wf_002_set": eval_wf_002_set,
    "eval_wf_003_set": eval_wf_003_set,
    "eval_wf_004_set": eval_wf_004_set,
    "eval_wf_005_set": eval_wf_005_set,
    "eval_wf_006_set": eval_wf_006_set,
    "eval_wf_007_set": eval_wf_007_set,
    "eval_wf_008_set": eval_wf_008_set,
    "eval_wf_009_set": eval_wf_009_set,
    "eval_wf_010_set": eval_wf_010_set,
}

_DEF_BY_ID = {d["id"]: d for d in CONTROL_DEFINITIONS}


def get_control_definition(control_id: str) -> Optional[Dict[str, Any]]:
    return _DEF_BY_ID.get(control_id)


def list_executable_definitions() -> List[Dict[str, Any]]:
    return [dict(d) for d in CONTROL_DEFINITIONS if d.get("executable")]


def list_blocked_definitions() -> List[Dict[str, Any]]:
    return [dict(d) for d in CONTROL_DEFINITIONS if not d.get("executable")]


def _population_rows(defn: Dict[str, Any], parties: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    pop = defn.get("population")
    if pop == "consider_parties":
        return _pop_consider(parties)
    if pop == "none":
        return []
    return _pop_all(parties)


def execute_control(
    defn: Dict[str, Any],
    parties: List[Dict[str, Any]],
    *,
    actor: str = "system",
    ctx: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Execute one control definition; returns a run result document."""
    started = time.perf_counter()
    ctx = ctx or {}
    run_id = f"CR-{uuid.uuid4().hex[:10].upper()}"
    base = {
        "id": run_id,
        "control_id": defn["id"],
        "control_version": defn.get("version"),
        "control_title": defn.get("title"),
        "control_group": defn.get("group"),
        "severity": defn.get("severity"),
        "week": "live",
        "run_at": _now(),
        "actor": actor,
        "input_hash": _input_hash(parties),
        "population": defn.get("population"),
        "formula": defn.get("formula"),
        "tolerance": defn.get("tolerance"),
        "executable": bool(defn.get("executable")),
        "mode": defn.get("mode") or "row",
    }

    if not defn.get("executable"):
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        return {
            **base,
            "status": "not_executable",
            "tested": 0,
            "passed": 0,
            "failed": 0,
            "failed_records": [],
            "monetary_exposure": 0.0,
            "duration_ms": elapsed_ms,
            "error": defn.get("blocked_reason") or "No deterministic evaluator registered",
        }

    eval_name = defn.get("evaluator") or ""
    rows = _population_rows(defn, parties)
    failures: List[Dict[str, Any]] = []
    mode = defn.get("mode") or "row"

    if mode == "set":
        fn_set = _SET_EVALUATORS.get(eval_name)
        if not fn_set:
            elapsed_ms = int((time.perf_counter() - started) * 1000)
            return {
                **base,
                "status": "error",
                "tested": 0,
                "passed": 0,
                "failed": 0,
                "failed_records": [],
                "monetary_exposure": 0.0,
                "duration_ms": elapsed_ms,
                "error": f"Missing set evaluator {eval_name}",
            }
        try:
            failures = fn_set(rows, ctx)
        except Exception as exc:  # noqa: BLE001
            elapsed_ms = int((time.perf_counter() - started) * 1000)
            return {
                **base,
                "status": "error",
                "tested": len(rows),
                "passed": 0,
                "failed": 0,
                "failed_records": [],
                "monetary_exposure": 0.0,
                "duration_ms": elapsed_ms,
                "error": str(exc),
            }
        # Set controls: tested = population size (or number of entity checks)
        tested = max(len(rows), len(failures)) if rows else len(failures)
    else:
        fn = _EVALUATORS.get(eval_name)
        if not fn:
            elapsed_ms = int((time.perf_counter() - started) * 1000)
            return {
                **base,
                "status": "error",
                "tested": 0,
                "passed": 0,
                "failed": 0,
                "failed_records": [],
                "monetary_exposure": 0.0,
                "duration_ms": elapsed_ms,
                "error": f"Missing evaluator {eval_name}",
            }
        for party in rows:
            try:
                fail = fn(party, ctx)
            except Exception as exc:  # noqa: BLE001
                fail = _fail(party, f"evaluator_error: {exc}", party.get("total"))
            if fail:
                failures.append(fail)
        tested = len(rows)

    failed = len(failures)
    passed = max(0, tested - failed)
    exposure = float(q2(sum(money(f.get("exposure")) for f in failures)))
    elapsed_ms = int((time.perf_counter() - started) * 1000)

    return {
        **base,
        "status": "executed",
        "tested": tested,
        "passed": passed,
        "failed": failed,
        "failed_records": failures[:200],
        "failed_record_count": failed,
        "monetary_exposure": exposure,
        "duration_ms": elapsed_ms,
        "error": None,
    }


def execute_library(
    library: List[Dict[str, Any]],
    parties: List[Dict[str, Any]],
    *,
    actor: str = "system",
    ctx: Optional[Dict[str, Any]] = None,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """
    Run every control in the UI library.
    Executable IDs use CONTROL_DEFINITIONS; others marked not_executable.
    """
    results: List[Dict[str, Any]] = []
    for item in library:
        cid = item.get("id")
        defn = get_control_definition(cid) if cid else None
        if defn:
            results.append(execute_control(defn, parties, actor=actor, ctx=ctx))
        else:
            results.append(
                execute_control(
                    {
                        "id": cid,
                        "version": "0.0.0",
                        "group": item.get("group"),
                        "title": item.get("title"),
                        "severity": item.get("severity"),
                        "population": "none",
                        "formula": None,
                        "tolerance": None,
                        "executable": False,
                        "blocked_reason": "Evaluator not yet implemented for this control ID",
                    },
                    parties,
                    actor=actor,
                    ctx=ctx,
                )
            )

    executed = [r for r in results if r.get("status") == "executed"]
    summary = {
        "total_controls": len(results),
        "executed": len(executed),
        "not_executable": sum(1 for r in results if r.get("status") == "not_executable"),
        "dependency_blocked": len(list_blocked_definitions()),
        "total_failed": sum(r.get("failed") or 0 for r in executed),
        "total_tested_rows": sum(r.get("tested") or 0 for r in executed),
        "engine_version": "1.2.0",
        "executable_definitions": len(list_executable_definitions()),
    }
    return results, summary
