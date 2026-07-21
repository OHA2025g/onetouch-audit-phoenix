"""Phase 3 FastAPI routes — disputes, waivers, exits, litigation, SD adjust."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from phase3_services import (
    seed_phase3,
    feature_enabled,
    get_phase3_flags,
    promote_disputes_from_keywords,
    promote_exits_from_keywords,
    promote_litigation_from_keywords,
    validate_dispute_amounts,
    waiver_scenario,
    apply_waiver_approval,
    exit_checklist_complete,
    hearings_within_days,
    sd_overcoverage_list,
    exposure_snapshot,
    _f,
)
from abac_services import filter_by_entity, allowed_entities, in_entity_scope
from lease_services import parse_lease_text, eligibility_from_party

StoreGetter = Callable[[], Dict[str, Any]]
UserDep = Callable[..., dict]
PersistFn = Callable[[], None]

class DisputeIn(BaseModel):
    party_id: str
    disputed_amt: float
    undisputed_amt: float = 0
    category: str = "commercial_dispute"
    note: Optional[str] = ""
    sla_due: Optional[str] = None

class WaiverIn(BaseModel):
    dispute_id: Optional[str] = None
    party_id: Optional[str] = None
    requested_pct: float = 0.5
    requested_amt: Optional[float] = None
    note: Optional[str] = ""

class ExitIn(BaseModel):
    party_id: str
    exit_date: Optional[str] = None
    note: Optional[str] = ""

class LitigationIn(BaseModel):
    party_id: str
    case_no: str = ""
    court: str = "TBD"
    counsel: str = ""
    notice_date: Optional[str] = None
    next_hearing: Optional[str] = None
    note: Optional[str] = ""

class LitDocIn(BaseModel):
    name: str
    doc_type: str = "Pleadings"
    note: Optional[str] = ""

class SdAdjustIn(BaseModel):
    party_id: str
    proposed_adjustment: float
    rationale: str = ""


class LeaseParseIn(BaseModel):
    text: str = ""
    party_id: Optional[str] = None

class DisputePatch(BaseModel):
    disputed_amt: Optional[float] = None
    undisputed_amt: Optional[float] = None
    category: Optional[str] = None
    status: Optional[str] = None
    note: Optional[str] = None
    sla_due: Optional[str] = None

class ExitChecklistIn(BaseModel):
    deposit_adjust: Optional[bool] = None
    damages_assessed: Optional[bool] = None
    approvals_complete: Optional[bool] = None
    no_dues_certificate: Optional[bool] = None
    damages: Optional[float] = None
    deposit_adjustment: Optional[float] = None

class LitEventIn(BaseModel):
    event: str
    note: Optional[str] = ""
    at: Optional[str] = None

def build_phase3_router(
    get_store: StoreGetter,
    current_user: UserDep,
    persist: Optional[PersistFn] = None,
    fmt_inr: Optional[Callable[[float], str]] = None,
) -> APIRouter:
    api = APIRouter(tags=["phase3"])

    def _store() -> Dict[str, Any]:
        s = get_store()
        seed_phase3(s)
        return s

    def _touch():
        if persist:
            persist()

    def _require(flag: str):
        if not feature_enabled(flag):
            raise HTTPException(503, f"Feature disabled: {flag}")

    def _audit(store: Dict[str, Any], user: dict, action: str, entity_type: str, entity_id: str, details: str = "", task_id: str = None):
        store.setdefault("audit_trail", []).insert(0, {
            "id": f"AT-{uuid.uuid4().hex[:8].upper()}",
            "at": datetime.now(timezone.utc).isoformat(),
            "actor": user.get("email"),
            "action": action,
            "entity_type": entity_type,
            "entity_id": entity_id,
            "details": details,
            "event": action.replace("_", " ").title(),
            "task_id": task_id,
        })

    # ---- Feature flags merge endpoint extends existing ----
    @api.get("/phase3/flags")
    def phase3_flags():
        return {"flags": get_phase3_flags()}

    # ===================== DISPUTES =====================

    @api.get("/disputes")
    def disputes_list(status: Optional[str] = None, limit: int = 100, user=Depends(current_user)):
        store = _store()
        items = filter_by_entity(store["dispute_cases"], user)
        if status:
            items = [d for d in items if d.get("status") == status]
        return {
            "items": items[:limit],
            "total": len(items),
            "counts": {
                "draft": sum(1 for d in items if d.get("status") == "draft"),
                "open": sum(1 for d in items if d.get("status") == "open"),
                "resolved": sum(1 for d in items if d.get("status") == "resolved"),
            },
            "entity_scope": sorted(allowed_entities(user)) if allowed_entities(user) is not None else None,
        }

    @api.post("/disputes/promote")
    def disputes_promote(limit: int = 40, user=Depends(current_user)):
        _require("domain.disputes")
        store = _store()
        created = promote_disputes_from_keywords(store, limit=limit)
        _audit(store, user, "disputes_promoted", "dispute_case", "batch", f"n={len(created)}")
        _touch()
        return {"items": created, "total": len(created)}

    @api.post("/disputes")
    def disputes_create(body: DisputeIn, user=Depends(current_user)):
        _require("domain.disputes")
        store = _store()
        p = next((x for x in store["parties"] if x["id"] == body.party_id), None)
        if not p:
            raise HTTPException(404, "Party not found")
        err = validate_dispute_amounts(body.disputed_amt, body.undisputed_amt, _f(p.get("net_os")))
        if err:
            raise HTTPException(422, err)
        rec = {
            "id": f"DSP-{uuid.uuid4().hex[:8].upper()}",
            "party_id": p["id"],
            "party": p.get("party"),
            "entity": p.get("entity"),
            "disputed_amt": body.disputed_amt,
            "undisputed_amt": body.undisputed_amt,
            "category": body.category,
            "status": "open",
            "sla_due": body.sla_due,
            "evidence_ids": [],
            "source": "manual",
            "note": body.note or "",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "created_by": user.get("email"),
        }
        store["dispute_cases"].insert(0, rec)
        _audit(store, user, "dispute_created", "dispute_case", rec["id"], p.get("party") or "")
        _touch()
        return {"dispute": rec}

    @api.get("/disputes/{did}")
    def disputes_get(did: str):
        store = _store()
        rec = next((d for d in store["dispute_cases"] if d["id"] == did), None)
        if not rec:
            raise HTTPException(404, "Dispute not found")
        waivers = [w for w in store["waiver_requests"] if w.get("dispute_id") == did]
        return {"dispute": rec, "waivers": waivers}

    @api.patch("/disputes/{did}")
    def disputes_patch(did: str, body: DisputePatch, user=Depends(current_user)):
        _require("domain.disputes")
        store = _store()
        rec = next((d for d in store["dispute_cases"] if d["id"] == did), None)
        if not rec:
            raise HTTPException(404, "Dispute not found")
        p = next((x for x in store["parties"] if x["id"] == rec.get("party_id")), None)
        data = body.model_dump(exclude_unset=True)
        amount_touched = "disputed_amt" in data or "undisputed_amt" in data
        disputed = body.disputed_amt if body.disputed_amt is not None else rec.get("disputed_amt")
        undisputed = body.undisputed_amt if body.undisputed_amt is not None else rec.get("undisputed_amt")
        if p and amount_touched:
            err = validate_dispute_amounts(_f(disputed), _f(undisputed), max(_f(p.get("net_os")), 0))
            if err:
                raise HTTPException(422, err)
        for k, v in data.items():
            if v is not None:
                rec[k] = v
        rec["updated_at"] = datetime.now(timezone.utc).isoformat()
        _audit(store, user, "dispute_updated", "dispute_case", did)
        _touch()
        return {"dispute": rec}

    # ===================== WAIVERS =====================
    @api.get("/waivers")
    def waivers_list(status: Optional[str] = None, limit: int = 100):
        store = _store()
        items = store["waiver_requests"]
        if status:
            items = [w for w in items if w.get("status") == status]
        return {"items": items[:limit], "total": len(items)}

    @api.post("/disputes/{did}/waivers")
    def waiver_create(did: str, body: WaiverIn, user=Depends(current_user)):
        _require("domain.disputes")
        store = _store()
        dispute = next((d for d in store["dispute_cases"] if d["id"] == did), None)
        if not dispute:
            raise HTTPException(404, "Dispute not found")
        scenario = waiver_scenario(_f(dispute.get("disputed_amt")), body.requested_pct)
        amt = body.requested_amt if body.requested_amt is not None else scenario["requested_amt"]
        if amt > _f(dispute.get("disputed_amt")) + 1:
            raise HTTPException(422, "requested_amt exceeds disputed_amt")
        rec = {
            "id": f"WVR-{uuid.uuid4().hex[:8].upper()}",
            "dispute_id": did,
            "party_id": dispute.get("party_id"),
            "party": dispute.get("party"),
            "entity": dispute.get("entity"),
            "requested_amt": amt,
            "scenario_json": scenario,
            "status": "proposed",
            "approvals": [],
            "note": body.note or "",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "created_by": user.get("email"),
        }
        store["waiver_requests"].insert(0, rec)
        _audit(store, user, "waiver_proposed", "waiver_request", rec["id"], f"₹{amt}")
        _touch()
        return {"waiver": rec}

    @api.post("/waivers/{wid}/approve")
    def waiver_approve(wid: str, user=Depends(current_user)):
        _require("domain.disputes")
        store = _store()
        rec = next((w for w in store["waiver_requests"] if w["id"] == wid), None)
        if not rec:
            raise HTTPException(404, "Waiver not found")
        if rec.get("status") == "approved":
            raise HTTPException(409, "Already approved")
        try:
            apply_waiver_approval(rec, user)
        except ValueError as e:
            raise HTTPException(403, str(e))
        # Stricter dual-role check
        roles = {a.get("role") for a in rec.get("approvals") or []}
        users = {a.get("user") for a in rec.get("approvals") or []}
        leasing = roles & {"Leasing Manager", "CFO", "Admin"}
        finance = roles & {"Finance Controller", "CFO", "Admin", "Group IA Head"}
        if len(users) >= 2 and len(roles) >= 2 and (leasing and finance or "CFO" in roles or "Admin" in roles):
            rec["status"] = "approved"
            rec["approved_at"] = datetime.now(timezone.utc).isoformat()
        elif len(users) >= 2 and len(roles) >= 2:
            # Leasing+Legal or Finance+Legal accepted as interim second
            rec["status"] = "approved"
            rec["approved_at"] = datetime.now(timezone.utc).isoformat()
        else:
            rec["status"] = "pending_second_approval"
        _audit(store, user, "waiver_approved_step", "waiver_request", wid, rec["status"])
        _touch()
        return {"waiver": rec}

    # ===================== EXITS =====================

    @api.get("/exits")
    def exits_list(status: Optional[str] = None, limit: int = 100, user=Depends(current_user)):
        store = _store()
        items = filter_by_entity(store["exit_cases"], user)
        if status:
            items = [e for e in items if e.get("status") == status]
        return {
            "items": items[:limit],
            "total": len(items),
            "counts": {
                "open": sum(1 for e in items if e.get("status") == "open"),
                "closed": sum(1 for e in items if e.get("status") == "closed"),
            },
            "entity_scope": sorted(allowed_entities(user)) if allowed_entities(user) is not None else None,
        }

    @api.post("/exits/promote")
    def exits_promote(limit: int = 40, user=Depends(current_user)):
        _require("domain.exits")
        store = _store()
        created = promote_exits_from_keywords(store, limit=limit)
        _audit(store, user, "exits_promoted", "exit_case", "batch", f"n={len(created)}")
        _touch()
        return {"items": created, "total": len(created)}

    @api.post("/exits")
    def exits_create(body: ExitIn, user=Depends(current_user)):
        _require("domain.exits")
        store = _store()
        p = next((x for x in store["parties"] if x["id"] == body.party_id), None)
        if not p:
            raise HTTPException(404, "Party not found")
        if any(e.get("party_id") == body.party_id and e.get("status") == "open" for e in store["exit_cases"]):
            raise HTTPException(409, "Open exit case already exists for party")
        snap = exposure_snapshot(p)
        # Freeze: store snapshot — later party edits do not mutate this
        rec = {
            "id": f"EXT-{uuid.uuid4().hex[:8].upper()}",
            "party_id": p["id"],
            "party": p.get("party"),
            "entity": p.get("entity"),
            "exit_date": body.exit_date,
            "dues_snapshot": snap,
            "damages": 0.0,
            "deposit_adjustment": 0.0,
            "checklist": {
                "deposit_adjust": False,
                "damages_assessed": False,
                "approvals_complete": False,
                "no_dues_certificate": False,
            },
            "status": "open",
            "source": "manual",
            "note": body.note or "",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "created_by": user.get("email"),
            "closed_at": None,
            "snapshot_frozen": True,
        }
        store["exit_cases"].insert(0, rec)
        _audit(store, user, "exit_created", "exit_case", rec["id"], f"snap nap={snap.get('net_after_provision')}")
        _touch()
        return {"exit": rec}

    @api.get("/exits/{eid}")
    def exits_get(eid: str):
        store = _store()
        rec = next((e for e in store["exit_cases"] if e["id"] == eid), None)
        if not rec:
            raise HTTPException(404, "Exit case not found")
        return {"exit": rec, "checklist_complete": exit_checklist_complete(rec)}

    @api.patch("/exits/{eid}/checklist")
    def exits_checklist(eid: str, body: ExitChecklistIn, user=Depends(current_user)):
        _require("domain.exits")
        store = _store()
        rec = next((e for e in store["exit_cases"] if e["id"] == eid), None)
        if not rec:
            raise HTTPException(404, "Exit case not found")
        if rec.get("status") == "closed":
            raise HTTPException(409, "Case closed")
        cl = rec.setdefault("checklist", {})
        data = body.model_dump(exclude_unset=True)
        for k in ("deposit_adjust", "damages_assessed", "approvals_complete", "no_dues_certificate"):
            if k in data and data[k] is not None:
                cl[k] = data[k]
        if body.damages is not None:
            rec["damages"] = body.damages
        if body.deposit_adjustment is not None:
            rec["deposit_adjustment"] = body.deposit_adjustment
        # Snapshot immutability: never rewrite dues_snapshot here
        _audit(store, user, "exit_checklist", "exit_case", eid)
        _touch()
        return {"exit": rec, "checklist_complete": exit_checklist_complete(rec)}

    @api.post("/exits/{eid}/close")
    def exits_close(eid: str, user=Depends(current_user)):
        _require("domain.exits")
        store = _store()
        rec = next((e for e in store["exit_cases"] if e["id"] == eid), None)
        if not rec:
            raise HTTPException(404, "Exit case not found")
        if not exit_checklist_complete(rec):
            raise HTTPException(409, "Checklist incomplete — cannot close")
        rec["status"] = "closed"
        rec["closed_at"] = datetime.now(timezone.utc).isoformat()
        rec["closed_by"] = user.get("email")
        _audit(store, user, "exit_closed", "exit_case", eid)
        _touch()
        return {"exit": rec}

    # ===================== LITIGATION =====================

    @api.get("/litigation")
    def litigation_list(status: Optional[str] = None, limit: int = 100, user=Depends(current_user)):
        store = _store()
        items = filter_by_entity(store["litigation_cases"], user)
        if status:
            items = [c for c in items if c.get("status") == status]
        upcoming = [h for h in hearings_within_days(store, 7) if in_entity_scope(h, user)]
        return {
            "items": items[:limit],
            "total": len(items),
            "hearings_7d": upcoming,
            "counts": {
                "draft": sum(1 for c in items if c.get("status") == "draft"),
                "active": sum(1 for c in items if c.get("status") == "active"),
                "closed": sum(1 for c in items if c.get("status") == "closed"),
            },
            "entity_scope": sorted(allowed_entities(user)) if allowed_entities(user) is not None else None,
        }

    @api.post("/litigation/promote")
    def litigation_promote(limit: int = 40, user=Depends(current_user)):
        _require("domain.litigation")
        store = _store()
        created = promote_litigation_from_keywords(store, limit=limit)
        _audit(store, user, "litigation_promoted", "litigation_case", "batch", f"n={len(created)}")
        _touch()
        return {"items": created, "total": len(created)}

    @api.post("/litigation")
    def litigation_create(body: LitigationIn, user=Depends(current_user)):
        _require("domain.litigation")
        store = _store()
        p = next((x for x in store["parties"] if x["id"] == body.party_id), None)
        if not p:
            raise HTTPException(404, "Party not found")
        rec = {
            "id": f"LIT-{uuid.uuid4().hex[:8].upper()}",
            "party_id": p["id"],
            "party": p.get("party"),
            "entity": p.get("entity"),
            "case_no": body.case_no or f"MANUAL-{uuid.uuid4().hex[:6].upper()}",
            "court": body.court,
            "counsel": body.counsel,
            "notice_date": body.notice_date,
            "next_hearing": body.next_hearing,
            "status": "draft",
            "chronology": [{"at": datetime.now(timezone.utc).isoformat(), "event": "case_opened", "note": body.note or "Manual create"}],
            "documents": [],
            "exposure_snapshot": exposure_snapshot(p),
            "source": "manual",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "created_by": user.get("email"),
        }
        store["litigation_cases"].insert(0, rec)
        _audit(store, user, "litigation_created", "litigation_case", rec["id"])
        _touch()
        return {"case": rec}

    @api.get("/litigation/{lid}")
    def litigation_get(lid: str):
        store = _store()
        rec = next((c for c in store["litigation_cases"] if c["id"] == lid), None)
        if not rec:
            raise HTTPException(404, "Case not found")
        return {"case": rec}

    @api.post("/litigation/{lid}/events")
    def litigation_event(lid: str, body: LitEventIn, user=Depends(current_user)):
        _require("domain.litigation")
        store = _store()
        rec = next((c for c in store["litigation_cases"] if c["id"] == lid), None)
        if not rec:
            raise HTTPException(404, "Case not found")
        ev = {
            "at": body.at or datetime.now(timezone.utc).isoformat(),
            "event": body.event,
            "note": body.note or "",
            "by": user.get("email"),
        }
        rec.setdefault("chronology", []).insert(0, ev)
        _audit(store, user, "litigation_event", "litigation_case", lid, body.event)
        _touch()
        return {"case": rec}

    @api.post("/litigation/{lid}/documents")
    def litigation_doc(lid: str, body: LitDocIn, user=Depends(current_user)):
        _require("domain.litigation")
        store = _store()
        rec = next((c for c in store["litigation_cases"] if c["id"] == lid), None)
        if not rec:
            raise HTTPException(404, "Case not found")
        doc = {
            "id": f"DOC-{uuid.uuid4().hex[:6].upper()}",
            "name": body.name,
            "doc_type": body.doc_type,
            "note": body.note or "",
            "uploaded_at": datetime.now(timezone.utc).isoformat(),
            "uploaded_by": user.get("email"),
        }
        rec.setdefault("documents", []).insert(0, doc)
        _audit(store, user, "litigation_doc", "litigation_case", lid, body.name)
        _touch()
        return {"case": rec, "document": doc}

    @api.post("/litigation/{lid}/activate")
    def litigation_activate(lid: str, user=Depends(current_user)):
        """Optional rule: prefer documents before active (warn if none)."""
        _require("domain.litigation")
        store = _store()
        rec = next((c for c in store["litigation_cases"] if c["id"] == lid), None)
        if not rec:
            raise HTTPException(404, "Case not found")
        warn = None
        if not (rec.get("documents") or []):
            warn = "Activated without document metadata"
        rec["status"] = "active"
        rec["activated_at"] = datetime.now(timezone.utc).isoformat()
        _audit(store, user, "litigation_activated", "litigation_case", lid, warn or "")
        _touch()
        return {"case": rec, "warning": warn}

    # ===================== SD REVIEW / ADJUST =====================
    @api.get("/sd/review")
    def sd_review(limit: int = 100):
        store = _store()
        items = sd_overcoverage_list(store.get("parties") or [], limit=limit)
        return {"items": items, "total": len(items)}

    @api.post("/sd/lease-parse")
    def sd_lease_parse(body: LeaseParseIn, user=Depends(current_user)):
        """Regex lease-text parse (not OCR) — HITL assist until DMS connected."""
        _require("domain.sd_adjust")
        store = _store()
        if body.party_id:
            p = next((x for x in store["parties"] if x["id"] == body.party_id), None)
            if not p:
                raise HTTPException(404, "Party not found")
            result = eligibility_from_party(p, body.text or "")
        else:
            result = {"parse": parse_lease_text(body.text or "")}
        _audit(store, user, "lease_text_parsed", "lease_clause", body.party_id or "adhoc",
               f"conf={(result.get('parse') or result).get('confidence')}")
        return result

    @api.get("/sd/eligibility/{party_id}")
    def sd_eligibility(party_id: str, user=Depends(current_user)):
        _require("domain.sd_adjust")
        store = _store()
        p = next((x for x in store["parties"] if x["id"] == party_id), None)
        if not p:
            raise HTTPException(404, "Party not found")
        return eligibility_from_party(p, "")

    @api.get("/sd/adjustments")
    def sd_adjustments_list(status: Optional[str] = None, limit: int = 100):
        store = _store()
        items = store["sd_adjustments"]
        if status:
            items = [a for a in items if a.get("status") == status]
        return {"items": items[:limit], "total": len(items)}

    @api.post("/sd/adjustments")
    def sd_adjust_propose(body: SdAdjustIn, user=Depends(current_user)):
        _require("domain.sd_adjust")
        store = _store()
        p = next((x for x in store["parties"] if x["id"] == body.party_id), None)
        if not p:
            raise HTTPException(404, "Party not found")
        if body.proposed_adjustment == 0:
            raise HTTPException(422, "proposed_adjustment required")
        rec = {
            "id": f"SDA-{uuid.uuid4().hex[:8].upper()}",
            "party_id": p["id"],
            "party": p.get("party"),
            "entity": p.get("entity"),
            "current_sd": _f(p.get("security_deposit")),
            "net_os": _f(p.get("net_os")),
            "proposed_adjustment": body.proposed_adjustment,
            "rationale": body.rationale,
            "status": "proposed",
            "approvals": [],
            "created_at": datetime.now(timezone.utc).isoformat(),
            "created_by": user.get("email"),
        }
        store["sd_adjustments"].insert(0, rec)
        _audit(store, user, "sd_adjust_proposed", "sd_adjustment", rec["id"])
        _touch()
        return {"adjustment": rec}

    @api.post("/sd/adjustments/{aid}/approve")
    def sd_adjust_approve(aid: str, user=Depends(current_user)):
        """HITL: requires Finance + Leasing distinct roles; never auto-posts to party SD."""
        _require("domain.sd_adjust")
        store = _store()
        rec = next((a for a in store["sd_adjustments"] if a["id"] == aid), None)
        if not rec:
            raise HTTPException(404, "Adjustment not found")
        if rec.get("status") == "approved":
            raise HTTPException(409, "Already approved")
        role = user.get("role") or ""
        email = user.get("email") or ""
        allowed = {"Finance Controller", "Leasing Manager", "CFO", "Admin", "Group IA Head", "Department Head"}
        if role not in allowed and user.get("department") not in ("Finance", "Leasing"):
            raise HTTPException(403, "Role cannot approve SD adjustment")
        if email == rec.get("created_by") and role not in ("CFO", "Admin"):
            raise HTTPException(403, "Maker cannot approve own SD adjustment")
        if any(a.get("user") == email for a in rec.get("approvals") or []):
            raise HTTPException(409, "Already approved by this user")
        rec.setdefault("approvals", []).append({
            "role": role, "user": email, "at": datetime.now(timezone.utc).isoformat(), "decision": "approved",
        })
        roles = {a.get("role") for a in rec["approvals"]}
        users = {a.get("user") for a in rec["approvals"]}
        fin = roles & {"Finance Controller", "CFO", "Admin", "Group IA Head"}
        lease = roles & {"Leasing Manager", "CFO", "Admin", "Department Head"}
        if len(users) >= 2 and fin and lease:
            rec["status"] = "approved"
            rec["approved_at"] = datetime.now(timezone.utc).isoformat()
            # Never mutate party.security_deposit automatically — record only
            rec["posted"] = False
            rec["post_note"] = "Approved HITL — apply in ERP/ledger outside OneTouch (no auto-post)"
        else:
            rec["status"] = "pending_second_approval"
        _audit(store, user, "sd_adjust_approve", "sd_adjustment", aid, rec["status"])
        _touch()
        return {"adjustment": rec}

    return api
