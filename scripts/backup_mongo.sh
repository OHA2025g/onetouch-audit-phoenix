#!/usr/bin/env bash
# MongoDB backup — Loop 18 / Gate 9
# Usage: ./scripts/backup_mongo.sh [output_dir]
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT_DIR="${1:-$ROOT/backups}"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
DEST="$OUT_DIR/mongodump-$STAMP"
DB_NAME="${DB_NAME:-onetouch_audit}"

mkdir -p "$DEST"
echo "Backing up MongoDB ($DB_NAME) → $DEST"

if docker compose -f "$ROOT/docker-compose.yml" ps mongo --status running >/dev/null 2>&1 \
  || docker compose -f "$ROOT/docker-compose.yml" ps --status running 2>/dev/null | grep -q mongo; then
  docker compose -f "$ROOT/docker-compose.yml" exec -T mongo \
    mongodump --db "$DB_NAME" --archive --gzip > "$DEST/${DB_NAME}.archive.gz"
else
  echo "Compose mongo not running — trying local mongodump on localhost:27017" >&2
  mongodump --uri "${MONGO_URL:-mongodb://localhost:27017}" --db "$DB_NAME" --archive --gzip \
    > "$DEST/${DB_NAME}.archive.gz"
fi

# checksum for restore verification
if command -v shasum >/dev/null 2>&1; then
  shasum -a 256 "$DEST/${DB_NAME}.archive.gz" > "$DEST/${DB_NAME}.archive.gz.sha256"
elif command -v sha256sum >/dev/null 2>&1; then
  sha256sum "$DEST/${DB_NAME}.archive.gz" > "$DEST/${DB_NAME}.archive.gz.sha256"
fi

echo "OK: $DEST/${DB_NAME}.archive.gz"
echo "$DEST"
