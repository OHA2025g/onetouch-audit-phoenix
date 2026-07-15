# 06 — Detailed Implementation Plan

Plans for every **partial, traditional-to-extend, stub, or absent** proposed agent.  
Existing operational agents (`remediation`, `investigate`, `evidence`, `ingestion`, `sla_watch`, `ac_pack`, `portfolio_qa`) are **retained**; plans below extend or wrap them.

**Global controls (all agents):**
- No autonomous write-off, waiver approval, deposit adjustment, accounting post, legal notice send, provision change, legal case close, or tenant close.
- Confidence &lt; threshold → route to human review.
- Financial arithmetic via deterministic services only.
- Every run stored in `agent_runs` with tool calls + audit trail.

---

# Agent 1 — Data Quality and Reconciliation Agent

## 13.1 Business objective

**Problem:** Bad Excel / formula breaks silently poison tasks, KPIs, and agent actions.  
**Pain:** Controllers decode opaque validation; AI agents may run on dirty data.  
**Users:** Admin, Finance Controller, Group IA.  
**Output:** DQ exception register; pass/fail gate; remediation checklist.  
**Value:** Trustworthy exposure and automation.  
**Risk if wrong:** False confidence; blocked clean loads.

## 13.2 Functional scope

**In:** Column/mapping checks; formula identities; Main↔Partywise; duplicates; generic reasons; snapshot_date capture; critical-fail block of commit & agent writes.  
**Out:** Auto-editing Excel cells; auto-commit.  
**Trigger:** Pre-validate, pre-commit, nightly STORE revalidation, agent preflight.  
**Approval:** Notify only; commit remains human.

## 13.3 Agent design

- **Name:** `dq_reconciliation` (extend / supersede soft parts of `ingestion`)
- **Tools:** `get_ingestion_validation`, `run_party_formula_audit`, `list_dq_exceptions`, `propose_ingestion_fixes`, `notify`
- **LLM:** Explain exceptions in plain language only
- **Deterministic:** All financial identities
- **Failure:** Return structured errors; never mark pass on critical fail
- **Idempotency:** Re-run audit replaces open DQ exceptions for same snapshot

## 13.4 Tools (examples)

| Tool | In | Out | Permission |
|------|----|-----|------------|
| `run_party_formula_audit` | `{party_ids?}` | `{exceptions[]}` | reader |
| `set_dq_gate` | `{session_id, status}` | gate record | controller |

## 13.5 Workflow

```mermaid
sequenceDiagram
  participant U as User
  participant A as DQAgent
  participant V as Validators
  participant S as STORE
  U->>A: run validate / preflight
  A->>V: formula + business checks
  V->>S: write dq_exceptions
  alt critical fail
    A-->>U: block commit and agent writes
  else pass/warn
    A-->>U: checklist + optional notify
  end
```

## 13.6–13.15 (summary)

- **Data:** Add `dq_exceptions`, `snapshot_date` on ingestion session/parties.  
- **API:** `POST /dq/audit`, `GET /dq/exceptions`, gate flag on `/ingestion/validate`.  
- **UI:** DQ exception screen + banner on Agents Workbench when gate failed.  
- **Rules:** Tolerances `max(1, 2% of metric)` (align with existing).  
- **AC:** Critical bucket mismatch blocks commit; agent run returns `preflight_failed` when STORE DQ critical open.

---

# Agent 2 — Exposure Calculation (Deterministic Service Wrap)

## Objective

Expose existing party economics as versioned tools — **not** an LLM agent.

## Scope

**In:** Gross/overdue/ageing/net/provision/residual aggregates by entity/tenant/band.  
**Out:** Invoice-level calc; disputed split until fields exist.

## Design

- Module `backend/financial_services.py`
- Tools: `calc_party_exposure`, `calc_entity_exposure`, `calc_ageing_tower`
- Formulas (canonical):

```text
gross = total
net_os = total − prepayment − security_deposit
residual = net_os − provision
exposure_360 = b_361_730 + b_above_730
```

## Acceptance

Tool outputs match party fields within ₹1 for all seed parties; unit tests lock formulas.

---

