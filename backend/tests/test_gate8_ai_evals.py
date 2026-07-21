"""
Gate 8 — AI offline evals (Loop 28).

Offline eval fixtures:
- Assert deterministic memo fallback has no hardcoded Cr figures
- Assert redact_pii removes emails, phone-like, PAN-like patterns
- Assert money_calc field is false on all AI provenance
"""
import pytest
import re
from ai_governance import (
    redact_pii,
    deterministic_risk_summary,
    make_provenance,
    PROMPT_REGISTRY,
)


def test_redact_pii_email():
    """Redact email addresses before LLM prompt."""
    text = "Contact john.doe@example.com for details"
    redacted, was_redacted = redact_pii(text)
    assert was_redacted
    assert "[EMAIL]" in redacted
    assert "@" not in redacted


def test_redact_pii_phone():
    """Redact Indian phone numbers."""
    text = "Call 9876543210 or +91 9876543210"
    redacted, was_redacted = redact_pii(text)
    assert was_redacted
    assert "[PHONE]" in redacted
    assert "9876543210" not in redacted


def test_redact_pii_pan():
    """Redact PAN-like patterns."""
    text = "PAN ABCDE1234F on file"
    redacted, was_redacted = redact_pii(text)
    assert was_redacted
    assert "[PAN]" in redacted
    assert "ABCDE1234F" not in redacted


def test_redact_pii_combined():
    """Multiple PII patterns in one text."""
    text = "Contact jane@corp.com at 8765432109 with PAN XYZAB9876C"
    redacted, was_redacted = redact_pii(text)
    assert was_redacted
    assert "[EMAIL]" in redacted
    assert "[PHONE]" in redacted
    assert "[PAN]" in redacted
    assert "jane@corp.com" not in redacted
    assert "8765432109" not in redacted
    assert "XYZAB9876C" not in redacted


def test_redact_pii_no_pii():
    """No PII → no redaction."""
    text = "Normal business text with no sensitive data"
    redacted, was_redacted = redact_pii(text)
    assert not was_redacted
    assert redacted == text


def test_deterministic_memo_no_hardcoded_cr():
    """Deterministic risk summary fallback must not invent Cr figures."""
    def mock_fmt(v):
        if v is None:
            return "—"
        if v >= 1e7:
            return f"₹{v / 1e7:.2f} Cr"
        return f"₹{v}"
    
    party = {
        "party": "Test Party",
        "net_after_provision": 5_50_00_000,  # 5.5 Cr
        "risk_band": "High",
        "ia_remark": "Pending follow-up",
    }
    
    summary = deterministic_risk_summary(party, mock_fmt)
    # Should use formatted exposure (5.50 Cr), not fabricated text like "10 Cr"
    assert "5.50 Cr" in summary or "5.5 Cr" in summary
    # Should NOT contain hardcoded different Cr figures
    assert "10 Cr" not in summary
    assert "15 Cr" not in summary
    # Must reference actual fields
    assert "High" in summary
    assert party["party"] in summary


def test_deterministic_memo_missing_exposure():
    """Fallback when net_after_provision is None."""
    def mock_fmt(v):
        return "—" if v is None else f"₹{v}"
    
    party = {
        "party": "Missing NAP Party",
        "net_after_provision": None,
        "risk_band": "Very High",
        "ia_remark": "Under review",
    }
    
    summary = deterministic_risk_summary(party, mock_fmt)
    assert "—" in summary
    assert "Missing NAP Party" in summary
    assert "Very High" in summary
    # Must not fabricate numbers when None
    assert not re.search(r'\d+\.?\d* Cr', summary)


def test_provenance_money_calc_false():
    """All AI prompts must have money_calc=false."""
    for prompt_id, meta in PROMPT_REGISTRY.items():
        prov = make_provenance(prompt_id=prompt_id, source="mistral")
        assert prov["money_calc"] is False, f"{prompt_id} must not calculate money"
        assert prov["prompt_id"] == prompt_id
        assert prov["prompt_version"] == meta["version"]


def test_provenance_includes_redacted_flag():
    """When PII redacted, provenance includes redacted=true."""
    prov = make_provenance(
        prompt_id="ai.cfo_memo",
        source="mistral",
        extra={"redacted": True},
    )
    assert prov["redacted"] is True
    assert prov["money_calc"] is False


def test_keyword_heuristic_source():
    """Keyword/heuristic paths must declare source != mistral."""
    # Test heuristic evidence scoring
    prov_heuristic = make_provenance(
        prompt_id="rules.evidence_heuristic",
        source="heuristic_rules",
        model=None,
    )
    assert prov_heuristic["source"] == "heuristic_rules"
    assert prov_heuristic["model"] is None
    assert prov_heuristic["money_calc"] is False
    
    # Test keyword reason classification
    prov_keyword = make_provenance(
        prompt_id="rules.reason_classify",
        source="keyword_rules",
        model=None,
    )
    assert prov_keyword["source"] == "keyword_rules"
    assert prov_keyword["method"] == "keyword_rules"
