# 01 — Current System Audit

**Product:** One Touch Audit — Receivables Assurance & Action Command Center  
**Repository:** `onetouch-audit-source`  
**Audit date:** 2026-07-15  
**Scope:** Verified findings from repository reconnaissance only. Recommendations are labeled explicitly.

---

## 1. Executive summary

OneTouch Audit is a **receivables ageing, exposure, and collections-remediation** application. The working set is an in-memory `STORE` seeded from Excel-derived party data; MongoDB persists committed ingestion loads. A **deterministic HITL agent framework** (`backend/agents/`) exposes seven operational agents. Mistral LLM is used for narrative endpoints only — not as the agent orchestrator. Snapshot AR economics (ageing → net O/s → provision → residual) are real and formula-consistent in the seed; invoice ledgers, PTP, bank recon, lease PDFs, and recovery forecasting are **not present**.

---

## 2. Technology stack

| Layer | Technology | Evidence |
|-------|------------|----------|
| Frontend | React 19, CRA + CRACO, React Router 7, Tailwind 3, Radix UI, Recharts, Axios, TanStack Query / SWR, Framer Motion | `frontend/package.json` |
| Backend | FastAPI 0.110, Uvicorn, Pydantic v2, pandas, openpyxl, httpx | `backend/requirements.txt`, `backend/server.py` |
| Database | MongoDB 7 (Motor); runtime reads/writes mostly in-memory `STORE` | `docker-compose.yml`, `server.py` `STORE` |
| Auth | Custom HS256 JWT (HMAC), Bearer header, demo users in STORE | `server.py` `make_token` / `current_user` |
| AI / LLM | Mistral chat (`mistral-large-latest`) for `/api/ai/*` | `server.py` AI routes; `MISTRAL_API_KEY` |
| Agents | Deterministic skills + tool registry + HITL approve/reject | `backend/agents/{catalog,runtime,skills,tools}.py` |
| Testing | pytest: unit, API, integration ingestion, security, smoke, performance | `backend/tests/` |
| Deploy | Docker Compose: mongo + backend + frontend (nginx on **5180**) | `docker-compose.yml`, `frontend/nginx.conf` |

**Not present:** Redis, Celery/Temporal/Camunda, vector DB, event bus, dedicated ORM beyond Motor, object storage for documents (evidence is metadata + stub scoring).

---

## 3. Architecture (as implemented)

```text
Browser (React :5180)
    → nginx proxies /api → FastAPI :8000
        → Application routes (server.py + modules)
        → Agent runtime (skills → tools → STORE)
        → Deterministic services (KPI, heatmap, ingestion, controls)
        → STORE (parties, tasks, exceptions, evidence, agent_runs, …)
        → MongoDB (parties / entity_summaries / ingestion_runs on Excel commit)
        → Mistral (optional narrative polish)
```

### Data flow

1. **Startup:** `load_seed()` reads `backend/parties_seed.json` (~306 parties) → `build_parties_from_raw` → `rebuild_derived_state` (exceptions, tasks, SLA matrix, notifications, audit trail).
2. **Ingestion:** Upload Main/PPT/Partywise → map → validate → commit overwrites STORE parties/derived state; writes Mongo collections.
3. **Ops:** Users work tasks/SLA/escalations/evidence against derived STORE objects.
4. **Agents:** `POST /api/agents/run` executes a skill; write-tools stay `pending` until approve.

---

## 4. Modules and capabilities

### 4.1 Receivables assurance (UI + APIs)

| Capability | Frontend | Backend |
|------------|----------|---------|
| CFO cockpit / KPIs | `frontend/src/pages/Cfo.jsx`, `KpiDrilldown.jsx` | `GET /dashboard/cfo`, `GET /dashboard/kpi/{kpi_key}`, `kpi_drilldown.py` |
| Risk heatmap | `RiskHeatmap.jsx`, `HeatmapDrilldown.jsx` | `GET /dashboard/heatmap/drill`, `heatmap_drilldown.py` |
| Ageing tower | `AgeingTower.jsx` | `GET /ageing/summary` |
| Party register | `PartyRegister.jsx`, `PartyDetail.jsx` | `GET /parties`, `GET /parties/{pid}` |
| Entity exposure | `EntityExposure.jsx` | `GET /entities` |
| Net exposure / SD / Prepay / Provision | `NetExposure.jsx`, `SecurityDeposit.jsx`, `Prepayment.jsx`, `Provision.jsx` | party fields + `/reports/provision` |
| Litigation / F&F | `Litigation.jsx`, `Fnf.jsx` | `/reports/legal`, `/reports/fnf` (keyword filters on `ia_remark`) |
| Audit Committee | `AuditCommittee.jsx` | `/reports/audit-committee` |
| AI narrative | `AiNarrative.jsx` | `/ai/narrative`, `/ai/risk-summary`, `/ai/cfo-memo` |

### 4.2 Controls and exceptions

- Control library IDs `AR-ACC-*`, `AR-AGE-*`, `AR-EVD-*` in `CONTROL_LIBRARY` (`server.py`).
- Runtime exception generation is **heuristic** (ageing, missing reason/remark, litigation/F&F/waiver keywords), not a full ACC formula audit for every control ID.
- Pages: `ControlLibrary`, `ControlRuns`, `FailedControls`, `Exceptions`, `RepeatFindings`.

### 4.3 Action command center

- Tasks derived from Critical/High exceptions; SLA %, escalation L0–L5.
- Assign, escalate, comment, evidence upload APIs.
- Pages: task lists, Delegate Board, SLA Tracker, Escalation Center, Approval Queue.

### 4.4 Evidence

