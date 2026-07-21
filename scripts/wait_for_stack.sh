#!/usr/bin/env bash
# Wait until OneTouch stack is healthy (CI / local).
set -euo pipefail
BASE_URL="${OTA_TEST_BASE_URL:-http://localhost:5180}"
API="${BASE_URL%/}/api/"
ATTEMPTS="${OTA_WAIT_ATTEMPTS:-60}"
SLEEP_SECS="${OTA_WAIT_SLEEP:-5}"

echo "Waiting for API at ${API} (up to $((ATTEMPTS * SLEEP_SECS))s)..."
for i in $(seq 1 "$ATTEMPTS"); do
  if curl -sf "$API" >/dev/null 2>&1; then
    echo "API ready after attempt ${i}"
    exit 0
  fi
  sleep "$SLEEP_SECS"
done
echo "API not ready: ${API}" >&2
exit 1
