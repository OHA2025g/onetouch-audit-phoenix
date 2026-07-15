# 11 — Testing and Evaluation Plan

## 1. Layers

| Layer | Scope |
|-------|-------|
| Unit | financial_services formulas; scorers; parsers |
| Integration | ingestion validate/commit; agent skill → STORE |
| API | authz, pagination, error codes |
| Agent-tool | each tool schema + permission |
| Prompt | classification golden set; schema validation |
| Security | SoD, JWT, IDOR on party/task |
| DQ | structural + financial identities |
| Regression | seed KPI totals stable |
| Load | `/parties`, `/agents/run` read-only under concurrency |
| Failure | Mistral down; Mongo down on commit; DQ gate |
| HITL | approve/reject/idempotency |
| Audit | trail written for each write |

Leverage existing `backend/tests/*` and extend.

---

## 2. Financial calculation tests (mandatory)

| Case | Input | Expected |
|------|-------|----------|
| Buckets sum | known buckets | equals `total` ± ₹1 |
| Net O/s | total, prep, SD | total−prep−SD |
| Residual | net, prov | net−prov |
| Priority stability | fixed STORE | stable top-5 order |
| Provision band | ageing profile | recommended_pct within band table |

---

## 3. Agent skill tests

| Agent | Test |
|-------|------|
| dq / ingestion | Critical mismatch → gate fail status |
| remediation | Produces ≤ top_n pending actions; no auto-write |
| reason_intelligence | JSON schema valid; low conf → needs_review |
| nba | Policy table golden tasks |
| dunning | Draft only until approve |
| ptp monitor | Past due → broken |
| provision | Recommendation pending FIN |
| portfolio_qa | Empty proposed_actions |

---

## 4. Prompt evaluation

- Dataset: 50 labeled remarks (codes)  
- Metrics: accuracy, macro-F1, calibration (confidence vs correctness)  
- Hallucination: invented court names scored as fail  
- Run in CI as optional job when `MISTRAL_API_KEY` present; offline fixtures otherwise  

---

## 5. Security tests

- Unauth → 401 on `/agents/run`  
- Delegate cannot approve provision  
- Entity-scoped user cannot fetch other entity party  
- Approve twice → second is no-op / 409  

---

## 6. Data-quality tests

Re-use Excel fixtures under `Excel/`; corrupt copy fixtures for:

- Missing tcode  
- Bucket break  
- Main vs Partywise diverge &gt;10%  
- Duplicate entity|tcode  

---

## 7. Acceptance examples (measurable)

1. When Σ buckets ≠ total beyond tolerance on validate, commit is rejected and `dq_exceptions` contains `bucket_total_mismatch`.  
2. When promise date &lt; today and status `open` without fulfil, monitor marks `broken` and creates pending escalate action.  
3. When waiver approve attempted by maker role alone, API returns 403.  
4. When Mistral unavailable, `/ai/cfo-memo` and agents that need LLM fall back without 500 — deterministic narrative or skip LLM step.  
5. Residual exposure tool matches `net_after_provision` for all 306 seed parties.

---

## 8. Performance budgets (initial)

| Endpoint | p95 |
|----------|-----|
| GET /parties (306) | &lt; 300 ms local |
| POST /agents/run remediation | &lt; 2 s |
| POST /dq/audit store | &lt; 3 s |

---

## 9. Exit criteria per phase

Phase cannot mark done unless: unit+API green, HITL tests green, security SoD tests green, feature flag default documented, DQ baseline re-measured.
