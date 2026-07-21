"""
AI governance — prompt registry + response provenance (Loop 17 / Gate 8).

Rules:
- LLMs never calculate authoritative financial values
- Every AI/heuristic narrative response carries provenance
- Keyword/heuristic paths must declare source != mistral
- PII redaction applied before LLM prompts (Loop 28)
"""
from __future__ import annotations

import logging
import os
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import httpx

logger = logging.getLogger(__name__)

# Bump when prompt text or fallback contract changes
PROMPT_REGISTRY: Dict[str, Dict[str, Any]] = {
    "ai.narrative": {
        "version": "1.1.0",
        "title": "CFO narrative insights",
        "money_calc": False,
        "json_mode": True,
    },
    "ai.risk_summary": {
        "version": "1.1.0",
        "title": "Party risk summary",
        "money_calc": False,
        "json_mode": False,
    },
    "ai.cfo_memo": {
        "version": "1.1.0",
        "title": "Audit committee CFO memo",
        "money_calc": False,
        "json_mode": False,
    },
    "ai.evidence_review": {
        "version": "1.1.0",
        "title": "Evidence sufficiency review",
        "money_calc": False,
        "json_mode": True,
    },
    "ai.invoice_extract": {
        "version": "1.0.0",
        "title": "Invoice field extraction",
        "money_calc": False,
        "json_mode": True,
    },
    "rules.reason_classify": {
        "version": "1.1.0",
        "title": "Deterministic reason keyword classification",
        "money_calc": False,
        "json_mode": False,
        "method": "keyword_rules",
    },
    "rules.evidence_heuristic": {
        "version": "1.0.0",
        "title": "Evidence doc-type heuristic (non-LLM)",
        "money_calc": False,
        "method": "keyword_rules",
    },
}

