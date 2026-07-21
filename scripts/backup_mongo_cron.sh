#!/usr/bin/env bash
# Scheduled MongoDB backup wrapper (Loop 29 / Gate 9)
# Calls backup_mongo.sh and retains last 7 dumps under backups/scheduled/
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SCHED_DIR="$ROOT/backups/scheduled"
mkdir -p "$SCHED_DIR"

echo "[backup_mongo_cron] Starting scheduled backup → $SCHED_DIR"
"$ROOT/scripts/backup_mongo.sh" "$SCHED_DIR"

# Retain last 7 dumps
cd "$SCHED_DIR"
ls -1t mongodump-* 2>/dev/null | tail -n +8 | xargs -r rm -rf --
echo "[backup_mongo_cron] Retention: keeping last 7 dumps"
ls -1t mongodump-* 2>/dev/null | head -n 7 || true
echo "[backup_mongo_cron] Done"
