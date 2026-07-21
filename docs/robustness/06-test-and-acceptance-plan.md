# Test and Acceptance Plan

## Baseline (recorded)

- `pytest tests/` → **166 passed** (2026-07-21, ~58.5s)
- Auth smoke: 12 passed
- Docker compose: healthy stack on :5180

## Gate 1 acceptance tests (required)

1. Mutate a task comment → persist → restart backend → comment present
2. Parties count after restart equals pre-restart (Mongo SoT)
3. Retry identical idempotent POST does not duplicate
4. Existing 166 tests remain green (or justified deltas)

## Later gates

See master prompt Gates 2–9; each gate adds named pytest modules under `backend/tests/test_gateN_*.py` and eventually Playwright for UI.

## Definition of verification

A feature is accepted only when automated tests pass **and** a restart or negative-auth test (as applicable) is observed in logs/output — not merely that code compiles.
