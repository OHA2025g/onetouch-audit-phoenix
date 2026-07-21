"""Phase 2 — NBA policy, dunning templates, promise-to-pay helpers."""
from __future__ import annotations

import os
import re
import uuid
from datetime import datetime, timezone, timedelta, date
from typing import Any, Dict, List, Optional

from authz import can_write as _authz_can_write

DEFAULT_TEMPLATES: List[Dict[str, Any]] = [
    {
        "id": "TPL-REMINDER-SOFT",
        "key": "reminder_soft",
        "channel": "in_app",
        "subject": "Friendly reminder — outstanding receivables · {{party}}",
        "body": (
            "Dear Collections / Finance owner,\n\n"
            "This is a soft reminder regarding outstanding receivables for {{party}} "
            "(entity {{entity}}). Residual exposure after provision is {{net_after_provision}}.\n\n"
            "Please confirm payment status or update the promise-to-pay on task {{task_id}}.\n\n"
            "Regards,\nOneTouch Collections"
        ),
        "tokens": ["party", "entity", "net_after_provision", "task_id"],
        "active": True,
    },
    {
        "id": "TPL-PAYMENT-REQUEST",
        "key": "payment_request",
        "channel": "in_app",
        "subject": "Payment request — {{party}} · {{net_after_provision}}",
        "body": (
            "Please arrange payment of outstanding dues for {{party}}.\n"
            "Task: {{task_id}} · SLA {{sla_pct}}% · Escalation {{escalation_level}}.\n"
            "Due focus: residual {{net_after_provision}}."
        ),
        "tokens": ["party", "task_id", "sla_pct", "escalation_level", "net_after_provision"],
        "active": True,
    },
    {
        "id": "TPL-STMT-CONFIRM",
        "key": "stmt_confirm",
        "channel": "in_app",
        "subject": "Statement confirmation — {{party}}",
        "body": (
            "Kindly confirm the outstanding statement for {{party}} ({{entity}}).\n"
            "Net O/s context on file: {{net_after_provision}}.\n"
            "Reply via task {{task_id}} with confirmation or dispute details."
        ),
        "tokens": ["party", "entity", "net_after_provision", "task_id"],
        "active": True,
    },
    {
        "id": "TPL-ESCALATION",
        "key": "escalation",
        "channel": "in_app",
        "subject": "Escalation notice — {{party}} · {{escalation_level}}",
        "body": (
            "This account has been escalated.\n"
            "Party: {{party}} · Task {{task_id}} · SLA {{sla_pct}}% · Level {{escalation_level}}.\n"
            "Residual exposure: {{net_after_provision}}.\n"
            "Immediate owner action and evidence update required."
        ),
        "tokens": ["party", "task_id", "sla_pct", "escalation_level", "net_after_provision"],
        "active": True,
    },
    {
        "id": "TPL-RECON-MEETING",
        "key": "recon_meeting",
        "channel": "in_app",
        "subject": "Reconciliation meeting request — {{party}}",
        "body": (
            "We request a reconciliation discussion for {{party}} ({{entity}}).\n"
            "Please propose a slot and share working papers on task {{task_id}}."
        ),
        "tokens": ["party", "entity", "task_id"],
        "active": True,
    },
    {
        "id": "TPL-DEMAND-DRAFT",
        "key": "demand_letter_draft",
        "channel": "in_app",
        "subject": "DRAFT demand letter — {{party}} (HITL only · not legal send)",
        "body": (
            "[DRAFT — requires Legal approval before any external send]\n\n"
            "Without prejudice. We refer to outstanding dues of {{party}} "
            "totalling residual {{net_after_provision}}.\n"
            "Please treat this as an internal draft linked to task {{task_id}}."
        ),
        "tokens": ["party", "net_after_provision", "task_id"],
        "active": True,
    },
]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8].upper()}"


def _today() -> date:
    return datetime.now(timezone.utc).date()


def _parse_date(s: Any) -> Optional[date]:
    if not s:
        return None
    if isinstance(s, date) and not isinstance(s, datetime):
        return s
    try:
        return datetime.fromisoformat(str(s).replace("Z", "+00:00")).date()
    except Exception:
        try:
            return datetime.strptime(str(s)[:10], "%Y-%m-%d").date()
        except Exception:
            return None


def seed_phase2(store: Dict[str, Any]) -> None:
    store.setdefault("promises", [])
    store.setdefault("communications", [])
    store.setdefault("nba_recommendations", [])
    if not store.get("comm_templates"):
        store["comm_templates"] = [dict(t) for t in DEFAULT_TEMPLATES]


