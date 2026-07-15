# 13 — Requirement Traceability Matrix

Maps business capability → agent → data → API → backend → frontend → control → test → acceptance.

| ID | Business requirement | Agent | Data | API | Backend | Frontend | Control | Test | Acceptance criterion |
|----|----------------------|-------|------|-----|---------|----------|---------|------|----------------------|
| BR-01 | Validate spreadsheet identity formulas | 1 DQ | Excel/parties | `POST /dq/audit`, ingestion validate | `excel_ingestion`, dq service | DQ Exceptions, DataIngestion | Critical gate | DQ unit+integ | Critical mismatch blocks commit |
| BR-02 | Calculate net & residual exposure | 2 Exposure svc | party fields | `/finance/exposure/*`, existing CFO | `financial_services` | Ageing/Net/Party/CFO | ACC-001..003 | Formula unit | Matches fields ±₹1 on seed |
| BR-03 | Rank collection work | 3 Prioritisation | parties/tasks | `/collections/queues/*`, agents/run | extend `rank_remediation_pack` | Collection Queues | HITL writes | Ordering stable | Top-N queue built for open Critical |
| BR-04 | Structure outstanding reasons | 4 Reason Intel | reason/ia_remark | `/reasons/*` | new skill + keywords | Party 360, review queue | Conf&lt;0.7 review | Prompt F1 | No auto-write below threshold |
| BR-05 | Recommend next action | 5 NBA | task+party+SLA | `/nba/*` | policy module + propose tools | Task Detail, Workbench | HITL | Golden policy | Action matches table for fixtures |
| BR-06 | Draft collection communications | 6 Dunning | templates+party | `/comms/*` | draft skill | Comms preview | Approve before send | HITL | Reject leaves no sent record |
| BR-07 | Capture & monitor PTP | 7 PTP | promises | `/promises/*` | monitor job/skill | Promise Tracker | Broken→escalate propose | Monitor test | Past due→broken in one cycle |
| BR-08 | Reconcile payments | 8 Recon | invoices/receipts **missing** | `/recon/*` reserved | adapter future | pending page | Dual approve post | N/A until data | 501/flag-off until ERP |
| BR-09 | Security deposit review & adjust | 9 Lease/SD | security_deposit | finance tools; adjust HITL | SD tools; OCR later | SecurityDeposit + case | FIN+Leasing approve | SD&gt;net list | Adjustment never auto-posts |
| BR-10 | Manage disputes & waivers | 10 Dispute | dispute/waiver entities | `/disputes/*` | case services + agent | Disputes page | SoD | SoD 403 | Dual role required for approve |
| BR-11 | Exit & F&F settlement | 11 Exit | exit_cases | `/exits/*` | checklist + snapshot | Exits page | Close checklist | Snapshot freeze | Close blocked if checklist open |
| BR-12 | Litigation chronology | 12 Litigation | litigation_cases | `/litigation/*` | case + reminders | Litigation Cases | Legal approve notice | Hearing notify | Hearing≤7d → pending notify |
| BR-13 | Recommend provisions | 13 Provision | ageing+provision | `/provisions/*` | band engine + explain | Provision page | FIN approve | Band unit | Apply always pending |
| BR-14 | Forecast cash recovery | 14 Forecast | actuals **missing** | `/forecasts/*` | rules v1 later | forecast widget | Flag | 501 until ready | Three scenarios when enabled |
| BR-15 | Management / AC reporting | 15 Reporting | KPIs+reports | agents `ac_pack`, reports | skill extend | AC, CFO, Workbench | Notify HITL | KPI parity | Pack KPIs match CFO ±₹1 |
| BR-16 | Existing remediation pack | existing remediation | tasks | `/agents/run` | `skill_remediation` | Escalation/Agents | HITL | Agent tests | Pending actions need approve |
| BR-17 | Investigate red KPI/cell | existing investigate | KPI/heatmap | `/agents/run` | `skill_investigate` | KPI/Heatmap CTAs | optional comment HITL | Smoke | Brief+links returned |
| BR-18 | Evidence sufficiency | existing evidence | evidence meta | `/agents/run` | `skill_evidence` | Evidence pages | HITL | Score test | Approve triggers request/mark |
| BR-19 | SLA watch | existing sla_watch | SLA/tasks | `/agents/run` | `skill_sla_watch` | SLA Tracker | HITL | Funnel smoke | Proposes escalate/notify |
| BR-20 | Portfolio Q&A read-only | existing portfolio_qa | KPIs | `/agents/run` | `skill_portfolio_qa` | Workbench | No writes | proposed_actions=[] | No pending writes |

---

## Coverage notes

- **Data missing:** BR-08, BR-14 (and BR-07 until schema shipped).  
- **Traditional wrap:** BR-02.  
- **Keyword → structured migration:** BR-10, BR-11, BR-12.  

Traceability is complete for planning; implementation tickets should reference `BR-xx` IDs.
