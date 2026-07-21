# Robustness Implementation Loop Plan

**Created:** 2026-07-21  
**Source of truth for progress:** `STATUS.md`  
**Principle:** One measurable vertical slice per loop; verify before advancing.

---

## Loop backlog (ordered)

| Loop | Gate | Objective | Exit criteria | Status |
|------|------|-----------|---------------|--------|
| **5** | 2 | Versioned control **execution engine** (replace exception recount) | `/controls/run` executes rules; dynamic population; result schema; tests for ≥6 controls | **DONE** |
| **6** | 2 | Expand executable coverage to all Accuracy + Completeness + Ageing + Evidence rules that are data-derivable; flag others | ≥20 controls executable or explicitly `dependency_blocked` | **DONE** (33 executable, 5 blocked) |
| **7** | 2 | Period snapshot store (non-live periods) | KPI for prior period returns snapshot or explicit missing | **DONE** |
| **8** | 1 | Expand Idempotency-Key to evidence upload, task assign, agent approve | Duplicate retry tests pass | **DONE** |
| **9** | 3 | Require auth on all business GET/POST except login/health/demo-config | Unauth probe suite → 401 | **DONE** |
| **10** | 3 | AuthZ matrix + negative tests (External Auditor / AC read-only) | Negative tests pass | **DONE** |
| **11** | 3 | Prod profile: `OTA_DEMO_MODE=0` default in compose prod overlay | Demo-login 403 in prod profile | **DONE** |
| **12** | 4 | MinIO evidence upload + SHA-256 + CoC events | Upload/download/hash mismatch test | **DONE** |
| **13** | 6 | Ingestion commit transactional + duplicate file hash block | Double upload no dup parties | **DONE** |
| **14** | 5 | Worker/outbox for SLA + PTP (survive restart without double fire) | Failure-injection test | **DONE** |
| **15** | 7 | GitHub Actions CI (pytest + frontend build + secret scan) | PR check green | **DONE** |
| **16** | 7 | OTel traces on FastAPI + basic Prometheus metrics | `/metrics` or collector scrape | **DONE** |
| **17** | 8 | Prompt/model version on AI responses; remove remaining keyword-only gaps | AI response schema includes provenance | **DONE** |
| **18** | 9 | Wire CFO PDF/XLSX + Search/Notifications; mongodump restore drill | Export + restore checklist | **DONE** |
| **19** | 3 | Keycloak OIDC profile (optional compose service) | Login via OIDC in staging overlay | **DONE** |
| **20** | 2 | Decimal dashboards + real sla_trend + ingest snapshot capture | sum_money KPIs; AGE-008/PROV-007 unlockable | **DONE** |
| **21** | 2 | WF-001–010 + unlock COMP-007/PROV-002/006/007/AGE-008 | Engine 1.2.0; 48 executable / 0 blocked | **DONE** |
| **22** | 1 | Optimistic lock on promises + idempotency on controls/agents run | Unit + API tests | **DONE** |
| **23** | 3 | AuthZ action matrix + Keycloak TOTP/MFA staging | ROLE_MATRIX actions + realm OTP | **DONE** |
| **24** | 4 | ClamAV scan overlay + MinIO versioning helper | vault-scan compose + malware_scan.py | **DONE** |
| **25** | 5 | Agent approval timeout via durable outbox | awaiting_approval → timed_out job | **DONE** |
| **26** | 6 | Ingestion reverse/replay APIs | confirm=true reverse + light replay | **DONE** |
| **27** | 7 | OTel collector + Prometheus + Grafana overlay | docker-compose.observability.yml | **DONE** |
| **28** | 8 | AI PII redaction + offline evals + Phase3 evidence/exit-date | redact_pii + test_gate8_ai_evals | **DONE** |
| **29** | 9 | Scheduled backup + scratch restore + UI export stubs | cron + scratch drill + AC/AuditPack PDF | **DONE** |

---

## Partially implemented — finish criteria

| Item | Done | Remaining |
|------|------|-----------|
| Gate 1 versions/idempotency | tasks, promises, expanded write keys | More docs + routes |
| Gate 3 AuthZ | EA/AC + action helpers | Enforce `require_action` on every mutating route |
| Gate 3 OIDC | Keycloak MFA staging | Corporate IdP bind (needs customer creds) |
| Gate 6 replay | reverse + party_ids replay | Full party restore from snapshot |
| Gate 8 Phase3 | evidence_ids + exit_date | Full FK case models |

---

## Loop 5 detail (this session)

**Objective:** Replace `/controls/run` exception-recount with deterministic rule evaluation.

**Deliverables:**
1. `backend/control_engine.py` — definitions (id, version, population, rule, severity) + `execute_controls(store)`
2. Wire `POST /controls/run` to engine; persist runs with full result schema
3. `backend/tests/test_gate2_control_engine.py` — unit + API tests
4. Update `STATUS.md` + RTM

