"""Agent skills — deterministic multi-step planners with optional LLM brief polish later."""
from __future__ import annotations

from typing import Any, Callable, Dict, List
from urllib.parse import quote

from agents.tools import ToolContext


ToolFn = Callable[[str, Dict[str, Any]], Dict[str, Any]]


def run_skill(
    agent: str,
    params: Dict[str, Any],
    tool: ToolFn,
    ctx: ToolContext,
) -> Dict[str, Any]:
    handlers = {
        "remediation": skill_remediation,
        "prioritisation": skill_prioritisation,
        "investigate": skill_investigate,
        "evidence": skill_evidence,
        "reason_intelligence": skill_reason_intelligence,
        "ingestion": skill_ingestion,
        "dq_gate": skill_dq_gate,
        "controls_run": skill_controls_run,
        "sla_watch": skill_sla_watch,
        "ac_pack": skill_ac_pack,
        "portfolio_qa": skill_portfolio_qa,
        "nba": skill_nba,
        "dunning": skill_dunning,
        "ptp_monitor": skill_ptp_monitor,
        "dispute_waiver": skill_dispute_waiver,
        "exit_fnf": skill_exit_fnf,
        "litigation_mgmt": skill_litigation_mgmt,
        "lease_sd": skill_lease_sd,
        "provision": skill_provision,
        "forecast": skill_forecast,
        "invoice_extract": skill_invoice_extract,
    }
    fn = handlers.get(agent)
    if not fn:
        raise ValueError(f"Unknown agent: {agent}. Choose from {list(handlers)}")
    return fn(params, tool, ctx)


def skill_remediation(params: Dict[str, Any], tool: ToolFn, ctx: ToolContext) -> Dict[str, Any]:
    top_n = int(params.get("top_n") or 5)
    pack = tool("rank_remediation_pack", {"top_n": top_n})
    items = pack.get("items") or []
    insights = []
    proposed: List[Dict[str, Any]] = []
    fmt = ctx.fmt_inr

    for item in items:
        tid = item["task_id"]
        blockers = item.get("blockers") or []
        insights.append(
            f"{tid} · {item.get('party')} · score {item.get('score')} · "
            f"SLA {item.get('sla_consumed_pct')}% · {fmt(item.get('net_after_provision') or 0)}"
        )
        if "evidence_pending" in blockers or "sla_breached" in blockers:
            proposed.append({
                "title": f"Request evidence — {tid}",
                "description": item.get("draft_message"),
                "tool": "request_evidence",
                "arguments": {
                    "task_id": tid,
                    "note": (
                        f"Agent remediation pack: please upload missing evidence for {item.get('party')}. "
                        f"SLA at {item.get('sla_consumed_pct')}%."
                    ),
                },
                "href": item.get("href"),
            })
        if item.get("sla_consumed_pct", 0) >= 100 or "cfo_escalation" not in blockers and item.get("sla_consumed_pct", 0) >= 120:
            if item.get("escalation_level") not in ("L4", "L5"):
                proposed.append({
                    "title": f"Escalate {tid} → L3+",
                    "description": f"SLA {item.get('sla_consumed_pct')}% on {item.get('party')}",
                    "tool": "escalate_task",
                    "arguments": {
                        "task_id": tid,
                        "target_level": "L4" if item.get("sla_consumed_pct", 0) >= 120 else "L3",
                        "reason": "Remediation orchestrator: SLA breach requires leadership attention",
                    },
                    "href": item.get("href"),
                })
        proposed.append({
            "title": f"Notify owner — {tid}",
            "description": item.get("draft_message"),
            "tool": "add_comment",
            "arguments": {
                "task_id": tid,
                "body": item.get("draft_message") or "Please prioritize this remediation item.",
            },
            "href": item.get("href"),
        })

    # Cap actions for demo usability
    proposed = proposed[:12]
    brief = (
        f"Remediation pack ready: {len(items)} priority tasks. "
        f"{sum(1 for i in items if 'evidence_pending' in (i.get('blockers') or []))} need evidence; "
        f"{sum(1 for i in items if (i.get('sla_consumed_pct') or 0) >= 100)} breached SLA. "
        f"Review and approve proposed actions."
    )
    return {
        "brief": brief,
        "insights": insights,
        "proposed_actions": proposed,
        "links": [
            {"label": "Overdue Tasks", "path": "/tasks/overdue"},
            {"label": "Escalation Center", "path": "/escalation"},
            {"label": "Workflow Automation", "path": "/workflow"},
            {"label": "Agent Workbench", "path": "/agents?section=remediation"},
        ],
        "pack": items,
    }


def skill_prioritisation(params: Dict[str, Any], tool: ToolFn, ctx: ToolContext) -> Dict[str, Any]:
    horizon = params.get("horizon") or "daily"
    top_n = int(params.get("top_n") or 15)
    built = tool("build_priority_queue", {"horizon": horizon, "top_n": top_n})
    queue = built.get("queue") or {}
    items = queue.get("items") or []
    fmt = ctx.fmt_inr
    insights = [
        f"Queue {queue.get('id')} · {horizon} · {len(items)} items",
        "Score = exposure + ageing + risk + SLA + litigation + broken PTP − provision/deposit coverage",
    ]
    proposed: List[Dict[str, Any]] = []
    for it in items[:5]:
        insights.append(
            f"#{it['rank']} {it.get('party')} score {it['score']} · "
            f"SLA {it.get('sla_consumed_pct')}% · {fmt(it.get('net_after_provision') or 0)}"
        )
        tid = it.get("task_id")
        if not tid:
            continue
        if (it.get("sla_consumed_pct") or 0) >= 100 and it.get("escalation_level") not in ("L4", "L5"):
            proposed.append({
                "title": f"Escalate priority #{it['rank']} — {tid}",
                "description": f"Score {it['score']} · {it.get('party')}",
                "tool": "escalate_task",
                "arguments": {
                    "task_id": tid,
                    "target_level": "L3",
                    "reason": f"Prioritisation agent ({horizon} queue rank {it['rank']})",
                },
                "href": it.get("href"),
            })
        if (it.get("sla_consumed_pct") or 0) >= 75:
            proposed.append({
                "title": f"Request evidence — {tid}",
                "description": "High-priority queue item may lack pack",
                "tool": "request_evidence",
                "arguments": {
                    "task_id": tid,
                    "note": f"[Prioritisation] Rank #{it['rank']} — please confirm evidence for {it.get('party')}.",
                },
                "href": it.get("href"),
            })
    return {
        "brief": (
            f"{horizon.title()} collection queue ready ({len(items)} ranked). "
            f"Top score {items[0]['score'] if items else 0}. Approve optional escalations/evidence requests."
        ),
        "insights": insights[:12],
        "proposed_actions": proposed[:10],
        "links": [
            {"label": "Collection Queues", "path": "/collections/queues"},
            {"label": "Workflow · Remediation", "path": "/workflow#remediation"},
            {"label": "Overdue Tasks", "path": "/tasks/overdue"},
        ],
        "queue": queue,
    }


