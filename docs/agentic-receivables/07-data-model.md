# 07 — Data Model

Extends the existing party-centric STORE without duplicating ageing economics.

## 1. Current core (verified)

### Party (STORE / Mongo `parties`)

| Field | Type | Nullable | Notes |
|-------|------|----------|-------|
| id | string | no | Assigned at build |
| entity | string | no | |
| party | string | no | Tenant/brand name |
| tcode | string | yes | 12% empty in seed |
| b_0_30 … b_above_730 | number | no | Ageing |
| total | number | no | Gross |
| prepayment | number | no | |
| security_deposit | number | no | |
| net_os | number | no | |
| provision | number | no | |
| net_after_provision | number | no | Residual |
| consider | string | yes | |
| ia_remark | string | yes | |
| reason | string | yes | |
| risk_score | int | derived | |
| risk_band | string | derived | |
| snapshot_date | date | **add** | Currently missing |

Indexes (Mongo): `{entity:1,tcode:1}`, `{risk_band:1}`, `{net_after_provision:-1}`.

### Task / Exception / Evidence / AgentRun

Retain existing shapes in `server.py` `rebuild_derived_state` and agent runtime. Add foreign keys to new case entities where relevant (`dispute_case_id`, `litigation_case_id`, …).

---

## 2. New entities (target)

### dq_exceptions

| Field | Type | Notes |
|-------|------|-------|
| id | string PK | |
| source | enum | seed\|ingestion\|nightly |
| party_id | string FK nullable | |
| code | string | bucket_mismatch, … |
| severity | enum | critical\|warn\|info |
| message | string | |
| metrics | object | expected/actual |
| status | enum | open\|resolved\|waived |
| created_at / resolved_at | datetime | |

### collection_queues

| Field | Type |
|-------|------|
| id | PK |
| horizon | daily\|weekly |
| as_of | date |
| items[] | {party_id, task_id?, score, rank} |

### reason_classifications

| Field | Type |
|-------|------|
| id | PK |
| party_id | FK |
| code | enum class |
| proposed_reason | string |
| confidence | float |
| status | proposed\|accepted\|rejected |
| model_version | string |
| reviewer_id | string nullable |

### communications / templates

**templates:** id, key, channel, subject, body, tokens[], active  
**communications:** id, party_id, task_id?, template_key, body_rendered, status (draft\|approved\|sent\|failed), delivery_meta, approved_by, timestamps

### promises (PTP)

| Field | Type | Notes |
|-------|------|-------|
| id | PK | |
| party_id | FK | |
| task_id | FK nullable | |
| promised_amount | number | |
| promised_date | date | |
| commitment_date | date | |
| source | enum | manual\|comment_extract\|email |
| owner_id | string | |
| status | enum | open\|kept\|broken\|cancelled |
| actual_amount / actual_date | number/date nullable | |
| broken_at | datetime nullable | |
| audit | standard | |

Indexes: `{promised_date:1,status:1}`, `{party_id:1}`.

### dispute_cases / waiver_requests

**dispute_cases:** id, party_id, disputed_amt, undisputed_amt, category, status, sla_due, evidence_ids[]  
**waiver_requests:** id, dispute_id?, party_id, requested_amt, scenario_json, status, approvals[] (role, user, at, decision)

### exit_cases

id, party_id, exit_date, dues_snapshot (object copy of exposure), damages, deposit_adjustment, checklist{}, status, approvals[]

### litigation_cases

id, party_id, case_no, court, counsel, notice_date, next_hearing, status, chronology[] {at, event, note}, document_ids[]

### provision_recommendations

id, party_id, recommended_amt, recommended_pct, actual_provision, gap, rationale, status, approved_by

### forecasts (later)

id, as_of, scenario (best\|base\|downside), party_id nullable, entity nullable, amount, method, model_version

### invoices / receipts / allocations (integration-blocked)

Stub schemas only — do not create until ERP feed defined:

- invoices: id, party_id, invoice_no, invoice_date, due_date, amount, open_amount  
- receipts: id, amount, value_date, reference, unallocated_amount  
- allocations: receipt_id, invoice_id, amount, status

### agent_recommendations (optional normalise)

id, run_id, agent, payload, confidence, human_decision, decided_by, decided_at

---

## 3. ER diagram (logical)

```mermaid
erDiagram
  PARTY ||--o{ TASK : generates
  PARTY ||--o{ EXCEPTION : raises
  PARTY ||--o{ PROMISE : commits
  PARTY ||--o{ DISPUTE_CASE : has
  PARTY ||--o{ EXIT_CASE : exits
  PARTY ||--o{ LITIGATION_CASE : litigates
  PARTY ||--o{ REASON_CLASSIFICATION : classified
  PARTY ||--o{ PROVISION_RECOMMENDATION : reviewed
  TASK ||--o{ EVIDENCE : attaches
  TASK ||--o{ COMMUNICATION : sends
  DISPUTE_CASE ||--o{ WAIVER_REQUEST : may_have
  AGENT_RUN ||--o{ AGENT_RECOMMENDATION : produces
  DQ_EXCEPTION }o--|| PARTY : may_ref
```

---

## 4. Lineage

```text
Excel Partywise/PPT/Main → excel_ingestion → parties
parties → rebuild_derived_state → exceptions, tasks
parties + remarks → reason_classifications (new)
parties → provision_recommendations (new)
tasks/comments → promises (new, HITL)
agent skills → agent_runs → audit_trail
```

---

## 5. Retention

| Store | Retention |
|-------|-----------|
| agent_runs / audit_trail | ≥ 7 years (audit) |
| communications | ≥ 7 years |
| litigation docs meta | life of case + 7 years |
| dq_exceptions | 2 years |
| forecasts | 3 years |

---

## 6. Constraints

- `promised_amount` &gt; 0  
- `disputed_amt + undisputed_amt` ≤ `net_os` (+ tolerance)  
- Waiver approved_amt ≤ disputed or requested with audit reason  
- Provision recommendation apply cannot exceed 100% of net_os without override reason  

*Existing party formula identities remain source of truth for snapshot exposure.*
