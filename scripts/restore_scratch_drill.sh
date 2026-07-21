#!/usr/bin/env bash
# DR drill — restore into scratch DB (Loop 29 / Gate 9)
# Does NOT drop production; uses mongorestore --nsTo into onetouch_audit_scratch
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BACKUP_DIR="${1:-}"
DB_NAME="${DB_NAME:-onetouch_audit}"
SCRATCH_DB="onetouch_audit_scratch"

if [[ -z "$BACKUP_DIR" ]]; then
  echo "Usage: $0 <backup_dir_or_archive.gz>" >&2
  echo "Example: $0 backups/scheduled/mongodump-20260721T120000Z" >&2
  exit 1
fi

if [[ ! -e "$BACKUP_DIR" ]]; then
  echo "Error: Backup not found at $BACKUP_DIR" >&2
  exit 1
fi

# Detect archive.gz or directory
ARCHIVE=""
if [[ -f "$BACKUP_DIR" ]]; then
  ARCHIVE="$BACKUP_DIR"
elif [[ -f "$BACKUP_DIR/${DB_NAME}.archive.gz" ]]; then
  ARCHIVE="$BACKUP_DIR/${DB_NAME}.archive.gz"
else
  echo "Error: Could not find ${DB_NAME}.archive.gz in $BACKUP_DIR" >&2
  exit 1
fi

echo "[restore_scratch_drill] Restoring $ARCHIVE → $SCRATCH_DB (does NOT affect production)"

# Try docker compose mongo first, else local mongorestore
if docker compose -f "$ROOT/docker-compose.yml" ps mongo --status running >/dev/null 2>&1; then
  echo "Using docker compose mongo"
  cat "$ARCHIVE" | docker compose -f "$ROOT/docker-compose.yml" exec -T mongo \
    mongorestore --archive --gzip --nsFrom="${DB_NAME}.*" --nsTo="${SCRATCH_DB}.*" --drop
else
  echo "Using local mongorestore on localhost:27017"
  mongorestore --uri "${MONGO_URL:-mongodb://localhost:27017}" \
    --archive="$ARCHIVE" --gzip --nsFrom="${DB_NAME}.*" --nsTo="${SCRATCH_DB}.*" --drop
fi

echo "[restore_scratch_drill] Verifying collection count in $SCRATCH_DB"
if docker compose -f "$ROOT/docker-compose.yml" ps mongo --status running >/dev/null 2>&1; then
  docker compose -f "$ROOT/docker-compose.yml" exec -T mongo \
    mongosh "$SCRATCH_DB" --quiet --eval "db.getCollectionNames().length"
else
  mongosh "${MONGO_URL:-mongodb://localhost:27017}/$SCRATCH_DB" --quiet --eval "db.getCollectionNames().length"
fi

echo "[restore_scratch_drill] OK — scratch restore complete"
echo "Update docs/robustness/restore-drill-log.md with checklist item"
