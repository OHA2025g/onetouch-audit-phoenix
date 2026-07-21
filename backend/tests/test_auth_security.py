"""Auth hardening unit tests."""
import os
import sys

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from auth_security import verify_password, make_token, parse_token, demo_mode_enabled  # noqa: E402


class TestAuthSecurity:
    def test_verify_password_from_env(self, monkeypatch):
        monkeypatch.setenv("DEMO_PASSWORD", "test-secret-xyz")
        monkeypatch.delenv("DEMO_PASSWORD_HASH", raising=False)
        # reset cached hash
        import auth_security
        auth_security._DEMO_HASH = None
        assert verify_password("test-secret-xyz") is True
        assert verify_password("wrong") is False

    def test_jwt_roundtrip(self, monkeypatch):
        monkeypatch.setenv("JWT_SECRET", "unit-test-secret-with-sufficient-length-32chars")
        import auth_security
        auth_security.JWT_SECRET = "unit-test-secret-with-sufficient-length-32chars"
        token = make_token({"email": "a@b.com", "role": "CFO"})
        parsed = parse_token(token)
        assert parsed and parsed["email"] == "a@b.com"

    def test_demo_mode_fail_closed_default(self, monkeypatch):
        monkeypatch.delenv("OTA_DEMO_MODE", raising=False)
        assert demo_mode_enabled() is False

    def test_demo_mode_explicit_on(self, monkeypatch):
        monkeypatch.setenv("OTA_DEMO_MODE", "1")
        assert demo_mode_enabled() is True
