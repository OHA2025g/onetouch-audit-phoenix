# Risk Register

| ID | Risk | Likelihood | Impact | Mitigation | Status |
|----|------|------------|--------|------------|--------|
| R1 | Restart loses tasks/exceptions/audit | High | Critical | Gate 1 core persist | Open — mitigating |
| R2 | Dual SoT seed vs Mongo drift | High | High | Boot from Mongo; seed bootstrap-only | Open |
| R3 | Unauthenticated control/SLA mutation | High | Critical | Gate 3 authn | Open |
| R4 | Float money rounding errors | Medium | High | Decimal Gate 2 | Open |
| R5 | Controls falsely appear executed | High | High | Real engine Gate 2 | Open |
| R6 | Evidence not custody-grade | High | Critical | MinIO Gate 4 | Mitigated (Loop 12 vault + SHA-256 + CoC) |
| R7 | Large parties BSON / load time | Medium | Medium | Collection + indexes; batch load | Watch |
| R8 | Uncommitted local work conflict | Medium | Medium | Preserve dirty tree; additive commits | Watch |
| R9 | Demo mode left on in prod | High | High | Prod profile Gate 3 | Open |
| R10 | No CI → regressions ship | High | High | Gate 7 workflows | Mitigated (Loop 15 CI) |
