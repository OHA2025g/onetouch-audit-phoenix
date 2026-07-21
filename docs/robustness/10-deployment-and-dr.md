# Deployment and Disaster Recovery

## Current

- Docker Compose: mongo (volume), MinIO, backend, frontend :5180
- Backup scripts (Loop 18):
  - `scripts/backup_mongo.sh` — `mongodump` → `backups/<stamp>/…archive.gz`
  - `scripts/restore_mongo.sh <archive> --yes` — `mongorestore --drop` (non-prod only)
  - `scripts/restore_drill.sh` — non-destructive dump + SHA-256; appends `docs/robustness/restore-drill-log.md`
- Last drill: see `restore-drill-log.md` (gzip integrity verified; full restore still manual)

## Target (Gate 9)

| Item | Target |
|------|--------|
| RPO | ≤ 24h (Mongo dumps + object store versioning) |
| RTO | ≤ 4h |
| Backups | Daily `mongodump` + MinIO sync; restore drill quarterly |
| Health | liveness/readiness already partial; extend |
| Config | env separation: demo / staging (OIDC) / prod |
| Uploads | persistent volume |
| OIDC | Optional: `-f docker-compose.oidc.yml` → Keycloak :8180 |

## Config profiles

| Profile | Command | Demo login | SSO |
|---------|---------|------------|-----|
| Demo (default) | `docker compose up` | Enabled (`OTA_DEMO_MODE=1`) | Off |
| OIDC staging | `docker compose -f docker-compose.yml -f docker-compose.oidc.yml up --build` | As env | Keycloak |
| Prod-like | `docker compose -f docker-compose.yml -f docker-compose.prod.yml up --build` | Disabled (403) | Off (bind IdP later) |

Password login (`POST /api/auth/login`) works in both profiles.

## Restore runbook (non-prod)

1. `bash scripts/backup_mongo.sh` (or use an existing archive under `backups/`)
2. Stop writers / scale backend down if needed
3. `bash scripts/restore_mongo.sh backups/.../onetouch_audit.archive.gz --yes`
4. Restart backend; smoke CFO dashboard + `/api/health`
5. Record outcome in `restore-drill-log.md`