def skill_dq_gate(params: Dict[str, Any], tool: ToolFn, ctx: ToolContext) -> Dict[str, Any]:
    audit = tool("run_dq_audit", {"source": params.get("source") or "store"})
    gate = (audit.get("gate") or {})
    ex = tool("list_dq_exceptions", {"severity": "critical", "limit": 20})
    warn = tool("list_dq_exceptions", {"severity": "warn", "limit": 10})
    s = audit.get("summary") or {}
    insights = [
        f"Gate status: {s.get('gate_status')} · blocked={s.get('blocked')}",
        f"Critical {s.get('critical')} · Warn {s.get('warn')} · Info {s.get('info')}",
    ]
    for e in (ex.get("items") or [])[:8]:
        insights.append(f"CRITICAL {e.get('code')}: {e.get('party')} — {e.get('message')}")
    for e in (warn.get("items") or [])[:5]:
        insights.append(f"WARN {e.get('code')}: {e.get('party')}")
    proposed = []
    if s.get("blocked") or (s.get("critical") or 0) > 0 or (s.get("warn") or 0) > 20:
        proposed.append({
            "title": "Notify controllers — DQ gate requires attention",
            "description": f"Gate {s.get('gate_status')} with {s.get('critical')} critical / {s.get('warn')} warn",
            "tool": "notify",
            "arguments": {
                "title": f"DQ gate {s.get('gate_status')}: {s.get('critical')} critical exceptions",
                "type": "Data Quality",
                "severity": "Critical" if s.get("blocked") else "High",
                "recipients": ["Finance Controller", "Admin", "Group IA"],
            },
        })
    return {
        "brief": (
            f"Data quality audit complete — gate {s.get('gate_status')}. "
            f"{s.get('critical')} critical formula breaks; {s.get('warn')} warnings. "
            + ("Write-agents are blocked until criticals clear." if s.get("blocked") else "No critical blocks.")
        ),
        "insights": insights[:14],
        "proposed_actions": proposed,
        "links": [
            {"label": "DQ Exceptions", "path": "/dq/exceptions"},
            {"label": "Excel Ingestion", "path": "/config/data-ingestion"},
            {"label": "Workflow · Controls", "path": "/workflow#controls"},
        ],
        "gate": gate,
    }


def skill_controls_run(params: Dict[str, Any], tool: ToolFn, ctx: ToolContext) -> Dict[str, Any]:
    controls = tool("list_controls", {})
    ex = tool("list_exceptions", {"limit": 50})
    dq = tool("run_dq_audit", {})
    gate = tool("get_dq_gate", {})
    open_ex = [e for e in (ex.get("items") or ex.get("exceptions") or []) if e.get("status") == "Open"]
    # list_exceptions tool may return items differently - check
    if not open_ex and isinstance(ex.get("items"), list):
        open_ex = [e for e in ex["items"] if e.get("status") in ("Open", "open", None)][:30]
    sev = {}
    for e in open_ex:
        s = e.get("severity") or e.get("priority") or "Medium"
        sev[s] = sev.get(s, 0) + 1
    insights = [
        f"Control library: {controls.get('summary')}",
        f"Open exceptions sampled: {len(open_ex)} · by severity {sev}",
        f"DQ gate: {(gate.get('gate') or {}).get('status')} "
        f"(critical {(gate.get('gate') or {}).get('critical', 0)})",
        (dq.get("summary") or ""),
    ]
    proposed = []
    tasks = tool("list_open_tasks", {"limit": 5})
    for t in (tasks.get("items") or [])[:3]:
        proposed.append({
            "title": f"Controls follow-up note — {t['id']}",
            "description": f"Link control health pass to {t.get('party')}",
            "tool": "add_comment",
            "arguments": {
                "task_id": t["id"],
                "body": "[Controls agent] Reviewed in controls health pass — confirm evidence and owner action.",
            },
            "href": t.get("href"),
        })
    if (gate.get("gate") or {}).get("blocked"):
        proposed.append({
            "title": "Notify — critical DQ blocking automation",
            "description": "Critical formula exceptions open",
            "tool": "notify",
            "arguments": {
                "title": "Controls health: DQ gate blocked",
                "type": "Controls",
                "severity": "Critical",
                "recipients": ["Finance Controller", "Group IA"],
            },
        })
    return {
        "brief": (
            f"Controls health pass: {len(open_ex)} open exceptions in sample, "
            f"library size {(controls.get('items') or []).__len__()}. "
            f"DQ gate {(gate.get('gate') or {}).get('status')}."
        ),
        "insights": [i for i in insights if i][:12],
        "proposed_actions": proposed[:6],
        "links": [
            {"label": "Control Library", "path": "/controls/library"},
            {"label": "Failed Controls", "path": "/controls/failed"},
            {"label": "Exceptions", "path": "/exceptions"},
            {"label": "DQ Exceptions", "path": "/dq/exceptions"},
            {"label": "Workflow · Controls", "path": "/workflow#controls"},
        ],
    }


def skill_reason_intelligence(params: Dict[str, Any], tool: ToolFn, ctx: ToolContext) -> Dict[str, Any]:
    pid = params.get("party_id")
    classifications = []
    insights = []
    proposed: List[Dict[str, Any]] = []
    if pid:
        targets = [{"id": pid}]
    else:
        search = tool("search_parties", {"q": "", "limit": 40, "missing_reason": True})
        targets = search.get("items") or []
        if not targets:
            # fallback: any parties
            search = tool("search_parties", {"q": "", "limit": 25})
            targets = search.get("items") or []

    for p in targets[:15]:
        c = tool("classify_party_reason", {"party_id": p["id"]})
        rec = c.get("classification") or {}
        if not rec:
            continue
        classifications.append(rec)
        insights.append(
            f"{rec.get('party')}: {rec.get('code')} · conf {rec.get('confidence')} · {rec.get('status')}"
        )

    needs = [c for c in classifications if c.get("status") == "needs_review"]
    high = [c for c in classifications if c.get("confidence", 0) >= 0.7]
    if needs:
        proposed.append({
            "title": f"Notify IA — {len(needs)} reasons need review",
            "description": "Low-confidence or missing reason classifications",
            "tool": "notify",
            "arguments": {
                "title": f"Reason intelligence: {len(needs)} items need review",
                "type": "Evidence",
                "severity": "Medium",
                "recipients": ["Group IA", "Finance Controller"],
            },
        })
    # optional comment on a related open task for first high-confidence
    for rec in high[:3]:
        tasks = tool("list_open_tasks", {"limit": 20})
        match = next((t for t in (tasks.get("items") or []) if t.get("party") == rec.get("party")), None)
        if match:
            proposed.append({
                "title": f"Post classification — {match['id']}",
                "description": f"{rec.get('code')} ({rec.get('confidence')})",
                "tool": "add_comment",
                "arguments": {
                    "task_id": match["id"],
                    "body": (
                        f"[Reason intelligence] Proposed class `{rec.get('code')}` "
                        f"(confidence {rec.get('confidence')}): {rec.get('proposed_reason')}"
                    ),
                },
                "href": match.get("href"),
            })

    return {
        "brief": (
            f"Classified {len(classifications)} parties — {len(high)} high-confidence, "
            f"{len(needs)} need review."
        ),
        "insights": insights[:15],
        "proposed_actions": proposed[:8],
        "links": [
            {"label": "Reason Review", "path": "/reasons"},
            {"label": "Party Register", "path": "/parties"},
            {"label": "Missing Evidence Report", "path": "/exceptions"},
            {"label": "Workflow · Evidence", "path": "/workflow#evidence"},
        ],
        "classifications": classifications[:20],
    }


