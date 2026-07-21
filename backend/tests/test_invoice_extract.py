"""Invoice extract unit + API tests (fallback without Mistral)."""
import io
import os
import sys

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from invoice_extract_services import (  # noqa: E402
    fallback_parse_text,
    confirm_extract,
    reject_extract,
    ensure_invoice_extract_store,
    empty_fields,
    link_extract_to_evidence,
)
from phase4_services import get_phase4_flags  # noqa: E402
from abac_services import filter_by_entity  # noqa: E402


SAMPLE_TEXT = """
TAX INVOICE
Invoice No: INV-DEMO-9001
Invoice Date: 2026-01-15
Due Date: 2026-02-15
Bill To: Acme Retail India Pvt Ltd
From: Phoenix Malls Property Management
Entity: Phoenix Palladium
Mall: Palladium Mumbai
Subtotal: INR 45000
GST: INR 8100
Total Amount: INR 53100
Payment terms: Net 30
"""


class TestInvoiceExtractUnit:
    def test_flags(self):
        flags = get_phase4_flags()
        assert flags["domain.invoice_extract"] is True
        assert flags["agents.invoice_extract"] is True

    def test_fallback_schema(self):
        fields = fallback_parse_text(SAMPLE_TEXT)
        assert fields["invoice_number"] == "INV-DEMO-9001"
        assert fields["total_amount"] == 53100.0
        assert fields["customer_tenant"]
        assert fields["currency"] == "INR"
        assert 0 < fields["confidence_overall"] <= 1

    def test_empty_fields_keys(self):
        f = empty_fields()
        assert "invoice_number" in f
        assert f["line_items"] == []

    def test_confirm_upserts_recon(self):
        store = {
            "parties": [{
                "id": "P1", "party": "Acme Retail India Pvt Ltd", "entity": "PP", "tcode": "T1",
                "net_os": 100_000,
            }],
            "recon_invoices": [],
            "invoice_extracts": [{
                "id": "IEX-1",
                "status": "extracted",
                "fields": fallback_parse_text(SAMPLE_TEXT),
                "filename": "demo.txt",
                "entity": "PP",
                "party_id": None,
                "party": None,
                "recon_invoice_id": None,
            }],
            "invoice_upload_blobs": {},
            "audit_trail": [],
        }
        ensure_invoice_extract_store(store)
        result = confirm_extract(
            store, "IEX-1",
            fields={"invoice_number": "INV-DEMO-9001", "total_amount": 53100},
            user={"email": "cfo@onetouch.audit", "role": "CFO"},
        )
        assert result["extract"]["status"] == "confirmed"
        assert result["invoice"]["source"] == "upload_extract"
        assert result["invoice"]["amount"] == 53100
        assert result["invoice"]["invoice_no"] == "INV-DEMO-9001"
        assert any(i["source"] == "upload_extract" for i in store["recon_invoices"])

    def test_reject_blocks_confirm(self):
        store = {
            "parties": [],
            "recon_invoices": [],
            "invoice_extracts": [{
                "id": "IEX-2",
                "status": "extracted",
                "fields": empty_fields(),
                "filename": "x.pdf",
            }],
            "invoice_upload_blobs": {},
        }
        reject_extract(store, "IEX-2", user={"email": "cfo@x.com"}, reason="bad scan")
        assert store["invoice_extracts"][0]["status"] == "rejected"
        with pytest.raises(ValueError, match="rejected"):
            confirm_extract(store, "IEX-2", fields={}, user={"email": "cfo@x.com"})

    def test_evidence_link(self):
        store = {
            "invoice_extracts": [{
                "id": "IEX-3",
                "status": "extracted",
                "fields": {"invoice_number": "A1", "total_amount": 10, "customer_tenant": "X"},
                "extract_source": "fallback",
            }],
            "invoice_upload_blobs": {},
        }
        ev = {"name": "inv.pdf", "doc_type": "Invoice"}
        link_extract_to_evidence(store, evidence=ev, extract_id="IEX-3")
        assert ev["extract_id"] == "IEX-3"
        assert ev["structured"]["invoice_number"] == "A1"
        assert "Invoice extract" in (ev.get("ai_review") or "")

    def test_abac_filter_smoke(self):
        items = [
            {"id": "a", "entity": "PP", "party": "A"},
            {"id": "b", "entity": "OTHER", "party": "B"},
        ]
        user = {"role": "Collections Lead", "entities": ["PP"]}
        scoped = filter_by_entity(items, user)
        assert all(i["entity"] == "PP" for i in scoped)


class TestInvoiceExtractAPI:
    def test_status_and_upload_confirm(self, session, auth_headers, api_url):
        st = session.get(f"{api_url}/invoices/status", headers=auth_headers)
        assert st.status_code == 200
        body = st.json()
        assert "enabled" in body
        if not body.get("enabled"):
            pytest.skip("domain.invoice_extract disabled")

        fixture = os.path.join(os.path.dirname(__file__), "fixtures", "sample_invoice.txt")
        with open(fixture, "rb") as f:
            files = {"file": ("sample_invoice.txt", f, "text/plain")}
            # Session defaults to JSON content-type — clear it for multipart
            headers = {
                "Authorization": auth_headers["Authorization"],
                "Content-Type": None,
            }
            up = session.post(f"{api_url}/invoices/extract", headers=headers, files=files)
        assert up.status_code == 200, up.text
        extract = up.json()["extract"]
        assert extract["status"] == "extracted"
        assert extract["fields"]["invoice_number"] or extract["fields"]["total_amount"] is not None or extract["extract_source"]

        eid = extract["id"]
        fields = dict(extract.get("fields") or {})
        fields["invoice_number"] = fields.get("invoice_number") or "INV-API-1"
        fields["total_amount"] = fields.get("total_amount") or 1000
        conf = session.post(
            f"{api_url}/invoices/extracts/{eid}/confirm",
            headers=auth_headers,
            json={"fields": fields},
        )
        assert conf.status_code == 200, conf.text
        assert conf.json()["invoice"]["source"] == "upload_extract"
        assert conf.json()["extract"]["status"] == "confirmed"

        listed = session.get(f"{api_url}/invoices/extracts", headers=auth_headers)
        assert listed.status_code == 200
        assert any(e["id"] == eid for e in listed.json()["items"])

    def test_agent_run(self, session, auth_headers, api_url):
        r = session.post(
            f"{api_url}/agents/run",
            headers=auth_headers,
            json={"agent": "invoice_extract", "goal": "Summarise pending extracts", "params": {}},
        )
        assert r.status_code == 200, r.text
        run = r.json()["run"]
        assert run.get("agent") == "invoice_extract"
        assert run.get("status") in ("completed", "awaiting_approval", "blocked")

    def test_flag_shape(self, session, auth_headers, api_url):
        r = session.get(f"{api_url}/config/feature-flags", headers=auth_headers)
        assert r.status_code == 200
        flags = r.json().get("flags") or {}
        assert "domain.invoice_extract" in flags
        assert "agents.invoice_extract" in flags
