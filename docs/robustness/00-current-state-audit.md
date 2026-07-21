# OneTouch Audit — Current-State Audit (Gate 0)

**Verified:** 2026-07-21  
**Commit/SHA:** `ae54784c67720ce854d719485769ad857e03bdd6` (main) + extensive uncommitted local work (Phases 3–4, auth hardening, UI fixes)  
**Evidence source:** repository scan + pytest + docker compose health

## 1. Stack (verified)

| Layer | Technology | Notes |
|-------|------------|-------|
| Frontend | React 19 + CRA/CRACO, React Router 7, Tailwind | 66 routes in `App.js`, ~59 page modules |
| Backend | FastAPI + PyJWT + bcrypt | ~144 `/api` routes across `server.py`, `phase3_routes.py`, `phase4_routes.py` |
| Datastore | MongoDB 7 (Compose volume `mongo_data`) | Phase 2–4 singletons persist; **core STORE is process memory** |
| Edge | nginx on :5180 | Proxies `/api` → backend |
| Auth | Custom HS256 JWT | Demo users + shared `DEMO_PASSWORD`; OTA_DEMO_MODE defaults on |
| AI | Mistral optional | Deterministic fallbacks; float money math |

## 2. Persistence model (critical finding)

**Authoritative runtime = in-memory `STORE`** (`backend/server.py`).

| Domain | Authoritative store | Survives restart? |
|--------|---------------------|-------------------|
| Parties / exceptions / tasks / controls / evidence / comments / audit / notifications / agents / DQ / queues / reasons | `STORE` | **No** (re-seeded from `parties_seed.json`) |
| Promises, communications, NBA, templates | `STORE` + Mongo `phase2_state` | Yes |
| Disputes, exits, litigation, SD adjustments | `STORE` + Mongo `phase3_state` | Yes |
| Provisions, forecasts, recon, invoice extracts (no blobs) | `STORE` + Mongo `phase4_state` | Yes |
| Ingest Excel bytes | `backend/uploads/` | Lost on container recreate (no volume) |
| Mongo `parties` collection | Written on ingest commit | **Never loaded at boot** |

## 3. Feature inventory (classification)

| Area | Status | Evidence |
|------|--------|----------|
| CFO / ageing / entity / party dashboards | Operational (float math) | `/dashboard/cfo`, frontend pages |
| Control library (48 defs) | **Partial** — recount exceptions; `tested=306` hard-coded | `server.py` `/controls/run` |
| Task / SLA / escalation | Operational in memory | STORE; lost on restart |
| Evidence vault | **Placeholder** — metadata only | `EvidenceIn` name/doc_type/note |
| Excel ingestion | Partial — sessions in RAM; files on disk | `excel_ingestion.py` |
| PTP / NBA / dunning | Operational + Mongo | phase2 |
| Disputes / litigation / exits / SD | Operational + Mongo | phase3 |
| Provisions / forecast / recon / invoice extract | Operational + Mongo (flags) | phase4 |
| Agents (22 catalog / 21 runnable) | Operational HITL | `agents/*`; `payment_recon` not in AGENT_IDS |
| AuthN | Partial | JWT; ~41% routes unauthenticated |
| AuthZ / ABAC | Partial | `abac_services.py`; entity ABAC flag |
| OIDC / Keycloak | Absent | — |
| MinIO / evidence files | Absent | boto3 unused |
| OTel / Prometheus / Grafana | Absent | PostHog only (frontend) |
| CI/CD | Absent | `scripts/run_all_tests.sh` manual |
| Backup / DR | Absent | Mongo volume only |
| PDF/XLSX export | Placeholder | CFO buttons unwired |

## 4. Hard-coded / non-deterministic issues

- Control re-run `tested: 306` (`server.py` ~1305)
- CFO memo fallback Cr figures (`server.py` ~1754–1761)
- Login marketing stats ₹179.95 / ₹46.64 / 307 (`Login.jsx`)
- Synthetic historical control_runs via hash (`rebuild_derived_state`)
- Money: **float only** (no Decimal)

## 5. Security snapshot

- Shared demo password; demo-login passwordless when `OTA_DEMO_MODE=1`
- Unauthenticated mutating: `POST /controls/run`, `POST /sla/run-monitor`
- Many sensitive GETs unauthenticated (dashboard, reports, tasks list)
- JWT secret from env (good); must not be weak defaults

## 6. Baseline test results (2026-07-21)

| Command | Result |
|---------|--------|
| `docker compose config` | OK |
| `docker compose ps` | mongo/backend/frontend healthy |
| `pytest tests/test_auth_security.py tests/test_smoke_system.py` | **12 passed** |
| Full `pytest tests/` | See STATUS.md (recorded after run) |
| `yarn build` (host, no node_modules) | Failed (`craco` missing) — Docker frontend image builds OK |

## 7. Uncommitted local work (preserve)

Large dirty tree: phase3/4 services, auth_security, Loading/UI fixes, invoice extract, etc. Gate work must not discard these changes.
