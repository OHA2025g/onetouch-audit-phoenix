#!/usr/bin/env bash
# OneTouch Audit — full test runner
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
REPORT_DIR="$ROOT/test_reports/pytest"
mkdir -p "$REPORT_DIR"

export OTA_TEST_BASE_URL="${OTA_TEST_BASE_URL:-http://localhost:5180}"

echo "=== OneTouch Audit Test Suite ==="
echo "Target: $OTA_TEST_BASE_URL"
echo ""

echo "--- Frontend build (smoke) ---"
if command -v yarn >/dev/null 2>&1 && [ -f "$ROOT/frontend/package.json" ]; then
  (cd "$ROOT/frontend" && CI=false DISABLE_ESLINT_PLUGIN=true yarn build) && echo "Frontend build: PASS" || echo "Frontend build: FAIL"
else
  echo "Frontend build: SKIP (yarn not available)"
fi
echo ""

if command -v gitleaks >/dev/null 2>&1; then
  echo "--- Secret scan (gitleaks) ---"
  (cd "$ROOT" && gitleaks detect --source . --config .gitleaks.toml --no-git -v) && echo "Gitleaks: PASS" || echo "Gitleaks: FAIL"
  echo ""
fi

echo "--- Backend pytest ---"
cd "$ROOT/backend"
PYTHONPATH="$ROOT/backend" python3 -m pytest tests/ \
  -v \
  --tb=short \
  -m "not live_llm" \
  --junitxml="$REPORT_DIR/pytest_results.xml" \
  2>&1 | tee "$REPORT_DIR/pytest_console.log"
PYTEST_EXIT=${PIPESTATUS[0]}

echo ""
echo "JUnit report: $REPORT_DIR/pytest_results.xml"
exit $PYTEST_EXIT