def skill_investigate(params: Dict[str, Any], tool: ToolFn, ctx: ToolContext) -> Dict[str, Any]:
    insights: List[str] = []
    links: List[Dict[str, str]] = []
    proposed: List[Dict[str, Any]] = []

    entity = params.get("entity")
    band = params.get("band")
    kpi_key = params.get("kpi_key")

    if entity or band:
        heat = tool("heatmap_drill", {"entity": entity, "band": band})
        insights.extend(heat.get("insights") or [])
        insights.append(f"Scope count: {heat.get('value')} parties")
        for d in (heat.get("top_drivers") or [])[:5]:
            insights.append(
                f"Driver: {d.get('party')} · {d.get('risk_band')} · score {d.get('risk_score')} · "
                f"{ctx.fmt_inr(d.get('net_after_provision') or 0)}"
            )
        qs = []
        if entity:
            qs.append(f"entity={quote(str(entity))}")
        if band:
            qs.append(f"band={quote(str(band))}")
        links.append({"label": "Heatmap drill", "path": "/risk-heatmap/drill?" + "&".join(qs)})
        # Suggest following open tasks for top party
        for d in (heat.get("top_drivers") or [])[:3]:
            pid = d.get("id")
            if not pid:
                continue
            ex = tool("list_exceptions", {"party_id": pid})
            if (ex.get("total") or 0) > 0:
                insights.append(f"{d.get('party')}: {ex.get('total')} open exceptions")

    if kpi_key:
        kpi = tool("kpi_drill", {"kpi_key": kpi_key, "entity": entity})
        insights.extend(kpi.get("insights") or [])
        links.append({"label": f"KPI · {kpi_key}", "path": f"/kpi/{kpi_key}"})
        for d in (kpi.get("top_drivers") or [])[:5]:
            if d.get("href"):
                insights.append(f"Top: {d.get('party') or d.get('id')} → {d.get('href')}")

    if not entity and not band and not kpi_key:
        kpis = tool("cfo_kpis", {})
        k = kpis.get("kpis") or {}
        insights.append(f"Exposure >360d: {ctx.fmt_inr(k.get('exposure_360') or 0)}")
        insights.append(f"High-risk cases: {k.get('high_risk_cases')}")
        insights.append(f"SLA breached tasks: {k.get('sla_breached')}")
        insights.append(f"CFO escalations: {k.get('cfo_escalations')}")
        links.append({"label": "CFO Command Center", "path": "/cfo"})
        links.append({"label": "Risk Heatmap", "path": "/risk-heatmap"})

    rules = tool("list_risk_rules", {})
    insights.append("Risk factors considered: " + "; ".join((rules.get("rules") or [])[:4]))

    # Recommend reviewing related open tasks when investigation finds heat
    breached = tool("list_open_tasks", {"sla": "breached", "limit": 5})
    for t in (breached.get("items") or [])[:3]:
        if entity and t.get("entity") and str(entity) not in str(t.get("entity")) and str(entity) not in str(t.get("entity_name") or ""):
            # loose filter later
            pass
        proposed.append({
            "title": f"Open investigation note on {t['id']}",
            "description": f"Link investigation brief to breached task {t.get('party')}",
            "tool": "add_comment",
            "arguments": {
                "task_id": t["id"],
                "body": f"[Investigation agent] Review in context of {entity or kpi_key or 'portfolio'} — SLA {t.get('sla_consumed_pct')}%.",
            },
            "href": t.get("href"),
        })

    brief = "Investigation brief ready. " + (insights[0] if insights else "See findings below.")
    if entity and band:
        brief = f"Investigation: {entity} × {band}. " + brief
    elif kpi_key:
        brief = f"Investigation: KPI {kpi_key}. " + brief

    return {
        "brief": brief,
        "insights": insights[:12],
        "proposed_actions": proposed[:5],
        "links": links,
    }


def skill_evidence(params: Dict[str, Any], tool: ToolFn, ctx: ToolContext) -> Dict[str, Any]:
    tid = params.get("task_id")
    if not tid:
        # Pick a task with pending evidence
        pending = tool("list_open_tasks", {"evidence": "pending", "limit": 1})
        items = pending.get("items") or []
        if not items:
            return {
                "brief": "No open tasks with pending evidence.",
                "insights": [],
                "proposed_actions": [],
                "links": [{"label": "Evidence Hub", "path": "/evidence"}],
            }
        tid = items[0]["id"]

    detail = tool("get_task", {"task_id": tid})
    ev = tool("list_task_evidence", {"task_id": tid})
    scored = tool("score_evidence_pack", {"task_id": tid})
    t = detail.get("task") or {}
    insights = [
        scored.get("narrative") or scored.get("summary"),
        f"Required: {', '.join(ev.get('required') or []) or '—'}",
        f"Files on task: {len(ev.get('items') or [])}",
    ]
    proposed: List[Dict[str, Any]] = []
    rec = scored.get("recommendation")
    if rec == "accept":
        proposed.append({
            "title": f"Accept evidence pack — {tid}",
            "description": scored.get("narrative"),
            "tool": "mark_evidence_reviewed",
            "arguments": {
                "task_id": tid,
                "decision": "accepted",
                "score": scored.get("score"),
                "note": scored.get("narrative"),
            },
            "href": f"/tasks/{tid}",
        })
    else:
        proposed.append({
            "title": f"Request re-upload / evidence — {tid}",
            "description": f"Gaps: {', '.join(scored.get('gaps') or []) or 'incomplete pack'}",
            "tool": "request_evidence",
            "arguments": {
                "task_id": tid,
                "note": (
                    f"Evidence pack insufficient (score {scored.get('score')}). "
                    f"Please provide: {', '.join(scored.get('gaps') or ev.get('required') or ['supporting documents'])}."
                ),
            },
            "href": f"/tasks/{tid}",
        })
    proposed.append({
        "title": f"Add reviewer note — {tid}",
        "description": "Post scoring narrative as task comment",
        "tool": "add_comment",
        "arguments": {"task_id": tid, "body": f"[Evidence agent] {scored.get('narrative')}"},
        "href": f"/tasks/{tid}",
    })

    return {
        "brief": f"Evidence pack review for {tid} ({t.get('party')}). Recommend: {rec}.",
        "insights": insights,
        "proposed_actions": proposed,
        "links": [
            {"label": "Task detail", "path": f"/tasks/{tid}"},
            {"label": "AI Evidence", "path": "/evidence/ai"},
            {"label": "Evidence Review", "path": "/evidence/review"},
        ],
    }