**Rule set for Loop 5 (must execute):**
- AR-ACC-001 bucket sum = total (tolerance ₹1)
- AR-ACC-002 net_os identity
- AR-ACC-003 net_after_provision identity
- AR-COMP-004 blank entity
- AR-COMP-005 blank party
- AR-COMP-006 blank/zero total when unexpected
- AR-EVD-001 missing reason (Consider population)
- AR-EVD-002 missing IA remark (Consider)
- AR-AGE-002/003/004 aged exposure flags (Consider)
- AR-PROV-001 zero provision on material net (Consider)

**Other library IDs:** return `status: not_executable` with reason (no silent fake pass).

---

## Loop 6 detail (completed)

**Objective:** Expand data-derivable ACC/COMP/AGE/EVD/PROV coverage to ≥20 executable.

**Delivered (`control_engine.py` v1.1.0):**
- **33 executable** — ACC-001–008, COMP-001–006, AGE-001–007, PROV-001/003–005, EVD-001–008
- **5 dependency-blocked** — COMP-007, AGE-008, PROV-002/006/007 (need snapshots / approvals / evidence vault)
- Set-level mode for COMP-001 (entity coverage) and COMP-002 (entity totals via `ctx`)
- Keyword HITL flags for EVD-003–008; policy floor PROV-003 (50% of aged>360)

---

## Loop 7 detail (completed)

**Objective:** Non-live period KPIs return frozen snapshot data or explicit `snapshot_missing`.

**Delivered:**
- `backend/period_snapshots.py` — Mongo collection `period_snapshots`; resolve/seed/capture helpers
- `_filter_cfo_context` uses snapshot populations (never silent live reuse)
- Seeded `2026-01` / `2025-12` on startup; CFO response includes `lineage` (`snapshot_id`, `formula_id`, `as_of`)
- APIs: `GET /periods`, `GET /periods/{period}`, `POST /periods/{period}/capture`
- Tests: `test_gate2_period_snapshots.py` (8 passed)

---

## Loop 8 detail (completed)

**Objective:** Idempotent retries for evidence upload, task assign, agent approve.

**Delivered:**
- `Idempotency-Key` header on `POST /tasks/{tid}/evidence`, `/assign`, `/agents/runs/{run_id}/approve`
- Scoped Mongo keys: `evidence:…`, `assign:…`, `agent_approve:…`
- Tests: `test_gate1_idempotency_writes.py` (duplicate retry → same id / single side-effect)

---

## Loop 9 detail (completed)

**Objective:** Default-deny authentication on business APIs.

**Delivered:**
- `backend/auth_gate.py` — `RequireApiAuthMiddleware` + public allowlist
- Public: `GET /api`, `POST /auth/login`, `POST /auth/demo-login`, `GET /auth/demo-config`
- Tests: `test_gate3_auth_required.py` unauth probe → 401; authed CFO dashboard OK

---

## Loop 10 detail (completed)

**Objective:** External Auditor / Audit Committee are platform read-only.

**Delivered:**
- `backend/authz.py` — `ROLE_MATRIX`, `READ_ONLY_ROLES`, `can_write` / `capabilities_for`
- Middleware denies mutating methods for those roles (`code: authz_read_only`)
- `/auth/me` returns `capabilities`; `/auth/capabilities` endpoint
- Tests: `test_gate3_authz_readonly.py` (EA + AC write → 403, read → 200; CFO write OK)

---

## Loop 11 detail (completed)

**Objective:** Prod profile disables passwordless demo-login.

**Delivered:**
- `docker-compose.prod.yml` — `OTA_DEMO_MODE=0`, `REACT_APP_DEMO_MODE=0`
- Base compose keeps demo on via `${OTA_DEMO_MODE:-1}`
- `demo_mode_enabled()` fail-closed when unset
- `POST /auth/demo-login` → 403 `{code: demo_disabled}` when off
- Tests: `test_gate3_demo_prod_profile.py`

---

## Loop 12 detail (completed)

**Objective:** Custody-grade evidence files (not metadata-only).

**Delivered:**
- `backend/evidence_vault.py` — put/get, SHA-256, CoC events; MinIO or local
- `docker-compose.yml` — `minio` service + backend vault env
- `POST /tasks/{tid}/evidence/file` (multipart), `GET /evidence/{id}/download` (integrity check), `/custody`, `/vault/status`
- Hash mismatch → 409 + CoC `hash_mismatch`
- Tests: `test_gate4_evidence_vault.py`

---

## Loop 13 detail (completed)

**Objective:** Commit must not duplicate parties; failures must not leave half-applied STORE.

**Delivered:**
- File SHA-256 on upload; Mongo `ingestion_file_hashes` (unique)
- Upload/commit of already-committed digest → 409 `duplicate_file_hash`
- Commit snapshots STORE, persists Mongo, rolls back STORE on failure
- Already-committed session → 409 `already_committed`
- Tests: `test_gate6_ingestion_commit.py`

---

## Loop 14 detail (completed)

