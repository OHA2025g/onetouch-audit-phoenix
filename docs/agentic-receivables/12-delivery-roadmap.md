# 12 — Delivery Roadmap

## 1. Phase overview

```mermaid
flowchart LR
  P0[Phase0 Audit Docs]
  P1[Phase1 Control Visibility]
  P2[Phase2 Assisted Collections]
  P3[Phase3 Specialised Resolution]
  P4[Phase4 Predictive]
  P0 --> P1 --> P2 --> P3 --> P4
  BlockERP[ERP Bank feeds]
  BlockERP -.->|unblocks| Recon[Payment Recon]
  P2 -.-> Recon
```

| Phase | Focus | Agents / outcomes | Exit criteria |
|-------|-------|-------------------|---------------|
| **0** | Audit & foundation | This doc pack; DQ baseline numbers | Docs accepted; baseline published |
| **1** | Control & visibility | DQ gate; Exposure tools; Prioritisation v2; Reason Intelligence MVP; Reporting/`ac_pack` harden | Gates block bad commits; queues live; classify HITL |
| **2** | Assisted execution | NBA formal; Comms drafts HITL; PTP schema+monitor; task/escalation reuse | Templates+PTP in UAT |
| **3** | Specialised resolution | Dispute/Waiver; Exit/F&F; Litigation cases; SD tools (+ lease OCR if docs) | Case entities replace keyword-only ops |
| **4** | Predictive | Provision recommendation agent; Forecast v1 after actuals | FIN-approved recommendations; 3 scenarios |

**Blocked parallel track:** Payment Reconciliation — starts only when ERP/bank adapters deliver invoice+receipt data.

---

## 2. Workstreams

| Stream | Owner (role) | Phases |
|--------|--------------|--------|
| Data / DQ | Finance Controller + Backend | 0–1 |
| Agent platform | Backend TL | 1–4 |
| Domain cases | Full-stack | 2–3 |
| Frontend UX | Frontend TL | 1–3 |
| Security / SoD | Security + Backend | 1–3 |
| Integrations | Data Architect | 2–4 |
| QA | QA Lead | all |
| Change mgmt | IA / Product | all |

---

## 3. Dependencies

| Item | Depends on |
|------|------------|
| Prioritisation + PTP weight | PTP schema |
| Dunning email send | SMTP/Graph + templates |
| Payment recon agent | ERP + bank |
| Lease clause agent | DMS + OCR |
| Forecast backtest | Monthly recovery actuals (≥6–12 months) |
| Entity ABAC | User entity assignments |

---

## 4. Milestones (indicative)

| Milestone | Deliverable |
|-----------|-------------|
| M0 | Docs `01`–`13` accepted |
| M1 | DQ gate + financial_services + queue API + Reason MVP |
| M2 | NBA + Comms draft + PTP monitor |
| M3 | Dispute/Exit/Litigation case UIs |
| M4 | Provision agent + forecast flag |
| M5 | ERP recon pilot (optional calendar) |

Exact calendar dates are organisation-dependent; sequence is fixed by data readiness.

---

## 5. Risks

| Risk | Mitigation |
|------|------------|
| Seed 306 ≠ full Partywise | Commit Partywise in UAT early |
| Keyword false positives | Structured cases + HITL classify |
| LLM cost/latency | Deterministic first; LLM optional |
| Dual STORE/Mongo truth | Explicit reload-from-Mongo path |
| Scope creep into ERP replacement | Stay assurance + orchestration layer |

---

## 6. Roles (RACI sketch)

| Decision | A | R | C | I |
|----------|---|---|---|---|
| Formula definitions | Finance Ctrl | Backend | IA | CFO |
| Agent production flag | Product | Backend | Security | Users |
| Waiver policy | Leasing head | App | Legal/Finance | IA |

---

## 7. Why Phase 1 first

Highest financial trust leverage: **clean data**, **correct exposure math**, **ranked work**, **structured reasons**, **management pack** — all feasible on **current** Main/PPT/Partywise data without ERP.
