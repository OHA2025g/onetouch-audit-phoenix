"""Loop 17 — AI provenance (prompt/model version) + keyword-gap closure."""
from __future__ import annotations

import pytest

from ai_governance import (
    PROMPT_REGISTRY,
    deterministic_risk_summary,
    get_prompt,
    heuristic_evidence_score,
    list_prompts,
    make_provenance,
)
from financial_services import REASON_RULE_PACK_VERSION, classify_reason


def test_prompt_registry_has_ai_endpoints():
    ids = {p["prompt_id"] for p in list_prompts()}
    for required in ("ai.narrative", "ai.risk_summary", "ai.cfo_memo", "ai.evidence_review", "rules.reason_classify"):
        assert required in ids
    meta = get_prompt("ai.narrative")
    assert meta["version"]
    assert meta["money_calc"] is False


def test_make_provenance_shape():
    p = make_provenance(prompt_id="ai.risk_summary", source="deterministic", model=None)
    assert p["prompt_id"] == "ai.risk_summary"
    assert p["prompt_version"] == PROMPT_REGISTRY["ai.risk_summary"]["version"]
    assert p["source"] == "deterministic"
    assert p["money_calc"] is False
    assert p["model"] is None
    assert "generated_at" in p


def test_heuristic_evidence_not_labeled_as_mistral():
    out = heuristic_evidence_score(
        {"name": "Court Notice.pdf", "doc_type": "Legal"},
        "legal notice",
    )
    assert out["score"] >= 80
    assert out["provenance"]["source"] == "heuristic_rules"
    assert out["provenance"]["model"] is None
    assert "matched_keywords" in out


def test_deterministic_risk_summary_uses_formatter():
    text = deterministic_risk_summary(
        {"party": "Acme", "net_after_provision": 1_500_000, "risk_band": "Critical", "ia_remark": "litigation"},
        lambda x: f"INR:{x}",
    )
    assert "Acme" in text
    assert "INR:1500000" in text
    assert "Critical" in text
    # No silent ₹L float invention
    assert "/1e5" not in text


def test_classify_reason_expanded_packs():
    gst = classify_reason("GST credit pending on CAM", "")
    assert gst["code"] == "gst_tax"
    assert gst["method"] == "keyword_rules"
    assert gst["rule_pack_version"] == REASON_RULE_PACK_VERSION

    sd = classify_reason("Security deposit refund due", "")
    assert sd["code"] == "security_deposit"

    covid = classify_reason("COVID pandemic lockdown arrears", "")
    assert covid["code"] == "force_majeure"


def test_ai_prompts_api(session, api_url, auth_headers, require_stack):
    r = session.get(f"{api_url}/ai/prompts", headers=auth_headers)
    assert r.status_code == 200, r.text
    prompts = r.json().get("prompts") or []
    assert any(p["prompt_id"] == "ai.narrative" for p in prompts)


def _assert_provenance(body: dict):
    prov = body.get("provenance")
    assert isinstance(prov, dict), body
    assert prov.get("prompt_id")
    assert prov.get("prompt_version")
    assert prov.get("source") in (
        "mistral",
        "mistral_vision",
        "deterministic",
        "heuristic_rules",
        "keyword_rules",
    )
    assert prov.get("money_calc") is False
    assert body.get("prompt_version") == prov.get("prompt_version")


def test_ai_risk_summary_provenance(session, api_url, auth_headers, require_stack):
    r = session.post(
        f"{api_url}/ai/risk-summary",
        headers=auth_headers,
        json={"party": {"party": "X", "net_after_provision": 100000, "risk_band": "High", "ia_remark": "follow-up"}},
        timeout=45,
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body.get("summary")
    _assert_provenance(body)
    if body["provenance"]["source"] == "deterministic":
        assert "after provision" in body["summary"].lower() or "net exposure" in body["summary"].lower()
        assert "₹" + f"{(100000)/1e5:.2f}L" not in body["summary"]


def test_ai_cfo_memo_provenance(session, api_url, auth_headers, require_stack):
    r = session.post(f"{api_url}/ai/cfo-memo", headers=auth_headers, json={}, timeout=45)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body.get("memo")
    _assert_provenance(body)


def test_ai_narrative_provenance(session, api_url, auth_headers, require_stack):
    r = session.post(
        f"{api_url}/ai/narrative",
        headers=auth_headers,
        json={"context": "Loop17", "metrics": {}},
        timeout=45,
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body.get("narrative")
    _assert_provenance(body)
    assert body.get("insights", {}).get("provenance")
