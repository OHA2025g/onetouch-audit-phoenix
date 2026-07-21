# Target Architecture (Gate 0 / living)

## Principles

1. **One authoritative datastore:** MongoDB for all operational domains (extend existing singleton + collection pattern). Do **not** introduce PostgreSQL as a second SoT.
2. **STORE becomes a cache:** hydrated from Mongo on startup; every mutation flushes through repository helpers.
3. **Incremental modularization:** `core_persistence`, phase2/3/4 snapshots, later repository interfaces — avoid microservice split.
4. **Open-source only:** MinIO (evidence), Keycloak (OIDC), OTel + Prometheus/Grafana/Loki, ClamAV, Temporal *or* queue/worker if justified.

## Target persistence layout

| Collection | Contents |
|------------|----------|
| `parties` | Party register (replaces seed as SoT after bootstrap) |
| `core_state` | exceptions, tasks, evidence meta, comments, audit_trail, notifications, agent_runs, dq_*, queues, reasons, control_runs, idempotency keys |
| `phase2_state` | promises, communications, NBA, templates (exists) |
| `phase3_state` | disputes, exits, litigation, SD (exists) |
| `phase4_state` | provisions, forecasts, recon (exists) |
| `ingestion_runs` | exists |
| `evidence_objects` | Gate 4 — MinIO object keys + hashes |
| `control_definitions` | Gate 2 — versioned rules |
| `users` | Gate 3 — or external IdP subjects |

## Runtime diagram

```text
Client → nginx → FastAPI
                 ├─ Auth (JWT → OIDC Gate 3)
                 ├─ Domain services
                 ├─ STORE (cache)
                 ├─ /metrics (Prometheus)
                 └─ MongoDB (authoritative)
                      └─ MinIO (Gate 4 files)
         OTel spans ──► (optional) OTLP collector
```

## Migration stance

Prefer additive collections and singleton documents. Bootstrap: if Mongo empty, seed once from `parties_seed.json` then treat Mongo as SoT. Dev flag `OTA_FORCE_RESEED=1` may rebuild from seed.