def skill_ingestion(params: Dict[str, Any], tool: ToolFn, ctx: ToolContext) -> Dict[str, Any]:
    sessions = tool("list_ingestion_sessions", {})
    sid = params.get("session_id")
    if not sid and (sessions.get("items") or []):
        sid = sessions["items"][0].get("id")
    validation = tool("get_ingestion_validation", {"session_id": sid} if sid else {})
    fixes = tool("propose_ingestion_fixes", {})
    val = validation.get("validation") or {}
    errors = val.get("errors") or []
    warnings = val.get("warnings") or []
    insights = [f"Error: {e}" for e in errors[:5]] + [f"Warning: {w}" for w in warnings[:3]]
    if not insights:
        insights = ["No critical validation errors in session (or no session loaded).", "Review proposed mapping hygiene fixes below."]
    proposed = []
    for fix in (fixes.get("fixes") or []):
        proposed.append({
            "title": fix.get("fix"),
            "description": f"Suggested action: {fix.get('action')}",
            "tool": "add_comment",  # no destructive ingest write without UI commit
            "arguments": {
                "task_id": params.get("anchor_task_id") or "",
                "body": f"[Ingestion agent] {fix.get('fix')}",
            },
            "requires_approval": True,
            "status": "pending" if params.get("anchor_task_id") else "pending",
            "meta": fix,
        })
    # If no task to comment, keep actions as informational notify
    clean_proposed = []
    for p in proposed:
        if not p["arguments"].get("task_id"):
            clean_proposed.append({
                "title": p["title"],
                "description": p["description"],
                "tool": "notify",
                "arguments": {
                    "title": f"Ingestion fix: {p['title'][:60]}",
                    "type": "Ingestion",
                    "severity": "Medium",
                    "recipients": ["Finance Controller", "Admin"],
                },
            })
        else:
            clean_proposed.append(p)

    return {
        "brief": (
            f"Ingestion DQ agent reviewed session {sid or 'n/a'}: "
            f"{len(errors)} errors, {len(warnings)} warnings, {len(clean_proposed)} recommended fixes."
        ),
        "insights": insights,
        "proposed_actions": clean_proposed,
        "links": [
            {"label": "Excel Data Ingestion", "path": "/config/data-ingestion"},
            {"label": "Entity Master", "path": "/config/entities"},
        ],
    }


def skill_sla_watch(params: Dict[str, Any], tool: ToolFn, ctx: ToolContext) -> Dict[str, Any]:
    status = tool("get_sla_status", {})
    preview = tool("run_sla_monitor_preview", {})
    dept = tool("dept_performance", {})
    breached = tool("list_open_tasks", {"sla": "breached", "limit": 8})
    st = status.get("status") or {}
    insights = [
        f"On track {st.get('on_track')} · Warning {st.get('warning')} · Pre-breach {st.get('pre_breach')} · "
        f"Breached {st.get('breached')} · Critical {st.get('critical_breach')}",
        preview.get("summary") or "",
    ]
    for d in (dept.get("items") or [])[:5]:
        insights.append(f"Dept {d['department']}: {d['breached']} breached / {d['open']} open")

    proposed: List[Dict[str, Any]] = []
    for t in (breached.get("items") or [])[:5]:
        if t.get("escalation_level") in ("L0", "L1", "L2"):
            proposed.append({
                "title": f"Escalate breached {t['id']}",
                "description": f"{t.get('party')} SLA {t.get('sla_consumed_pct')}%",
                "tool": "escalate_task",
                "arguments": {
                    "task_id": t["id"],
                    "target_level": "L3",
                    "reason": "SLA watcher: open task past due date",
                },
                "href": t.get("href"),
            })
        proposed.append({
            "title": f"Notify TL — {t['id']}",
            "description": "Send SLA breach alert",
            "tool": "notify",
            "arguments": {
                "task_id": t["id"],
                "title": f"SLA breached — {t.get('party', '')[:40]}",
                "type": "SLA Breached",
                "severity": "Critical",
                "recipients": ["Team Lead", "Department Head"],
            },
            "href": t.get("href"),
        })

    return {
        "brief": (
            f"SLA watcher: {st.get('breached', 0)} breached and {st.get('critical_breach', 0)} critical. "
            f"{len(proposed)} actions proposed for approval."
        ),
        "insights": [i for i in insights if i][:10],
        "proposed_actions": proposed[:10],
        "links": [
            {"label": "SLA Tracker", "path": "/sla"},
            {"label": "Escalation Center", "path": "/escalation"},
            {"label": "Overdue", "path": "/tasks/overdue"},
        ],
    }


