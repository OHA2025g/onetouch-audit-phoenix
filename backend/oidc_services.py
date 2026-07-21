"""
OIDC (Keycloak) helpers — Loop 19 / Gate 3.

Authorization-code flow: browser → Keycloak → backend callback → app JWT.
Local DEMO_USERS remain the role source of truth (matched by email).
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import time
import urllib.parse
from typing import Any, Dict, Optional, Tuple

import httpx


def oidc_enabled() -> bool:
    return os.environ.get("OTA_OIDC_ENABLED", "0").strip().lower() in ("1", "true", "yes", "on")


def _client_id() -> str:
    return os.environ.get("OTA_OIDC_CLIENT_ID", "onetouch-audit").strip()


def _client_secret() -> str:
    return os.environ.get("OTA_OIDC_CLIENT_SECRET", "").strip()


def _redirect_uri() -> str:
    return os.environ.get(
        "OTA_OIDC_REDIRECT_URI",
        "http://localhost:5180/api/auth/oidc/callback",
    ).strip()


def _post_login_redirect() -> str:
    return os.environ.get(
        "OTA_OIDC_POST_LOGIN_REDIRECT",
        "http://localhost:5180/auth/oidc/complete",
    ).strip()


def _issuer_public() -> str:
    """Browser-facing issuer (authorize redirect)."""
    return os.environ.get(
        "OTA_OIDC_ISSUER",
        "http://localhost:8080/realms/onetouch",
    ).rstrip("/")


def _issuer_internal() -> str:
    """Backend-facing issuer for token exchange (Docker network)."""
    return os.environ.get(
        "OTA_OIDC_INTERNAL_ISSUER",
        _issuer_public(),
    ).rstrip("/")


def _state_secret() -> bytes:
    raw = os.environ.get("OTA_OIDC_STATE_SECRET") or os.environ.get("JWT_SECRET") or "oidc-state-dev"
    return raw.encode("utf-8")


def _oidc_provider() -> str:
    return (os.environ.get("OTA_OIDC_PROVIDER") or "keycloak").strip().lower()


def authorize_url() -> str:
    override = os.environ.get("OTA_OIDC_AUTHORIZE_URL", "").strip()
    if override:
        return override
    provider = _oidc_provider()
    if provider == "azure":
        return f"{_issuer_public()}/oauth2/v2.0/authorize"
    if provider == "okta":
        return f"{_issuer_public()}/v1/authorize"
    return f"{_issuer_public()}/protocol/openid-connect/auth"


def token_url() -> str:
    override = os.environ.get("OTA_OIDC_TOKEN_URL", "").strip()
    if override:
        return override
    provider = _oidc_provider()
    if provider == "azure":
        return f"{_issuer_internal()}/oauth2/v2.0/token"
    if provider == "okta":
        return f"{_issuer_internal()}/v1/token"
    return f"{_issuer_internal()}/protocol/openid-connect/token"


def logout_url() -> str:
    override = os.environ.get("OTA_OIDC_LOGOUT_URL", "").strip()
    if override:
        return override
    provider = _oidc_provider()
    if provider == "azure":
        return f"{_issuer_public()}/oauth2/v2.0/logout"
    if provider == "okta":
        return f"{_issuer_public()}/v1/logout"
    return f"{_issuer_public()}/protocol/openid-connect/logout"


def public_config() -> Dict[str, Any]:
    enabled = oidc_enabled()
    mfa_required = os.environ.get("OTA_OIDC_MFA", "0").strip().lower() in ("1", "true", "yes", "on")
    provider = _oidc_provider() if enabled else None
    return {
        "oidc_enabled": enabled,
        "provider": provider,
        "issuer": _issuer_public() if enabled else None,
        "login_path": "/api/auth/oidc/login" if enabled else None,
        "client_id": _client_id() if enabled else None,
        "mfa_required": mfa_required if enabled else False,
        "corp_idp_ready": bool(enabled and provider in ("azure", "okta", "keycloak")),
    }


def make_state(*, ttl_seconds: int = 600) -> str:
    """Signed opaque state: nonce.exp.signature"""
    nonce = secrets.token_urlsafe(16)
    exp = int(time.time()) + ttl_seconds
    body = f"{nonce}.{exp}"
    sig = hmac.new(_state_secret(), body.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{body}.{sig}"


def verify_state(state: str) -> bool:
    if not state or state.count(".") != 2:
        return False
    nonce, exp_s, sig = state.split(".", 2)
    body = f"{nonce}.{exp_s}"
    expect = hmac.new(_state_secret(), body.encode("utf-8"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expect, sig):
        return False
    try:
        exp = int(exp_s)
    except ValueError:
        return False
    return exp >= int(time.time())


def build_authorization_redirect(state: Optional[str] = None) -> str:
    st = state or make_state()
    params = {
        "client_id": _client_id(),
        "response_type": "code",
        "scope": "openid email profile",
        "redirect_uri": _redirect_uri(),
        "state": st,
    }
    return f"{authorize_url()}?{urllib.parse.urlencode(params)}"


def exchange_code(code: str) -> Dict[str, Any]:
    """Exchange authorization code for tokens. Returns token endpoint JSON."""
    if not code:
        raise ValueError("missing_code")
    data = {
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": _redirect_uri(),
        "client_id": _client_id(),
        "client_secret": _client_secret(),
    }
    with httpx.Client(timeout=20.0) as client:
        r = client.post(
            token_url(),
            data=data,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
    if r.status_code >= 400:
        raise RuntimeError(f"token_exchange_failed:{r.status_code}:{r.text[:200]}")
    return r.json()


def claims_from_id_token(id_token: str) -> Dict[str, Any]:
    """Decode JWT payload without verifying (Keycloak already issued after code exchange)."""
    import base64

    parts = (id_token or "").split(".")
    if len(parts) < 2:
        return {}
    pad = "=" * (-len(parts[1]) % 4)
    raw = base64.urlsafe_b64decode(parts[1] + pad)
    return json.loads(raw.decode("utf-8"))


def email_from_token_response(tokens: Dict[str, Any]) -> Optional[str]:
    id_token = tokens.get("id_token") or ""
    claims = claims_from_id_token(id_token)
    email = (claims.get("email") or claims.get("preferred_username") or "").strip().lower()
    return email or None


def resolve_local_user(store: Dict[str, Any], email: str) -> Optional[Dict[str, Any]]:
    if not email:
        return None
    users = store.get("users") or {}
    u = users.get(email) or users.get(email.lower())
    if u:
        return u
    # case-insensitive scan
    needle = email.lower()
    for k, v in users.items():
        if str(k).lower() == needle:
            return v
    return None


def post_login_url(app_token: str) -> str:
    """SPA landing with token in URL fragment (not sent to nginx/access logs as path query)."""
    base = _post_login_redirect().split("#")[0].split("?")[0]
    return f"{base}#token={urllib.parse.quote(app_token)}"


def require_oidc_config() -> Tuple[bool, Optional[str]]:
    """Return (ok, error_message)."""
    if not oidc_enabled():
        return False, "oidc_disabled"
    if not _client_secret():
        return False, "oidc_client_secret_missing"
    if not _issuer_public():
        return False, "oidc_issuer_missing"
    return True, None