DEFAULT_MODEL = os.environ.get("MISTRAL_MODEL", "mistral-large-latest")
MISTRAL_URL = os.environ.get("MISTRAL_URL", "https://api.mistral.ai/v1/chat/completions")


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def redact_pii(text: str) -> Tuple[str, bool]:
    """
    Strip PII patterns before sending to LLM (Loop 28).
    Returns: (redacted_text, was_redacted)
    """
    if not text:
        return text, False
    
    original = text
    # Email pattern
    text = re.sub(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b', '[EMAIL]', text)
    # Phone-like (Indian mobile 10 digits, or +91...)
    text = re.sub(r'\b(?:\+91[\s-]?)?[6-9]\d{9}\b', '[PHONE]', text)
    # PAN-like (5 letters, 4 digits, 1 letter)
    text = re.sub(r'\b[A-Z]{5}\d{4}[A-Z]\b', '[PAN]', text)
    
    return text, (text != original)


def list_prompts() -> List[Dict[str, Any]]:
    return [
        {"prompt_id": pid, **{k: v for k, v in meta.items()}}
        for pid, meta in sorted(PROMPT_REGISTRY.items())
    ]


def get_prompt(prompt_id: str) -> Dict[str, Any]:
    meta = PROMPT_REGISTRY.get(prompt_id)
    if not meta:
        raise KeyError(prompt_id)
    return {"prompt_id": prompt_id, **meta}


def make_provenance(
    *,
    prompt_id: str,
    source: str,
    model: Optional[str] = None,
    extra: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    source: mistral | mistral_vision | deterministic | heuristic_rules | keyword_rules
    """
    meta = PROMPT_REGISTRY.get(prompt_id) or {}
    prov: Dict[str, Any] = {
        "prompt_id": prompt_id,
        "prompt_version": meta.get("version") or "0.0.0",
        "model": model,
        "source": source,
        "money_calc": bool(meta.get("money_calc", False)),
        "generated_at": _now_iso(),
    }
    if meta.get("method"):
        prov["method"] = meta["method"]
    try:
        from observability import current_trace_context

        trace = current_trace_context()
        if trace.get("trace_id"):
            prov["trace_id"] = trace["trace_id"]
            prov["span_id"] = trace.get("span_id")
    except Exception:
        pass
    if extra:
        prov.update(extra)
    return prov


async def complete_chat(
    messages: list,
    *,
    prompt_id: str,
    json_mode: bool = False,
    model: Optional[str] = None,
) -> Tuple[str, Dict[str, Any]]:
    """
    Call Mistral when keyed; return (content, provenance).
    Empty content ⇒ caller must use deterministic/heuristic path.
    Applies PII redaction before sending prompts (Loop 28).
    """
    key = (os.environ.get("MISTRAL_API_KEY") or "").strip()
    use_model = model or DEFAULT_MODEL
    if not key:
        return "", make_provenance(
            prompt_id=prompt_id,
            source="deterministic",
            model=None,
            extra={"llm_skipped": "no_api_key"},
        )
    
    # Redact PII from all message content before sending
    redacted_messages = []
    pii_found = False
    for msg in messages:
        redacted_msg = dict(msg)
        if "content" in msg and isinstance(msg["content"], str):
            redacted_content, was_redacted = redact_pii(msg["content"])
            redacted_msg["content"] = redacted_content
            pii_found = pii_found or was_redacted
        redacted_messages.append(redacted_msg)

    payload: Dict[str, Any] = {
        "model": use_model,
        "messages": redacted_messages,
        "temperature": 0.2,
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}
    try:
        async with httpx.AsyncClient(timeout=25.0) as client:
            r = await client.post(
                MISTRAL_URL,
                json=payload,
                headers={
                    "Authorization": f"Bearer {key}",
                    "Content-Type": "application/json",
                },
            )
            if r.status_code >= 400:
                logger.warning("Mistral %s: %s", r.status_code, r.text[:200])
                return "", make_provenance(
                    prompt_id=prompt_id,
                    source="deterministic",
                    model=use_model,
                    extra={"llm_error": f"http_{r.status_code}"},
                )
            content = r.json()["choices"][0]["message"]["content"] or ""
            prov_extra = {}
            if pii_found:
                prov_extra["redacted"] = True
            return content, make_provenance(
                prompt_id=prompt_id,
                source="mistral",
                model=use_model,
                extra=prov_extra if prov_extra else None,
            )
    except Exception as exc:
        logger.error("Mistral error: %s", exc)
        return "", make_provenance(
            prompt_id=prompt_id,
            source="deterministic",
            model=use_model,
            extra={"llm_error": "exception"},
        )


def heuristic_evidence_score(
    ev: Dict[str, Any],
    expected_types: str,
) -> Dict[str, Any]:
    """Non-LLM sufficiency estimate — explicitly keyword/heuristic (not LLM)."""
    score = 60
    name = str(ev.get("name") or "").lower()
    dt = str(ev.get("doc_type") or "").lower()
    blob = name + " " + dt
    matched: List[str] = []
    rules = [
        (85, ("legal", "notice", "case", "court"), "legal"),
        (80, ("settlement", "f&f", "approval", "waiver"), "settlement"),
        (78, ("reconciliation", "ledger", "schedule"), "recon"),
        (65, ("email", "call"), "comms"),
    ]
    for sc, kws, label in rules:
        hits = [k for k in kws if k in blob]
        if hits:
            score = sc
            matched = hits
            break
    narrative = (
        f"Heuristic (non-LLM) match against required types ({expected_types}). "
        f"Document looks relevant to '{ev.get('doc_type')}'."
    )
    if matched:
        narrative += f" Matched: {', '.join(matched)}."
    return {
        "score": score,
        "narrative": narrative,
        "matched_keywords": matched,
        "provenance": make_provenance(
            prompt_id="rules.evidence_heuristic",
            source="heuristic_rules",
            model=None,
            extra={"matched_keywords": matched},
        ),
    }


def deterministic_risk_summary(party: Dict[str, Any], fmt_inr_fn) -> str:
    """Grounded fallback — uses formatted exposure, never invents Cr figures."""
    name = party.get("party") or "Party"
    nap = party.get("net_after_provision")
    try:
        nap_fmt = fmt_inr_fn(nap) if nap is not None else "—"
    except Exception:
        nap_fmt = str(nap) if nap is not None else "—"
    band = party.get("risk_band") or "High"
    remark = (party.get("ia_remark") or party.get("reason") or "follow-up required").strip()
    return (
        f"{name} carries net exposure after provision of {nap_fmt} "
        f"with risk band {band}. Status: {remark[:120]}. "
        f"Recommend department-level remediation with evidence closure."
    )
