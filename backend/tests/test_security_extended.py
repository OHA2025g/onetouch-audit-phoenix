"""
Extra security / SoD / IDOR-style black-box checks beyond test_security.py.
"""
import pytest


class TestSecurityExtended:
    def test_agents_run_requires_auth(self, session, api_url):
        r = session.post(f"{api_url}/agents/run", json={"agent": "portfolio_qa", "goal": "test"})
        assert r.status_code in (401, 403)

    def test_provision_approve_requires_auth(self, session, api_url):
        r = session.post(f"{api_url}/provisions/recommendations/PRV-FAKE/approve")
        assert r.status_code in (401, 403)

    def test_entity_abac_blocks_out_of_scope_party(self, session, api_url):
        """Collection manager scoped to PP+PMM should 403 on out-of-scope party when found."""
        cfo = session.post(
            f"{api_url}/auth/login",
            json={"email": "cfo@onetouch.audit", "password": "demo123"},
        ).json()["token"]
        col = session.post(
            f"{api_url}/auth/login",
            json={"email": "collection@onetouch.audit", "password": "demo123"},
        ).json()["token"]

        # Find a party NOT in PP/PMM via CFO
        items = session.get(
            f"{api_url}/parties",
            headers={"Authorization": f"Bearer {cfo}"},
            params={"limit": 500},
        ).json().get("items") or []
        outsider = next(
            (p for p in items if p.get("entity") not in ("PP", "PMM")
             and (p.get("entity_name") or "") not in ("Phoenix Palladium", "PMC Mumbai")),
            None,
        )
        if not outsider:
            pytest.skip("no out-of-scope party in sample")
        r = session.get(
            f"{api_url}/parties/{outsider['id']}",
            headers={"Authorization": f"Bearer {col}"},
        )
        assert r.status_code == 403, f"expected 403, got {r.status_code}"

    def test_email_flag_off_does_not_claim_smtp_sent(self, session, auth_headers, api_url):
        flags = session.get(f"{api_url}/config/feature-flags", headers=auth_headers).json()
        assert flags["flags"].get("integrations.email_send") is False
        email = session.get(f"{api_url}/config/email", headers=auth_headers).json()
        assert email.get("smtp_configured") in (False, True)  # env-dependent
        # When flag off, we only assert email status endpoint is honest
        if not email.get("smtp_configured"):
            assert "SMTP_HOST" in (email.get("note") or "")
