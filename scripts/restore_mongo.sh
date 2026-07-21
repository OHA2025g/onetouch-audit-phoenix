#!/usr/bin/env bash
# MongoDB restore drill — Loop 18 / Gate 9
# Usage: ./scripts/restore_mongo.sh <path-to-archive.gz> [--yes]
# WARNING: drops/replaces the target database contents from the archive.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
ARCHIVE="${1:-}"
CONFIRM="${2:-}"
DB_NAME="${DB_NAME:-onetouch_audit}"

if [[ -z "$ARCHIVE" || ! -f "$ARCHIVE" ]]; then
  echo "Usage: $0 <mongodump-archive.gz> [--yes]" >&2
  exit 1
fi

if [[ "$CONFIRM" != "--yes" ]]; then
  echo "About to restore $ARCHIVE into database '$DB_NAME'."
  echo "This overwrites collections in that DB. Re-run with --yes to proceed."
  exit 2
fi

echo "Restoring $ARCHIVE → $DB_NAME"

if docker compose -f "$ROOT/docker-compose.yml" ps --status running 2>/dev/null | grep -q mongo; then
  docker compose -f "$ROOT/docker-compose.yml" exec -T mongo \
    mongorestore --db "$DB_NAME" --archive --gzip --drop < "$ARCHIVE"
else
  mongorestore --uri "${MONGO_URL:-mongodb://localhost:27017}" --db "$DB_NAME" \
    --archive --gzip --drop < "$ARCHIVE"
fi

echo "Restore complete. Restart backend to re-hydrate STORE:"
echo "  docker compose restart backend"
