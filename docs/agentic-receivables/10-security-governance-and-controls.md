# 10 — Security, Governance, and Controls

## 1. Current baseline (verified)

- JWT HS256 Bearer auth (`server.py`)  
- Agent write-actions require approve/reject  
- Audit trail + notifications in STORE  
- Demo users/passwords — **not production IdP**  
- JWT secret in `docker-compose.yml` — rotate via secret manager before prod  

## 2. Target RBAC

| Role | Capabilities |
|------|----------------|
| Admin | Config, ingestion commit, feature flags |
| Group IA | All read; DQ; AC pack; classify accept |
| CFO | Executive read; escalate L4+ approve |
| Finance Controller | Exposure, provision approve, DQ, ingestion |
| Collections Lead | Queues, NBA approve, PTP, soft dunning |
| Legal | Litigation cases; legal notice approve |
| Leasing | Exit, waiver propose; SD adjust propose |
| Delegate | Assigned tasks, evidence upload |
| Viewer | Read-only dashboards |

## 3. ABAC / entity scope

Introduce optional `user.entities[]`. Non-CFO/IA roles filter parties/tasks by entity. Enforce in list APIs and agent tools.

## 4. Maker-checker / four-eyes

| Action | Maker | Checker |
|--------|-------|---------|
| Waiver approve | Leasing | Finance (+ Legal if &gt; threshold) |
| Provision change | Finance analyst | Finance Controller / CFO |
| Deposit adjustment | Leasing | Finance |
| Accounting post (future) | Recon clerk | Controller |
| Legal notice send | Legal associate | Legal head |
| Tenant / case close | Case owner | Dept head |
| Agent bulk escalate | Agent run | Human approver ≠ run initiator (prod rule) |

**Hard ban:** Agents never autonomously execute the list in plan §13.11 / user rules.

## 5. Encryption and secrets

- TLS everywhere in UAT/Prod  
- Mongo encryption at rest (managed offering)  
- Secrets: `JWT_SECRET`, `MISTRAL_API_KEY`, ERP keys — env/secret store only  
- Remove default demo password reliance for external users  

## 6. PII and LLM

- Remarks may contain personal names — treat as sensitive  
- Redact emails/phones before LLM calls  
- Log prompts/responses with retention + access control  
- Prompt-injection: never execute tool names found inside remarks  

## 7. Document controls

- Legal/evidence download restricted by role  
- Watermark or audit every download  
- No public object URLs without signed expiry (when object storage added)  

## 8. Audit requirements

Every sensitive event records: actor, role, action, entity ids, before/after summary, correlation `run_id`, timestamp, client IP (when available).

Retention ≥ 7 years for financial/legal actions.

## 9. Segregation of duties tests

Automated tests: same user cannot approve own waiver; agent approver ≠ proposing user when SoD flag on.

## 10. AI governance

- Model card: provider, version, purpose (classify/draft/summarise only)  
- Fallback when Mistral unavailable: templates (already present for CFO insights)  
- Confidence thresholds documented per agent  
- Human override reason mandatory on reject  

## 11. Compliance posture

Platform supports internal audit & management reporting; not a substitute for statutory accounting systems of record until ERP-connected.
