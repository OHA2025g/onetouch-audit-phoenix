"""Tests for payment recon demo, lease text parse, email config."""
import os
import sys

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from recon_services import seed_recon, run_recon_match, approve_recon_match  # noqa: E402
from lease_services import parse_lease_text, eligibility_from_party  # noqa: E402
from email_services import email_config_status, smtp_configured  # noqa: E402


class TestReconUnit:
    def test_match_proposes_and_no_post(self):
        store = {
            "parties": [{
                "id": "P1", "party": "Acme", "entity": "PP", "tcode": "T1",
                "net_os": 100_000,
            }],
            "recon_invoices": [],
            "recon_receipts": [],
            "recon_matches": [],
        }
        seed_recon(store)
        assert store["recon_invoices"]
        assert store["recon_receipts"]
        created = run_recon_match(store, limit=10)
        assert created
        rec = created[0]
        approve_recon_match(rec, {"email": "cfo@x.com", "role": "CFO"})
        assert rec["status"] == "approved"
        assert rec["posted"] is False


class TestLeaseUnit:
    def test_parse_sd_and_forfeit(self):
        text = (
            "Security deposit of ₹500000 shall be adjusted against dues on brand exit. "
            "Lock-in tenure of 36 months."
        )
        p = parse_lease_text(text)
        assert p["security_deposit"] == 500000
        assert p["tenure_months"] == 36
        assert p["eligible_for_sd_adjust_propose"] is True
        assert p["source"] == "pasted_text_not_ocr"

    def test_eligibility_overcoverage(self):
        party = {"id": "P1", "party": "X", "entity": "PP", "security_deposit": 9e6, "net_os": 1e5, "ia_remark": "", "reason": ""}
        e = eligibility_from_party(party, "")
        assert e["overcoverage"] is True


class TestEmailUnit:
    def test_smtp_status_shape(self):
        st = email_config_status()
        assert "smtp_configured" in st
        assert "note" in st
        assert isinstance(smtp_configured(), bool)


class TestIntegrationAPI:
    def test_recon_run_and_lease_parse(self, session, auth_headers, api_url):
        st = session.get(f"{api_url}/recon/status", headers=auth_headers)
        assert st.status_code == 200
        if st.json().get("enabled"):
            r = session.post(f"{api_url}/recon/run", headers=auth_headers, params={"limit": 10})
            assert r.status_code == 200
            assert "items" in r.json()

        lease = session.post(
            f"{api_url}/sd/lease-parse",
            headers=auth_headers,
            json={
                "text": "Security deposit of Rs. 250000 non-refundable on early exit. Tenure of 24 months.",
            },
        )
        assert lease.status_code == 200
        assert lease.json()["parse"]["security_deposit"] == 250000

        em = session.get(f"{api_url}/config/email", headers=auth_headers)
        assert em.status_code == 200
        assert "smtp_configured" in em.json()
