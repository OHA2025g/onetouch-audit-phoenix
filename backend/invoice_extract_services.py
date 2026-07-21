"""Invoice upload → structured field extraction (Mistral + deterministic fallback).

Adapts the InvoiceSense upload→vision pattern for OneTouch: FastAPI store,
HITL confirm into recon_invoices, no Streamlit/Ollama.
"""
from __future__ import annotations

import base64
import json
import logging
import os
import re
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import httpx

logger = logging.getLogger(__name__)

MISTRAL_KEY = os.environ.get("MISTRAL_API_KEY", "")
MISTRAL_URL = "https://api.mistral.ai/v1/chat/completions"
MISTRAL_MODEL = os.environ.get("MISTRAL_MODEL", "mistral-large-latest")
MISTRAL_VISION_MODEL = os.environ.get("MISTRAL_VISION_MODEL", "pixtral-12b-2409")

FIELD_KEYS = (
    "invoice_number",
    "invoice_date",
    "due_date",
    "vendor_or_issuer",
    "customer_tenant",
    "party_hint",
    "entity_hint",
    "mall_or_property",
    "currency",
    "subtotal",
    "tax_gst",
    "total_amount",
    "line_items",
    "payment_terms",
    "bank_refs",
    "raw_model_text",
    "confidence_overall",
)

EXTRACT_PROMPT = (
    "You are an expert AR invoice extraction agent for an Indian mall operator (Phoenix Mills). "
    "Extract fields from the invoice and respond ONLY as JSON with keys: "
    "invoice_number, invoice_date (ISO YYYY-MM-DD if possible), due_date, "
    "vendor_or_issuer, customer_tenant, party_hint, entity_hint, mall_or_property, "
    "currency (default INR), subtotal (number), tax_gst (number), total_amount (number), "
    "line_items (array of {description, qty, amount}), payment_terms, bank_refs, "
    "confidence_overall (0-1 float). Use null for unknown. Do not invent amounts."
)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8].upper()}"


def empty_fields() -> Dict[str, Any]:
    return {
        "invoice_number": None,
        "invoice_date": None,
        "due_date": None,
        "vendor_or_issuer": None,
        "customer_tenant": None,
        "party_hint": None,
        "entity_hint": None,
        "mall_or_property": None,
        "currency": "INR",
        "subtotal": None,
        "tax_gst": None,
        "total_amount": None,
        "line_items": [],
        "payment_terms": None,
        "bank_refs": None,
        "raw_model_text": "",
        "confidence_overall": 0.0,
    }


def ensure_invoice_extract_store(store: Dict[str, Any]) -> None:
    store.setdefault("invoice_extracts", [])
    store.setdefault("invoice_upload_blobs", {})


def _normalize_fields(raw: Dict[str, Any], raw_text: str = "") -> Dict[str, Any]:
    out = empty_fields()
    if not isinstance(raw, dict):
        out["raw_model_text"] = (raw_text or str(raw))[:4000]
        return out
    for k in FIELD_KEYS:
        if k not in raw:
            continue
        out[k] = raw[k]
    if out.get("line_items") is None:
        out["line_items"] = []
    if not isinstance(out.get("line_items"), list):
        out["line_items"] = []
    for amt_key in ("subtotal", "tax_gst", "total_amount"):
        if out.get(amt_key) is not None:
            try:
                out[amt_key] = float(out[amt_key])
            except (TypeError, ValueError):
                out[amt_key] = None
    try:
        out["confidence_overall"] = float(out.get("confidence_overall") or 0)
    except (TypeError, ValueError):
        out["confidence_overall"] = 0.0
    if not out.get("currency"):
        out["currency"] = "INR"
    if raw_text and not out.get("raw_model_text"):
        out["raw_model_text"] = raw_text[:4000]
    elif out.get("raw_model_text"):
        out["raw_model_text"] = str(out["raw_model_text"])[:4000]
    return out


def extract_text_from_pdf(data: bytes) -> str:
    try:
        from pypdf import PdfReader
        import io

        reader = PdfReader(io.BytesIO(data))
        parts: List[str] = []
        for page in reader.pages[:5]:
            try:
                parts.append(page.extract_text() or "")
            except Exception:
                continue
        return "\n".join(parts).strip()
    except Exception as e:
        logger.warning("PDF text extract failed: %s", e)
        return ""