def skill_ac_pack(params: Dict[str, Any], tool: ToolFn, ctx: ToolContext) -> Dict[str, Any]:
    ac = tool("audit_committee_report", {})
    kpis = tool("cfo_kpis", {})
    gaps = tool("provision_gaps", {})
    esc = tool("list_open_tasks", {"escalation": "L3+", "limit": 10})
    gate = tool("get_dq_gate", {})
    g = gate.get("gate") or {}
    k = kpis.get("kpis") or {}
    fmt = ctx.fmt_inr
    promises = tool("list_promises", {"limit": 100})
    broken = [p for p in (promises.get("items") or []) if p.get("status") == "broken"]
    open_ptp = [p for p in (promises.get("items") or []) if p.get("status") == "open"]
    prov = tool("list_provisions", {"status": "proposed", "limit": 20})
    forecasts = tool("list_forecasts", {"limit": 1})
    latest_fc = (forecasts.get("items") or [None])[0]
    fc_scenarios = {s.get("name"): s.get("expected_cash") for s in (latest_fc or {}).get("scenarios") or []}
    insights = [
        f"Litigation parties: {ac.get('litigation_count')} · exposure {fmt(ac.get('litigation_exposure') or 0)}",
        f"F&F parties: {ac.get('fnf_count')} · exposure {fmt(ac.get('fnf_exposure') or 0)}",
        f"Missing reason/IA parties: {ac.get('missing_evidence_parties')}",
        f"Portfolio net after provision: {fmt(k.get('net_after_provision') or 0)}",
        f"High-risk cases: {k.get('high_risk_cases')} · CFO escalations: {k.get('cfo_escalations')}",
        f"Top provision gaps: {len(gaps.get('items') or [])} parties flagged",
        f"Phase 4 provision recs proposed: {len(prov.get('items') or [])}",
        f"DQ gate: {g.get('status', 'unknown')} · critical {g.get('critical', '—')} · warn {g.get('warn', '—')}",
        f"PTP: {len(open_ptp)} open · {len(broken)} broken (feeds collection priority)",
    ]
    if latest_fc:
        insights.append(
            f"Forecast {latest_fc.get('id')}: base {fmt(fc_scenarios.get('base') or 0)} · "
            f"best {fmt(fc_scenarios.get('best') or 0)} · downside {fmt(fc_scenarios.get('downside') or 0)}"
        )
    else:
        insights.append("No forecast run yet — open /forecast or run forecast agent")
    questions = [
        "Which High/VH mall concentrations have remediation owners named this week?",
        "Is provision adequate vs aged >360 exposure for top gaps?",
        "What is timeline to clear L3–L5 escalations?",
        "Have critical data-quality formula breaks been cleared before committee decisions?",
        "Which broken promises are still without escalation?",
        "Have Finance Controllers cleared Phase 4 provision recommendations?",
    ]
    proposed = [{
        "title": "Notify Audit Committee — pack ready",
        "description": "Send draft pack notification to AC distribution",
        "tool": "notify",
        "arguments": {
            "title": "Audit Committee pack draft ready for review",
            "type": "Audit Committee",
            "severity": "High",
            "recipients": ["Audit Committee", "Group IA Head", "CFO"],
        },
    }]
    brief = (
        "Audit Committee pack assembled from live STORE: litigation, F&F, provision gaps, "
        f"Phase 4 recs ({len(prov.get('items') or [])} proposed), "
        f"forecast {'ready' if latest_fc else 'pending'}, "
        f"DQ gate ({g.get('status', 'n/a')}), PTP ({len(broken)} broken), "
        f"and {len(esc.get('items') or [])} CFO-level escalations."
    )
    return {
        "brief": brief,
        "insights": insights + [f"Q: {q}" for q in questions],
        "proposed_actions": proposed,
        "links": [
            {"label": "Audit Committee Pack", "path": "/audit-committee"},
            {"label": "Litigation Cases", "path": "/litigation/cases"},
            {"label": "Exit / F&F Cases", "path": "/exits"},
            {"label": "Provision Adequacy", "path": "/provision"},
            {"label": "Cash Forecast", "path": "/forecast"},
            {"label": "DQ Exceptions", "path": "/dq/exceptions"},
            {"label": "Promises (PTP)", "path": "/collections/promises"},
        ],
        "appendix": {
            "provision_gaps": (gaps.get("items") or [])[:10],
            "provision_recommendations": (prov.get("items") or [])[:10],
            "forecast": latest_fc,
            "escalations": esc.get("items") or [],
            "dq_gate": g,
            "ptp": {"open": len(open_ptp), "broken": len(broken), "broken_items": broken[:8]},
        },
    }


def skill_portfolio_qa(params: Dict[str, Any], tool: ToolFn, ctx: ToolContext) -> Dict[str, Any]:
    question = (params.get("question") or "").strip() or "Summarize portfolio risk and SLA pressure"
    q = question.lower()
    insights: List[str] = []
    links: List[Dict[str, str]] = []

    kpis = tool("cfo_kpis", {})
    k = kpis.get("kpis") or {}
    fmt = ctx.fmt_inr

    # Simple intent routing over tools (deterministic; no invented history)
    if any(w in q for w in ("heatmap", "risk band", "very high", "critical", "high band")):
        band = "Very High" if "very high" in q else ("Critical" if "critical" in q else ("High" if "high" in q else None))
        heat = tool("heatmap_drill", {"band": band} if band else {"band": "High"})
        insights.extend(heat.get("insights") or [])
        links.append({"label": "Risk Heatmap", "path": "/risk-heatmap"})
    if any(w in q for w in ("sla", "breach", "overdue", "escalat")):
        sla = tool("get_sla_status", {})
        st = sla.get("status") or {}
        insights.append(
            f"SLA funnel — breached {st.get('breached')}, critical {st.get('critical_breach')}, "
            f"pre-breach {st.get('pre_breach')}"
        )
        tasks = tool("list_open_tasks", {"sla": "breached", "limit": 5})
        for t in tasks.get("items") or []:
            insights.append(f"Breached: {t['id']} {t.get('party')} · {t.get('department')} · owner {t.get('current_owner')}")
        links.append({"label": "SLA Tracker", "path": "/sla"})
    if any(w in q for w in ("exposure", "ageing", "360", "provision", "net")):
        insights.append(f"Total debtor ageing {fmt(k.get('total_debtor_ageing') or 0)}")
        insights.append(f"Net after provision {fmt(k.get('net_after_provision') or 0)}")
        insights.append(f"Exposure >360d {fmt(k.get('exposure_360') or 0)}")
        if "360" in q or "ageing" in q:
            kpi = tool("kpi_drill", {"kpi_key": "exposure_360"})
            insights.extend((kpi.get("insights") or [])[:3])
            links.append({"label": "Exposure >360 deep dive", "path": "/kpi/exposure_360"})
        if "provision" in q:
            links.append({"label": "Provision Adequacy", "path": "/provision"})
    if any(w in q for w in ("department", "collections", "leasing", "finance", "owner")):
        dept = tool("dept_performance", {})
        for d in (dept.get("items") or [])[:6]:
            insights.append(f"{d['department']}: open {d['open']}, breached {d['breached']}")
    if any(w in q for w in ("party", "tenant", "who is")):
        search = tool("search_parties", {"q": question.split()[-1] if question.split() else "", "limit": 5})
        for p in search.get("items") or []:
            insights.append(
                f"{p.get('party')} · {p.get('entity_name') or p.get('entity')} · "
                f"{p.get('risk_band')} · {fmt(p.get('net_after_provision') or 0)}"
            )

    if not insights:
        insights = [
            f"Open tasks {k.get('open_tasks')} · open exceptions {k.get('open_exceptions')}",
            f"High-risk cases {k.get('high_risk_cases')} · CFO escalations {k.get('cfo_escalations')}",
            f"Net after provision {fmt(k.get('net_after_provision') or 0)} · >360d {fmt(k.get('exposure_360') or 0)}",
            "Ask about SLA, heatmap bands, exposure/provision, departments, or a party name.",
        ]
        links.append({"label": "CFO Command Center", "path": "/cfo"})

    return {
        "brief": f"Q: {question}",
        "insights": insights[:15],
        "proposed_actions": [],  # read-only
        "links": links or [{"label": "CFO Command Center", "path": "/cfo"}],
        "answer": "\n".join(insights[:8]),
    }