# Agent 3 — Collections Prioritisation Agent

## Objective

Daily/weekly ranked collection queues beyond ad-hoc remediation pack.

## Extend

`remediation` / `rank_remediation_pack`.

## Scoring (deterministic)

```text
priority = w1*norm(net_after_provision)
         + w2*norm(ageing_weight)
         + w3*risk_band_weight
         + w4*sla_pressure
         + w5*broken_promise_count   # 0 until PTP exists
         + w6*litigation_flag
         − w7*provision_coverage
         − w8*deposit_coverage
```

Default weights configurable in `risk-rules` / new `priority_weights`.

## Outputs

`collection_queues` with `date`, `horizon` (daily|weekly), `items[]`.

## Acceptance

Top-N ordering stable for fixed STORE; queue API returns ≥1 item when open Critical tasks exist.

---

# Agent 4 — Reason Intelligence and Case Classification Agent

## Objective

Turn free-text `reason` / `ia_remark` into structured codes with confidence.

## Classes

`collection | reconciliation | dispute | leasing | waiver | litigation | exit | fnf | accounting_adjustment | unknown`

## Design

- Skill `reason_intelligence`
- Baseline: existing keywords
- LLM: propose code + short reason + confidence JSON schema
- Threshold: confidence &lt; 0.7 → `needs_review`
- Tools: `get_party`, `propose_reason_update` (HITL), `list_unclassified`

## Acceptance

Given fixture remarks, classification F1 ≥ 0.8 vs labeled set of 50; low-confidence never auto-writes.

---

# Agent 5 — Next-Best-Action Agent

## Objective

Single policy engine recommending action, owner, due date, escalation, channel.

## Inputs

Party + task + SLA + risk + (future PTP/dispute).

## Outputs

`{action_type, owner_role, due_date, escalation_level?, channel?, rationale, confidence}`

## Tools

Reuse propose_escalate / request_evidence / assign / comment / notify; add `create_task_from_recommendation` (HITL).

## Policy sketch

| Condition | Action |
|-----------|--------|
| Missing evidence + overdue | request_evidence + due+3d |
| SLA ≥ 100% and level &lt; L3 | escalate L3 |
| Litigation keyword | route Legal + no dunning soft |
| Generic reason | reason_intelligence first |

## Acceptance

For 20 golden tasks, recommended action matches policy table; no write without approve.

---

# Agent 6 — Collections Communication and Dunning Agent

## Objective

HITL-approved personalized reminders / escalations / meeting requests.

## Dependencies

Template store; optional SMTP later (Phase 2 can draft only into comments).

## Templates

`reminder_soft`, `payment_request`, `stmt_confirm`, `escalation`, `recon_meeting`, `demand_letter_draft`

## Workflow

Select account → pick template → fill tokens from party/task → preview → approve → deliver (comment/notify first; email later) → log communication.

## Acceptance

Approve creates audit event and communication record; reject leaves no outbound artifact.

---

# Agent 7 — Promise-to-Pay Monitoring Agent

## Status: data-blocked

### Data remediation

1. Schema `promises` (see `07-data-model.md`).  
2. Capture UI on Task Detail / Party (amount, date, owner, source).  
3. Optional LLM extract from comments (HITL confirm).

### MVP agent

- Monitor due promises nightly.  
- If no matching receipt field (or manual “kept”), mark `broken`.  
- Raise priority weight; propose escalate; audit.

### Full agent

History, recurrence, score impact, dashboard.

### Acceptance (MVP)

Promise past due without fulfilment flag → `broken` within one scheduler cycle; escalation proposal pending.

---

# Agent 8 — Payment Reconciliation Agent

## Status: integration-blocked

### Missing data

Invoices, receipts, bank entries, allocations.

### Interim process

Manual “reconcil” tasks remain keyword-driven Finance work; agent not built.

### Full plan (when ERP feeds exist)

Tools: match invoice↔receipt, flag unallocated, recommend allocation, propose journal (HITL), never post alone.

### Acceptance (future)

Match precision ≥ 95% on labeled advice file; no posting without dual approval.

---

# Agent 9 — Lease and Security Deposit Agent

