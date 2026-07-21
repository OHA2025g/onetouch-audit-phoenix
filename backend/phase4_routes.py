"""Phase 4 FastAPI routes — provisions, forecasts, recon stubs."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Callable, Dict, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel

from phase4_services import (
    seed_phase4,
    feature_enabled,
    get_phase4_flags,
    generate_recommendations,
    approve_provision,
    run_forecast_rules,
    golden_provision_checks,
    forecast_backtest_status,
)
from recon_services import (
    seed_recon,
    run_recon_match,
    approve_recon_match,
    reject_recon_match,
    recon_status_payload,
)
from invoice_extract_services import (
    create_extract_from_upload,
    confirm_extract,
    reject_extract,
    ensure_invoice_extract_store,
    summarize_pending_extracts,
)
from abac_services import filter_by_entity

StoreGetter = Callable[[], Dict[str, Any]]
UserDep = Callable[..., dict]
PersistFn = Callable[[], None]


class ProvisionRecommendIn(BaseModel):
    party_id: Optional[str] = None
    limit: int = 40
    min_gap: float = 1.0


class ForecastRunIn(BaseModel):
    as_of: Optional[str] = None


class InvoiceConfirmIn(BaseModel):
    fields: Optional[Dict[str, Any]] = None


class InvoiceRejectIn(BaseModel):
    reason: Optional[str] = None


def build_phase4_router(
    get_store: StoreGetter,
    current_user: UserDep,
    persist: Optional[PersistFn] = None,
) -> APIRouter:
    api = APIRouter(tags=["phase4"])

    def _store() -> Dict[str, Any]:
        s = get_store()
        seed_phase4(s)
        return s

    def _touch():
        if persist:
            persist()

    def _require(flag: str):
        if not feature_enabled(flag):
            raise HTTPException(503, f"Feature disabled: {flag}")

    def _audit(store: Dict[str, Any], user: dict, action: str, entity_type: str, entity_id: str, details: str = ""):
        store.setdefault("audit_trail", []).insert(0, {
            "id": f"AT-{uuid.uuid4().hex[:8].upper()}",
            "at": datetime.now(timezone.utc).isoformat(),
            "actor": user.get("email"),
            "action": action,
            "entity_type": entity_type,
            "entity_id": entity_id,
            "details": details,
            "event": action.replace("_", " ").title(),
        })

    @api.get("/phase4/flags")
    def phase4_flags():
        return {"flags": get_phase4_flags()}

    # ---- Provisions (BR-13) ----
    @api.get("/provisions/recommendations")
    def provisions_list(status: Optional[str] = None, limit: int = 100):
        store = _store()
        items = store["provision_recommendations"]
        if status:
            items = [r for r in items if r.get("status") == status]
        return {
            "items": items[:limit],
            "total": len(items),
            "counts": {
                "proposed": sum(1 for r in store["provision_recommendations"] if r.get("status") == "proposed"),
                "approved": sum(1 for r in store["provision_recommendations"] if r.get("status") == "approved"),
                "rejected": sum(1 for r in store["provision_recommendations"] if r.get("status") == "rejected"),
            },
        }

    @api.post("/provisions/recommend")
    def provisions_recommend(body: ProvisionRecommendIn = ProvisionRecommendIn(), user=Depends(current_user)):
        _require("domain.provisions")
        store = _store()
        created = generate_recommendations(
            store,
            party_id=body.party_id,
            limit=body.limit,
            min_gap=body.min_gap,
            created_by=user.get("email") or "system",
        )
        _audit(store, user, "provisions_recommended", "provision_recommendation", "batch", f"n={len(created)}")
        _touch()
        return {"items": created, "total": len(created)}

    @api.get("/provisions/golden-check")
    def provisions_golden():
        return golden_provision_checks()

    @api.post("/provisions/recommendations/{rid}/approve")
    def provisions_approve(rid: str, user=Depends(current_user)):
        _require("domain.provisions")
        store = _store()
        rec = next((r for r in store["provision_recommendations"] if r["id"] == rid), None)
        if not rec:
            raise HTTPException(404, "Recommendation not found")
        try:
            approve_provision(rec, user)
        except ValueError as e:
            msg = str(e)
            code = 409 if "Already" in msg else 403
            raise HTTPException(code, msg)
        _audit(store, user, "provision_approved", "provision_recommendation", rid, f"gap={rec.get('gap')}")
        _touch()
        return {"recommendation": rec}

    @api.post("/provisions/recommendations/{rid}/reject")
    def provisions_reject(rid: str, user=Depends(current_user)):
        _require("domain.provisions")
        store = _store()
        rec = next((r for r in store["provision_recommendations"] if r["id"] == rid), None)
        if not rec:
            raise HTTPException(404, "Recommendation not found")
        if rec.get("status") != "proposed":
            raise HTTPException(409, f"Cannot reject status={rec.get('status')}")
        rec["status"] = "rejected"
        rec["rejected_by"] = user.get("email")
        rec["rejected_at"] = datetime.now(timezone.utc).isoformat()
        _audit(store, user, "provision_rejected", "provision_recommendation", rid)
        _touch()
        return {"recommendation": rec}

    # ---- Forecast (BR-14) — rules v1 ----
    @api.post("/forecasts/run")
    def forecasts_run(body: ForecastRunIn = ForecastRunIn(), user=Depends(current_user)):
        if not feature_enabled("domain.forecast"):
            raise HTTPException(
                501,
                "Forecast disabled — set OTA_FF_DOMAIN_FORECAST=true when recovery actuals/rules are ready",
            )
        store = _store()
        forecast = run_forecast_rules(store, as_of=body.as_of)
        _audit(store, user, "forecast_run", "forecast", forecast["id"], f"base={forecast['components_total']}")
        _touch()
        return {"forecast": forecast}

    @api.get("/forecasts/latest")
    def forecasts_latest():
        if not feature_enabled("domain.forecast"):
            raise HTTPException(501, "Forecast feature disabled")
        store = _store()
        items = store.get("forecasts") or []
        if not items:
            return {"forecast": None, "message": "No forecast run yet — POST /forecasts/run"}
        return {"forecast": items[0]}

    @api.get("/forecasts")
    def forecasts_list(limit: int = 10):
        if not feature_enabled("domain.forecast"):
            raise HTTPException(501, "Forecast feature disabled")
        store = _store()
        return {"items": (store.get("forecasts") or [])[:limit]}

    @api.get("/forecasts/backtest")
    def forecasts_backtest():
        """Stub until recovery actuals exist — returns skipped status, never invents MAPE."""
        if not feature_enabled("domain.forecast"):
            raise HTTPException(501, "Forecast feature disabled")
        store = _store()
        return forecast_backtest_status(store)

    # ---- Payment recon (BR-08) — demo adapter until ERP/bank ----
    def _require_recon():
        if not feature_enabled("domain.recon"):
            raise HTTPException(
                501,
                "Payment reconciliation disabled — set OTA_FF_DOMAIN_RECON=true "
                "(demo) or wire ERP/bank adapters",
            )

    @api.get("/recon/status")
    def recon_status():
        store = _store()
        seed_phase4(store)
        seed_recon(store)
        return recon_status_payload(store, feature_enabled("domain.recon"))

    @api.get("/recon/invoices")
    def recon_invoices(limit: int = 100, user=Depends(current_user)):
        _require_recon()
        store = _store()
        seed_recon(store)
        items = filter_by_entity(store.get("recon_invoices") or [], user)
        return {"items": items[:limit], "total": len(items)}

    @api.get("/recon/receipts")
    def recon_receipts(limit: int = 100, user=Depends(current_user)):
        _require_recon()
        store = _store()
        seed_recon(store)
        items = filter_by_entity(store.get("recon_receipts") or [], user)
        return {"items": items[:limit], "total": len(items)}

    @api.get("/recon/matches")
    def recon_matches(status: Optional[str] = None, limit: int = 100, user=Depends(current_user)):
        _require_recon()
        store = _store()
        seed_recon(store)
        items = filter_by_entity(store.get("recon_matches") or [], user)
        if status:
            items = [m for m in items if m.get("status") == status]
        return {"items": items[:limit], "total": len(items)}

    @api.post("/recon/run")
    def recon_run(limit: int = 80, user=Depends(current_user)):
        _require_recon()
        store = _store()
        created = run_recon_match(store, limit=limit)
        for m in created:
            if not m.get("created_by") or m.get("created_by") == "system":
                m["created_by"] = user.get("email") or "system"
        _audit(store, user, "recon_match_run", "recon_match", "batch", f"n={len(created)}")
        _touch()
        return {"items": created, "total": len(created)}

    @api.post("/recon/matches/{mid}/approve")
    def recon_approve(mid: str, user=Depends(current_user)):
        _require_recon()
        store = _store()
        rec = next((m for m in store.get("recon_matches") or [] if m["id"] == mid), None)
        if not rec:
            raise HTTPException(404, "Match not found")
        try:
            approve_recon_match(rec, user)
        except ValueError as e:
            msg = str(e)
            code = 409 if "Already" in msg or "Cannot" in msg else 403
            raise HTTPException(code, msg)
        _audit(store, user, "recon_match_approved", "recon_match", mid, f"amt={rec.get('matched_amount')}")
        _touch()
        return {"match": rec}

    @api.post("/recon/matches/{mid}/reject")
    def recon_reject(mid: str, user=Depends(current_user)):
        _require_recon()
        store = _store()
        rec = next((m for m in store.get("recon_matches") or [] if m["id"] == mid), None)
        if not rec:
            raise HTTPException(404, "Match not found")
        try:
            reject_recon_match(rec, user)
        except ValueError as e:
            raise HTTPException(409, str(e))
        _audit(store, user, "recon_match_rejected", "recon_match", mid)
        _touch()
        return {"match": rec}

    # ---- Invoice extract (upload → LLM/fallback → HITL → recon_invoices) ----
    def _require_invoice_extract():
        if not feature_enabled("domain.invoice_extract"):
            raise HTTPException(
                501,
                "Invoice extract disabled — set OTA_FF_DOMAIN_INVOICE_EXTRACT=true",
            )

    @api.get("/invoices/status")
    def invoices_status():
        store = _store()
        ensure_invoice_extract_store(store)
        enabled = feature_enabled("domain.invoice_extract")
        pending = summarize_pending_extracts(store)
        return {
            "enabled": enabled,
            "status": "ready" if enabled else "blocked",
            "detail": (
                "Upload invoice PDF/image → extract fields → confirm into recon queue"
                if enabled
                else "Feature flag domain.invoice_extract is off"
            ),
            "counts": {
                "extracts": pending["total"],
                "pending": pending["pending"],
            },
        }

    @api.post("/invoices/extract")
    async def invoices_extract(
        file: UploadFile = File(...),
        task_id: Optional[str] = Form(None),
        entity: Optional[str] = Form(None),
        user=Depends(current_user),
    ):
        _require_invoice_extract()
        store = _store()
        data = await file.read()
        if not data:
            raise HTTPException(400, "Empty file")
        if len(data) > 8_000_000:
            raise HTTPException(400, "File too large (max 8MB)")
        rec = await create_extract_from_upload(
            store,
            data=data,
            filename=file.filename or "invoice.bin",
            content_type=file.content_type or "application/octet-stream",
            user=user,
            task_id=task_id,
            entity=entity,
        )
        _audit(
            store, user, "invoice_extracted", "invoice_extract", rec["id"],
            f"source={rec.get('extract_source')} file={rec.get('filename')}",
        )
        _touch()
        return {"extract": rec}

    @api.get("/invoices/extracts")
    def invoices_list(status: Optional[str] = None, limit: int = 50, user=Depends(current_user)):
        _require_invoice_extract()
        store = _store()
        ensure_invoice_extract_store(store)
        items = filter_by_entity(store.get("invoice_extracts") or [], user)
        if status:
            items = [e for e in items if e.get("status") == status]
        return {"items": items[:limit], "total": len(items)}

    @api.get("/invoices/extracts/{eid}")
    def invoices_get(eid: str, user=Depends(current_user)):
        _require_invoice_extract()
        store = _store()
        ensure_invoice_extract_store(store)
        rec = next((e for e in store.get("invoice_extracts") or [] if e["id"] == eid), None)
        if not rec:
            raise HTTPException(404, "Extract not found")
        scoped = filter_by_entity([rec], user)
        if not scoped:
            raise HTTPException(403, "Outside entity scope")
        return {"extract": rec}

    @api.post("/invoices/extracts/{eid}/confirm")
    def invoices_confirm(eid: str, body: InvoiceConfirmIn = InvoiceConfirmIn(), user=Depends(current_user)):
        _require_invoice_extract()
        store = _store()
        try:
            result = confirm_extract(store, eid, fields=body.fields, user=user)
        except ValueError as e:
            msg = str(e)
            code = 404 if "not found" in msg.lower() else 409
            raise HTTPException(code, msg)
        inv = result["invoice"]
        _audit(
            store, user, "invoice_extract_confirmed", "invoice_extract", eid,
            f"recon={inv.get('id')} amt={inv.get('amount')}",
        )
        store.setdefault("audit_trail", []).insert(0, {
            "id": f"AT-{uuid.uuid4().hex[:8].upper()}",
            "at": datetime.now(timezone.utc).isoformat(),
            "actor": user.get("email"),
            "event": "Invoice Extract Confirmed",
            "action": "invoice_extract_confirmed",
            "entity_type": "recon_invoice",
            "entity_id": inv.get("id"),
            "details": f"From extract {eid}",
        })
        _touch()
        return result

    @api.post("/invoices/extracts/{eid}/reject")
    def invoices_reject(eid: str, body: InvoiceRejectIn = InvoiceRejectIn(), user=Depends(current_user)):
        _require_invoice_extract()
        store = _store()
        try:
            rec = reject_extract(store, eid, user=user, reason=body.reason or "")
        except ValueError as e:
            msg = str(e)
            code = 404 if "not found" in msg.lower() else 409
            raise HTTPException(code, msg)
        _audit(store, user, "invoice_extract_rejected", "invoice_extract", eid, body.reason or "")
        _touch()
        return {"extract": rec}

    return api
