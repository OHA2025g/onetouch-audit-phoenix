# 02 — Agent Inventory

Maps **15 proposed domain agents** to repository evidence, plus inventory of the **7 existing operational agents**.

Legend — presence status:
- **PRESENT AND OPERATIONAL** — end-to-end usable with STORE data and HITL where needed
- **PARTIALLY PRESENT** — some components exist; full use case incomplete
- **PRESENT AS TRADITIONAL FUNCTIONALITY** — capability exists without agent orchestration
- **STUB OR PLACEHOLDER** — mock / keyword / incomplete write path
- **NOT PRESENT** — no behavioural equivalent after search
- **UNKNOWN** — evidence insufficient (not used after this audit)

---

## Part A — Existing operational agents (verified)

| ID | Purpose | Evidence | Read/Write | HITL |
|----|---------|----------|------------|------|
| `remediation` | Rank overdue/high-exposure tasks; propose evidence/escalate/comment | `catalog.py`, `skills.skill_remediation`, `tools.rank_remediation_pack`, Escalation “Agent pack” | Read + proposed writes | Yes |
| `investigate` | Explain red KPI/heatmap; drivers + links | `skill_investigate`, KPI/heatmap “Investigate” CTAs | Mostly read; optional comment | Yes if write |
| `evidence` | Score evidence pack; accept vs re-request | `skill_evidence`, Evidence “Pack agent” | Read + mark/request | Yes |
| `ingestion` | Interpret Excel validation; propose DQ fixes (no auto-commit) | `skill_ingestion`, Data Ingestion “DQ agent” | Read + notify | Yes |
| `sla_watch` | SLA funnel + escalate/notify proposals | `skill_sla_watch`, SLA “Agent watch” | Read + escalate/notify | Yes |
| `ac_pack` | Audit Committee brief from live STORE | `skill_ac_pack`, AC “Agent pack” | Read + optional notify | Yes for notify |
| `portfolio_qa` | Portfolio Q&A over KPIs/SLA/heatmap | `skill_portfolio_qa` | Read-only | N/A |
| `invoice_extract` | Upload invoice PDF/image → structured fields → HITL confirm into recon | `skill_invoice_extract`, `/invoices/*`, Invoice Extract page | Read + HITL write via confirm API | Yes |

**APIs:** `GET /api/agents/catalog`, `POST /api/agents/run`, `GET /api/agents/runs`, `GET /api/agents/approvals`, `POST .../approve|reject`  
**UI:** `frontend/src/pages/AgentsWorkbench.jsx`  
**Persistence:** `STORE["agent_runs"]`

---

## Part B — Proposed agents (1–15)

### Agent 1 — Data Quality and Reconciliation Agent

| Attribute | Finding |
|-----------|---------|
| **Status** | PARTIALLY PRESENT |
| **Equivalence** | `ingestion` agent + `excel_ingestion.validate_session` / per-row checks + control titles `AR-ACC-001..003` |
| **Backend** | `backend/excel_ingestion.py`, `backend/agents/skills.py` `skill_ingestion`, `CONTROL_LIBRARY` |
| **Frontend** | `DataIngestion.jsx`, Agents Workbench |
| **Gaps** | No hard block of downstream agents on critical DQ fail; no snapshot-date / mixed-period validation; broken Excel formulas / external links not scanned; ACC controls not all enforced as runtime formula audits |
| **Reuse** | Extend `ingestion` agent + validators; wire DQ gate into agent runtime preflight |
| **Action** | Extension plan (Phase 1) |

### Agent 2 — Exposure Calculation Agent