**Objective:** SLA + PTP monitors survive restart without double-firing side effects.

**Delivered:**
- `workflow_outbox.py` — enqueue (dedupe), atomic claim/lease, complete/fail/dead, drain
- `workflow_handlers.py` — SLA tick + PTP monitor handlers
- Effect ledger `workflow_effects` — at-most-once mutate
- Replaced in-proc PTP-only sleep loop with outbox worker (scheduled SLA + PTP)
- Failure-injection API + tests: crash after mutate → retry skips
- ADR-003 updated (Mongo outbox before Temporal)

---

## Loop 15 detail (completed)

**Objective:** PR checks for secrets, frontend compile, and pytest.

**Delivered:**
- `.github/workflows/ci.yml` — 4 jobs (gitleaks, yarn build, unit pytest, compose+pytest)
- `.gitleaks.toml` allowlist for demos/examples
- `backend/pytest.ini` markers: `slow`, `live_llm`, `integration`
- Conftest: stack check only for auth/integration fixtures (unit runs offline)
- `scripts/wait_for_stack.sh`

---

## Loop 16 detail (completed)

**Objective:** Scrapable metrics + FastAPI request traces.

**Delivered:**
- `backend/observability.py` — Instrumentator `/metrics` + OTel `FastAPIInstrumentor`
- Nginx proxies `/metrics` and `/metrics-ready`
- Compose env for metrics/otel; exporter `none|console|otlp`
- Tests: `test_gate7_observability.py`

---

## Loop 17 detail (completed)

**Objective:** Every AI response carries prompt/model provenance; keyword paths are explicit.

**Delivered:**
- `ai_governance.py` registry + `complete_chat` / `make_provenance`
- Provenance on narrative, risk-summary, cfo-memo, evidence review
- Reason rule pack 1.1.0 + EVD keyword findings tagged `evaluation_method`
- Tests: `test_gate8_ai_provenance.py`

---

## Loop 18 detail (completed)

**Objective:** Real CFO exports, wired Search/Notifications, mongodump restore drill.

**Delivered:**
- `export_services.py` + `/exports/cfo.xlsx|pdf`; CFO UI download CTAs
- `search_services.py` + `/search`; TopBar search panel
- Notification mark-read / read-all + TopBar panel
- `scripts/backup_mongo.sh`, `restore_mongo.sh`, `restore_drill.sh`
- Drill log: `docs/robustness/restore-drill-log.md`
- Tests: `test_gate9_exports_dr.py`

---

## Loop 19 detail (completed)

**Objective:** Optional Keycloak OIDC staging profile; SSO login issues app JWT.

**Delivered:**
- `docker-compose.oidc.yml` + realm import `deploy/keycloak/realm-onetouch.json`
- `oidc_services.py` + `/auth/oidc/config|login|callback`
- Login **Sign in with SSO** + `/auth/oidc/complete`
- Role mapping via email → local `DEMO_USERS`
- Tests: `test_gate3_oidc.py`

---

## Loop 28 detail (completed)

**Objective:** AI PII redaction + offline eval harness + Phase3 light fixes.

**Delivered:**
- `ai_governance.redact_pii(text)` — strips emails, phone, PAN before LLM prompts
- Provenance includes `redacted=true` when PII found
- `test_gate8_ai_evals.py` — offline evals (memo fallback no hardcoded Cr, redaction, money_calc=false)
- `phase3_services.py` fixes: dispute promote links evidence_ids from tasks; exit promote sets exit_date when "exited"/"terminated"

---

## Loop 29 detail (completed)

**Objective:** Scheduled backups + scratch restore drill + UI export cleanup.

**Delivered:**
- `scripts/backup_mongo_cron.sh` — wrapper with 7-day retention under `backups/scheduled/`
- `scripts/restore_scratch_drill.sh` — restores into `onetouch_audit_scratch` (safe for production)
- `docs/robustness/restore-drill-log.md` — DR drill protocol checklist
- Frontend fixes: Cfo.jsx dead "Reorder" button removed; AuditCommittee.jsx + AuditPack.jsx use `downloadExport` for PDF

---

## Loop 30 detail (completed) — residual close

**Objective:** Close remaining partial gaps G1-03/04, G3-02/03, G6-01, G8-02, G1 STORE.

**Delivered:**
- `_version` on exceptions, DQ exceptions, comments, evidence, agent_runs, reason classifications, collection queues; party bump on reason accept
- Idempotency-Key on escalate, reverse/replay, agent reject, dq resolve, collections build, reason accept/reject
- Middleware AuthZ action map on every mutating `/api` route
- Full ingestion replay from `parties_after` (`confirm=true`)
- `OTA_STORE_AUTHORITY=mongo` re-hydrate on CFO/parties reads
- Phase3 case FKs + approvals + `_version`
- Corp IdP compose template (Azure/Okta) — live bind blocked on customer secrets

---

## Cadence

After each loop: OBSERVE → VERIFY tests → RECORD STATUS → start next loop immediately unless blocked.
