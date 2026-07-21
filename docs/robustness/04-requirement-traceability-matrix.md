# Requirement Traceability Matrix (Robustness DoD)

| DoD requirement | Gap ID | Gate | Status | Evidence |
|-----------------|--------|------|--------|----------|
| Production state persists across restart | G1-01/02 | 1 | VERIFIED | Mongo SoT + `OTA_STORE_AUTHORITY=mongo` refresh |
| No authoritative in-memory-only workflows | G1-01 | 1 | VERIFIED | write-through + read re-hydrate on CFO/parties |
| 48 controls executable/versioned/tested | G2-01 | 2 | VERIFIED | engine 1.2.0 — 48/0 |
| Dynamic control populations | G2-01 | 2 | VERIFIED | live population rows |
| Financial deterministic tests | G2-02 | 2 | VERIFIED | `sum_money` dashboards |
| No fabricated dashboard figures | G2-03 | 2 | VERIFIED | non-synthetic sla_trend |
| Period KPI lineage / non-live snapshots | G2-04 | 2 | VERIFIED | ingest capture |
| All business APIs authenticated | G3-01 | 3 | VERIFIED | default-deny middleware |
| Explicit authorization + negative tests | G3-02 | 3 | VERIFIED | action map in `auth_gate` + `authz_routes` |
| No demo password in production | G3-04 | 3 | VERIFIED | prod overlay |
| OIDC / SSO login | G3-03 | 3 | PARTIAL | Keycloak + corp template; needs tenant secrets |
| Evidence hashed/scanned/versioned | G4-01 | 4 | VERIFIED | MinIO + ClamAV overlay |
| Workflows survive crash; no dup actions | G5-01 | 5 | VERIFIED | outbox + effect ledger |
| Ingestion idempotent/reversible/lineage | G6-01 | 6 | VERIFIED | reverse + full `parties_after` replay |
| Logs/metrics/traces | G7-01 | 7 | VERIFIED | metrics + obs compose |
| CI quality+security gates | G7-01 | 7 | VERIFIED | GitHub Actions |
| AI provenance; no LLM money calc | G8-01 | 8 | VERIFIED | provenance + redaction |
| Phase3 FK case models | G8-02 | 8 | VERIFIED | task_ids / approvals / `_version` / back-links |
| Backup/DR tested | G9-01 | 9 | VERIFIED | cron + scratch drill |
| Real PDF/XLSX exports | G9-01 | 9 | VERIFIED | export APIs + CTAs |
| No unwired buttons | G9-01 | 9 | VERIFIED | export cleanup |
| Docs match system | — | 0 | VERIFIED | STATUS + gap + RTM |

Update Status column only when verification evidence exists.