- Evidence records attached to tasks; AI sufficiency score is **filename/type keyword heuristics** (`ai_review_evidence`).
- Not a real document store / OCR pipeline.

### 4.5 Excel ingestion

- Module: `backend/excel_ingestion.py`.
- Wizard: `DataIngestion.jsx`.
- APIs: `/ingestion/session|upload|mapping|validate|commit`.
- Source files on disk: `Excel/Main.xlsx`, `Excel/PPT.xlsx`, `Excel/Partywise.xlsx`.

### 4.6 Agentic layer

| Agent ID | Catalog label (outcome-oriented) | Operational |
|----------|----------------------------------|-------------|
| `remediation` | Close high-impact tasks today | Yes |
| `investigate` | Explain why a KPI or heatmap cell is red | Yes |
| `evidence` | Decide if evidence is enough to clear a task | Yes |
| `ingestion` | Fix Excel upload / mapping problems | Yes |
| `sla_watch` | Watch SLA breaches and propose escalations | Yes |
| `ac_pack` | Prepare Audit Committee reading pack | Yes |
| `portfolio_qa` | Ask a question about the portfolio | Yes (read-only) |

UI: `AgentsWorkbench.jsx` (`/agents`) with explainer panel (purpose / what it does / outcome).

---

## 5. API surface (grouped)

**Auth:** `/auth/login`, `/auth/me`, `/auth/users`  
**Dashboard:** `/dashboard/cfo`, `/dashboard/kpi/{kpi_key}`, `/dashboard/heatmap/drill`  
**Register:** `/parties`, `/parties/{pid}`, `/entities`, `/ageing/summary`  
**Controls:** `/controls/library|run|runs|failed`, `/exceptions`  
**Tasks:** `/tasks`, assign / escalate / comments / evidence  
**SLA:** `/sla/status`, `/sla/run-monitor`  
**Reports:** audit-committee, legal, fnf, missing-evidence, provision, department-performance  
**AI:** narrative, risk-summary, cfo-memo  
**Agents:** catalog, run, runs, approvals, approve, reject  
**Ingestion:** schema, session, upload, mapping, validate, commit  
**Config:** hierarchy, sla-rules, escalation-matrix, risk-rules  
**Ops:** notifications, audit-trail, health `/api/`

All routes registered on `APIRouter(prefix="/api")` in `backend/server.py`.

---

## 6. Database / STORE model

### 6.1 In-memory STORE keys

`users`, `parties`, `exceptions`, `tasks`, `controls`, `control_runs`, `evidence`, `comments`, `audit_trail`, `notifications`, `sla_rules`, `escalation_matrix`, `agent_runs`.

### 6.2 Party snapshot fields (verified)

`entity`, `party`, `tcode`, `b_0_30` … `b_above_730`, `total`, `prepayment`, `security_deposit`, `net_os`, `provision`, `net_after_provision`, `consider`, `ia_remark`, `reason` (+ derived `id`, `risk_score`, `risk_band`, `status`, `entity_name`).

### 6.3 Mongo

On ingestion commit: `parties`, `entity_summaries`, `ingestion_runs`. Day-to-day APIs primarily hit STORE.

---

## 7. Integrations

| Integration | Status |
|-------------|--------|
| Excel workbook load | Present |
| Mongo persistence | Present (commit path) |
| Mistral LLM | Present (optional; fallback narratives if key absent) |
| Email / SMS gateway | Absent |
| ERP / bank / invoice feed | Absent |
| Lease DMS / OCR | Absent |
| Court / legal CMS | Absent |

---

## 8. Security (verified)

- JWT required on mutating task/evidence/agent endpoints via `Depends(current_user)`.
- Demo credentials stored in STORE (fine for demo; not production-grade IdP).
- Docker Compose embeds a fixed `JWT_SECRET` — **technical debt** for production.
- CORS configured via env.
- No ABAC / entity-scoped row filters beyond role demo users.
- Agent write actions require HITL approval (good governance pattern).

---

## 9. Testing

| Suite | File |
|-------|------|
| Unit ingestion | `backend/tests/test_unit_ingestion.py` |
| Integration ingestion | `backend/tests/test_integration_ingestion.py` |
| API | `backend/tests/test_backend_api.py` |
| Security | `backend/tests/test_security.py` |
| Smoke | `backend/tests/test_smoke_system.py` |
| Performance | `backend/tests/test_performance.py` |

**Gap:** Limited automated tests for agent skills / HITL approval path / financial formula regression beyond ingestion validators.

---

## 10. Deployment

- Local/demo: `docker compose up` → http://localhost:5180  
- Frontend nginx proxies `/api` to backend.  
- No CI workflow inventored in this audit pack beyond pytest presence (verify `.github` separately when productionizing).

---

## 11. Technical debt (verified risks)

1. Monolithic `server.py` mixes auth, seed, dashboards, tasks, reports, AI, agents, ingestion.
2. Runtime STORE vs Mongo dual-truth after commit can confuse operators if seed restarts lose Mongo state without reload path.
3. Litigation / F&F / waiver are **keyword views**, not case systems.
4. SLA monitor artificially increments consumption (`run_sla_monitor`) — synthetic for demo.
5. Evidence AI scoring is stub keyword logic.
6. Seed is ~306 parties; full Partywise ~3,988 sits on disk until committed.
7. Secrets in compose file; demo passwords in store.
8. No invoice/PTP/payment domains — blocks several proposed agents without data work.

---

## 12. Classification note for the 15 proposed agents

The seven existing agents are **assurance / remediation / reporting agents**, not a 1:1 match to the 15 proposed names. Mapping and gaps are in `02-agent-inventory.md` and `04-agent-gap-matrix.md`.

---

*Verified finding vs recommendation: everything above is verified unless labeled debt/gap.*
