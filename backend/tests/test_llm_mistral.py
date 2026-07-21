"""
Live Mistral LLM checks — skip unless MISTRAL_API_KEY is available to the API process.

Validates that AI endpoints return model-generated content (not only deterministic fallbacks)
when the key is configured in Docker via backend/.env.
"""
import os
import re

import pytest
import requests

pytestmark = pytest.mark.live_llm


def _api_has_mistral(session, api_url, auth_headers) -> bool:
    """Probe: risk-summary with unique marker; heuristic fallback is predictable."""
    # Use a canary party unlikely to match the exact fallback sentence structure
    party = {
        "party": "MistralProbe Tenant XYZ",
        "net_after_provision": 1234567,
        "risk_band": "Critical",
        "ia_remark": "Probe remark for LLM live path",
    }
    r = session.post(
        f"{api_url}/ai/risk-summary",
        headers=auth_headers,
        json={"party": party},
        timeout=60,
    )
    if r.status_code != 200:
        return False
    summary = (r.json().get("summary") or "").strip()
    # Deterministic fallback always starts with "{party} carries net exposure"
    if summary.startswith("MistralProbe Tenant XYZ carries net exposure"):
        return False
    return len(summary) > 40


@pytest.fixture(scope="module")
def require_mistral(session, api_url, auth_headers):
    if not _api_has_mistral(session, api_url, auth_headers):
        pytest.skip(
            "Mistral not active in running API — set MISTRAL_API_KEY in backend/.env "
            "and recreate the backend container (env_file)."
        )


class TestMistralLive:
    def test_risk_summary_uses_llm(self, session, auth_headers, api_url, require_mistral):
        party = {
            "party": "Alpha Mall Foods Pvt Ltd",
            "entity": "PP",
            "net_after_provision": 5_500_000,
            "risk_band": "Very High",
            "ia_remark": "Under follow-up for aged dues",
            "b_above_730": 2_000_000,
        }
        r = session.post(
            f"{api_url}/ai/risk-summary",
            headers=auth_headers,
            json={"party": party},
            timeout=60,
        )
        assert r.status_code == 200
        summary = r.json()["summary"]
        assert len(summary) > 60
        assert "carries net exposure of ₹" not in summary  # not pure fallback template

    def test_cfo_memo_uses_llm(self, session, auth_headers, api_url, require_mistral):
        r = session.post(
            f"{api_url}/ai/cfo-memo",
            headers=auth_headers,
            json={"context": "Acceptance LLM probe", "metrics": {"note": "live mistral"}},
            timeout=90,
        )
        assert r.status_code == 200
        memo = r.json().get("memo") or ""
        assert len(memo) > 120
        # Fallback memo always starts with this exact header
        assert not memo.startswith("MEMO — RECEIVABLES EXPOSURE & REMEDIATION")

    def test_narrative_insights_shape(self, session, auth_headers, api_url, require_mistral):
        r = session.post(
            f"{api_url}/ai/narrative",
            headers=auth_headers,
            json={"context": "CFO Command Center", "metrics": {}},
            timeout=90,
        )
        assert r.status_code == 200
        body = r.json()
        assert body.get("narrative")
        insights = body.get("insights") or {}
        assert insights.get("headline")
        # LLM or normalized fallback both supply finding lists
        assert isinstance(insights.get("key_findings") or insights.get("priority_actions") or [], list)


class TestMistralFallbackStillSafe:
    """Even without asserting live LLM, endpoints must not 500."""

    def test_ai_endpoints_never_500(self, session, auth_headers, api_url):
        calls = [
            ("/ai/risk-summary", {"party": {"party": "X", "net_after_provision": 1, "risk_band": "High"}}),
            ("/ai/cfo-memo", {}),
            ("/ai/narrative", {"context": "test", "metrics": {}}),
        ]
        for path, payload in calls:
            r = session.post(f"{api_url}{path}", headers=auth_headers, json=payload, timeout=90)
            assert r.status_code == 200, f"{path} → {r.status_code} {r.text[:200]}"