def broken_promise_count(store: Dict[str, Any], party_id: Optional[str] = None, party_name: Optional[str] = None) -> int:
    n = 0
    for p in store.get("promises") or []:
        if p.get("status") != "broken":
            continue
        if party_id and p.get("party_id") == party_id:
            n += 1
        elif party_name and p.get("party") == party_name:
            n += 1
        elif not party_id and not party_name:
            n += 1
    return n


def recommend_nba(
    task: Dict[str, Any],
    party: Optional[Dict[str, Any]] = None,
    store: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Deterministic next-best-action policy (Phase 2)."""
    store = store or {}
    party = party or {}
    sla = float(task.get("sla_consumed_pct") or 0)
    esc = task.get("escalation_level") or "L0"
    evidence = task.get("evidence_uploaded") or []
    rem = (
        (party.get("ia_remark") or "")
        + " "
        + (party.get("reason") or "")
        + " "
        + (task.get("description") or "")
    ).lower()
    reason = (party.get("reason") or "").strip().lower()
    broken = broken_promise_count(store, party_id=party.get("id"), party_name=task.get("party"))
    open_ptp = [
        p for p in (store.get("promises") or [])
        if p.get("status") == "open"
        and (p.get("party_id") == party.get("id") or p.get("task_id") == task.get("id"))
    ]

    action_type = "comment"
    owner_role = task.get("department") or "Collections"
    due_days = 5
    escalation_level = None
    channel = "in_app"
    template_key = "reminder_soft"
    confidence = 0.75
    rationale_parts = []

    if any(k in rem for k in ("litigation", "dispute", "suit", "court")):
        action_type = "route_legal"
        owner_role = "Legal"
        due_days = 3
        template_key = "recon_meeting"
        channel = "in_app"
        confidence = 0.88
        rationale_parts.append("Litigation/dispute language → Legal ownership; avoid soft dunning")
    elif broken >= 1 or (open_ptp and sla >= 75):
        action_type = "escalate"
        escalation_level = "L3" if esc in ("L0", "L1", "L2") else ("L4" if esc == "L3" else esc)
        owner_role = "Team Lead"
        due_days = 1
        template_key = "escalation"
        confidence = 0.9
        rationale_parts.append(f"Broken/open PTP pressure (broken={broken}, open={len(open_ptp)})")
    elif sla >= 100 and esc not in ("L3", "L4", "L5"):
        action_type = "escalate"
        escalation_level = "L3"
        owner_role = "Department Head"
        due_days = 1
        template_key = "escalation"
        confidence = 0.92
        rationale_parts.append("SLA ≥ 100% and escalation below L3")
    elif not evidence and sla >= 75:
        action_type = "request_evidence"
        owner_role = task.get("department") or "Collections"
        due_days = 3
        template_key = "payment_request"
        confidence = 0.86
        rationale_parts.append("Missing evidence with SLA pressure ≥ 75%")
    elif not reason or any(g in reason for g in ("follow-up", "follow up", "wip", "under follow")):
        action_type = "classify_reason"
        owner_role = "Group IA"
        due_days = 2
        template_key = "stmt_confirm"
        confidence = 0.8
        rationale_parts.append("Missing/generic outstanding reason — classify before chase")
    elif sla >= 50:
        action_type = "payment_request"
        owner_role = "Collections"
        due_days = 4
        template_key = "payment_request"
        confidence = 0.78
        rationale_parts.append("Mid-SLA pressure — payment request")
    else:
        action_type = "soft_reminder"
        owner_role = "Collections"
        due_days = 7
        template_key = "reminder_soft"
        confidence = 0.7
        rationale_parts.append("On-track — soft reminder only")

    due_date = (_today() + timedelta(days=due_days)).isoformat()
    rec = {
        "id": _new_id("NBA"),
        "task_id": task.get("id"),
        "party_id": party.get("id"),
        "party": task.get("party") or party.get("party"),
        "action_type": action_type,
        "owner_role": owner_role,
        "due_date": due_date,
        "escalation_level": escalation_level,
        "channel": channel,
        "template_key": template_key,
        "confidence": confidence,
        "rationale": "; ".join(rationale_parts),
        "status": "proposed",
        "created_at": _now(),
    }
    return rec


def render_template(template: Dict[str, Any], ctx: Dict[str, Any]) -> Dict[str, str]:
    subject = template.get("subject") or ""
    body = template.get("body") or ""
    for k, v in ctx.items():
        token = "{{" + k + "}}"
        subject = subject.replace(token, str(v))
        body = body.replace(token, str(v))
    return {"subject": subject, "body": body}


def build_comm_context(task: Optional[Dict[str, Any]], party: Optional[Dict[str, Any]], fmt_inr) -> Dict[str, Any]:
    task = task or {}
    party = party or {}
    fin = task.get("financial") or {}
    nap = fin.get("net_after_provision")
    if nap is None:
        nap = party.get("net_after_provision") or 0
    return {
        "party": task.get("party") or party.get("party") or "—",
        "entity": task.get("entity") or party.get("entity") or "—",
        "task_id": task.get("id") or "—",
        "sla_pct": task.get("sla_consumed_pct") or 0,
        "escalation_level": task.get("escalation_level") or "L0",
        "net_after_provision": fmt_inr(nap) if callable(fmt_inr) else str(nap),
    }


def monitor_promises(store: Dict[str, Any]) -> Dict[str, Any]:
    """Mark open promises past due as broken; return changed ids."""
    seed_phase2(store)
    today = _today()
    newly_broken: List[Dict[str, Any]] = []
    for p in store["promises"]:
        if p.get("status") != "open":
            continue
        due = _parse_date(p.get("promised_date"))
        if due and due < today:
            p["status"] = "broken"
            p["broken_at"] = _now()
            newly_broken.append(p)
    return {
        "scanned": len(store["promises"]),
        "newly_broken": len(newly_broken),
        "items": newly_broken[:50],
    }


# ---------------------------------------------------------------------------
# Feature flags, RBAC helpers, extract, trend, golden fixtures
# ---------------------------------------------------------------------------

FEATURE_FLAG_DEFAULTS = {
    "agents.dunning": True,
    "agents.nba": True,
    "domain.ptp": True,
    "integrations.email_send": False,  # stub queue only until SMTP/Graph
}


def get_feature_flags() -> Dict[str, bool]:
    flags = dict(FEATURE_FLAG_DEFAULTS)
    for key in list(flags.keys()):
        env_key = "OTA_FF_" + key.replace(".", "_").upper()
        raw = os.environ.get(env_key)
        if raw is None:
            continue
        flags[key] = str(raw).strip().lower() in ("1", "true", "yes", "on")
    return flags


def feature_enabled(name: str) -> bool:
    return bool(get_feature_flags().get(name, False))


# Soft SoD for Phase 2 writes (read remains open to authenticated users)
# Read-only roles are owned by authz.READ_ONLY_ROLES (Loop 10).
PHASE2_WRITE_ROLES = {
    "CFO",
    "Admin",
    "Collection Manager",
    "Team Lead",
    "Department Head",
    "Finance Controller",
    "Group IA Head",
    "Delegate",
    "Legal Manager",
}


def can_write_phase2(user: Optional[Dict[str, Any]]) -> bool:
    user = user or {}
    if not _authz_can_write(user):
        return False
    role = user.get("role") or ""
    if role in PHASE2_WRITE_ROLES:
        return True
    if user.get("department") in ("Collections", "Finance", "Internal Audit", "Legal"):
        return True
    return False


def broken_promise_trend(store: Dict[str, Any], days: int = 14) -> Dict[str, Any]:
    """Simple daily counts of broken_at for last N days (for UI sparkline)."""
    seed_phase2(store)
    today = _today()
    buckets = {(today - timedelta(days=i)).isoformat(): 0 for i in range(days - 1, -1, -1)}
    for p in store.get("promises") or []:
        if p.get("status") != "broken":
            continue
        bd = _parse_date(p.get("broken_at") or p.get("promised_date"))
        if not bd:
            continue
        key = bd.isoformat()
        if key in buckets:
            buckets[key] += 1
    series = [{"date": k, "broken": v} for k, v in buckets.items()]
    return {
        "days": days,
        "series": series,
        "total_broken": sum(1 for p in (store.get("promises") or []) if p.get("status") == "broken"),
        "total_open": sum(1 for p in (store.get("promises") or []) if p.get("status") == "open"),
    }


_PTP_DATE_RE = re.compile(
    r"(?:by|on|before)\s+(\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{4}-\d{2}-\d{2})",
    re.I,
)
_PTP_AMT_RE = re.compile(
    r"(?:₹|rs\.?|inr)\s*([\d,]+(?:\.\d+)?)\s*(cr|crore|lakh|lacs|l)?",
    re.I,
)
_PTP_HINT_RE = re.compile(r"\b(promise[sd]?|ptp|will pay|payment by|commit(?:ted|ment)?)\b", re.I)


def extract_ptp_from_comments(
    comments: List[Dict[str, Any]],
    task: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """Keyword extract candidate PTPs from comment text — HITL confirm required."""
    task = task or {}
    out: List[Dict[str, Any]] = []
    for c in comments or []:
        body = c.get("body") or ""
        if not _PTP_HINT_RE.search(body):
            continue
        amount = None
        m_amt = _PTP_AMT_RE.search(body)
        if m_amt:
            raw = float(m_amt.group(1).replace(",", ""))
            unit = (m_amt.group(2) or "").lower()
            if unit in ("cr", "crore"):
                raw *= 10_000_000
            elif unit in ("lakh", "lacs", "l"):
                raw *= 100_000
            amount = raw
        promised_date = None
        m_date = _PTP_DATE_RE.search(body)
        if m_date:
            raw_d = m_date.group(1).replace("/", "-")
            parts = raw_d.split("-")
            try:
                if len(parts[0]) == 4:
                    promised_date = f"{parts[0]}-{parts[1].zfill(2)}-{parts[2].zfill(2)}"
                else:
                    y = parts[2] if len(parts[2]) == 4 else f"20{parts[2]}"
                    promised_date = f"{y}-{parts[1].zfill(2)}-{parts[0].zfill(2)}"
            except Exception:
                promised_date = None
        out.append({
            "id": _new_id("EXT"),
            "task_id": c.get("task_id") or task.get("id"),
            "source": "comment_extract",
            "source_comment_id": c.get("id"),
            "promised_amount": amount,
            "promised_date": promised_date,
            "note": body[:240],
            "confidence": 0.55 if amount and promised_date else 0.35,
            "status": "needs_confirm",
        })
    return out[:20]


# Golden fixtures for NBA policy acceptance (unit-tested)
GOLDEN_NBA_CASES: List[Dict[str, Any]] = [
    {
        "name": "litigation_routes_legal",
        "task": {"id": "G1", "party": "X", "sla_consumed_pct": 40, "escalation_level": "L0",
                 "department": "Collections", "evidence_uploaded": ["a"], "description": ""},
        "party": {"id": "P", "party": "X", "ia_remark": "Under litigation", "reason": "court case"},
        "expect_action": "route_legal",
    },
    {
        "name": "sla_100_escalates",
        "task": {"id": "G2", "party": "Y", "sla_consumed_pct": 110, "escalation_level": "L1",
                 "department": "Collections", "evidence_uploaded": ["a"], "description": ""},
        "party": {"id": "P2", "party": "Y", "ia_remark": "", "reason": "collection follow-up pending"},
        "expect_action": "escalate",
    },
    {
        "name": "missing_evidence_prebreach",
        "task": {"id": "G3", "party": "Z", "sla_consumed_pct": 80, "escalation_level": "L0",
                 "department": "Collections", "evidence_uploaded": [], "description": ""},
        "party": {"id": "P3", "party": "Z", "ia_remark": "", "reason": "awaiting payment confirmation"},
        "expect_action": "request_evidence",
    },
    {
        "name": "generic_reason_classify",
        "task": {"id": "G4", "party": "W", "sla_consumed_pct": 20, "escalation_level": "L0",
                 "department": "Collections", "evidence_uploaded": ["a"], "description": ""},
        "party": {"id": "P4", "party": "W", "ia_remark": "", "reason": "under follow-up"},
        "expect_action": "classify_reason",
    },
]


def run_golden_nba_checks() -> Dict[str, Any]:
    passed = []
    failed = []
    for case in GOLDEN_NBA_CASES:
        rec = recommend_nba(case["task"], case["party"], {"promises": []})
        if rec.get("action_type") == case["expect_action"]:
            passed.append(case["name"])
        else:
            failed.append({
                "name": case["name"],
                "expected": case["expect_action"],
                "got": rec.get("action_type"),
            })
    return {"passed": passed, "failed": failed, "ok": len(failed) == 0}


def phase2_snapshot(store: Dict[str, Any]) -> Dict[str, Any]:
    seed_phase2(store)
    return {
        "_id": "phase2_singleton",
        "updated_at": _now(),
        "promises": list(store.get("promises") or []),
        "communications": list(store.get("communications") or []),
        "nba_recommendations": list(store.get("nba_recommendations") or []),
        "comm_templates": list(store.get("comm_templates") or []),
    }


def apply_phase2_snapshot(store: Dict[str, Any], snap: Dict[str, Any]) -> None:
    if not snap:
        seed_phase2(store)
        return
    store["promises"] = list(snap.get("promises") or [])
    store["communications"] = list(snap.get("communications") or [])
    store["nba_recommendations"] = list(snap.get("nba_recommendations") or [])
    templates = list(snap.get("comm_templates") or [])
    store["comm_templates"] = templates if templates else [dict(t) for t in DEFAULT_TEMPLATES]