| Attribute | Finding |
|-----------|---------|
| **Status** | PRESENT AS TRADITIONAL FUNCTIONALITY |
| **Equivalence** | Party field economics + CFO/KPI aggregations |
| **Backend** | Party fields; `cfo_dashboard`, `kpi_drilldown.py`, ageing summary |
| **Frontend** | Ageing / Net Exposure / Entity / Party / CFO |
| **Gaps** | Not wrapped as agent tool; no invoice-level gross; disputed vs undisputed split absent |
| **Reuse** | Deterministic `financial_services` / agent tools — **do not** LLM-calculate |
| **Action** | Wrap as deterministic service (Phase 1) |

### Agent 3 — Collections Prioritisation Agent

| Attribute | Finding |
|-----------|---------|
| **Status** | PARTIALLY PRESENT |
| **Equivalence** | `remediation` / `rank_remediation_pack` |
| **Gaps** | No PTP/broken-promise factor; no first-class daily/weekly queue entity; limited deposit/provision scoring dimensions |
| **Reuse** | Extend remediation scoring + queues |
| **Action** | Extension (Phase 1) |

### Agent 4 — Reason Intelligence and Case Classification Agent

| Attribute | Finding |
|-----------|---------|
| **Status** | PRESENT AS TRADITIONAL FUNCTIONALITY (heuristics) → treat as PARTIAL for agentic target |
| **Equivalence** | Keyword routing in `rebuild_derived_state` / `compute_risk_score` (litigation, dispute, f&f, waiver, reconcil) |
| **Gaps** | No structured reason taxonomy, confidence scores, LLM classification, low-confidence review queue |
| **Reuse** | Keep keywords as baseline; add `reason_intelligence` skill |
| **Action** | New skill + optional LLM (Phase 1–2) |

### Agent 5 — Next-Best-Action Agent

| Attribute | Finding |
|-----------|---------|
| **Status** | PARTIALLY PRESENT |
| **Equivalence** | Propose escalate / request_evidence / comment / notify inside remediation & sla_watch |
| **Gaps** | No unified NBA policy engine; incomplete owner/due-date/comms-type selection; no formal task creation from agent beyond propose tools |
| **Reuse** | Extract shared NBA module used by multiple agents |
| **Action** | Formalise (Phase 2) |

### Agent 6 — Collections Communication and Dunning Agent

| Attribute | Finding |
|-----------|---------|
| **Status** | STUB OR PLACEHOLDER / traditional notify |
| **Equivalence** | `draft_message` strings; `add_comment`; `notify`; in-app notifications |
| **Gaps** | No template library, personalisation engine, email/SMS send, delivery/response tracking, demand-letter workflow |
| **Reuse** | HITL draft → approve pattern from agents |
| **Action** | New domain + agent (Phase 2); outbound channel optional |

### Agent 7 — Promise-to-Pay Monitoring Agent

| Attribute | Finding |
|-----------|---------|
| **Status** | NOT PRESENT |
| **Search** | No PTP/promise fields, APIs, UI, or tools |
| **Data** | Not available |
| **Action** | Data capture + schema first, then agent (Phase 2 blocked on schema) |

### Agent 8 — Payment Reconciliation Agent

| Attribute | Finding |
|-----------|---------|
| **Status** | PRESENT AND OPERATIONAL (demo) + invoice upload extract |
| **Equivalence** | `payment_recon` catalog + `/recon/*` HITL match; `invoice_extract` agent + `/invoices/*` upload→fields→confirm into `recon_invoices` |
| **Backend** | `recon_services.py`, `invoice_extract_services.py`, phase4 routes |
| **Frontend** | `PaymentRecon.jsx`, `InvoiceExtract.jsx` |
| **Gaps** | ERP/bank replace demo feeds; OCR quality for complex PDFs |
| **Action** | Keep HITL; swap adapters when ERP ready |

### Agent 9 — Lease and Security Deposit Agent

| Attribute | Finding |
|-----------|---------|
| **Status** | PRESENT AS TRADITIONAL FUNCTIONALITY (partial) |
| **Equivalence** | `security_deposit` field; `SecurityDeposit.jsx`; control title `AR-ACC-005` |
| **Gaps** | No lease/OCR, eligibility rules engine, adjustment approval workflow, post-adjustment exposure calc service beyond Excel math |
| **Action** | Deterministic SD tools now; lease extraction later when docs available |

