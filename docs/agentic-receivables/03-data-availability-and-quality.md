# 03 — Data Availability and Quality

**Audit date:** 2026-07-15  
**Method:** File discovery + seed JSON profile + Excel sheet shape inspection + code field mapping.

---

## 1. Dataset inventory

### 1.1 Reference files requested vs found

| Requested | Found | Path |
|-----------|-------|------|
| `Main(2).xlsx` | **No** — equivalent `Main.xlsx` | `Excel/Main.xlsx` |
| `PPT(2).xlsx` | **No** — equivalent `PPT.xlsx` | `Excel/PPT.xlsx` |
| `Partywise(2).xlsx` | **No** — equivalent `Partywise.xlsx` | `Excel/Partywise.xlsx` |
| `Open Exposure_Retail Q4(1).xlsx` | **Not found** | — |

### 1.2 Runtime / derived datasets

| Dataset | Location | Records | Role |
|---------|----------|---------|------|
| Party seed | `backend/parties_seed.json` | **306** | Default STORE parties at startup |
| PPT workbook | `Excel/PPT.xlsx` sheet `PPT` | ~**307** data rows (header row 7) | Presentation / top register |
| Partywise workbook | `Excel/Partywise.xlsx` sheet `Partywise` | ~**3,988** data rows | Full party register |
| Main workbook | `Excel/Main.xlsx` sheet `Main` | **13** entity rows | Entity-level ageing totals |
| Ingestion uploads | `backend/uploads/ING-*/` | Session copies of Main/PPT/Partywise | Wizard artefacts |
| Mongo (post-commit) | `parties`, `entity_summaries`, `ingestion_runs` | Variable | Persisted commit |

**Verified finding:** Default running app uses **306-party seed**, not full Partywise, until an operator commits ingestion.

---

## 2. Field mapping (Excel → STORE)

### 2.1 Party sheets (PPT / Partywise)

| Excel header | STORE / code field | Type (logical) |
|--------------|--------------------|----------------|
| Entity Name | `entity` | string (code/name) |
| Brand / Retailer Name / Tenant Name | `party` | string |
| Tcode | `tcode` | string |
| 0 to 30 | `b_0_30` | number |
| 31 to 60 | `b_31_60` | number |
| 61 to 90 | `b_61_90` | number |
| 91 to 180 | `b_91_180` | number |
| 181 to 360 | `b_181_360` | number |
| 361 to 730 | `b_361_730` | number |
| Above 730 | `b_above_730` | number |
| Total | `total` (gross outstanding) | number |
| Prepayments | `prepayment` | number |
| SD | `security_deposit` | number |
| Net O/s | `net_os` | number |
| Provision | `provision` | number |
| Net off Provision | `net_after_provision` | number |
| Consider/No consider | `consider` | string |
| Group IA Remarks | `ia_remark` | string |
| Reason why amount is Outstanding… | `reason` | string |

Aliases: `backend/excel_ingestion.py` `PARTY_FIELD_ALIASES`.

### 2.2 Main sheet

Positional / alias map to entity ageing: `entity_name`, buckets, `total`, `prepayment`, `gross` (see `MAIN_FIELD_ALIASES`).

### 2.3 Domains not in datasets

| Domain | Availability |
|--------|--------------|
| Invoice number / date / due date | **Not available** |
| Receipt / bank / payment advice | **Not available** |
| Days past due (DPD) | **Not available** (bucketed ageing only) |
| Promise-to-pay amount/date | **Not available** |
| Lease/licence PDF clauses | **Not available** |
| Court / hearing / counsel | **Not available** |
| Snapshot / ageing as-of date column | **Not available** (implicit single workbook snapshot) |
| Cash recovery history for ML | **Not available** |

---

## 3. Seed profile (306 parties) — measured 2026-07-15

| Metric | Value |
|--------|------:|
| Parties | 306 |
| Distinct entities | 13 |
| Sum `total` | ₹591,213,581.84 |
| Sum `net_os` | ₹393,295,476.34 |
| Sum `net_after_provision` | ₹202,890,504.25 |
| Empty `reason` | 156 (51%) |
| Empty `ia_remark` | 21 (7%) |
| Empty `tcode` | 37 (12%) |
| Empty `entity` / `party` | 0 |

### Keyword hits in `ia_remark` + `reason` (seed)

| Keyword | Parties |
|---------|--------:|
| litigation | 11 |
| dispute | 7 |
| f&f | 27 |
| exit | 26 |
| waiver | 16 |
| reconcil* | 9 |
| settlement | 6 |

### Formula DQ on seed (tolerance: max(1, 2% of metric))

| Check | Failures |
|-------|---------:|
| Σ ageing buckets = `total` | **0** |
| `total` − prepayment − SD = `net_os` | **0** |
| `net_os` − provision = `net_after_provision` | **0** |

