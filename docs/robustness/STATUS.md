# STATUS — OneTouch Audit Robustness Program

## Current
**Loops 5–30 done** + residual close (G1/G3/G6/G8) completed 2026-07-22.

## Residual close (this pass)
| Gap | Delivered |
|-----|-----------|
| G1-03 | `_version` on tasks, promises, exceptions, DQ, comments, evidence, agent_runs, reasons, queues; party bump on reason accept |
| G1-04 | Idempotency on comments/evidence/assign/approve/controls/agents/escalate/reverse/replay/reject/dq/collections/reasons |
| G3-02 | Middleware enforces `resolve_mutation_action` → ROLE_MATRIX on all mutating `/api` |
| G3-03 | `docker-compose.oidc-corp.yml` + Azure/Okta URL helpers (needs customer secrets) |
| G6-01 | Full party restore replay from `parties_after` snapshot (`confirm=true`) |
| G8-02 | Phase3 `task_ids`, `approvals`, `_version`, task FK back-links |
| G1 STORE | `OTA_STORE_AUTHORITY=mongo` (default) re-hydrates parties on CFO/parties reads |

## Still needs customer
- Fill `.env.corp` for Azure AD / Okta and bring up `docker-compose.oidc-corp.yml`

## App
http://localhost:5180