def fallback_parse_text(text: str) -> Dict[str, Any]:
    """Deterministic heuristics when Mistral is unavailable."""
    fields = empty_fields()
    fields["raw_model_text"] = (text or "")[:4000]
    if not text:
        fields["confidence_overall"] = 0.05
        return fields

    inv = re.search(
        r"(?:invoice\s*(?:no\.?|number|#|num)\s*[:#]?\s*)([A-Z0-9][A-Z0-9\-/]{3,})",
        text,
        re.I,
    )
    if inv:
        fields["invoice_number"] = inv.group(1).strip()

    dates = re.findall(r"\b(20\d{2}[-/]\d{1,2}[-/]\d{1,2})\b", text)
    if dates:
        fields["invoice_date"] = dates[0].replace("/", "-")
        if len(dates) > 1:
            fields["due_date"] = dates[1].replace("/", "-")

    amounts = re.findall(
        r"(?:(?:INR|Rs\.?|₹)\s*)([\d,]+\.?\d*)|([\d,]+\.?\d*)\s*(?:INR|Rs\.?)",
        text,
        re.I,
    )
    nums: List[float] = []
    for a, b in amounts:
        raw = (a or b).replace(",", "")
        try:
            nums.append(float(raw))
        except ValueError:
            continue
    if nums:
        fields["total_amount"] = max(nums)
        fields["confidence_overall"] = 0.45
    else:
        # bare large numbers near "total"
        m = re.search(r"total[^\d]{0,20}([\d,]+\.?\d*)", text, re.I)
        if m:
            try:
                fields["total_amount"] = float(m.group(1).replace(",", ""))
                fields["confidence_overall"] = 0.4
            except ValueError:
                pass

    tenant = re.search(
        r"(?:bill\s*to|tenant|customer|lessee)[:\s]+([A-Za-z0-9 &.\-]{3,60})",
        text,
        re.I,
    )
    if tenant:
        fields["customer_tenant"] = tenant.group(1).strip()
        fields["party_hint"] = fields["customer_tenant"]

    issuer = re.search(
        r"(?:from|issuer|vendor|billed\s*by)[:\s]+([A-Za-z0-9 &.\-]{3,60})",
        text,
        re.I,
    )
    if issuer:
        fields["vendor_or_issuer"] = issuer.group(1).strip()

    if re.search(r"\bGST\b|CGST|SGST|IGST", text, re.I):
        gst = re.search(r"(?:GST|tax)[^\d]{0,15}([\d,]+\.?\d*)", text, re.I)
        if gst:
            try:
                fields["tax_gst"] = float(gst.group(1).replace(",", ""))
            except ValueError:
                pass

    fields["currency"] = "INR"
    if fields["invoice_number"] and fields["total_amount"]:
        fields["confidence_overall"] = max(fields["confidence_overall"], 0.55)
    elif fields["invoice_number"] or fields["total_amount"]:
        fields["confidence_overall"] = max(fields["confidence_overall"], 0.35)
    else:
        fields["confidence_overall"] = max(fields["confidence_overall"], 0.15)
    return fields


async def _mistral_chat(
    messages: list,
    *,
    json_mode: bool = True,
    model: Optional[str] = None,
) -> str:
    if not MISTRAL_KEY:
        return ""
    payload: Dict[str, Any] = {
        "model": model or MISTRAL_MODEL,
        "messages": messages,
        "temperature": 0.1,
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}
    try:
        async with httpx.AsyncClient(timeout=45.0) as client:
            r = await client.post(
                MISTRAL_URL,
                json=payload,
                headers={
                    "Authorization": f"Bearer {MISTRAL_KEY}",
                    "Content-Type": "application/json",
                },
            )
            if r.status_code >= 400:
                logger.warning("Mistral invoice extract %s: %s", r.status_code, r.text[:200])
                return ""
            return r.json()["choices"][0]["message"]["content"]
    except Exception as e:
        logger.error("Mistral invoice extract error: %s", e)
        return ""


async def llm_extract_fields(
    text: str,
    *,
    image_b64: Optional[str] = None,
    media_type: str = "image/jpeg",
) -> Tuple[Dict[str, Any], str]:
    """Returns (fields, source) where source is mistral|mistral_vision|fallback."""
    content: Any
    model = MISTRAL_MODEL
    if image_b64 and not (text and len(text.strip()) > 80):
        model = MISTRAL_VISION_MODEL
        content = [
            {"type": "text", "text": EXTRACT_PROMPT + "\nAnalyze the invoice image."},
            {
                "type": "image_url",
                "image_url": f"data:{media_type};base64,{image_b64}",
            },
        ]
        source = "mistral_vision"
    else:
        snippet = (text or "")[:8000]
        content = EXTRACT_PROMPT + f"\n\nInvoice text:\n{snippet}"
        source = "mistral"

    raw = await _mistral_chat(
        [{"role": "user", "content": content}],
        json_mode=True,
        model=model,
    )
    if raw:
        try:
            parsed = json.loads(raw)
            fields = _normalize_fields(parsed, raw)
            if fields.get("confidence_overall", 0) <= 0:
                fields["confidence_overall"] = 0.7
            return fields, source
        except Exception:
            logger.warning("Failed to parse Mistral invoice JSON")

    return fallback_parse_text(text or ""), "fallback"


