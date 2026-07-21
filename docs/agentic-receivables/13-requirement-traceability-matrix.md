# 13 — Requirement Traceability Matrix

Maps business capability → agent → data → API → backend → frontend → control → test → acceptance.

| ID | Business requirement | Agent | Data | API | Backend | Frontend | Control | Test | Acceptance criterion |
|----|----------------------|-------|------|-----|---------|----------|---------|------|----------------------|
| BR-01 | Validate spreadsheet identity formulas | 1 DQ | Excel/parties | `POST /dq/audit`, ingestion validate | `excel_ingestion`, dq service | DQ Exceptions, DataIngestion | Critical gate | DQ unit+integ | Critical mismatch blocks commit |
| BR-02 | Calculate net & residual exposure | 2 Exposure svc | party fields | `/finance/exposure/*`, existing CFO | `financial_services` | Ageing/Net/Party/CFO | ACC-001..003 | Formula unit | Matches fields ±₹1 on seed |
| BR-03 | Rank collection work | 3 Prioritisation | parties/tasks | `/collections/queues/*`, agents/run | extend `rank_remediation_pack` | Collection Queues | HITL writes | Ordering stable | Top-N queue built for open Critical |
| BR-04 | Structure outstanding reasons | 4 Reason Intel | reason/ia_remark | `/reasons/*` | new skill + keywords | Party 360, review queue | Conf&lt;0.7 review | Prompt F1 | No auto-write below threshold |
| BR-05 | Recommend next action | 5 NBA | task+party+SLA | `/nba/*` | policy module + propose tools | Task Detail, Workbench | HITL | Golden policy | Action matches table for fixtures |
| BR-06 | Draft collection communications | 6 Dunning | templates+party | `/comms/*` | draft + SMTP adapter | Comms preview | Approve before send | HITL | Reject leaves no sent; live send needs SMTP+flag |
| BR-07 | Capture & monitor PTP | 7 PTP | promises | `/promises/*` | monitor job/skill | Promise Tracker | Broken→escalate propose | Monitor test | Past due→broken in one cycle |
| BR-08 | Reconcile payments | 8 Recon | demo invoices/receipts; ERP later | `/recon/*` | match engine + HITL | Payment Recon | FIN approve | Match SoD | Approve never posts ERP |
| BR-08a | Extract invoice fields from upload | `invoice_extract` | PDF/image → `invoice_extracts` | `/invoices/*` | `invoice_extract_services` + Mistral/fallback | Invoice Extract | HITL confirm | Extract+confirm unit/API | Confirm upserts `recon_invoices`; never ERP |
| BR-09 | Security deposit review & adjust | 9 Lease/SD | security_deposit + lease text | `/sd/*` | SD tools + regex parse | SecurityDeposit | FIN+Leasing approve | SD&gt;net list | Adjustment never auto-posts; OCR/DMS later |
| BR-10 | Manage disputes & waivers | 10 Dispute | dispute/waiver entities | `/disputes/*` | case services + agent | Disputes page | SoD | SoD 403 | Dual role required for approve |
| BR-11 | Exit & F&F settlement | 11 Exit | exit_cases | `/exits/*` | checklist + snapshot | Exits page | Close checklist | Snapshot freeze | Close blocked if checklist open |
| BR-12 | Litigation chronology | 12 Litigation | litigation_cases | `/litigation/*` | case + reminders | Litigation Cases | Legal approve notice | Hearing notify | Hearing≤7d → pending notify |
| BR-13 | Recommend provisions | 13 Provision | ageing+provision | `/provisions/*` | band engine + explain | Provision page | FIN approve | Band unit | Apply always pending |
| BR-14 | Forecast cash recovery | 14 Forecast | demo actuals; ERP later | `/forecasts/*` | rules v1 + MAPE backtest | Forecast + CFO strip | Flag | Backtest MAPE | Three scenarios; backtest when ≥12m |
| BR-15 | Management / AC reporting | 15 Reporting | KPIs+reports | agents `ac_pack`, reports | skill extend | AC, CFO, Workbench | Notify HITL | KPI parity | Pack KPIs match CFO ±₹1 |
| BR-16 | Existing remediation pack | existing remediation | tasks | `/agents/run` | `skill_remediation` | Escalation/Agents | HITL | Agent tests | Pending actions need approve |
| BR-17 | Investigate red KPI/cell | existing investigate | KPI/heatmap | `/agents/run` | `skill_investigate` | KPI/Heatmap CTAs | optional comment HITL | Smoke | Brief+links returned |
| BR-18 | Evidence sufficiency | existing evidence | evidence meta | `/agents/run` | `skill_evidence` | Evidence pages | HITL | Score test | Approve triggers request/mark |
| BR-19 | SLA watch | existing sla_watch | SLA/tasks | `/agents/run` | `skill_sla_watch` | SLA Tracker | HITL | Funnel smoke | Proposes escalate/notify |
| BR-20 | Portfolio Q&A read-only | existing portfolio_qa | KPIs | `/agents/run` | `skill_portfolio_qa` | Workbench | No writes | proposed_actions=[] | No pending writes |

---

## Coverage notes

- **Still needs real credentials / feeds:** live SMTP send (`SMTP_*` + `integrations.email_send`), ERP/bank replace of demo recon, DMS OCR for leases, production recovery actuals.
- **Shipped with demo adapters:** BR-08 recon matching; BR-09 lease text regex; BR-14 MAPE backtest; entity ABAC; keyword→case redirects.
- **Traditional wrap:** BR-02.

Traceability should stay aligned with implementation; tickets reference `BR-xx` IDs.
