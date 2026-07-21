# AI Governance

## Rules (non-negotiable)

- LLMs must not calculate authoritative financial values
- Agents recommend/classify/summarize/orchestrate only
- HITL required for financial posts, waivers, external comms, evidence status changes
- Record model, prompt version, tool list, input snapshot, output schema validation

## Current (Loop 17)

- Prompt registry in `backend/ai_governance.py` (`GET /api/ai/prompts`)
- AI endpoints return `provenance` + `prompt_version`:
  - `prompt_id`, `prompt_version`, `model`, `source` (`mistral` | `deterministic` | `heuristic_rules` | `keyword_rules`), `money_calc: false`
- Evidence review heuristic path is **explicitly** non-LLM (`rules.evidence_heuristic`)
- Reason classify uses versioned keyword pack (`rules.reason_classify` v1.1.0) with expanded SD/GST/CAM/force-majeure codes
- Deterministic risk-summary fallback uses `fmt_inr` (no invented ₹L floats)
- Mistral optional with labeled deterministic fallbacks

## Target

Eval suites (grounding/hallucination), redaction, cost/latency metrics, override register, collector-backed prompt audit log.
