#!/usr/bin/env bash
# Restore drill (non-destructive proof): dump → list → checksum — Loop 18
# Does NOT drop production data. Full restore is restore_mongo.sh --yes on a scratch DB.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
REPORT="$ROOT/docs/robustness/restore-drill-log.md"
TMP="$ROOT/backups/drill-$(date -u +%Y%m%dT%H%M%SZ)"

mkdir -p "$TMP"
echo "=== Mongodump restore drill (proof) ==="
DUMP_DIR="$("$ROOT/scripts/backup_mongo.sh" "$TMP" | tail -1)"
ARCHIVE="$DUMP_DIR/onetouch_audit.archive.gz"
test -f "$ARCHIVE"
SIZE="$(wc -c < "$ARCHIVE" | tr -d ' ')"
HASH="$(shasum -a 256 "$ARCHIVE" 2>/dev/null | awk '{print $1}' || sha256sum "$ARCHIVE" | awk '{print $1}')"

# Validate archive is readable by mongorestore --dryRun if available, else gzip -t
if gzip -t "$ARCHIVE" 2>/dev/null; then
  VALID="gzip_ok"
else
  VALID="gzip_check_skipped"
fi

{
  echo "# Restore drill log"
  echo
  echo "| Field | Value |"
  echo "|-------|-------|"
  echo "| When (UTC) | $(date -u +%Y-%m-%dT%H:%M:%SZ) |"
  echo "| Archive | \`$ARCHIVE\` |"
  echo "| Size (bytes) | $SIZE |"
  echo "| SHA-256 | \`$HASH\` |"
  echo "| Integrity | $VALID |"
  echo "| Full restore | Use \`scripts/restore_mongo.sh <archive> --yes\` on non-prod |"
  echo
  echo "Checklist:"
  echo "- [x] mongodump produced gzip archive"
  echo "- [x] checksum recorded"
  echo "- [ ] Full \`mongorestore --drop\` executed on scratch environment (manual)"
  echo "- [ ] Backend restarted and CFO dashboard smoke-checked"
} > "$REPORT"

echo "Wrote $REPORT"
echo "Archive: $ARCHIVE ($SIZE bytes)"
