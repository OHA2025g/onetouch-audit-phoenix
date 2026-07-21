# Security Model (target + current)

## Current

- Bearer JWT (HS256), bcrypt demo password hash
- Roles in token; ABAC enrichment for entity lists
- Feature flag `security.entity_abac`
- Demo-login when `OTA_DEMO_MODE=1`
- **OIDC (Loop 19):** optional Keycloak via `docker-compose.oidc.yml`
  - Auth-code → backend callback → app JWT (email matched to local users)
  - Staging: Keycloak http://localhost:8180 · realm `onetouch`

## Target (Gate 3)

- OIDC via Keycloak (open-source) — **staging overlay done**; prod IdP bind + MFA policies later
- Default deny on all business routes
- Role × action × entity matrix (External Auditor / AC read-only)
- Maker-checker for high-impact actions (already partial in phase3/4)
- Secrets only via env/secret manager; no tracked production secrets
- Rate limits, security headers, structured security audit events

## MFA readiness note (Loop 28)
Keycloak staging overlay supports MFA configuration in realm settings. Production IdP binding should enable organizational MFA policies (TOTP / WebAuthn / SMS).

## Interim hardening (allowed before full OIDC)

1. **Done (Loop 9):** Require JWT on all `/api` routes except login / health / demo-config (`auth_gate.py`)
2. **Done (Loop 11):** Disable demo-login unless demo profile — `docker-compose.prod.yml` sets `OTA_DEMO_MODE=0`; app fail-closed when unset
3. **Done (Loop 10):** Deny write for `External Auditor` / `Audit Committee` (`authz.py` + middleware 403)
4. **Done (Loop 19):** Keycloak OIDC staging overlay + SSO login CTA
5. **Done (residual):** Per-route AuthZ actions in middleware; corp IdP compose template (`docker-compose.oidc-corp.yml`) for Azure/Okta when secrets provided

## OIDC staging quickstart

```bash
docker compose -f docker-compose.yml -f docker-compose.oidc.yml up --build
```

| Item | Value |
|------|--------|
| SSO user | `cfo@onetouch.audit` / `CfoOidcDemo1!` |
| Keycloak admin | `admin` / `admin` @ :8180 |
| Client | `onetouch-audit` / secret from compose env |

## Corporate IdP (Azure / Okta)

1. Copy tenant values into a local `.env.corp` (do not commit secrets)
2. `docker compose -f docker-compose.yml -f docker-compose.oidc-corp.yml --env-file .env.corp up --build`
3. Set `OTA_OIDC_PROVIDER=azure|okta` and issuer/client credentials
4. Local users still matched by email until SCIM/JIT is added