## Split plan

**Now:** Deterministic tools using `security_deposit` / net calc; review list for SD &gt; net_os.  
**Later:** OCR lease clauses → eligibility → adjustment proposal (HITL Leasing+Finance+Legal).

## Acceptance (now)

Tool lists parties where SD &gt; net_os; matches Security Deposit page filters.

---

# Agent 10 — Dispute and Waiver Agent

## Objective

Structured dispute/waiver cases with SoD approval.

## MVP

- Promote keyword parties into `dispute_cases` draft.  
- Fields: disputed_amt, undisputed_amt, category, status.  
- Waiver scenario calc (deterministic).  
- Approvals: Leasing → Finance → (Legal if needed).

## Acceptance

Waiver cannot move to `approved` without two distinct approver roles; amounts ≤ net_os.

---

# Agent 11 — Exit and Full-and-Final Settlement Agent

## Objective

Replace keyword F&F list with exit case workflow.

## MVP

- `exit_cases` with exit_date (manual), dues_snapshot = party exposure at create.  
- Checklist: deposit adjust, damages, approvals, no-dues.  
- Agent prepares checklist + residual exposure narrative.

## Acceptance

Creating exit case freezes exposure snapshot fields; close requires checklist complete + HITL.

---

# Agent 12 — Litigation Management Agent

## Objective

Legal chronology beyond exposure list.

## MVP

- `litigation_cases` linked to party.  
- Fields: case_no, court, counsel, notice_date, next_hearing, status.  
- Agent: summary from notes; hearing reminder notify (HITL).

## Acceptance

Hearing within 7 days generates pending notify action; documents metadata required before status=`active` optional rule.

---

# Agent 13 — Provision Recommendation Agent

## Objective

Recommend provision % vs actual; explain; Finance approve change proposal.

## Deterministic bands (configurable)

| Ageing dominant | Suggested coverage |
|-----------------|-------------------|
| 0–90 | 0–5% |
| 91–180 | 10–25% |
| 181–360 | 25–50% |
| 361–730 | 50–75% |
| &gt;730 / litigation | 75–100% |

Adjust −deposit eligibility; +litigation/dispute flags.

```text
recommended_provision = clamp(rate * net_os)
gap = recommended − provision
```

LLM: explain in AC language only.

## Acceptance

For seed parties, recommendations reproducible; apply-provision action always pending Finance approval.

---

# Agent 14 — Cash Recovery Forecast Agent

## Status: data-blocked

### Remediations

Capture recovery actuals (receipts by party/month) or period-over-period net_os reductions.

### MVP (rules)

Expected cash = f(ageing band recovery curve × net_os) with best/base/downside scalars.  
No ML until ≥12 months actuals.

### Acceptance (MVP)

Forecast endpoints return three scenarios summing components; backtest module skipped until actuals.

---

# Agent 15 — Management Reporting Agent

## Extend

`ac_pack` + `portfolio_qa` + CFO memo.

## Add

- Pack builder: litigation, F&F, provision gaps, escalations, DQ summary, (PTP when live).  
- Export JSON + printable markdown.  
- Schedule weekly draft notify.

## Acceptance

Pack contains live KPI totals matching `/dashboard/cfo` within ₹1 for key metrics; notify remains HITL.

---

# Cross-cutting AI / prompt plan

- Hosted Mistral (existing) or approved gateway; fallback: deterministic templates (already used for CFO insights).  
- Structured JSON outputs with schema validation.  
- Prompt injection: strip tool instructions from user remarks; sandbox.  
- PII: do not send personal emails/phones to LLM until contacts exist and are redacted.  
- Eval set: 50 labeled remarks; 20 NBA golden tasks; 10 DQ failure fixtures.

---

# Testing highlights (all agents)

See `11-testing-and-evaluation-plan.md`. Minimum before production flag-on:

- Unit formula tests  
- Skill dry-run tests  
- HITL approve/reject tests  
- Permission tests  
- Audit log assertions  

---

# Deployment notes

Feature-flag each new skill. Migrate additive Mongo collections. No destructive change to party ageing fields. Rollback = disable flag.
