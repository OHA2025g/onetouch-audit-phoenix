"""Observation closure timelines, reminders, and auto action-plan tasks."""
from __future__ import annotations

import logging
import os
import re
import uuid
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from email_services import email_config_status, send_email, smtp_configured
from phase2_services import feature_enabled

logger = logging.getLogger(__name__)

ACTION_PLAN_OPEN = "open"
ACTION_PLAN_CLOSED = "closed"
REMINDER_KIND_PENDING_MR = "pending_management_response"
REMINDER_KIND_ACTION_PLAN = "action_plan_due"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_str(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _env_int(name: str, default: int) -> int:
    try:
        return max(0, int(os.environ.get(name, str(default))))
    except (TypeError, ValueError):
        return default


def mr_reminder_days() -> int:
    return _env_int("OTA_OBS_MR_REMINDER_DAYS", 3)


def action_plan_lead_days() -> int:
    return _env_int("OTA_OBS_ACTION_PLAN_LEAD_DAYS", 3)


def parse_target_date(raw: Any) -> Optional[date]:
    """Parse target_date strings: DD-MM-YY, DD-MM-YYYY, YYYY-MM-DD."""
    text = _safe_str(raw)
    if not text:
        return None
    text = text.replace("/", "-").replace(".", "-")
    for fmt in ("%d-%m-%Y", "%Y-%m-%d", "%d-%m-%y", "%d/%m/%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    m = re.match(r"^(\d{1,2})-(\d{1,2})-(\d{2,4})$", text)
    if m:
        d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if y < 100:
            y += 2000
        try:
            return date(y, mo, d)
        except ValueError:
            return None
    return None


def normalize_action_plan_status(raw: Any) -> str:
    value = _safe_str(raw).lower()
    if value in ("closed", "close", "done", "completed"):
        return ACTION_PLAN_CLOSED
    return ACTION_PLAN_OPEN


def apply_workflow_timestamps(
    obs: Dict[str, Any],
    *,
    previous_status: Optional[str] = None,
    now: Optional[str] = None,
) -> Dict[str, Any]:
    """Set sent_to_management_at / returned_to_auditor_at on status transitions."""
    stamp = now or _now_iso()
    status = _safe_str(obs.get("workflow_status")).lower()
    prev = _safe_str(previous_status).lower() if previous_status is not None else ""
    if status == "sent_to_management" and prev != "sent_to_management":
        if not obs.get("sent_to_management_at"):
            obs["sent_to_management_at"] = stamp
    if status == "returned_to_auditor" and prev != "returned_to_auditor":
        if not obs.get("returned_to_auditor_at"):
            obs["returned_to_auditor_at"] = stamp
    if status == "finalized" and not obs.get("returned_to_auditor_at"):
        # Finalized without explicit return still marks closure clock
        obs["returned_to_auditor_at"] = stamp
    return obs


def normalize_management_response(mr_in: Any) -> Dict[str, str]:
    src = mr_in if isinstance(mr_in, dict) else {}
    mr = {
        "incident_fix": _safe_str(src.get("incident_fix")),
        "systemic_fix": _safe_str(src.get("systemic_fix")),
        "person_responsible": _safe_str(src.get("person_responsible")),
        "target_date": _safe_str(src.get("target_date")),
        "owner_email": _safe_str(src.get("owner_email")).lower(),
        "owner_user_id": _safe_str(src.get("owner_user_id")),
        "raw": _safe_str(src.get("raw")),
    }
    if not mr["raw"]:
        parts = []
        if mr["incident_fix"]:
            parts.append(f"Incident Fix:\n{mr['incident_fix']}")
        if mr["systemic_fix"]:
            parts.append(f"Systemic Fix:\n{mr['systemic_fix']}")
        if mr["person_responsible"]:
            parts.append(f"Person Responsible: {mr['person_responsible']}")
        if mr["owner_email"]:
            parts.append(f"Owner email: {mr['owner_email']}")
        if mr["target_date"]:
            parts.append(f"Target date: {mr['target_date']}")
        mr["raw"] = "\n".join(parts)
    return mr


def ensure_closure_fields(obs: Dict[str, Any]) -> Dict[str, Any]:
    """Ensure closure-related fields exist on an observation dict."""
    mr = normalize_management_response(obs.get("management_response"))
    obs["management_response"] = mr
    if "action_plan_status" not in obs or not obs.get("action_plan_status"):
        obs["action_plan_status"] = ACTION_PLAN_OPEN
    else:
        obs["action_plan_status"] = normalize_action_plan_status(obs.get("action_plan_status"))
    obs.setdefault("action_plan_closed_at", None)
    obs.setdefault("action_plan_closed_by", None)
    obs.setdefault("action_task_id", None)
    obs.setdefault("sent_to_management_at", obs.get("sent_to_management_at"))
    obs.setdefault("returned_to_auditor_at", obs.get("returned_to_auditor_at"))
    return obs


def _has_action_plan_text(mr: Dict[str, Any]) -> bool:
    return bool(_safe_str(mr.get("incident_fix")) or _safe_str(mr.get("systemic_fix")))


def _resolve_owner(obs: Dict[str, Any], store: Dict[str, Any]) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    """Return (owner_user_id_or_email, owner_email, display_name)."""
    mr = obs.get("management_response") or {}
    email = _safe_str(mr.get("owner_email")).lower()
    user_id = _safe_str(mr.get("owner_user_id"))
    users = store.get("users") or {}
    # users may be dict keyed by email or list
    user_list: List[Dict[str, Any]] = []
    if isinstance(users, dict):
        user_list = list(users.values())
    elif isinstance(users, list):
        user_list = users

    match = None
    if user_id:
        match = next(
            (
                u for u in user_list
                if _safe_str(u.get("id")) == user_id
                or _safe_str(u.get("email")).lower() == user_id.lower()
            ),
            None,
        )
    if not match and email:
        match = next(
            (u for u in user_list if _safe_str(u.get("email")).lower() == email),
            None,
        )
    if match:
        resolved_email = _safe_str(match.get("email")).lower() or email
        display = _safe_str(match.get("name")) or resolved_email
        owner_key = resolved_email or _safe_str(match.get("id"))
        return owner_key or None, resolved_email or None, display or None
    if email:
        return email, email, _safe_str(mr.get("person_responsible")) or email
    return None, None, None


def ensure_observation_action_task(
    store: Dict[str, Any],
    obs: Dict[str, Any],
    report: Optional[Dict[str, Any]] = None,
    *,
    actor: Optional[str] = None,
) -> Dict[str, Any]:
    """Idempotently create a Task Management task for an observation action plan.

    Creates when workflow is returned_to_auditor/finalized and MR has action-plan
    text + target_date + resolvable owner.
    """
    ensure_closure_fields(obs)
    status = _safe_str(obs.get("workflow_status")).lower()
    if status not in ("returned_to_auditor", "finalized"):
        return {"created": False, "reason": "wrong_status", "observation_id": obs.get("id")}

    existing_id = _safe_str(obs.get("action_task_id"))
    tasks = store.setdefault("tasks", [])
    if existing_id:
        existing = next((t for t in tasks if t.get("id") == existing_id), None)
        if existing:
            return {
                "created": False,
                "reason": "already_linked",
                "task_id": existing_id,
                "observation_id": obs.get("id"),
            }

    mr = obs.get("management_response") or {}
    if not _has_action_plan_text(mr):
        return {"created": False, "reason": "no_action_plan_text", "observation_id": obs.get("id")}
    due = parse_target_date(mr.get("target_date"))
    if not due:
        return {"created": False, "reason": "no_target_date", "observation_id": obs.get("id")}

    owner_key, owner_email, owner_name = _resolve_owner(obs, store)
    if not owner_key and not owner_email:
        return {"created": False, "reason": "no_owner", "observation_id": obs.get("id")}

    report_id = ""
    if report:
        report_id = _safe_str(report.get("id") or report.get("_id"))
    report_id = report_id or _safe_str(obs.get("target_report_id") or obs.get("report_id"))

    # Avoid duplicate tasks for same observation if action_task_id was lost
    dup = next(
        (
            t for t in tasks
            if t.get("observation_id") == obs.get("id")
            and t.get("source") == "audit_observation"
            and _safe_str(t.get("status")).lower() not in ("cancelled", "deleted")
        ),
        None,
    )
    if dup:
        obs["action_task_id"] = dup.get("id")
        return {
            "created": False,
            "reason": "existing_observation_task",
            "task_id": dup.get("id"),
            "observation_id": obs.get("id"),
        }

    new_id = f"TSK-{len(tasks) + 1:05d}"
    title = _safe_str(obs.get("title")) or f"Observation {obs.get('sr_no') or ''}"
    action_bits = []
    if mr.get("incident_fix"):
        action_bits.append(f"Incident Fix:\n{mr['incident_fix']}")
    if mr.get("systemic_fix"):
        action_bits.append(f"Systemic Fix:\n{mr['systemic_fix']}")
    description = "\n\n".join(action_bits) or "Action plan from audit observation"
    if mr.get("person_responsible"):
        description += f"\n\nPerson responsible: {mr['person_responsible']}"

    task = {
        "id": new_id,
        "title": f"Action plan: {title}",
        "description": description,
        "party": owner_name or owner_email or "Management",
        "party_id": None,
        "entity": _safe_str((report or {}).get("entity")) or _safe_str(obs.get("area")),
        "status": "Open",
        "priority": "High" if _safe_str(obs.get("risk_rating")).lower() == "high" else "Medium",
        "severity": "High" if _safe_str(obs.get("risk_rating")).lower() == "high" else "Medium",
        "risk_level": _safe_str(obs.get("risk_rating")) or "Medium",
        "department": "Internal Audit",
        "escalation_level": "L0",
        "sla_consumed_pct": 0,
        "sla_due": due.isoformat(),
        "exception_id": None,
        "tcode": None,
        "financial": {},
        "evidence_required": ["Action plan evidence", "Closure confirmation"],
        "evidence_uploaded": [],
        "evidence_sufficiency_score": 0,
        "current_owner": owner_key or owner_email,
        "owner_email": owner_email,
        "department_head": None,
        "team_lead": None,
        "delegate": None,
        "comments_count": 0,
        "created_from_nba": None,
        "created_at": _now_iso(),
        "source": "audit_observation",
        "observation_id": obs.get("id"),
        "report_id": report_id or None,
        "tags": ["audit_observation", "action_plan"],
        "created_by": actor or "system",
    }
    tasks.insert(0, task)
    store.setdefault("audit_trail", []).append({
        "id": f"AT-{len(store['audit_trail']) + 1:05d}",
        "event": "Task Created from Audit Observation",
        "task_id": new_id,
        "actor": actor or "system",
        "at": _now_iso(),
        "details": f"Observation {obs.get('id')}: {title}",
    })
    obs["action_task_id"] = new_id
    return {
        "created": True,
        "task_id": new_id,
        "observation_id": obs.get("id"),
        "task": task,
        "href": f"/tasks/{new_id}",
    }


def close_action_plan(
    obs: Dict[str, Any],
    *,
    actor: str,
    now: Optional[str] = None,
) -> Dict[str, Any]:
    ensure_closure_fields(obs)
    stamp = now or _now_iso()
    obs["action_plan_status"] = ACTION_PLAN_CLOSED
    obs["action_plan_closed_at"] = stamp
    obs["action_plan_closed_by"] = actor
    return obs


def _parse_iso_date(raw: Any) -> Optional[datetime]:
    text = _safe_str(raw)
    if not text:
        return None
    try:
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        return datetime.fromisoformat(text)
    except ValueError:
        return None


def _auditor_email(obs: Dict[str, Any], report: Optional[Dict[str, Any]]) -> str:
    # Prefer explicit email-looking auditor; otherwise leave blank (CC skipped)
    for candidate in (
        obs.get("auditor_email"),
        (report or {}).get("auditor_email"),
        obs.get("auditor"),
        (report or {}).get("auditor"),
    ):
        val = _safe_str(candidate)
        if "@" in val:
            return val.lower()
    return ""


def _date_bucket(d: Optional[date] = None) -> str:
    return (d or datetime.now(timezone.utc).date()).isoformat()


async def _already_reminded(
    db,
    *,
    observation_id: str,
    reminder_kind: str,
    date_bucket: str,
) -> bool:
    existing = await db.observation_reminders.find_one({
        "observation_id": observation_id,
        "reminder_kind": reminder_kind,
        "date_bucket": date_bucket,
    })
    return bool(existing)


async def _deliver_reminder_email(
    *,
    to_email: str,
    cc_email: str,
    subject: str,
    body: str,
) -> Dict[str, Any]:
    email_flag = feature_enabled("integrations.email_send")
    smtp_ok = smtp_configured()
    delivery: Dict[str, Any] = {
        "email": to_email,
        "cc": cc_email or None,
        "subject": subject,
    }
    if not email_flag:
        delivery["status"] = "queued_email"
        delivery["detail"] = "integrations.email_send=false — held as queued_email"
        return delivery
    if not smtp_ok:
        delivery["status"] = "queued_email"
        delivery["detail"] = "SMTP_HOST not set — held as queued_email"
        return delivery
    # send_email may not support CC; append CC into body and send to owner
    full_body = body
    if cc_email:
        full_body = f"{body}\n\nCC (auditor): {cc_email}"
    ok, detail = send_email(to_email, subject, full_body)
    if cc_email and cc_email.lower() != to_email.lower():
        send_email(cc_email, f"[CC] {subject}", body)
    delivery["status"] = "delivered" if ok else "queued_email"
    delivery["detail"] = detail
    return delivery


def _collect_candidates(report: Dict[str, Any]) -> List[Tuple[Dict[str, Any], Dict[str, Any]]]:
    out = []
    for obs in report.get("observations") or []:
        if isinstance(obs, dict):
            out.append((obs, report))
    return out


async def send_scheduled_observation_closure_reminders(
    db,
    store: Dict[str, Any],
    *,
    source: str = "schedule",
    actor: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Daily job: pending MR reminders + near/overdue action-plan reminders."""
    today = datetime.now(timezone.utc).date()
    mr_days = mr_reminder_days()
    lead_days = action_plan_lead_days()
    bucket = _date_bucket(today)
    actor_email = _safe_str((actor or {}).get("email") or (actor or {}).get("name") or "scheduler")

    sent: List[Dict[str, Any]] = []
    skipped = 0
    scanned = 0

    cursor = db.audit_observation_reports.find({})
    async for report in cursor:
        for obs, rep in _collect_candidates(report):
            scanned += 1
            ensure_closure_fields(obs)
            mr = obs.get("management_response") or {}
            status = _safe_str(obs.get("workflow_status")).lower()
            obs_id = _safe_str(obs.get("id"))
            if not obs_id:
                continue

            owner_key, owner_email, _owner_name = _resolve_owner(obs, store)
            to_email = owner_email or ""
            cc = _auditor_email(obs, rep)

            # Mode 1: pending management response
            if status == "sent_to_management":
                has_mr = bool(_safe_str(mr.get("incident_fix")) or _safe_str(mr.get("systemic_fix")))
                if not has_mr:
                    sent_at = _parse_iso_date(obs.get("sent_to_management_at"))
                    age_ok = False
                    if sent_at:
                        age_ok = (datetime.now(timezone.utc) - sent_at).days >= mr_days
                    elif mr_days == 0:
                        age_ok = True
                    if age_ok and to_email:
                        if await _already_reminded(
                            db,
                            observation_id=obs_id,
                            reminder_kind=REMINDER_KIND_PENDING_MR,
                            date_bucket=bucket,
                        ):
                            skipped += 1
                        else:
                            title = _safe_str(obs.get("title")) or obs_id
                            subject = f"Reminder: Management response pending — {title}"
                            body = (
                                f"Observation: {title}\n"
                                f"Status: Sent to management\n"
                                f"Sent at: {obs.get('sent_to_management_at') or 'n/a'}\n"
                                f"Please provide Incident Fix / Systemic Fix, owner, and target date.\n"
                            )
                            delivery = await _deliver_reminder_email(
                                to_email=to_email,
                                cc_email=cc,
                                subject=subject,
                                body=body,
                            )
                            log_doc = {
                                "_id": f"OBSREM-{uuid.uuid4().hex[:12].upper()}",
                                "observation_id": obs_id,
                                "report_id": _safe_str(rep.get("id") or rep.get("_id")),
                                "reminder_kind": REMINDER_KIND_PENDING_MR,
                                "date_bucket": bucket,
                                "owner_email": to_email,
                                "cc_auditor": cc or None,
                                "deliveries": [delivery],
                                "source": source,
                                "created_at": _now_iso(),
                                "created_by": actor_email,
                                "title": title,
                            }
                            log_doc["id"] = log_doc["_id"]
                            await db.observation_reminders.insert_one(log_doc)
                            sent.append(log_doc)
                    elif age_ok and not to_email:
                        skipped += 1

            # Mode 2: action plan near/overdue
            if normalize_action_plan_status(obs.get("action_plan_status")) == ACTION_PLAN_CLOSED:
                continue
            due = parse_target_date(mr.get("target_date"))
            if not due or not to_email:
                continue
            if status not in ("returned_to_auditor", "finalized", "sent_to_management"):
                # Only remind when an action plan exists (has text + date)
                if not _has_action_plan_text(mr):
                    continue
            elif not _has_action_plan_text(mr):
                continue

            days_until = (due - today).days
            if days_until > lead_days:
                continue
            overdue = days_until < 0
            kind = REMINDER_KIND_ACTION_PLAN
            if await _already_reminded(
                db,
                observation_id=obs_id,
                reminder_kind=kind,
                date_bucket=bucket,
            ):
                skipped += 1
                continue

            title = _safe_str(obs.get("title")) or obs_id
            due_label = "OVERDUE" if overdue else "due soon"
            subject = f"Reminder: Action plan {due_label} — {title}"
            body = (
                f"Observation: {title}\n"
                f"Target date: {due.isoformat()} ({due_label})\n"
                f"Action task: {obs.get('action_task_id') or 'not created yet'}\n"
                f"Please close the action plan or update progress.\n"
            )
            delivery = await _deliver_reminder_email(
                to_email=to_email,
                cc_email=cc,
                subject=subject,
                body=body,
            )
            log_doc = {
                "_id": f"OBSREM-{uuid.uuid4().hex[:12].upper()}",
                "observation_id": obs_id,
                "report_id": _safe_str(rep.get("id") or rep.get("_id")),
                "reminder_kind": kind,
                "date_bucket": bucket,
                "owner_email": to_email,
                "cc_auditor": cc or None,
                "target_date": due.isoformat(),
                "days_until": days_until,
                "overdue": overdue,
                "deliveries": [delivery],
                "source": source,
                "created_at": _now_iso(),
                "created_by": actor_email,
                "title": title,
            }
            log_doc["id"] = log_doc["_id"]
            await db.observation_reminders.insert_one(log_doc)
            sent.append(log_doc)

    if sent:
        store.setdefault("notifications", [])
        store["notifications"].insert(0, {
            "id": f"NOT-{uuid.uuid4().hex[:8].upper()}",
            "type": "Observation Closure Reminder",
            "severity": "Medium",
            "title": f"{len(sent)} observation closure reminder(s) processed",
            "recipients": ["Internal Audit"],
            "created_at": _now_iso(),
            "read": False,
            "body": (
                f"source={source} · scanned={scanned} · sent={len(sent)} · skipped={skipped}"
            ),
        })

    return {
        "status": "ok" if sent else "noop",
        "source": source,
        "scanned": scanned,
        "sent_count": len(sent),
        "skipped": skipped,
        "reminders": [
            {
                "id": r.get("id"),
                "observation_id": r.get("observation_id"),
                "reminder_kind": r.get("reminder_kind"),
                "owner_email": r.get("owner_email"),
            }
            for r in sent
        ],
        "mr_reminder_days": mr_days,
        "action_plan_lead_days": lead_days,
        "message": (
            f"Processed {len(sent)} reminder(s); skipped {skipped}; scanned {scanned} observations"
        ),
    }


async def list_observation_closure_reminders(
    db,
    *,
    observation_id: Optional[str] = None,
    limit: int = 50,
) -> List[Dict[str, Any]]:
    query: Dict[str, Any] = {}
    if observation_id:
        query["observation_id"] = observation_id
    cursor = db.observation_reminders.find(query).sort("created_at", -1).limit(limit)
    out = []
    async for doc in cursor:
        doc.pop("_id", None)
        out.append(doc)
    return out


async def build_closure_tracker_summary(db, store: Dict[str, Any]) -> Dict[str, Any]:
    """Compact hub stats: pending MR, overdue action plans, last reminder run."""
    today = datetime.now(timezone.utc).date()
    pending_mr = 0
    overdue_plans = 0
    open_plans = 0
    with_tasks = 0
    samples_pending: List[Dict[str, Any]] = []
    samples_overdue: List[Dict[str, Any]] = []

    cursor = db.audit_observation_reports.find({})
    async for report in cursor:
        report_id = _safe_str(report.get("id") or report.get("_id"))
        for obs in report.get("observations") or []:
            if not isinstance(obs, dict):
                continue
            ensure_closure_fields(obs)
            mr = obs.get("management_response") or {}
            status = _safe_str(obs.get("workflow_status")).lower()
            title = _safe_str(obs.get("title")) or obs.get("id")
            if status == "sent_to_management" and not (
                _safe_str(mr.get("incident_fix")) or _safe_str(mr.get("systemic_fix"))
            ):
                pending_mr += 1
                if len(samples_pending) < 8:
                    samples_pending.append({
                        "observation_id": obs.get("id"),
                        "report_id": report_id,
                        "title": title,
                        "sent_to_management_at": obs.get("sent_to_management_at"),
                        "owner_email": (mr.get("owner_email") or ""),
                    })
            if normalize_action_plan_status(obs.get("action_plan_status")) != ACTION_PLAN_CLOSED:
                due = parse_target_date(mr.get("target_date"))
                if due and _has_action_plan_text(mr):
                    open_plans += 1
                    if due < today:
                        overdue_plans += 1
                        if len(samples_overdue) < 8:
                            samples_overdue.append({
                                "observation_id": obs.get("id"),
                                "report_id": report_id,
                                "title": title,
                                "target_date": due.isoformat(),
                                "owner_email": (mr.get("owner_email") or ""),
                                "action_task_id": obs.get("action_task_id"),
                            })
            if obs.get("action_task_id"):
                with_tasks += 1

    last = None
    async for doc in db.observation_reminders.find({}).sort("created_at", -1).limit(1):
        doc.pop("_id", None)
        last = doc

    return {
        "pending_management_responses": pending_mr,
        "open_action_plans": open_plans,
        "overdue_action_plans": overdue_plans,
        "linked_tasks": with_tasks,
        "pending_samples": samples_pending,
        "overdue_samples": samples_overdue,
        "last_reminder": last,
        "mr_reminder_days": mr_reminder_days(),
        "action_plan_lead_days": action_plan_lead_days(),
    }
