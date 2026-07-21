"""
Default-deny auth gate for /api/* (Loop 9 / Gate 3).
Write AuthZ for read-only roles (Loop 10) + per-route actions (G3-02).

Only explicitly allowlisted routes are reachable without a valid Bearer JWT.
External Auditor / Audit Committee may GET but not mutate.
Mutating routes additionally require the mapped ROLE_MATRIX action.
"""
from __future__ import annotations

from typing import FrozenSet, Tuple

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from auth_security import parse_token
from authz import (
    MUTATING_METHODS,
    action_allowed,
    deny_action_detail,
    deny_write_detail,
    is_read_only_role,
)
from authz_routes import resolve_mutation_action

# (METHOD, path) — paths as seen by Starlette (include /api prefix)
PUBLIC_API_ROUTES: FrozenSet[Tuple[str, str]] = frozenset(
    {
        ("GET", "/api"),
        ("GET", "/api/"),
        ("POST", "/api/auth/login"),
        ("POST", "/api/auth/demo-login"),
        ("GET", "/api/auth/demo-config"),
        ("GET", "/api/auth/oidc/config"),
        ("GET", "/api/auth/oidc/login"),
        ("GET", "/api/auth/oidc/callback"),
    }
)


def normalize_api_path(path: str) -> str:
    if not path:
        return "/"
    if path != "/" and path.endswith("/"):
        if path == "/api/":
            return "/api/"
        return path.rstrip("/")
    return path


def is_public_api_route(method: str, path: str) -> bool:
    m = (method or "").upper()
    if m == "OPTIONS":
        return True
    p = normalize_api_path(path)
    candidates = {p}
    if p == "/api":
        candidates.add("/api/")
    elif p == "/api/":
        candidates.add("/api")
    return any((m, c) in PUBLIC_API_ROUTES for c in candidates)


class RequireApiAuthMiddleware(BaseHTTPMiddleware):
    """Reject unauthenticated /api requests; enforce read-only + action AuthZ."""

    async def dispatch(self, request: Request, call_next) -> Response:
        path = request.url.path or ""
        method = (request.method or "GET").upper()

        if not path.startswith("/api"):
            return await call_next(request)

        if is_public_api_route(method, path):
            return await call_next(request)

        auth = request.headers.get("Authorization") or ""
        if not auth.startswith("Bearer "):
            return JSONResponse({"detail": "Missing auth"}, status_code=401)
        token = auth[7:].strip()
        payload = parse_token(token)
        if not payload:
            return JSONResponse({"detail": "Invalid token"}, status_code=401)

        role = str(payload.get("role") or "")
        if method in MUTATING_METHODS:
            if is_read_only_role(role):
                return JSONResponse(
                    {"detail": deny_write_detail(role), "code": "authz_read_only"},
                    status_code=403,
                )
            action = resolve_mutation_action(method, normalize_api_path(path))
            if action and not action_allowed(payload, action):
                return JSONResponse(
                    {
                        "detail": deny_action_detail(role, action),
                        "code": "authz_action_denied",
                        "action": action,
                    },
                    status_code=403,
                )

        return await call_next(request)
