"""Payment reconciliation — demo invoice/receipt matching (BR-08) until ERP/bank adapters."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone, date, timedelta
from typing import Any, Dict, List, Optional


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8].upper()}"


def _f(x: Any) -> float:
    try:
        return float(x or 0)
    except (TypeError, ValueError):
        return 0.0


def seed_recon(store: Dict[str, Any]) -> None:
    store.setdefault("recon_invoices", [])
    store.setdefault("recon_receipts", [])
    store.setdefault("recon_matches", [])
    ensure_demo_recon(store)


def ensure_demo_recon(store: Dict[str, Any]) -> None:
    """Seed synthetic AR invoices + bank receipts from parties when empty."""
    if store.get("recon_invoices") and store.get("recon_receipts"):
        return
    parties = [
        p for p in (store.get("parties") or [])
        if max(_f(p.get("net_os")), 0) > 1000
    ]
    parties = sorted(parties, key=lambda p: -max(_f(p.get("net_os")), 0))[:40]
    if not parties:
        return

    invoices: List[Dict[str, Any]] = []
    receipts: List[Dict[str, Any]] = []
    as_of = date(2026, 2, 15)
    for i, p in enumerate(parties):
        net = max(_f(p.get("net_os")), 0)
        inv_amt = round(min(net * 0.35, net), 2)
        if inv_amt <= 0:
            continue
        inv_id = _new_id("INV")
        invoices.append({
            "id": inv_id,
            "party_id": p.get("id"),
            "party": p.get("party"),
            "entity": p.get("entity"),
            "tcode": p.get("tcode"),
            "invoice_no": f"AR-{as_of.year}-{1000 + i}",
            "invoice_date": (as_of - timedelta(days=20 + (i % 10))).isoformat(),
            "amount": inv_amt,
            "currency": "INR",
            "open_amount": inv_amt,
            "source": "demo_synthetic",
            "status": "open",
        })
        # Exact match receipt for first 60%; partial/mismatch/unmatched for rest
        if i % 5 != 4:
            factor = 1.0 if i % 5 < 3 else (0.5 if i % 5 == 3 else 1.02)
            r_amt = round(inv_amt * factor, 2)
            receipts.append({
                "id": _new_id("RCP"),
                "party_id": p.get("id") if i % 5 != 3 else None,  # one orphan-ish with amount only
                "party": p.get("party") if i % 5 != 3 else "UNALLOCATED",
                "entity": p.get("entity"),
                "tcode": p.get("tcode"),
                "receipt_ref": f"BNK-{as_of.strftime('%Y%m')}-{2000 + i}",
                "value_date": (as_of - timedelta(days=5 + (i % 7))).isoformat(),
                "amount": r_amt,
                "currency": "INR",
                "unallocated": r_amt,
                "source": "demo_synthetic",
                "status": "open",
            })
        # Extra orphan receipt with no invoice
        if i % 7 == 0:
            receipts.append({
                "id": _new_id("RCP"),
                "party_id": p.get("id"),
                "party": p.get("party"),
                "entity": p.get("entity"),
                "tcode": p.get("tcode"),
                "receipt_ref": f"BNK-ORPH-{3000 + i}",
                "value_date": as_of.isoformat(),
                "amount": round(inv_amt * 0.15, 2),
                "currency": "INR",
                "unallocated": round(inv_amt * 0.15, 2),
                "source": "demo_synthetic",
                "status": "open",
            })

    store["recon_invoices"] = invoices
    store["recon_receipts"] = receipts
    store["recon_matches"] = []


def _amount_close(a: float, b: float, tol_pct: float = 0.01, tol_abs: float = 1.0) -> bool:
    if abs(a - b) <= tol_abs:
        return True
    base = max(abs(a), abs(b), 1.0)
    return abs(a - b) / base <= tol_pct


def run_recon_match(store: Dict[str, Any], limit: int = 80) -> List[Dict[str, Any]]:
    """
    Propose invoice↔receipt matches (party+amount). Does not post to ledger.
    Idempotent: skips receipts/invoices already in proposed/approved matches.
    """
    seed_recon(store)
    used_inv = set()
    used_rcp = set()
    for m in store.get("recon_matches") or []:
        if m.get("status") in ("proposed", "approved", "pending"):
            used_inv.add(m.get("invoice_id"))
            used_rcp.add(m.get("receipt_id"))

    invoices = [i for i in store["recon_invoices"] if i.get("status") == "open" and i["id"] not in used_inv]
    receipts = [r for r in store["recon_receipts"] if r.get("status") == "open" and r["id"] not in used_rcp]
    created: List[Dict[str, Any]] = []

    for inv in invoices:
        if len(created) >= limit:
            break
        best = None
        best_score = 0.0
        for rcp in receipts:
            if rcp["id"] in used_rcp:
                continue
            score = 0.0
            if inv.get("party_id") and inv.get("party_id") == rcp.get("party_id"):
                score += 0.55
            elif (inv.get("party") or "").lower() == (rcp.get("party") or "").lower():
                score += 0.4
            elif inv.get("tcode") and inv.get("tcode") == rcp.get("tcode"):
                score += 0.35
            if _amount_close(_f(inv.get("open_amount") or inv.get("amount")), _f(rcp.get("unallocated") or rcp.get("amount"))):
                score += 0.45
            elif abs(_f(inv.get("amount")) - _f(rcp.get("amount"))) / max(_f(inv.get("amount")), 1) <= 0.5:
                score += 0.2  # partial
            if score > best_score and score >= 0.55:
                best_score = score
                best = rcp
        if not best:
            continue
        inv_amt = _f(inv.get("open_amount") or inv.get("amount"))
        rcp_amt = _f(best.get("unallocated") or best.get("amount"))
        matched_amt = round(min(inv_amt, rcp_amt), 2)
        kind = "exact" if _amount_close(inv_amt, rcp_amt) else "partial"
        rec = {
            "id": _new_id("MTCH"),
            "invoice_id": inv["id"],
            "receipt_id": best["id"],
            "party_id": inv.get("party_id"),
            "party": inv.get("party"),
            "entity": inv.get("entity"),
            "invoice_amount": inv_amt,
            "receipt_amount": rcp_amt,
            "matched_amount": matched_amt,
            "match_kind": kind,
            "confidence": round(min(best_score, 0.99), 3),
            "status": "proposed",
            "posted": False,
            "post_note": "HITL Finance approval only — does not mutate ERP/ledger in OneTouch",
            "source": "demo_matching_v1",
            "created_at": _now(),
            "created_by": "system",
            "approved_by": None,
            "approved_at": None,
        }
        store["recon_matches"].insert(0, rec)
        created.append(rec)
        used_inv.add(inv["id"])
        used_rcp.add(best["id"])

    store["recon_matches"] = store["recon_matches"][:400]
    return created


def approve_recon_match(rec: Dict[str, Any], user: Dict[str, Any]) -> Dict[str, Any]:
    role = user.get("role") or ""
    email = user.get("email") or ""
    allowed = {
        "Finance Controller", "CFO", "Admin", "Group IA Head",
        "Department Head", "Collection Manager", "Team Lead",
    }
    if role not in allowed and user.get("department") not in ("Finance", "Collections"):
        raise ValueError("Role cannot approve recon matches")
    if email and rec.get("created_by") == email and role not in ("CFO", "Admin"):
        raise ValueError("Maker cannot approve own match")
    if rec.get("status") == "approved":
        raise ValueError("Already approved")
    if rec.get("status") not in ("proposed", "pending"):
        raise ValueError(f"Cannot approve status={rec.get('status')}")
    rec["status"] = "approved"
    rec["approved_by"] = email
    rec["approved_at"] = _now()
    rec["posted"] = False
    rec["post_note"] = (
        "Approved HITL — apply cash application in ERP/bank outside OneTouch "
        "(no auto-post of invoice open_amount)"
    )
    return rec


def reject_recon_match(rec: Dict[str, Any], user: Dict[str, Any]) -> Dict[str, Any]:
    if rec.get("status") != "proposed":
        raise ValueError(f"Cannot reject status={rec.get('status')}")
    rec["status"] = "rejected"
    rec["rejected_by"] = user.get("email")
    rec["rejected_at"] = _now()
    return rec


def recon_status_payload(store: Dict[str, Any], enabled: bool) -> Dict[str, Any]:
    seed_recon(store)
    matches = store.get("recon_matches") or []
    return {
        "enabled": enabled,
        "status": "demo" if enabled else "blocked",
        "detail": (
            "Demo synthetic invoices/receipts + rules matching — replace with ERP/bank adapters for production"
            if enabled
            else "Awaiting ERP AR + bank statement adapters (set OTA_FF_DOMAIN_RECON=true to enable demo)"
        ),
        "source": "demo_synthetic",
        "counts": {
            "invoices": len(store.get("recon_invoices") or []),
            "receipts": len(store.get("recon_receipts") or []),
            "matches_proposed": sum(1 for m in matches if m.get("status") == "proposed"),
            "matches_approved": sum(1 for m in matches if m.get("status") == "approved"),
            "matches_rejected": sum(1 for m in matches if m.get("status") == "rejected"),
        },
        "endpoints": [
            "/recon/status", "/recon/invoices", "/recon/receipts",
            "/recon/matches", "/recon/run", "/recon/matches/{id}/approve",
            "/recon/matches/{id}/reject",
        ],
    }
