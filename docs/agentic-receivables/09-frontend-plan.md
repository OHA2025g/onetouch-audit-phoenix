# 09 — Frontend Implementation Plan

## 1. Principles

- Reuse existing shell, nav (`nav-config.js`), Atoms, Agent Workbench patterns.  
- No duplicate CFO/ageing dashboards.  
- Outcome-first agent copy already in `AgentsWorkbench.jsx` — extend catalog fields for new agents.  
- Role-based visibility via existing auth context.

---

## 2. Navigation additions

| Section | Item | Path | Phase |
|---------|------|------|-------|
| Executive | (keep) Agent Workbench | `/agents` | — |
| Controls | Data Quality Exceptions | `/dq/exceptions` | 1 |
| Action | Collection Queues | `/collections/queues` | 1 |
| Action | Promise Tracker | `/promises` | 2 |
| Evidence/Comms | Communication Drafts | `/comms` | 2 |
| Receivables | Disputes & Waivers | `/disputes` | 3 |
| Receivables | Exit / F&F Cases | `/exits` | 3 |
| Receivables | Litigation Cases | `/litigation/cases` | 3 |
| Receivables | (keep) keyword Litigation/F&F pages as reports | existing | transition |

---

## 3. Pages and components

### 3.1 Agents Workbench (extend)

File: `AgentsWorkbench.jsx`  
- Catalog cards for new agents  
- Explainer blocks unchanged pattern  
- Show DQ gate banner if `/dq` critical open  
- Confidence indicator on recommendations  
- Evidence / links panel already present — reuse

### 3.2 DQ Exceptions

- Table: severity, code, party, message, status  
- Filters; link to Party Detail  
- Empty: “No open DQ exceptions”  
- Loading/error standard

### 3.3 Collection Queues

- Horizon toggle daily/weekly  
- Ranked table: score, party, exposure, SLA, actions → Task  
- CTA “Build via Prioritisation Agent”

### 3.4 Tenant 360 (Party Detail extend)

File: `PartyDetail.jsx`  
Tabs/sections: Exposure (existing) · Tasks · Reasons · Promises · Disputes · Litigation · Exit · Communications · Agent runs  
Confidence chips on classified reason.

### 3.5 Approval Queue (extend)

File: `ApprovalQueue.jsx`  
Include agent actions + waiver + provision recommendations with type filter.

### 3.6 Comms draft preview

Modal: subject/body, tokens resolved, Approve/Reject, role gate.

### 3.7 Promise Tracker

Table + create form; broken promises highlight; link NBA.

### 3.8 Case pages (Dispute / Exit / Litigation)

Forms + timeline + checklist + document metadata list; HITL approve buttons.

### 3.9 Provision recommendations

Extend `Provision.jsx` with “Recommended vs Actual” columns + “Run agent” + approve.

### 3.10 Reporting

Extend `AuditCommittee.jsx` / AC pack agent result; add sections when PTP/forecast flags on.

---

## 4. Shared UI states

| State | Pattern |
|-------|---------|
| Loading | skeleton rows |
| Empty | mono eyebrow + one sentence + CTA |
| Error | toast + inline retry |
| HITL pending | amber StatusPill |
| Read-only agent | blue info chip |

---

## 5. Charts

Reuse `frontend/src/components/charts/*` for ageing and exposure; add broken-promise trend only when data exists.

---

## 6. Responsiveness & a11y

- Tables horizontal scroll on mobile  
- Buttons with accessible names (already mono labels)  
- Focus rings on Approve/Reject  
- Do not rely on color alone for severity (include text)

---

## 7. Role visibility

| Role | See |
|------|-----|
| CFO / IA | All executive + reports + agents |
| Finance Controller | DQ, provision, ingestion, exposure |
| Collections | Queues, tasks, PTP, comms drafts |
| Legal | Litigation cases, disputes |
| Leasing | Exit, waiver, SD |
| Delegate | Assigned tasks + evidence only |

---

## 8. Out of scope UI

- Building a second agent framework UI  
- Invoice recon screens until ERP (show “integration pending” page only if nav linked)