def skill_nba(params: Dict[str, Any], tool: ToolFn, ctx: ToolContext) -> Dict[str, Any]:
    tid = params.get("task_id")
    limit = int(params.get("limit") or 12)
    built = tool("recommend_nba", {"task_id": tid, "limit": limit} if tid else {"limit": limit})
    items = built.get("items") or []
    insights = [f"Generated {len(items)} next-best-action recommendations"]
    proposed: List[Dict[str, Any]] = []
    for rec in items[:10]:
        insights.append(
            f"{rec.get('task_id')} · {rec.get('action_type')} → {rec.get('owner_role')} "
            f"due {rec.get('due_date')} · conf {rec.get('confidence')} · {rec.get('rationale')}"
        )
        proposed.append({
            "title": f"Execute NBA — {rec.get('action_type')} · {rec.get('task_id')}",
            "description": rec.get("rationale") or rec.get("action_type"),
            "tool": "execute_nba",
            "arguments": {"nba_id": rec["id"]},
            "href": f"/tasks/{rec.get('task_id')}" if rec.get("task_id") else "/collections/nba",
        })
        if rec.get("action_type") in ("escalate", "route_legal", "payment_request"):
            proposed.append({
                "title": f"Create follow-up task — {rec.get('task_id')}",
                "description": f"Spawn owned task for {rec.get('action_type')}",
                "tool": "create_task_from_recommendation",
                "arguments": {"nba_id": rec["id"], "task_id": rec.get("task_id")},
                "href": f"/tasks/{rec.get('task_id')}" if rec.get("task_id") else "/tasks",
            })
    return {
        "brief": (
            f"NBA policy pass complete ({len(items)} proposals). "
            "Approve to execute comments / escalations / evidence / draft dunning — HITL only."
        ),
        "insights": insights[:14],
        "proposed_actions": proposed[:12],
        "links": [
            {"label": "NBA queue", "path": "/collections/nba"},
            {"label": "Promises (PTP)", "path": "/collections/promises"},
            {"label": "Comms drafts", "path": "/collections/comms"},
            {"label": "Workflow · Remediation", "path": "/workflow#remediation"},
        ],
        "items": items,
    }


def skill_dunning(params: Dict[str, Any], tool: ToolFn, ctx: ToolContext) -> Dict[str, Any]:
    template_key = params.get("template_key") or "reminder_soft"
    tid = params.get("task_id")
    limit = int(params.get("limit") or 8)
    tpls = tool("list_comm_templates", {})
    insights = [f"{len(tpls.get('templates') or [])} active templates available"]

    targets = []
    if tid:
        targets = [tid]
    else:
        open_t = tool("list_open_tasks", {"sla": "pre_breach"})
        targets = [t["id"] for t in (open_t.get("items") or [])[:limit]]
        if not targets:
            open_t = tool("list_open_tasks", {})
            targets = [t["id"] for t in (open_t.get("items") or [])[:limit]]

    drafted = []
    proposed: List[Dict[str, Any]] = []
    for task_id in targets:
        d = tool("draft_comm", {"template_key": template_key, "task_id": task_id})
        if not d.get("ok"):
            continue
        com = d.get("communication") or {}
        drafted.append(com)
        insights.append(f"Draft {com.get('id')} · {template_key} · {task_id} · {com.get('party')}")
        proposed.append({
            "title": f"Deliver dunning draft — {com.get('id')}",
            "description": com.get("subject") or template_key,
            "tool": "deliver_comm",
            "arguments": {"comm_id": com["id"]},
            "href": f"/tasks/{task_id}",
        })

    return {
        "brief": (
            f"Comms & dunning: {len(drafted)} drafts using `{template_key}`. "
            "Approve to deliver as task comment + in-app notify (no external email send)."
        ),
        "insights": insights[:12],
        "proposed_actions": proposed[:10],
        "links": [
            {"label": "Comms drafts", "path": "/collections/comms"},
            {"label": "NBA", "path": "/collections/nba"},
            {"label": "Agent Workbench", "path": "/agents?agent=dunning&section=remediation"},
        ],
        "drafts": drafted,
    }


def skill_ptp_monitor(params: Dict[str, Any], tool: ToolFn, ctx: ToolContext) -> Dict[str, Any]:
    scanned = tool("monitor_promises", {})
    broken = tool("list_promises", {"status": "broken", "limit": 30})
    open_p = tool("list_promises", {"status": "open", "limit": 20})
    newly = scanned.get("newly_broken") or 0
    items = broken.get("items") or []
    insights = [
        f"Monitor scanned {scanned.get('scanned', 0)} promises · newly broken {newly}",
        f"Open PTPs: {len(open_p.get('items') or [])} · Broken on file: {len(items)}",
    ]
    proposed: List[Dict[str, Any]] = []
    for p in items[:8]:
        insights.append(
            f"BROKEN {p.get('id')} · {p.get('party')} · promised {p.get('promised_date')} · task {p.get('task_id')}"
        )
        tid = p.get("task_id")
        if tid:
            proposed.append({
                "title": f"Comment broken PTP — {p.get('id')}",
                "description": f"{p.get('party')} past due {p.get('promised_date')}",
                "tool": "add_comment",
                "arguments": {
                    "task_id": tid,
                    "body": (
                        f"[PTP Monitor] Promise {p.get('id')} is broken "
                        f"(promised {p.get('promised_date')}). Re-engage owner / escalate."
                    ),
                },
                "href": f"/tasks/{tid}",
            })
            if p.get("task_id"):
                proposed.append({
                    "title": f"Escalate after broken PTP — {tid}",
                    "description": "Broken promise increases collection priority",
                    "tool": "escalate_task",
                    "arguments": {
                        "task_id": tid,
                        "target_level": "L3",
                        "reason": f"Broken promise {p.get('id')}",
                    },
                    "href": f"/tasks/{tid}",
                })
    return {
        "brief": (
            f"PTP monitor complete — {newly} newly marked broken. "
            "Broken promises feed priority scoring on the next queue build."
        ),
        "insights": insights[:12],
        "proposed_actions": proposed[:10],
        "links": [
            {"label": "Promises", "path": "/collections/promises"},
            {"label": "Collection Queues", "path": "/collections/queues"},
            {"label": "NBA", "path": "/collections/nba"},
        ],
        "monitor": scanned,
    }


