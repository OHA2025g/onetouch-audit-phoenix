# 05 — Target Architecture

## 1. Principles

1. **Reuse** FastAPI + React + STORE/Mongo + existing `backend/agents` orchestrator.  
2. **Deterministic money math** — never LLM.  
3. **HITL** for financial, legal, contractual writes.  
4. **DQ gate** before agent writes and before commit.  
5. Prefer **wrapping** existing APIs as tools over duplicate modules.  
6. Add new tech (queue, OCR, ERP connector) only when data blockers require it.

---

## 2. Current architecture

```mermaid
flowchart TB
  UI[React SPA nginx:5180]
  API[FastAPI /api]
  Agents[AgentRuntime skills HITL]
  Det[KPI Controls SLA Ingestion]
  Store[InMemory STORE]
  Seed[parties_seed.json]
  Excel[Excel Main PPT Partywise]
  Mongo[(MongoDB)]
  Mistral[Mistral narratives]

  UI --> API
  API --> Agents
  API --> Det
  Agents --> Store
  Det --> Store
  Seed --> Store
  Excel --> API
  API -->|commit| Mongo
  API --> Mistral
```

---

## 3. Target architecture (evolutionary)

```mermaid
flowchart TB
  UI[React SPA + Agent Workbench + Tenant360]
  API[FastAPI Application Services]
  Orch[Agent Orchestrator existing runtime]
  Spec[Specialised Agents catalog skills]
  Fin[Deterministic Financial Services]
  Wf[HITL Approval + Audit Trail]
  DQ[DQ Gate Service]
  Data[STORE + Mongo collections]
  Docs[Object store docs optional later]
  Ext[ERP Bank Email Lease optional]

  UI --> API
  API --> Orch
  API --> Fin
  API --> DQ
  Orch --> Spec
  Spec --> Fin
  Spec --> Wf
  Spec --> Data
  DQ --> Data
  Fin --> Data
  Wf --> Data
  Ext -.-> API
  Docs -.-> API
```

### Component mapping to existing code

| Target component | Current anchor | Change |
|------------------|----------------|--------|
| Frontend | `frontend/` | Extend Workbench, Tenant 360, DQ exceptions, domain case pages |
| API Gateway | nginx `/api` proxy | Keep |
| Application services | `server.py` + modules | Split gradually; add domain routers |
| Agent orchestrator | `backend/agents/runtime.py` | Keep; add preflight DQ; confidence fields |
| Specialised agents | `catalog.py` / `skills.py` | Add domain skills; rename labels as needed |
| Financial services | Inline in server/KPI | Extract `financial_services.py` tools |
| Workflow / approval | Agent approve + Approval Queue | Unify agent actions + waiver/provision approvals |
| Data platform | STORE + Mongo | New collections for PTP, dispute, litigation, templates |
| Integrations | None | Phase adapters behind interfaces |

**Not required in Phase 1:** Temporal/Camunda, Redis, vector DB, OpenSearch, Prometheus stack (add when scale/ops demand).

---

## 4. Agent orchestration pattern (retain)

```text
Trigger (UI / API)
  → AuthZ
  → DQ preflight (new)
  → run_skill(agent, params)
  → tools read STORE / financial services
  → LLM only for classify/draft/summarise (optional)
  → proposed_actions (pending)
  → Human approve/reject
  → write tools execute
  → audit_trail + agent_runs update
```

Idempotency: approval of a run executes each pending action once; rejected actions never execute.

---

## 5. Data flow — exposure snapshot

```text
Excel Main/PPT/Partywise
  → excel_ingestion parse/map/validate
  → DQ gate (critical fail → block commit & agent writes)
  → parties STORE
  → rebuild_derived_state (exceptions, tasks)
  → dashboards / agents / reports
```

---

## 6. Security architecture (target)

- Role-based access (extend demo roles): CFO, IA, Finance Controller, Collections, Legal, Leasing, Admin.
- Entity-scoped filters for non-CFO roles (phase introduction).
- Maker-checker for waiver, provision change, deposit adjustment, legal notice send.
- Encrypt in transit (TLS in production); secrets via env/secret manager (remove compose hardcoding).
- Mask PII in LLM prompts where contacts exist; log prompts with redaction.
- Segregation: agent cannot self-approve own proposed write in production (dual control).

---

## 7. Deployment architecture

| Env | Purpose |
|-----|---------|
| Dev | Local compose; seed data |
| Test | CI pytest + agent skill tests |
| UAT | Full Partywise commit; finance UAT users |
| Prod | TLS, managed Mongo, secret store, feature flags |

Feature flags: `agents.reason_intelligence`, `agents.dunning`, `domain.ptp`, `integrations.erp` — default off until data ready.

Rollback: disable flag; agent catalog hides skill; no STORE migration reverse needed if additive collections.

---

## 8. Integration architecture (later)

| System | Protocol | Consumers |
|--------|----------|-----------|
| ERP AR | REST/SFTP | Payment recon, invoice tools |
| Bank | CAMT/MT940/CSV | Unallocated cash |
| Email | Graph/SMTP | Dunning send + PTP extract |
| Lease DMS | API + OCR | Deposit eligibility |
| Object storage | S3-compatible | Evidence / legal docs |

Adapters behind `IntegrationPort` interfaces so agents depend on tools, not vendors.

---

## 9. Gap from target vs current

| Capability | Current | Target Phase 1 |
|------------|---------|----------------|
| DQ gate blocking agents | Soft advise | Hard fail critical |
| Financial service module | Inline | Extracted tools |
| Domain case entities | Keyword views | Structured Mongo/STORE |
| Comms templates | Absent | Template collection + HITL draft |
| Observability | Audit trail events | Agent metrics dashboard (acceptance/reject rates) |

---

*Architecture choices above are recommendations grounded in verified stack constraints.*