def _is_image(content_type: str, filename: str) -> bool:
    ct = (content_type or "").lower()
    fn = (filename or "").lower()
    if ct.startswith("image/"):
        return True
    return any(fn.endswith(ext) for ext in (".png", ".jpg", ".jpeg", ".webp", ".gif"))


def _is_pdf(content_type: str, filename: str) -> bool:
    ct = (content_type or "").lower()
    fn = (filename or "").lower()
    return "pdf" in ct or fn.endswith(".pdf")


async def analyze_invoice_bytes(
    data: bytes,
    *,
    filename: str = "invoice.pdf",
    content_type: str = "application/octet-stream",
) -> Tuple[Dict[str, Any], str, str]:
    """
    Analyze invoice bytes → (fields, extract_source, text_preview).
    """
    text = ""
    image_b64: Optional[str] = None
    media_type = content_type or "application/octet-stream"

    if _is_pdf(content_type, filename):
        text = extract_text_from_pdf(data)
        media_type = "application/pdf"
    elif _is_image(content_type, filename):
        image_b64 = base64.b64encode(data).decode("ascii")
        if "png" in (content_type + filename).lower():
            media_type = "image/png"
        elif "webp" in (content_type + filename).lower():
            media_type = "image/webp"
        else:
            media_type = "image/jpeg"
    else:
        # Treat as text / unknown
        try:
            text = data.decode("utf-8", errors="ignore")
        except Exception:
            text = ""

    fields, source = await llm_extract_fields(text, image_b64=image_b64, media_type=media_type)
    return fields, source, (text or "")[:2000]