### Agent 10 — Dispute and Waiver Agent

| Attribute | Finding |
|-----------|---------|
| **Status** | PRESENT AS TRADITIONAL FUNCTIONALITY (partial) |
| **Equivalence** | Remark keywords; AC `waiver_exposure` / `waiver_cases`; risk score bumps |
| **Gaps** | No structured disputed/undisputed amounts, waiver scenarios, maker-checker waiver approval, addendum tracking |
| **Action** | New entities + agent (Phase 3) |

### Agent 11 — Exit and Full-and-Final Settlement Agent

| Attribute | Finding |
|-----------|---------|
| **Status** | PRESENT AS TRADITIONAL FUNCTIONALITY (partial) |
| **Equivalence** | `/reports/fnf`, `Fnf.jsx` keyword filter (`f&f`, `exit`) |
| **Gaps** | No exit date, dues-to-date engine, damage/restoration lines, no-dues workflow, ledger close |
| **Action** | Structured exit case + agent (Phase 3) |

### Agent 12 — Litigation Management Agent

| Attribute | Finding |
|-----------|---------|
| **Status** | PRESENT AS TRADITIONAL FUNCTIONALITY (partial) |
| **Equivalence** | `/reports/legal`, `Litigation.jsx` keyword filter |
| **Gaps** | No case number, court, hearings, counsel, chronology, document vault, hearing reminders |
| **Action** | Legal case entity + agent (Phase 3); keep report as view |

### Agent 13 — Provision Recommendation Agent

| Attribute | Finding |
|-----------|---------|
| **Status** | PRESENT AS TRADITIONAL FUNCTIONALITY (partial) |
| **Equivalence** | `/reports/provision` gap = max(0, ageing>360 − provision); Provision page; ACC-004 title |
| **Gaps** | No recommended %, explanation pack, finance approval workflow for provision change |
| **Action** | Deterministic band rules + explain skill + HITL (Phase 1–4) |

### Agent 14 — Cash Recovery Forecast Agent

| Attribute | Finding |
|-----------|---------|
| **Status** | NOT PRESENT |
| **Data** | No recovery time series / actual cash vs promise |
| **Action** | Actuals capture then rules-based forecast v1 (Phase 4) |

### Agent 15 — Management Reporting Agent

| Attribute | Finding |
|-----------|---------|
| **Status** | PARTIALLY PRESENT |
| **Equivalence** | CFO/Ageing/AC dashboards + `ac_pack` + `portfolio_qa` + AI memo endpoints |
| **Gaps** | No PTP/broken-promise/forecast/deposit-opportunity agentised packs; limited automated pack export |
| **Reuse** | Extend `ac_pack` / reporting skill family |
| **Action** | Extension (Phase 1); new dashboards when data exists |

---

## Part C — Summary counts (proposed 15)

Primary status per agent (one label each; see gap matrix for detail):

| Status | Count | IDs |
|--------|------:|-----|
| Present and operational (as the named domain agent) | 0 | — |
| Partially present | 6 | 1, 3, 4, 5, 13, 15 |
| Present as traditional functionality | 5 | 2, 9, 10, 11, 12 |
| Stub or placeholder | 1 | 6 |
| Not present | 3 | 7, 8, 14 |
| Unknown | 0 | — |

**Existing 7 assurance agents:** all PRESENT AND OPERATIONAL within their catalogued scope.

---

## Part D — Reuse principle

1. Do not rebuild CFO, ageing, party register, or task workflows.
2. Extend `backend/agents` catalog/skills/tools rather than a parallel orchestrator.
3. Keep financial arithmetic in deterministic Python services.
4. Prefer wrapping `/reports/*` and dashboard analytics as tools.
