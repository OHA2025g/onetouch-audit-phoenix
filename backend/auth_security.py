"""Authentication helpers — bcrypt passwords and PyJWT tokens (no custom JWT, no plaintext store)."""
from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

import bcrypt
import jwt

JWT_SECRET = os.environ.get("JWT_SECRET", "")
JWT_ALG = "HS256"
JWT_TTL_HOURS = int(os.environ.get("JWT_TTL_HOURS", "12"))
_WEAK_JWT_VALUES = frozenset({"", "dev-secret", "change-me", "change-me-use-openssl-rand"})


def jwt_secret_ok() -> bool:
    return bool(JWT_SECRET) and JWT_SECRET not in _WEAK_JWT_VALUES and len(JWT_SECRET) >= 32


def _demo_password_hash() -> Optional[bytes]:
    raw = os.environ.get("DEMO_PASSWORD_HASH", "").strip()
    if raw:
        return raw.encode("utf-8")
    plain = os.environ.get("DEMO_PASSWORD", "").strip()
    if not plain:
        return None
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt(rounds=12))


_DEMO_HASH: Optional[bytes] = None


def verify_password(plain: str) -> bool:
    global _DEMO_HASH
    if not plain:
        return False
    if _DEMO_HASH is None:
        _DEMO_HASH = _demo_password_hash()
    if not _DEMO_HASH:
        return False
    try:
        return bcrypt.checkpw(plain.encode("utf-8"), _DEMO_HASH)
    except ValueError:
        return False


def make_token(payload: Dict[str, Any]) -> str:
    if not jwt_secret_ok():
        raise ValueError("JWT_SECRET must be set to a random string of at least 32 characters")
    body = dict(payload)
    now = datetime.now(timezone.utc)
    body.setdefault("iat", int(now.timestamp()))
    body.setdefault("exp", int((now + timedelta(hours=JWT_TTL_HOURS)).timestamp()))
    return jwt.encode(body, JWT_SECRET, algorithm=JWT_ALG)


def parse_token(token: str) -> Optional[dict]:
    if not token:
        return None
    try:
        return jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALG])
    except jwt.PyJWTError:
        return None


def demo_mode_enabled() -> bool:
    """Fail-closed: demo login is off unless OTA_DEMO_MODE explicitly enables it."""
    return os.environ.get("OTA_DEMO_MODE", "0").strip().lower() in ("1", "true", "yes", "on")