def match_party(store: Dict[str, Any], fields: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    hint = (fields.get("party_hint") or fields.get("customer_tenant") or "").strip().lower()
    if not hint:
        return None
    parties = store.get("parties") or []
    for p in parties:
        name = (p.get("party") or "").strip().lower()
        if not name:
            continue
        if hint in name or name in hint:
            return p
    return None


async def create_extract_from_upload(
    store: Dict[str, Any],
    *,
    data: bytes,
    filename: str,
    content_type: str,
    user: Dict[str, Any],
    task_id: Optional[str] = None,
    entity: Optional[str] = None,
) -> Dict[str, Any]:
    ensure_invoice_extract_store(store)
    fields, source, text_preview = await analyze_invoice_bytes(
        data, filename=filename, content_type=content_type
    )
    party = match_party(store, fields)
    if party and not fields.get("entity_hint"):
        fields["entity_hint"] = party.get("entity")
    if party and not fields.get("party_hint"):
        fields["party_hint"] = party.get("party")

    eid = _new_id("IEX")
    # Keep a small blob reference for audit (cap size stored)
    blob_key = eid
    store["invoice_upload_blobs"][blob_key] = {
        "filename": filename,
        "content_type": content_type,
        "size": len(data),
        "stored": len(data) <= 2_000_000,
        "bytes_b64": base64.b64encode(data).decode("ascii") if len(data) <= 2_000_000 else None,
    }

    rec = {
        "id": eid,
        "filename": filename,
        "content_type": content_type,
        "status": "extracted",
        "fields": fields,
        "extract_source": source,
        "text_preview": text_preview,
        "task_id": task_id,
        "entity": entity or fields.get("entity_hint") or (party or {}).get("entity"),
        "party_id": (party or {}).get("id"),
        "party": (party or {}).get("party") or fields.get("customer_tenant"),
        "uploaded_by": user.get("email") or user.get("name") or "system",
        "uploaded_at": _now(),
        "confirmed_at": None,
        "rejected_at": None,
        "recon_invoice_id": None,
        "blob_key": blob_key,
    }
    store["invoice_extracts"].insert(0, rec)
    return rec


def confirm_extract(
    store: Dict[str, Any],
    extract_id: str,
    *,
    fields: Optional[Dict[str, Any]],
    user: Dict[str, Any],
) -> Dict[str, Any]:
    """HITL confirm — upsert into recon_invoices. Never posts ERP."""
    ensure_invoice_extract_store(store)
    store.setdefault("recon_invoices", [])
    rec = next((e for e in store["invoice_extracts"] if e["id"] == extract_id), None)
    if not rec:
        raise ValueError("Extract not found")
    if rec.get("status") == "rejected":
        raise ValueError("Cannot confirm a rejected extract")

    merged = _normalize_fields({**(rec.get("fields") or {}), **(fields or {})})
    rec["fields"] = merged
    party = match_party(store, merged)
    if party:
        rec["party_id"] = party.get("id")
        rec["party"] = party.get("party")
        if not rec.get("entity"):
            rec["entity"] = party.get("entity")
    elif merged.get("customer_tenant"):
        rec["party"] = merged["customer_tenant"]
    if merged.get("entity_hint"):
        rec["entity"] = merged["entity_hint"]

    amount = merged.get("total_amount")
    try:
        amount = float(amount) if amount is not None else 0.0
    except (TypeError, ValueError):
        amount = 0.0

    inv_id = rec.get("recon_invoice_id")
    existing = None
    if inv_id:
        existing = next((i for i in store["recon_invoices"] if i["id"] == inv_id), None)

    invoice_payload = {
        "party_id": rec.get("party_id"),
        "party": rec.get("party") or merged.get("customer_tenant") or "UNKNOWN",
        "entity": rec.get("entity") or merged.get("entity_hint") or "Unknown",
        "tcode": (party or {}).get("tcode") if party else None,
        "invoice_no": merged.get("invoice_number") or f"UP-{extract_id[-8:]}",
        "invoice_date": merged.get("invoice_date") or _now()[:10],
        "due_date": merged.get("due_date"),
        "amount": amount,
        "currency": merged.get("currency") or "INR",
        "open_amount": amount,
        "source": "upload_extract",
        "status": "open",
        "extract_id": extract_id,
        "line_items": merged.get("line_items") or [],
        "tax_gst": merged.get("tax_gst"),
        "subtotal": merged.get("subtotal"),
    }

    if existing:
        existing.update(invoice_payload)
        inv = existing
    else:
        inv = {"id": _new_id("INV"), **invoice_payload}
        store["recon_invoices"].insert(0, inv)
        rec["recon_invoice_id"] = inv["id"]

    rec["status"] = "confirmed"
    rec["confirmed_at"] = _now()
    rec["confirmed_by"] = user.get("email") or user.get("name")
    return {"extract": rec, "invoice": inv}


def reject_extract(
    store: Dict[str, Any],
    extract_id: str,
    *,
    user: Dict[str, Any],
    reason: str = "",
) -> Dict[str, Any]:
    ensure_invoice_extract_store(store)
    rec = next((e for e in store["invoice_extracts"] if e["id"] == extract_id), None)
    if not rec:
        raise ValueError("Extract not found")
    if rec.get("status") == "confirmed":
        raise ValueError("Cannot reject a confirmed extract")
    rec["status"] = "rejected"
    rec["rejected_at"] = _now()
    rec["rejected_by"] = user.get("email") or user.get("name")
    rec["reject_reason"] = reason or ""
    return rec


def link_extract_to_evidence(
    store: Dict[str, Any],
    *,
    evidence: Dict[str, Any],
    extract_id: Optional[str],
) -> Dict[str, Any]:
    """Attach structured invoice fields onto an evidence record."""
    if not extract_id:
        return evidence
    ensure_invoice_extract_store(store)
    rec = next((e for e in store["invoice_extracts"] if e["id"] == extract_id), None)
    if not rec:
        return evidence
    evidence["extract_id"] = extract_id
    evidence["structured"] = rec.get("fields") or {}
    fields = rec.get("fields") or {}
    if not evidence.get("ai_review"):
        evidence["ai_review"] = (
            f"Invoice extract {extract_id}: "
            f"no={fields.get('invoice_number')} total={fields.get('total_amount')} "
            f"tenant={fields.get('customer_tenant')} (source={rec.get('extract_source')})"
        )[:400]
    return evidence


def summarize_pending_extracts(store: Dict[str, Any], limit: int = 20) -> Dict[str, Any]:
    ensure_invoice_extract_store(store)
    items = [e for e in store["invoice_extracts"] if e.get("status") == "extracted"]
    return {
        "pending": len(items),
        "items": items[:limit],
        "total": len(store["invoice_extracts"]),
    }
