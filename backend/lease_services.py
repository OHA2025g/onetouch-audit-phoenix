"""Lease clause text parser — regex MVP until DMS/OCR pipeline exists (BR-09)."""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional


_AMT = re.compile(
    r"(?:(?:INR|Rs\.?|₹)\s*|#?\s*)([\d,]+(?:\.\d+)?)\s*(?:lakh|lac|cr|crore)?",
    re.I,
)
_SD = re.compile(
    r"(?:security\s*deposit|refundable\s*deposit|SD)\s*(?:of|:|=|-)?\s*"
    r"(?:(?:INR|Rs\.?|₹)\s*)?([\d,]+(?:\.\d+)?)",
    re.I,
)
_TENURE = re.compile(
    r"(?:tenure|lock[- ]?in|term)\s*(?:of|:)?\s*(\d+)\s*(months?|years?|yrs?)",
    re.I,
)
_FORFEIT = re.compile(
    r"(forfeit|non[- ]?refundable|shall\s+not\s+be\s+refunded|adjust(?:ed|ment)?\s+against)",
    re.I,
)
_EXIT = re.compile(
    r"(exit|vacation|handover|fit[- ]?out\s+restoration|brand\s+exit)",
    re.I,
)


def _parse_number(raw: str) -> Optional[float]:
    try:
        return float(str(raw).replace(",", ""))
    except (TypeError, ValueError):
        return None


def parse_lease_text(text: str) -> Dict[str, Any]:
    """
    Extract crude lease signals from pasted clause text (not real OCR).
    Safe for HITL: returns confidence + eligibility hints only.
    """
    text = (text or "").strip()
    findings: List[str] = []
    sd_amt = None
    m = _SD.search(text)
    if m:
        sd_amt = _parse_number(m.group(1))
        findings.append(f"security_deposit≈{sd_amt}")
    tenure_months = None
    tm = _TENURE.search(text)
    if tm:
        n = int(tm.group(1))
        unit = tm.group(2).lower()
        tenure_months = n * 12 if unit.startswith("y") else n
        findings.append(f"tenure_months={tenure_months}")
    forfeit = bool(_FORFEIT.search(text))
    if forfeit:
        findings.append("forfeiture_or_adjust_language")
    exit_language = bool(_EXIT.search(text))
    if exit_language:
        findings.append("exit_handover_language")

    # Eligibility heuristic: SD mentioned + (forfeit/adjust OR exit) → may support adjust propose
    eligible = bool(sd_amt and (forfeit or exit_language))
    confidence = 0.2
    if sd_amt:
        confidence += 0.35
    if tenure_months:
        confidence += 0.15
    if forfeit:
        confidence += 0.2
    if exit_language:
        confidence += 0.15
    confidence = round(min(confidence, 0.95), 2)

    return {
        "method": "regex_lease_text_v1",
        "source": "pasted_text_not_ocr",
        "security_deposit": sd_amt,
        "tenure_months": tenure_months,
        "forfeiture_language": forfeit,
        "exit_language": exit_language,
        "eligible_for_sd_adjust_propose": eligible,
        "confidence": confidence,
        "findings": findings,
        "note": (
            "Not a DMS/OCR extract — paste lease clauses until document store is connected. "
            "Never auto-posts SD; Leasing+Finance HITL still required."
        ),
        "char_count": len(text),
    }


def eligibility_from_party(party: Dict[str, Any], lease_text: str = "") -> Dict[str, Any]:
    parsed = parse_lease_text(lease_text) if lease_text else {
        "method": "party_fields_only",
        "source": "ia_remark_reason",
        "security_deposit": None,
        "tenure_months": None,
        "forfeiture_language": False,
        "exit_language": False,
        "eligible_for_sd_adjust_propose": False,
        "confidence": 0.1,
        "findings": [],
        "note": "Provide lease text for regex parse, or use overcoverage list.",
        "char_count": 0,
    }
    # Enrich from party remark keywords if no paste
    if not lease_text:
        blob = f"{party.get('ia_remark') or ''} {party.get('reason') or ''}"
        rem = parse_lease_text(blob)
        parsed = rem
        parsed["method"] = "party_remark_regex_v1"
        parsed["source"] = "ia_remark_reason"
    current_sd = float(party.get("security_deposit") or 0)
    net_os = float(party.get("net_os") or 0)
    overcoverage = current_sd > max(net_os, 0) and current_sd > 0
    return {
        "party_id": party.get("id"),
        "party": party.get("party"),
        "entity": party.get("entity"),
        "current_sd": current_sd,
        "net_os": net_os,
        "overcoverage": overcoverage,
        "parse": parsed,
        "recommend_action": (
            "propose_sd_adjust" if (parsed.get("eligible_for_sd_adjust_propose") or overcoverage) else "review_manual"
        ),
    }
