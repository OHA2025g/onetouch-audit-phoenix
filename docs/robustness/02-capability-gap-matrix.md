# Capability Gap Matrix

| ID | Capability | Current | Target | Gate | Priority |
|----|------------|---------|--------|------|----------|
| G1-01 | Core STORE → Mongo persist + reload | **Done** | Authoritative Mongo | 1 | P0 |
| G1-02 | Parties boot from Mongo | **Done** | Load on startup | 1 | P0 |
| G1-03 | Optimistic locking / versions | **Done** (tasks, promises, exceptions, DQ, comments, evidence, agents, reasons) | All mutating docs | 1 | P1 |
| G1-04 | Idempotency keys on writes | **Done** (core writes + escalate/reverse/replay/reject/dq/collections/reasons) | Broader surface | 1 | P1 |
| G1-05 | Uploads volume | **Done** | Named volume | 1 | P1 |
| G2-01 | Executable versioned controls | **Done** (48/0, engine 1.2.0) | Real engine | 2 | P0 |
| G2-02 | Decimal money math | **Done** | Decimal | 2 | P0 |
| G2-03 | Remove hard-coded financials | **Done** | Dynamic only | 2 | P0 |
| G2-04 | Period snapshots | **Done** | Real snapshots | 2 | P1 |
| G3-01 | Authenticate all business APIs | **Done** | 100% | 3 | P0 |
| G3-02 | Authorize every action | **Done** (middleware action map) | Every mutating route | 3 | P0 |
| G3-03 | OIDC / MFA-ready | **Partial** (Keycloak MFA + corp overlay template) | Customer IdP secrets | 3 | P1 |
| G3-04 | Disable demo in production | **Done** | Prod profile off | 3 | P0 |
| G4-01 | Evidence file vault | **Done** | Scan + versioning | 4 | P0 |
| G5-01 | Durable workflows | **Done** | Outbox | 5 | P1 |
| G6-01 | Ingestion reversible/idempotent | **Done** (hash + rollback + reverse + full replay) | Full lifecycle | 6 | P0 |
| G7-01 | OTel + CI gates | **Done** | Collector overlay | 7 | P1 |
| G8-01 | AI provenance + redaction | **Done** | Evals | 8 | P1 |
| G8-02 | Structured cases | **Done** (FKs + approvals + versions on promote) | Complete models | 8 | P1 |
| G9-01 | Backup/DR + real exports | **Done** | Ops runbooks | 9 | P1 |

**Blocked on customer credentials only:** Azure AD / Okta federation secrets for `docker-compose.oidc-corp.yml`.
