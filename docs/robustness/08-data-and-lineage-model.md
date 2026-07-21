# Data and Lineage Model

## Authoritative entities (target)

Party → Exception → Task → Evidence → Comment → AuditEvent  
ControlDefinition → ControlRun → FailedRecord  
IngestionSession → Snapshot → KPI lineage  
Promise / Communication / NBA / Case types (dispute, litigation, exit, SD, provision)

## Lineage rule

Every KPI response must eventually include: `snapshot_id`, `formula_id`, `population`, `exclusions`, `as_of`.

## Current gap

**Loop 7:** Mongo `period_snapshots` stores frozen party populations per period.  
`LIVE_PERIOD = "2026-02"` uses live STORE; `2026-01` / `2025-12` seeded on boot; unknown periods return empty with `snapshot_missing` + lineage (`snapshot_id`, `formula_id`, `as_of`).

Remaining: auto-capture on ingestion commit; wire AGE-008 / PROV-007 to multi-period diffs.
