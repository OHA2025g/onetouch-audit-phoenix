"""
Security testing — auth enforcement, token validation, injection resilience.
"""
import pytest


class TestAuthentication:
    def test_protected_endpoints_reject_no_token(self, session, api_url):
        """Endpoints that enforce JWT auth must reject anonymous calls."""
        endpoints = [
            ("GET", f"{api_url}/auth/me"),
            ("POST", f"{api_url}/ingestion/session"),
            ("GET", f"{api_url}/dashboard/cfo"),
            ("GET", f"{api_url}/tasks"),
        ]
        for method, url in endpoints:
            r = session.request(method, url)
            assert r.status_code in (401, 403), f"{method} {url} returned {r.status_code}"

    def test_read_endpoints_require_auth(self, session, api_url):
        """Loop 9: former public read APIs now require auth."""
        r = session.get(f"{api_url}/dashboard/cfo")
        assert r.status_code == 401

    def test_invalid_token_on_protected_route(self, session, api_url):
        headers = {"Authorization": "Bearer invalid.token.here", "Content-Type": "application/json"}
        r = session.get(f"{api_url}/auth/me", headers=headers)
        assert r.status_code in (401, 403)

    def test_login_no_password_leak(self, session, api_url):
        r = session.post(f"{api_url}/auth/login", json={"email": "cfo@onetouch.audit", "password": "wrong"})
        assert r.status_code in (400, 401, 403)
        assert "demo123" not in r.text.lower()

    def test_users_list_no_password_field(self, session, auth_headers, api_url):
        r = session.get(f"{api_url}/auth/users", headers=auth_headers)
        assert r.status_code == 200
        for u in r.json().get("users", []):
            assert "password" not in u


class TestInputValidation:
    def test_invalid_party_id(self, session, auth_headers, api_url):
        r = session.get(f"{api_url}/parties/INVALID-ID-99999", headers=auth_headers)
        assert r.status_code == 404

    def test_invalid_upload_type(self, session, auth_headers, api_url):
        r = session.post(f"{api_url}/ingestion/session", headers=auth_headers)
        sid = r.json()["session_id"]
        r2 = session.post(
            f"{api_url}/ingestion/upload/{sid}",
            headers={"Authorization": auth_headers["Authorization"]},
            files={"file": ("test.xlsx", b"not-excel", "application/octet-stream")},
            data={"file_type": "invalid_type"},
        )
        assert r2.status_code in (400, 422)

    def test_sql_injection_search_party(self, session, auth_headers, api_url):
        payload = "'; DROP TABLE parties; --"
        r = session.get(f"{api_url}/parties", params={"search": payload}, headers=auth_headers)
        assert r.status_code == 200
        r2 = session.get(f"{api_url}/parties", headers=auth_headers)
        assert r2.status_code == 200