def skill_dispute_waiver(params: Dict[str, Any], tool: ToolFn, ctx: ToolContext) -> Dict[str, Any]:
    limit = int(params.get("limit") or 40)
    promoted = tool("promote_disputes", {"limit": limit})
    drafts = tool("list_disputes", {"status": "draft", "limit": 30})
    open_d = tool("list_disputes", {"status": "open", "limit": 30})
    pending_w = tool("list_waivers", {"status": "pending_second_approval", "limit": 20})
    proposed_w = tool("list_waivers", {"status": "proposed", "limit": 20})
    insights = [
        f"Promoted {len(promoted.get('items') or [])} keyword dispute cases",
        f"Draft {len(drafts.get('items') or [])} · open {len(open_d.get('items') or [])}",
        f"Waivers proposed {len(proposed_w.get('items') or [])} · awaiting 2nd SoD {len(pending_w.get('items') or [])}",
    ]
    proposed: List[Dict[str, Any]] = []
    for d in (drafts.get("items") or open_d.get("items") or [])[:8]:
        insights.append(
            f"{d.get('id')} · {d.get('party')} · disputed {d.get('disputed_amt')} · {d.get('status')}"
        )
    for w in (list(pending_w.get("items") or []) + list(proposed_w.get("items") or []))[:6]:
        proposed.append({
            "title": f"SoD notify — waiver {w.get('id')}",
            "description": "Waiver needs dual-role approval; never single-click post (BR-10).",
            "tool": "notify",
            "arguments": {
                "type": "Waiver SoD",
                "title": f"Waiver needs dual approval — {w.get('id')}",
                "severity": "High",
                "recipients": ["CFO", "Finance Controller", "Leasing Manager"],
            },
            "href": "/disputes",
        })
    return {
        "brief": (
            f"Dispute/Waiver: promoted {len(promoted.get('items') or [])}. "
            f"{len(pending_w.get('items') or []) + len(proposed_w.get('items') or [])} waivers need SoD dual approval."
        ),
        "insights": insights[:14],
        "proposed_actions": proposed[:8],
        "links": [
            {"label": "Disputes & Waivers", "path": "/disputes"},
            {"label": "Audit Committee", "path": "/audit-committee"},
        ],
    }


def skill_exit_fnf(params: Dict[str, Any], tool: ToolFn, ctx: ToolContext) -> Dict[str, Any]:
    limit = int(params.get("limit") or 40)
    promoted = tool("promote_exits", {"limit": limit})
    listed = tool("list_exits", {"status": "open", "limit": 40})
    incomplete = listed.get("incomplete") or []
    insights = [
        f"Promoted {len(promoted.get('items') or [])} exit / F&F cases with frozen dues_snapshot",
        f"Open exits {len(listed.get('items') or [])} · checklist incomplete {len(incomplete)}",
    ]
    proposed: List[Dict[str, Any]] = []
    for e in incomplete[:10]:
        snap = e.get("dues_snapshot") or {}
        done = sum(1 for v in (e.get("checklist") or {}).values() if v)
        total_cl = len(e.get("checklist") or {})
        insights.append(
            f"{e.get('id')} · {e.get('party')} · snap nap {snap.get('net_after_provision')} · checklist {done}/{total_cl}"
        )
        proposed.append({
            "title": f"Exit checklist incomplete — {e.get('id')}",
            "description": "Close is blocked until all checklist items are complete (BR-11).",
            "tool": "notify",
            "arguments": {
                "type": "Exit Checklist",
                "title": f"Exit checklist incomplete — {e.get('party')}",
                "severity": "High",
                "recipients": ["Leasing Manager", "Finance Controller"],
            },
            "href": "/exits",
        })
    return {
        "brief": (
            f"Exit/F&F: promoted {len(promoted.get('items') or [])}. "
            f"{len(incomplete)} open cases blocked on checklist — snapshot freeze enforced."
        ),
        "insights": insights[:14],
        "proposed_actions": proposed[:8],
        "links": [
            {"label": "Exit / F&F cases", "path": "/exits"},
            {"label": "Keyword F&F tracker", "path": "/fnf"},
        ],
    }


def skill_litigation_mgmt(params: Dict[str, Any], tool: ToolFn, ctx: ToolContext) -> Dict[str, Any]:
    limit = int(params.get("limit") or 40)
    promoted = tool("promote_litigation", {"limit": limit})
    drafts = tool("list_litigation_cases", {"status": "draft", "limit": 20})
    active = tool("list_litigation_cases", {"status": "active", "limit": 20})
    hearings = tool("list_hearings_due", {"days": 7})
    insights = [
        f"Promoted {len(promoted.get('items') or [])} litigation cases",
        f"Draft {len(drafts.get('items') or [])} · active {len(active.get('items') or [])}",
        f"Hearings within 7d: {len(hearings.get('items') or [])}",
    ]
    proposed: List[Dict[str, Any]] = []
    for c in (list(drafts.get("items") or []) + list(active.get("items") or []))[:8]:
        insights.append(
            f"{c.get('id')} · {c.get('party')} · hearing {c.get('next_hearing')} · docs {len(c.get('documents') or [])}"
        )
    for h in (hearings.get("items") or [])[:8]:
        proposed.append({
            "title": f"Hearing ≤7d — {h.get('id')}",
            "description": "Upcoming hearing requires HITL counsel/ops notify (BR-12).",
            "tool": "notify",
            "arguments": {
                "type": "Hearing Alert",
                "title": f"Hearing due — {h.get('party')} ({h.get('next_hearing')})",
                "severity": "Critical",
                "recipients": ["Legal Manager", "Group IA Head"],
            },
            "href": "/litigation/cases",
        })
    return {
        "brief": (
            f"Litigation: promoted {len(promoted.get('items') or [])}. "
            f"{len(hearings.get('items') or [])} hearings ≤7d need HITL notify."
        ),
        "insights": insights[:14],
        "proposed_actions": proposed[:10],
        "links": [
            {"label": "Litigation cases", "path": "/litigation/cases"},
            {"label": "Keyword legal tracker", "path": "/litigation"},
        ],
    }


def skill_lease_sd(params: Dict[str, Any], tool: ToolFn, ctx: ToolContext) -> Dict[str, Any]:
    limit = int(params.get("limit") or 40)
    over = tool("list_sd_overcoverage", {"limit": limit})
    pending = tool("list_sd_adjustments", {"status": "proposed", "limit": 20})
    awaiting = tool("list_sd_adjustments", {"status": "pending_second_approval", "limit": 20})
    insights = [
        f"{len(over.get('items') or [])} parties with SD > net_os (overcoverage)",
        f"Adjustments proposed {len(pending.get('items') or [])} · awaiting 2nd SoD {len(awaiting.get('items') or [])}",
    ]
    proposed: List[Dict[str, Any]] = []
    for row in (over.get("items") or [])[:12]:
        insights.append(
            f"{row.get('party')} · SD {row.get('security_deposit')} vs net_os {row.get('net_os')} · excess {row.get('excess')}"
        )
        proposed.append({
            "title": f"HITL SD review — {row.get('party')}",
            "description": "Propose adjustment only; never auto-post to ERP/ledger (BR-09).",
            "tool": "notify",
            "arguments": {
                "type": "SD Review",
                "title": f"SD overcoverage — {row.get('party')} (excess {row.get('excess')})",
                "severity": "Medium",
                "recipients": ["Finance Controller", "Leasing Manager"],
            },
            "href": "/security-deposit",
        })
    return {
        "brief": (
            f"Lease/SD: {len(over.get('items') or [])} overcoverage candidates. "
            "Adjustments are HITL dual-approve and never mutate party SD in OneTouch."
        ),
        "insights": insights[:14],
        "proposed_actions": proposed[:10],
        "links": [
            {"label": "Security Deposit", "path": "/security-deposit"},
            {"label": "Agent Workbench", "path": "/agents?agent=lease_sd&section=remediation"},
        ],
    }


