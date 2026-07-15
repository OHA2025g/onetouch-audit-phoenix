# 08 — API Specification

Base path: `/api`. Auth: Bearer JWT unless noted. All mutating agent/domain writes audit-logged.

## 1. Existing APIs to reuse (verified)

See `01-current-system-audit.md` §5 — parties, dashboard, tasks, SLA, reports, agents, ingestion, AI, config.

**Do not duplicate** exposure totals already on `/dashboard/cfo`, `/parties`, `/reports/*`.

---

## 2. Agent APIs (extend existing)

### GET `/agents/catalog`

Response already includes purpose / what_it_does / you_achieve (`catalog.py`). Add new skills as they ship.

### POST `/agents/run`

```json
{ "agent": "reason_intelligence", "goal": "Classify party P-001", "params": { "party_id": "..." } }
```

Response: `{ run: AgentRun }`  
Errors: `400` unknown agent; `403` auth; `409` `preflight_failed` if DQ gate critical.

### POST `/agents/runs/{id}/approve` | `/reject`

Unchanged pattern; extend allowed write tools carefully.

---

## 3. DQ APIs

| Method | Route | Body / Query | Response | Auth |
|--------|-------|--------------|----------|------|
| POST | `/dq/audit` | `{ scope: "store"\|"session", session_id? }` | `{ summary, exceptions[] }` | controller+ |
| GET | `/dq/exceptions` | `severity,status,limit` | `{ items, total }` | reader |
| PATCH | `/dq/exceptions/{id}` | `{ status, note }` | exception | controller |

**Idempotency:** `POST /dq/audit` with same snapshot fingerprint replaces open exceptions for that fingerprint.

---

## 4. Financial services

| Method | Route | Notes |
|--------|-------|-------|
| GET | `/finance/exposure/party/{pid}` | Deterministic breakdown |
| GET | `/finance/exposure/entity/{entity}` | Aggregate |
| GET | `/finance/ageing/summary` | Alias or wrap existing `/ageing/summary` |

---

## 5. Prioritisation / queues

| Method | Route | Body |
|--------|-------|------|
| POST | `/collections/queues/build` | `{ horizon: "daily"\|"weekly", top_n }` |
| GET | `/collections/queues/latest` | `horizon` |

---

## 6. Reason intelligence

| Method | Route | Body |
|--------|-------|------|
| POST | `/reasons/classify` | `{ party_id }` or `{ text }` |
| GET | `/reasons/queue` | `status=needs_review` |
| POST | `/reasons/{id}/accept` | `{ edited_code?, edited_reason? }` |

---

## 7. NBA

| Method | Route | Body |
|--------|-------|------|
| POST | `/nba/recommend` | `{ task_id }` or `{ party_id }` |
| POST | `/nba/{id}/approve` | executes via same HITL path as agents |

---

## 8. Communications

| Method | Route |
|--------|-------|
| GET/POST | `/comms/templates` |
| POST | `/comms/draft` | `{ template_key, party_id, task_id? }` |
| POST | `/comms/{id}/approve` |
| GET | `/comms` | filters |

---

## 9. Promises (PTP)

| Method | Route |
|--------|-------|
| POST | `/promises` | create |
| GET | `/promises` | `status,party_id,from,to` |
| POST | `/promises/{id}/fulfil` | `{ actual_amount, actual_date }` |
| POST | `/promises/monitor/run` | scheduler/manual — marks broken |

Errors: `422` invalid amount/date; `409` already terminal status.

---

## 10. Dispute / waiver / exit / litigation

CRUD-style:

- `/disputes`, `/disputes/{id}`, `/disputes/{id}/waivers`  
- `/exits`, `/exits/{id}/checklist`  
- `/litigation`, `/litigation/{id}/events`, `/litigation/{id}/documents` (metadata)

Approvals: `POST .../approve` with role check; `403` if SoD violated.

---

## 11. Provision recommendations

| Method | Route |
|--------|-------|
| POST | `/provisions/recommend` | `{ party_id? }` batch or single |
| POST | `/provisions/recommendations/{id}/approve` | FIN only |

---

## 12. Forecast (phase 4)

| Method | Route |
|--------|-------|
| POST | `/forecasts/run` | `{ as_of, scenarios[] }` |
| GET | `/forecasts/latest` | |

Return `501` while feature flag off / no actuals.

---

## 13. Payment recon (blocked)

Reserve:

- `/recon/invoices`, `/recon/receipts`, `/recon/matches`, `/recon/matches/{id}/approve`  
Documented only; implement after ERP adapter.

---

## 14. Common conventions

- Pagination: `limit`, `offset` or cursor `next`  
- Sorting: `sort=field:asc|desc`  
- Errors: `{ detail: string, code?: string }`  
- Idempotency-Key header on approve endpoints  
- All writes append `audit_trail` `{ action, actor, entity_type, entity_id, at, details }`
