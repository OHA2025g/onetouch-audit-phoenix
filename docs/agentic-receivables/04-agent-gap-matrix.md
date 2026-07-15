# 04 — Agent Gap Matrix

**Legend — Presence:** Partial | Traditional | Stub | Not present | Operational (existing 7 only)  
**Legend — Data readiness:** Full | Mapping needed | Incomplete | Unreliable text | File-only | External | Missing  

| Agent | Presence status | Existing module | Backend evidence | Frontend evidence | Data readiness | Missing capabilities | Reuse potential | Recommended action | Priority |
| ----- | --------------- | --------------- | ---------------- | ----------------- | -------------- | -------------------- | --------------- | ------------------ | -------- |
| 1 Data Quality & Reconciliation | Partial | Excel ingestion + `ingestion` agent + ACC controls | `excel_ingestion.py` validate; `skill_ingestion`; `CONTROL_LIBRARY` AR-ACC-001..003 | `DataIngestion.jsx`; Agents Workbench | Full snapshot; strengthen gates | Hard block on critical DQ; snapshot dates; formula/external-link scan; full ACC enforcement | High — extend existing | Extend DQ gate + agent | P0 |
| 2 Exposure Calculation | Traditional | Party economics + dashboards | Party fields; `cfo_dashboard`; `kpi_drilldown.py` | Ageing, Net Exposure, Entity, Party, CFO | Full (party snapshot) | Invoice-level; disputed split; agent tool wrap | High — wrap deterministic | Deterministic financial service/tools | P0 |
| 3 Collections Prioritisation | Partial | `remediation` agent | `rank_remediation_pack`; `skill_remediation` | Escalation CTA; Agents Workbench | Incomplete (no PTP) | Queue entity; PTP/broken factor; richer deposit/provision weights | High | Extend remediation | P0 |
| 4 Reason Intelligence | Partial (heuristic today) | Keyword risk/routing | `compute_risk_score`; `rebuild_derived_state` | Party/Exceptions/AC | Incomplete / unreliable text (51% empty reason) | Taxonomy; LLM classify; confidence; review queue | Medium — keep keywords | New `reason_intelligence` skill | P1 |
| 5 Next-Best-Action | Partial | remediation / sla_watch proposes | propose_* tools; escalate/request_evidence/notify | Task/SLA/Escalation | Available for tasks | Unified policy; owner/due/comms type; task create tool | High | Formalise NBA module | P1 |
| 6 Comms & Dunning | Stub | Comments + notify | `add_comment`; `notify`; draft_message | Notification inbox | Missing templates/channels | Template store; personalise; send; delivery track | Medium — HITL pattern | New dunning agent + templates | P2 |
| 7 Promise-to-Pay | Not present | — | No matches | — | Missing | Entire PTP lifecycle | Low until schema | Capture + monitor agent | P2 (blocked) |
| 8 Payment Reconciliation | Not present | Remark “reconcil” → Finance | Keyword only in `rebuild_derived_state` | — | Missing / external | Invoice-receipt match; allocation; posting | None until ERP | Integration then agent | P3 (blocked) |
| 9 Lease & Security Deposit | Traditional partial | SD field + review page | `security_deposit`; AR-ACC-005 title | `SecurityDeposit.jsx` | SD amount full; lease docs missing | Clause extract; eligibility; adjustment approval | Medium | SD tools now; lease later | P2/P3 |
| 10 Dispute & Waiver | Traditional partial | Keyword reports + AC metrics | `/reports/legal`; AC waiver_* | `Litigation.jsx`; AC | Unstructured text | Structured amounts; scenarios; SoD approval | Medium | Entities + agent | P2 |
| 11 Exit & F&F | Traditional partial | F&F report | `/reports/fnf` | `Fnf.jsx` | Exposure + keywords | Exit date; dues engine; no-dues; close | Medium | Exit case + agent | P2 |
| 12 Litigation Management | Traditional partial | Legal report | `/reports/legal` | `Litigation.jsx` | Exposure + keywords | Case chronology; hearings; counsel; docs | Medium | Legal case + agent | P2 |
| 13 Provision Recommendation | Partial (traditional gap calc) | Provision report | `/reports/provision`; ACC-004 | `Provision.jsx` | Full inputs for bands | Recommended %; explain; FIN approve | High | Rules + explain agent | P1 |
| 14 Cash Recovery Forecast | Not present | — | — | — | Missing history | Forecast scenarios; backtest; retrain | Low until actuals | Actuals then forecast | P4 (blocked) |
| 15 Management Reporting | Partial | Dashboards + `ac_pack` + `portfolio_qa` + AI memo | report APIs; `skill_ac_pack`; AI routes | CFO, AC, Ageing, Agents | Full exposure; weak PTP/forecast | Unified pack export; missing domain dashboards | High | Extend reporting agents | P0/P1 |

### Existing assurance agents (reference — already operational)

| Agent ID | Presence | Module | Action |
|----------|----------|--------|--------|
| remediation, investigate, evidence, ingestion, sla_watch, ac_pack, portfolio_qa | Operational | `backend/agents/*`, `/api/agents/*`, `AgentsWorkbench.jsx` | Retain; map as tools/building blocks for domain agents above |

---

## Decision rules applied

| Scenario | Agents | Outcome |
|----------|--------|---------|
| A — Complete | Existing 7 (own scope) | Improve tests/observability only |
| B — Partial | 1, 3, 4, 5, 13, 15 | Extension plans in `06` |
| C — Traditional | 2, 9–12 | Retain deterministic UI; wrap tools; add entity layers where needed |
| D — Absent + data | — | None fully in this class without capture |
| E — Absent + partial data | 6, 10–12 overlays | Data remediation + MVP agent |
| F — Absent + no data | 7, 8, 14 | Dependencies before build |

---

*All file references are repository paths verified during audit.*