def skill_provision(params: Dict[str, Any], tool: ToolFn, ctx: ToolContext) -> Dict[str, Any]:
    limit = int(params.get("limit") or 40)
    party_id = params.get("party_id")
    args = {"limit": limit, "min_gap": float(params.get("min_gap") or 1)}
    if party_id:
        args["party_id"] = party_id
    built = tool("recommend_provisions", args)
    proposed_list = tool("list_provisions", {"status": "proposed", "limit": 30})
    items = built.get("items") or []
    insights = [
        f"Generated {len(items)} provision recommendations (band engine; never auto-posts)",
        f"Proposed on file: {len(proposed_list.get('items') or [])}",
    ]
    proposed: List[Dict[str, Any]] = []
    for r in items[:10]:
        insights.append(
            f"{r.get('party')} · band {r.get('band')} · rec {r.get('recommended_pct'):.0%} "
            f"amt {r.get('recommended_amt')} · gap {r.get('gap')}"
        )
        if (r.get("gap") or 0) > 0:
            proposed.append({
                "title": f"FIN review provision — {r.get('id')}",
                "description": r.get("rationale") or "Provision gap recommendation",
                "tool": "notify",
                "arguments": {
                    "type": "Provision Recommendation",
                    "title": f"Provision gap {r.get('gap')} — {r.get('party')}",
                    "severity": "High",
                    "recipients": ["Finance Controller", "CFO"],
                },
                "href": "/provision",
            })
    return {
        "brief": (
            f"Provision agent: {len(items)} recommendations. "
            "Approve in /provision — party.provision is never mutated automatically."
        ),
        "insights": insights[:14],
        "proposed_actions": proposed[:8],
        "links": [
            {"label": "Provision recommendations", "path": "/provision"},
            {"label": "Audit Committee", "path": "/audit-committee"},
        ],
    }


def skill_forecast(params: Dict[str, Any], tool: ToolFn, ctx: ToolContext) -> Dict[str, Any]:
    result = tool("run_forecast", {"as_of": params.get("as_of")} if params.get("as_of") else {})
    forecast = result.get("forecast") or {}
    scenarios = forecast.get("scenarios") or []
    insights = [
        f"Forecast {forecast.get('id')} · method {forecast.get('method')} · as_of {forecast.get('as_of')}",
        forecast.get("backtest_note") or "No backtest",
    ]
    for s in scenarios:
        insights.append(f"{s.get('name')}: expected cash {s.get('expected_cash')} (×{s.get('scalar')})")
    for c in (forecast.get("top_components") or [])[:6]:
        insights.append(
            f"{c.get('party')} · {c.get('curve_key')} · base {c.get('base_expected')}"
        )
    return {
        "brief": (
            f"Cash recovery forecast complete — base {forecast.get('components_total')}. "
            "Three scenarios available; backtest awaits recovery actuals."
        ),
        "insights": insights[:14],
        "proposed_actions": [],
        "links": [
            {"label": "Forecast", "path": "/forecast"},
            {"label": "CFO Command Center", "path": "/cfo"},
        ],
        "forecast": forecast,
    }


def skill_invoice_extract(params: Dict[str, Any], tool: ToolFn, ctx: ToolContext) -> Dict[str, Any]:
    limit = int(params.get("limit") or 20)
    extract_id = params.get("extract_id")
    if extract_id:
        one = tool("get_invoice_extract", {"extract_id": extract_id})
        item = (one.get("items") or [None])[0]
        if not item:
            return {
                "brief": f"Invoice extract {extract_id} not found.",
                "insights": [],
                "proposed_actions": [],
                "links": [{"label": "Invoice Extract", "path": "/invoices"}],
            }
        fields = item.get("fields") or {}
        insights = [
            f"{item.get('id')} · status {item.get('status')} · source {item.get('extract_source')}",
            f"Invoice {fields.get('invoice_number')} · total {fields.get('total_amount')} · "
            f"tenant {fields.get('customer_tenant')}",
            f"Confidence {fields.get('confidence_overall')}",
        ]
        proposed = []
        if item.get("status") == "extracted":
            proposed.append({
                "title": f"Confirm extract {item.get('id')} on Invoice Extract",
                "description": "HITL confirm posts into recon_invoices (never ERP)",
                "tool": "notify",
                "arguments": {
                    "type": "Invoice Extract",
                    "title": f"Confirm invoice {fields.get('invoice_number')}",
                    "severity": "Medium",
                    "recipients": ["Finance Controller"],
                },
                "href": "/invoices",
            })
        return {
            "brief": f"Invoice extract {extract_id}: {item.get('status')}.",
            "insights": insights,
            "proposed_actions": proposed,
            "links": [
                {"label": "Invoice Extract", "path": "/invoices"},
                {"label": "Payment Recon", "path": "/recon"},
            ],
            "extract": item,
        }

    listed = tool("list_invoice_extracts", {"status": "extracted", "limit": limit})
    items = listed.get("items") or []
    insights = [
        f"Pending HITL extracts: {len(items)} (showing up to {limit})",
        f"Total extracts on file: {listed.get('total')}",
    ]
    proposed: List[Dict[str, Any]] = []
    for e in items[:8]:
        fields = e.get("fields") or {}
        conf = fields.get("confidence_overall") or 0
        insights.append(
            f"{e.get('id')} · {e.get('filename')} · inv {fields.get('invoice_number')} · "
            f"amt {fields.get('total_amount')} · conf {conf} · {e.get('extract_source')}"
        )
        if conf < 0.5 or not fields.get("invoice_number") or fields.get("total_amount") is None:
            proposed.append({
                "title": f"Review low-confidence extract {e.get('id')}",
                "description": "Edit fields then confirm into recon queue",
                "tool": "notify",
                "arguments": {
                    "type": "Invoice Extract",
                    "title": f"Review extract {e.get('filename')}",
                    "severity": "High",
                    "recipients": ["Finance Controller"],
                },
                "href": "/invoices",
            })
    return {
        "brief": (
            f"Invoice extract agent: {len(items)} pending confirmation. "
            "Confirm on /invoices — never auto-posts ERP."
        ),
        "insights": insights[:14],
        "proposed_actions": proposed[:8],
        "links": [
            {"label": "Invoice Extract", "path": "/invoices"},
            {"label": "Payment Recon", "path": "/recon"},
            {"label": "Agent Workbench", "path": "/agents?agent=invoice_extract&section=remediation"},
        ],
    }