**Data readiness for snapshot AR:** Fully available and production-usable for **demo/control-tower** purposes; reasons incomplete; full portfolio needs Partywise commit.

---

## 4. Existing DQ validation (code)

### 4.1 Per-row (`parse_party_sheet`)

- `missing_tcode`
- `bucket_total_mismatch`
- `net_os_mismatch`

### 4.2 Session (`validate_session`)

- Required mapped fields: entity, party, tcode, total, net_os, net_after_provision
- Missing reason / IA remark / tcode counts; zero totals; duplicate `entity|tcode`
- Main vs Partywise entity total variance bands (≤2% / ≤10% / fail)
- PPT ⊆ Partywise by `(entity, tcode)`

### 4.3 Control library (titles present; enforcement partial)

- `AR-ACC-001` Ageing bucket total equals total  
- `AR-ACC-002` Net O/s = Total − Prepayment − SD  
- `AR-ACC-003` Net after provision = Net O/s − Provision  
- `AR-ACC-004` Provision % correctly calculated  
- Plus ageing / evidence control titles

**Verified finding:** Exception generation uses heuristics more than exhaustive ACC formula reruns.

---

## 5. Designed DQ tests (to implement / report continuously)

### Structural

- Missing / unexpected columns vs `PARTY_FIELD_ALIASES`
- Duplicate headers, blank sheets, merged-cell dependency
- Formula / external-link detection on raw workbooks (openpyxl)

### Financial identities

```text
Σ(b_0_30 … b_above_730) = total
total − prepayment − security_deposit = net_os
net_os − provision = net_after_provision
```

Flag all exceptions above absolute/relative tolerance.

### Business

- Negative buckets / net O/s  
- SD > total (review)  
- Provision > net_os  
- Missing tenant code / entity / reason  
- Generic reasons (“under follow-up”)  
- Duplicate party under different tcodes  
- Status spelling variants in `consider`

### Temporal

- Capture/store `snapshot_date` on ingest (currently missing)  
- Reject mixed period sheets when/if multi-period introduced  
- Future promise dates validation (when PTP exists)

---

## 6. Data readiness by proposed agent

| Agent | Readiness classification | Notes |
|-------|--------------------------|-------|
| 1 DQ & Reconciliation | Available; requires mapping of exceptions UX | Excel + seed solid; extend gate |
| 2 Exposure Calculation | Fully available (party snapshot) | No invoice gross split |
| 3 Prioritisation | Available but incomplete | Missing PTP/broken promise |
| 4 Reason Intelligence | Available but incomplete / unreliable free text | 51% missing reason |
| 5 NBA | Available for task actions | Policy richness limited |
| 6 Comms / Dunning | Available only as mock/stub channels | Need templates; contacts sparse |
| 7 PTP | **Not available** | Capture workflow required |
| 8 Payment Recon | **Not available** / external ERP | Integration required |
| 9 Lease & SD | SD amount available; lease docs not available | Split plan |
| 10 Dispute & Waiver | Available only as unstructured text | Needs structuring |
| 11 Exit & F&F | Available as keyword + exposure | Exit dates/charges missing |
| 12 Litigation | Available as keyword + exposure | Case fields missing |
| 13 Provision recommendation | Fully available for ageing/provision inputs | History weak |
| 14 Cash forecast | **Not available** | Need recovery actuals |
| 15 Mgmt reporting | Fully available for exposure dashboards; incomplete for PTP/forecast | Extend packs |

---

## 7. Data ownership / refresh (recommended)

| Dataset | Owner (recommended) | Refresh |
|---------|---------------------|---------|
| Main / PPT / Partywise | Finance Controller / Group IA | Monthly (or as report pack issued) |
| Task / SLA / evidence | Ops / Team Leads | Continuous |
| Agent runs / approvals | Platform | Continuous |
| PTP / disputes / legal cases | Process owners (new) | Continuous after schema |

---

## 8. Integration requirements (blocked agents)

1. **ERP AR open items** → invoices, receipts, allocations (Agent 8).  
2. **Bank statement / lockbox** → unallocated cash (Agent 8).  
3. **Lease DMS** → deposit clauses (Agent 9 advanced).  
4. **Collections CRM / email** → PTP extraction & dunning delivery (Agents 6–7).  
5. **Cash application actuals** → forecast backtest (Agent 14).

---

## 9. Quality baseline conclusion

| Area | Verdict |
|------|---------|
| Snapshot economics | **Reliable** on seed (0 formula mismatches at 2% tolerance) |
| Coverage vs Partywise | **Incomplete** at runtime (306 vs ~3988) |
| Narrative fields | **Incomplete** (reasons) / **useful but unstructured** (IA remarks) |
| Case domains | **Unreliable as systems of record** when inferred from keywords |
| Open Exposure Retail Q4 | **Missing file** — do not invent |

*All counts above are verified measurements or code-path findings.*
