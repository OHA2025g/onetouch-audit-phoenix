# Architecture Decisions

## ADR-001 — MongoDB remains the single operational SoT

**Date:** 2026-07-21  
**Status:** Accepted  

**Context:** Prompt allows Mongo or justified DB change. Phase2–4 already persist via Mongo singletons. Adding PostgreSQL would create dual SoT risk.

**Decision:** Keep MongoDB. Extend with `core_state` + authoritative `parties` collection load-on-boot. STORE is a cache.

**Consequences:** Large party documents require collection + indexes; singleton size must stay under BSON limits for non-party core_state.

## ADR-002 — Bootstrap from seed only when Mongo empty

**Decision:** `parties_seed.json` is bootstrap/demo input. If `db.parties` has documents, they win. `OTA_FORCE_RESEED=1` for deliberate rebuild.

## ADR-003 — Defer Temporal; use Mongo outbox for Gate 5 (Loop 14)

**Date:** 2026-07-21  
**Status:** Accepted (supersedes prior “evaluate Temporal in Gate 5” deferral)

**Context:** Gate 5 needs durable, idempotent SLA/PTP monitors. Temporal is heavier than needed for two cron-style jobs.

**Decision:** Mongo collections `workflow_outbox` + `workflow_effects` with atomic claim/lease and at-most-once effect ledger. In-process worker drains the outbox. Revisit Temporal if agent approval waits / multi-step sagas require it.

**Consequences:** No new runtime dependency. At-most-once means a crash after effect reservation but before mutate can skip one tick (next schedule recovers).
