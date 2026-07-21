"""Tool registry wrapping OneTouch STORE operations for agents."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional
from urllib.parse import quote

from heatmap_drilldown import build_heatmap_drilldown
from kpi_drilldown import VALID_KPI_KEYS, build_kpi_drilldown

try:
    from excel_ingestion import INGESTION_SESSIONS, get_mapping_report, validate_session
except Exception:  # pragma: no cover
    INGESTION_SESSIONS = {}
    def get_mapping_report(sid): return {}
    def validate_session(sid): return {"ok": False, "errors": ["ingestion unavailable"]}

from dq_service import apply_audit_to_store, list_exceptions as list_dq_exceptions, ensure_dq_store
from financial_services import (
    build_collection_queue,
    calc_entity_exposure,
    calc_party_exposure,
    classify_reason,
)
from phase2_services import (
    seed_phase2,
    recommend_nba,
    render_template,
    build_comm_context,
    monitor_promises,
    broken_promise_count,
)
from phase3_services import (
    seed_phase3,
    promote_disputes_from_keywords,
    promote_exits_from_keywords,
    promote_litigation_from_keywords,
    sd_overcoverage_list,
    hearings_within_days,
    exit_checklist_complete,
)
from phase4_services import (
    seed_phase4,
    generate_recommendations,
    run_forecast_rules,
)
from invoice_extract_services import ensure_invoice_extract_store
from abac_services import enrich_user, filter_by_entity, in_entity_scope


@dataclass
class ToolContext:
    store: Dict[str, Any]
    run: Dict[str, Any]
    actor: Dict[str, Any]
    fmt_inr: Callable[[float], str]
    entity_names: Dict[str, str]


AGENT_TOOLS: Dict[str, List[str]] = {
    "remediation": [
        "list_open_tasks", "get_task", "get_party", "list_exceptions",
        "rank_remediation_pack", "propose_escalate", "propose_request_evidence",
        "propose_assign", "propose_comment",
    ],
    "prioritisation": [
        "build_priority_queue", "list_open_tasks", "get_task", "get_party",
        "propose_escalate", "propose_request_evidence", "propose_comment",
    ],
    "nba": [
        "list_open_tasks", "get_task", "get_party", "recommend_nba", "list_nba",
        "propose_execute_nba", "propose_comment", "propose_escalate", "propose_request_evidence",
        "propose_create_task_from_recommendation",
    ],
    "dunning": [
        "list_comm_templates", "list_comms", "draft_comm", "get_task", "get_party",
        "propose_deliver_comm", "propose_comment", "propose_notify",
    ],
    "ptp_monitor": [
        "list_promises", "monitor_promises", "list_open_tasks", "get_task",
        "propose_comment", "propose_escalate", "propose_notify",
    ],
    "dispute_waiver": [
        "promote_disputes", "list_disputes", "list_waivers", "propose_notify",
    ],
    "exit_fnf": [
        "promote_exits", "list_exits", "propose_notify", "list_fnf",
    ],
    "litigation_mgmt": [
        "promote_litigation", "list_litigation_cases", "list_hearings_due",
        "propose_notify", "list_litigation",
    ],
    "lease_sd": [
        "list_sd_overcoverage", "list_sd_adjustments", "propose_notify", "get_party",
    ],
    "provision": [
        "recommend_provisions", "list_provisions", "propose_notify", "get_party",
    ],
    "forecast": [
        "run_forecast", "list_forecasts",
    ],
    "invoice_extract": [
        "list_invoice_extracts", "get_invoice_extract", "propose_notify",
    ],
    "investigate": [
        "kpi_drill", "heatmap_drill", "get_party", "list_exceptions",
        "list_open_tasks", "list_risk_rules", "cfo_kpis",
    ],
    "evidence": [
        "get_task", "list_task_evidence", "score_evidence_pack",
        "propose_comment", "propose_mark_evidence_reviewed", "propose_request_evidence",
    ],
    "reason_intelligence": [
        "search_parties", "get_party", "classify_party_reason", "list_reason_queue",
        "propose_comment", "propose_notify",
    ],
    "ingestion": [
        "list_ingestion_sessions", "get_ingestion_validation", "propose_ingestion_fixes",
    ],
    "dq_gate": [
        "run_dq_audit", "list_dq_exceptions", "get_dq_gate", "propose_notify",
    ],
    "controls_run": [
        "list_controls", "list_exceptions", "list_open_tasks", "run_dq_audit",
        "get_dq_gate", "propose_comment", "propose_notify",
    ],
    "sla_watch": [
        "get_sla_status", "list_open_tasks", "dept_performance",
        "propose_escalate", "propose_notify", "run_sla_monitor_preview",
    ],
    "ac_pack": [
        "audit_committee_report", "list_open_tasks", "cfo_kpis",
        "list_litigation", "list_fnf", "provision_gaps", "get_dq_gate",
        "list_promises", "list_provisions", "list_forecasts", "propose_notify",
    ],
    "portfolio_qa": [
        "cfo_kpis", "list_open_tasks", "heatmap_drill", "kpi_drill",
        "dept_performance", "get_party", "search_parties", "get_dq_gate",
        "calc_party_exposure",
    ],
}


def list_tools_for_agent(agent: str) -> List[str]:
    return AGENT_TOOLS.get(agent, list({t for tools in AGENT_TOOLS.values() for t in tools}))


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _find_task(store: Dict[str, Any], tid: str) -> Optional[Dict[str, Any]]:
    return next((t for t in store["tasks"] if t["id"] == tid), None)


def _find_party(store: Dict[str, Any], pid: str) -> Optional[Dict[str, Any]]:
    return next((p for p in store["parties"] if p["id"] == pid), None)


def execute_tool(name: str, args: Dict[str, Any], ctx: ToolContext) -> Dict[str, Any]:
    store = ctx.store
    fmt = ctx.fmt_inr
    actor = enrich_user(ctx.actor, store)

    try:
        if name == "list_open_tasks":
            items = [t for t in store["tasks"] if t.get("status") != "Closed"]
            items = filter_by_entity(items, actor)
            sla = args.get("sla")
            esc = args.get("escalation")
            dept = args.get("department")
            evidence = args.get("evidence")
            if sla == "breached":
                items = [t for t in items if (t.get("sla_consumed_pct") or 0) >= 100]
            if sla == "pre_breach":
                items = [t for t in items if 75 <= (t.get("sla_consumed_pct") or 0) < 100]
            if esc in ("L3+", "cfo"):
                items = [t for t in items if t.get("escalation_level") in ("L3", "L4", "L5")]
            if dept:
                items = [t for t in items if t.get("department") == dept]
            if evidence == "pending":
                items = [t for t in items if not (t.get("evidence_uploaded") or [])]
            limit = int(args.get("limit") or 50)
            slim = [{
                "id": t["id"], "party": t.get("party"), "entity": t.get("entity"),
                "department": t.get("department"), "priority": t.get("priority"),
                "sla_consumed_pct": t.get("sla_consumed_pct"), "escalation_level": t.get("escalation_level"),
                "status": t.get("status"), "current_owner": t.get("current_owner"),
                "net_after_provision": (t.get("financial") or {}).get("net_after_provision", 0),
                "href": f"/tasks/{t['id']}",
            } for t in items[:limit]]
            return {"ok": True, "summary": f"{len(items)} open tasks (showing {len(slim)})", "items": slim, "total": len(items)}

        if name == "get_task":
            t = _find_task(store, args.get("task_id") or "")
            if not t:
                return {"ok": False, "error": "Task not found"}
            if not in_entity_scope(t, actor):
                return {"ok": False, "error": "Entity out of scope for this user"}
            return {"ok": True, "summary": f"Loaded {t['id']}", "task": t}

        if name == "get_party":
            p = _find_party(store, args.get("party_id") or "")
            if not p:
                # try by name
                name_q = (args.get("party") or "").lower()
                p = next((x for x in store["parties"] if name_q and name_q in (x.get("party") or "").lower()), None)
            if not p:
                return {"ok": False, "error": "Party not found"}
            if not in_entity_scope(p, actor):
                return {"ok": False, "error": "Entity out of scope for this user"}
            return {"ok": True, "summary": f"Loaded {p['id']}", "party": p}

        if name == "search_parties":
            q = (args.get("q") or "").lower()
            risk = args.get("risk")
            items = filter_by_entity(store["parties"], actor)
            if q:
                items = [p for p in items if q in (p.get("party") or "").lower() or q in (p.get("entity") or "").lower()]
            if risk:
                items = [p for p in items if p.get("risk_band") == risk]
            if args.get("missing_reason"):
                items = [p for p in items if not str(p.get("reason") or "").strip()]
            # Prefer higher residual exposure first for agent sampling
            items = sorted(items, key=lambda p: -float(p.get("net_after_provision") or 0))
            limit = int(args.get("limit") or 20)
            slim = [{
                "id": p["id"], "party": p.get("party"), "entity": p.get("entity"),
                "entity_name": ctx.entity_names.get(p.get("entity"), p.get("entity")),
                "risk_band": p.get("risk_band"),
                "net_after_provision": p.get("net_after_provision"),
                "reason": p.get("reason"),
                "ia_remark": p.get("ia_remark"),
                "href": f"/parties/{p['id']}",
            } for p in items[:limit]]
            return {"ok": True, "summary": f"{len(items)} parties", "items": slim, "total": len(items)}

        if name == "list_exceptions":
            items = [e for e in store["exceptions"] if e.get("status") == "Open"]
            items = filter_by_entity(items, actor)
            if args.get("party_id"):
                items = [e for e in items if e.get("party_id") == args["party_id"]]
            if args.get("entity"):
                items = [e for e in items if e.get("entity") == args["entity"]]
            return {"ok": True, "summary": f"{len(items)} open exceptions", "items": items[:50], "total": len(items)}

        if name == "rank_remediation_pack":
            items = [t for t in store["tasks"] if t.get("status") != "Closed"]
            scored = []
            for t in items:
                nap = (t.get("financial") or {}).get("net_after_provision", 0) or 0
                sla = t.get("sla_consumed_pct") or 0
                band = (t.get("risk_level") or t.get("severity") or "")
                band_w = {"Critical": 1.5, "High": 1.2, "Medium": 1.0, "Low": 0.8}.get(band, 1.0)
                no_ev = 1.25 if not (t.get("evidence_uploaded") or []) else 1.0
                score = (nap / 1e7) * (1 + sla / 100) * band_w * no_ev
                blockers = []
                if not (t.get("evidence_uploaded") or []):
                    blockers.append("evidence_pending")
                if sla >= 100:
                    blockers.append("sla_breached")
                elif sla >= 75:
                    blockers.append("pre_breach")
                if t.get("escalation_level") in ("L3", "L4", "L5"):
                    blockers.append("cfo_escalation")
                scored.append({
                    "task_id": t["id"], "party": t.get("party"), "department": t.get("department"),
                    "score": round(score, 3), "sla_consumed_pct": sla,
                    "net_after_provision": nap, "blockers": blockers,
                    "owner": t.get("current_owner"), "escalation_level": t.get("escalation_level"),
                    "href": f"/tasks/{t['id']}",
                    "draft_message": (
                        f"Please prioritize {t['id']} ({t.get('party')}). "
                        f"SLA {sla}% · residual {fmt(nap)}. Blockers: {', '.join(blockers) or 'none'}."
                    ),
                })
            scored.sort(key=lambda x: -x["score"])
            top_n = int(args.get("top_n") or 5)
            pack = scored[:top_n]
            return {"ok": True, "summary": f"Top {len(pack)} remediation targets", "items": pack}

        if name == "kpi_drill":
            key = args.get("kpi_key") or "exposure_360"
            if key not in VALID_KPI_KEYS:
                return {"ok": False, "error": f"Unknown KPI {key}"}
            data = build_kpi_drilldown(
                key, store["parties"], store["exceptions"], store["tasks"],
                ctx.entity_names, fmt, entity=args.get("entity"),
            )
            return {
                "ok": True,
                "summary": f"KPI {key}: {data.get('formatted_value')}",
                "kpi_key": key,
                "value": data.get("value"),
                "formatted_value": data.get("formatted_value"),
                "insights": data.get("insight_bullets"),
                "top_drivers": (data.get("drivers") or {}).get("items", [])[:10],
                "href": f"/kpi/{key}",
            }

        if name == "heatmap_drill":
            data = build_heatmap_drilldown(
                store["parties"], ctx.entity_names, fmt,
                entity=args.get("entity"), band=args.get("band"),
            )
            return {
                "ok": True,
                "summary": data.get("label"),
                "value": data.get("value"),
                "insights": data.get("insight_bullets"),
                "top_drivers": (data.get("drivers") or {}).get("items", [])[:10],
                "scope": data.get("scope"),
                "href": f"/risk-heatmap/drill?entity={quote(args.get('entity') or '')}&band={quote(args.get('band') or '')}".rstrip("&").replace("entity=&", "").replace("band=", "band="),
            }

        if name == "list_risk_rules":
            return {
                "ok": True,
                "summary": "Risk scoring factors",
                "rules": [
                    "Net after provision tiers",
                    "Ageing ≥91 / ≥181 / ≥361 / ≥730",
                    "Litigation / dispute / F&F / waiver in IA remark",
                    "Missing reason / missing IA remark",
                    "Zero provision on material net",
                    "Zero SD on large total",
                ],
            }

        if name == "list_task_evidence":
            tid = args.get("task_id") or ""
            items = [e for e in store.get("evidence", []) if e.get("task_id") == tid]
            t = _find_task(store, tid)
            return {
                "ok": True,
                "summary": f"{len(items)} evidence files",
                "required": (t or {}).get("evidence_required") or [],
                "items": items,
                "sufficiency_score": (t or {}).get("evidence_sufficiency_score"),
            }

        if name == "score_evidence_pack":
            tid = args.get("task_id") or ""
            t = _find_task(store, tid)
            if not t:
                return {"ok": False, "error": "Task not found"}
            items = [e for e in store.get("evidence", []) if e.get("task_id") == tid]
            required = t.get("evidence_required") or []
            uploaded = t.get("evidence_uploaded") or []
            scores = [e.get("sufficiency_score") for e in items if e.get("sufficiency_score") is not None]
            avg = round(sum(scores) / len(scores), 1) if scores else (40 if not uploaded else 55)
            gaps = [r for r in required if not any(r.lower() in (u or "").lower() for u in uploaded)]
            if not gaps and not uploaded and required:
                gaps = list(required)
            recommendation = "accept" if avg >= 75 and not gaps else ("request_reupload" if uploaded else "request_evidence")
            narrative = (
                f"Pack score {avg}/100 across {len(items)} file(s). "
                f"Required {len(required)}; gaps: {', '.join(gaps) or 'none'}. Recommend: {recommendation}."
            )
            return {
                "ok": True,
                "summary": narrative,
                "score": avg,
                "gaps": gaps,
                "recommendation": recommendation,
                "narrative": narrative,
            }

        if name == "get_sla_status":
            tasks = store["tasks"]
            open_t = [t for t in tasks if t.get("status") != "Closed"]
            return {
                "ok": True,
                "summary": "SLA funnel snapshot",
                "status": {
                    "on_track": len([t for t in open_t if (t.get("sla_consumed_pct") or 0) < 50]),
                    "warning": len([t for t in open_t if 50 <= (t.get("sla_consumed_pct") or 0) < 75]),
                    "pre_breach": len([t for t in open_t if 75 <= (t.get("sla_consumed_pct") or 0) < 100]),
                    "breached": len([t for t in open_t if 100 <= (t.get("sla_consumed_pct") or 0) < 150]),
                    "critical_breach": len([t for t in open_t if (t.get("sla_consumed_pct") or 0) >= 150]),
                },
            }

        if name == "dept_performance":
            grouped: Dict[str, Dict[str, Any]] = {}
            for t in store["tasks"]:
                d = t.get("department") or "—"
                g = grouped.setdefault(d, {"department": d, "open": 0, "breached": 0, "total": 0})
                g["total"] += 1
                if t.get("status") != "Closed":
                    g["open"] += 1
                if (t.get("sla_consumed_pct") or 0) >= 100 and t.get("status") != "Closed":
                    g["breached"] += 1
            items = sorted(grouped.values(), key=lambda x: -x["breached"])
            return {"ok": True, "summary": f"{len(items)} departments", "items": items}

        if name == "run_sla_monitor_preview":
            # Preview only — does not mutate unless write tool used
            open_t = [t for t in store["tasks"] if t.get("status") != "Closed"]
            would_warn = [t["id"] for t in open_t if 70 <= (t.get("sla_consumed_pct") or 0) < 75]
            would_breach = [t["id"] for t in open_t if 95 <= (t.get("sla_consumed_pct") or 0) < 100]
            return {
                "ok": True,
                "summary": f"Preview: {len(would_warn)} approaching 75%, {len(would_breach)} approaching breach",
                "would_warn": would_warn[:20],
                "would_breach": would_breach[:20],
            }

        if name == "cfo_kpis":
            parties = store["parties"]
            managed = [p for p in parties if str(p.get("consider") or "").strip().lower() == "consider"]
            tasks = store["tasks"]
            excs = store["exceptions"]
            open_tasks = [t for t in tasks if t.get("status") != "Closed"]
            kpis = {
                "total_debtor_ageing": sum((p.get("total") or 0) for p in parties),
                "net_after_provision": sum((p.get("net_after_provision") or 0) for p in managed),
                "exposure_360": sum((p.get("b_361_730") or 0) + (p.get("b_above_730") or 0) for p in parties),
                "high_risk_cases": len([p for p in managed if p.get("risk_band") in ("Very High", "Critical")]),
                "open_exceptions": len([e for e in excs if e.get("status") == "Open"]),
                "open_tasks": len(open_tasks),
                "sla_breached": len([t for t in open_tasks if (t.get("sla_consumed_pct") or 0) >= 100]),
                "cfo_escalations": len([t for t in open_tasks if t.get("escalation_level") in ("L3", "L4", "L5")]),
            }
            return {"ok": True, "summary": "CFO KPI snapshot", "kpis": kpis}

        if name == "audit_committee_report":
            parties = store["parties"]
            lit = [p for p in parties if "litigation" in (p.get("ia_remark") or "").lower() or "dispute" in (p.get("ia_remark") or "").lower()]
            fnf = [p for p in parties if "f&f" in (p.get("ia_remark") or "").lower() or "exit" in (p.get("ia_remark") or "").lower()]
            missing = [p for p in parties if not (p.get("ia_remark") or "").strip() or not (p.get("reason") or "").strip()]
            return {
                "ok": True,
                "summary": "AC pack inputs gathered",
                "litigation_count": len(lit),
                "fnf_count": len(fnf),
                "missing_evidence_parties": len(missing),
                "litigation_exposure": sum((p.get("net_after_provision") or 0) for p in lit),
                "fnf_exposure": sum((p.get("net_after_provision") or 0) for p in fnf),
            }

        if name == "list_litigation":
            items = [p for p in store["parties"] if "litigation" in (p.get("ia_remark") or "").lower()]
            return {"ok": True, "summary": f"{len(items)} litigation parties", "items": items[:30], "total": len(items)}

        if name == "list_fnf":
            items = [p for p in store["parties"] if "f&f" in (p.get("ia_remark") or "").lower()]
            return {"ok": True, "summary": f"{len(items)} F&F parties", "items": items[:30], "total": len(items)}

        if name == "provision_gaps":
            gaps = []
            for p in store["parties"]:
                old = (p.get("b_361_730") or 0) + (p.get("b_above_730") or 0)
                gap = max(0, old - (p.get("provision") or 0))
                if gap > 0:
                    gaps.append({"id": p["id"], "party": p.get("party"), "gap": gap, "href": f"/parties/{p['id']}"})
            gaps.sort(key=lambda x: -x["gap"])
            return {"ok": True, "summary": f"{len(gaps)} provision gaps", "items": gaps[:25], "total": len(gaps)}

        if name == "list_ingestion_sessions":
            sessions = []
            for sid, sess in (INGESTION_SESSIONS or {}).items():
                sessions.append({
                    "id": sid,
                    "status": sess.get("status"),
                    "files": list((sess.get("files") or {}).keys()),
                    "created_at": sess.get("created_at"),
                })
            return {"ok": True, "summary": f"{len(sessions)} sessions", "items": sessions}

        if name == "get_ingestion_validation":
            sid = args.get("session_id")
            if not sid or sid not in INGESTION_SESSIONS:
                # Fallback when no live session
                return {
                    "ok": True,
                    "summary": "No active session — returning guidance from last known patterns",
                    "validation": {
                        "errors": [
                            "Ambiguous column 'O/S' — map to net_os or total",
                            "Entity values mix codes and names",
                            "Ageing bucket '361-730' missing in one file",
                        ],
                        "warnings": ["3 parties with zero total but non-zero net_os"],
                    },
                }
            try:
                report = validate_session(sid)
            except Exception as e:
                report = {"ok": False, "errors": [str(e)]}
            return {"ok": True, "summary": "Validation loaded", "validation": report}

        if name == "propose_ingestion_fixes":
            fixes = [
                {"fix": "Map column 'O/S' → net_os", "action": "remap_column", "from": "O/S", "to": "net_os"},
                {"fix": "Normalize entity names via Entity Master", "action": "resolve_entities"},
                {"fix": "Flag rows with total=0 and net_os>0 for review", "action": "flag_rows"},
            ]
            return {"ok": True, "summary": f"{len(fixes)} proposed fixes", "fixes": fixes}

        if name == "run_dq_audit":
            result = apply_audit_to_store(store, source=args.get("source") or "store")
            s = result["summary"]
            return {
                "ok": True,
                "summary": (
                    f"DQ gate {s['gate_status']}: {s['critical']} critical, "
                    f"{s['warn']} warn, {s['info']} info across {s['parties_audited']} parties"
                ),
                **result,
            }

        if name == "list_dq_exceptions":
            ensure_dq_store(store)
            items = list_dq_exceptions(
                store,
                severity=args.get("severity"),
                status=args.get("status") or "open",
                limit=int(args.get("limit") or 100),
            )
            return {"ok": True, "summary": f"{len(items)} DQ exceptions", "items": items, "total": len(items)}

        if name == "get_dq_gate":
            ensure_dq_store(store)
            gate = store.get("dq_gate") or {}
            return {"ok": True, "summary": f"Gate {gate.get('status', 'unknown')}", "gate": gate}

        if name == "list_controls":
            controls = store.get("controls") or []
            return {
                "ok": True,
                "summary": f"{len(controls)} controls in library",
                "items": controls,
                "failed_open": len([e for e in store.get("exceptions") or [] if e.get("status") == "Open"]),
            }

        if name == "build_priority_queue":
            horizon = args.get("horizon") or "daily"
            top_n = int(args.get("top_n") or 15)
            queue = build_collection_queue(
                store.get("parties") or [],
                store.get("tasks") or [],
                top_n=top_n,
                horizon=horizon,
                store=store,
            )
            store.setdefault("collection_queues", [])
            snap = {
                "id": f"CQ-{horizon[:1].upper()}-{len(store['collection_queues']) + 1:04d}",
                "as_of": _now(),
                **queue,
            }
            store["collection_queues"].insert(0, snap)
            store["collection_queues"] = store["collection_queues"][:20]
            return {"ok": True, "summary": f"{queue['count']} ranked items ({horizon})", "queue": snap}

        if name == "calc_party_exposure":
            p = _find_party(store, args.get("party_id") or "")
            if not p:
                return {"ok": False, "error": "Party not found"}
            exp = calc_party_exposure(p)
            return {"ok": True, "summary": f"Exposure for {p.get('party')}", "exposure": exp}

        if name == "calc_entity_exposure":
            entity = args.get("entity") or ""
            exp = calc_entity_exposure(store.get("parties") or [], entity)
            return {"ok": True, "summary": f"Entity {entity} exposure", "exposure": exp}

        if name == "classify_party_reason":
            p = _find_party(store, args.get("party_id") or "")
            if not p:
                return {"ok": False, "error": "Party not found"}
            result = classify_reason(p.get("reason") or "", p.get("ia_remark") or "")
            store.setdefault("reason_classifications", [])
            rec = {
                "id": f"RC-{len(store['reason_classifications']) + 1:05d}",
                "party_id": p["id"],
                "party": p.get("party"),
                "entity": p.get("entity"),
                **result,
                "created_at": _now(),
            }
            store["reason_classifications"].insert(0, rec)
            return {"ok": True, "summary": f"{p.get('party')}: {result['code']} ({result['confidence']})", "classification": rec}

        if name == "list_reason_queue":
            store.setdefault("reason_classifications", [])
            status = args.get("status") or "needs_review"
            items = [r for r in store["reason_classifications"] if r.get("status") == status]
            limit = int(args.get("limit") or 50)
            return {"ok": True, "summary": f"{len(items)} in {status}", "items": items[:limit]}

        if name == "recommend_nba":
            seed_phase2(store)
            tid = args.get("task_id")
            limit = int(args.get("limit") or 15)
            created = []
            if tid:
                tasks = [t for t in store["tasks"] if t["id"] == tid]
            else:
                tasks = sorted(
                    [t for t in store["tasks"] if t.get("status") != "Closed"],
                    key=lambda t: -(t.get("sla_consumed_pct") or 0),
                )[:limit]
            for t in tasks:
                party = _find_party(store, t.get("party_id") or "") or {}
                if not party:
                    party = next(
                        (x for x in store["parties"] if x.get("party") == t.get("party")),
                        {},
                    )
                rec = recommend_nba(t, party, store)
                store["nba_recommendations"] = [
                    r for r in store["nba_recommendations"]
                    if not (r.get("task_id") == t["id"] and r.get("status") == "proposed")
                ]
                store["nba_recommendations"].insert(0, rec)
                created.append(rec)
            return {"ok": True, "summary": f"{len(created)} NBA recommendations", "items": created}

        if name == "list_nba":
            seed_phase2(store)
            status = args.get("status") or "proposed"
            items = [r for r in store["nba_recommendations"] if r.get("status") == status]
            return {"ok": True, "summary": f"{len(items)} NBA ({status})", "items": items[: int(args.get("limit") or 50)]}

        if name == "list_comm_templates":
            seed_phase2(store)
            return {"ok": True, "summary": f"{len(store['comm_templates'])} templates", "templates": store["comm_templates"]}

        if name == "list_comms":
            seed_phase2(store)
            status = args.get("status")
            items = store["communications"]
            if status:
                items = [c for c in items if c.get("status") == status]
            return {"ok": True, "summary": f"{len(items)} communications", "items": items[: int(args.get("limit") or 50)]}

        if name == "draft_comm":
            seed_phase2(store)
            key = args.get("template_key") or "reminder_soft"
            tid = args.get("task_id") or ""
            tpl = next((t for t in store["comm_templates"] if t.get("key") == key), None)
            t = _find_task(store, tid)
            if not tpl or not t:
                return {"ok": False, "error": "template_key and valid task_id required"}
            party = _find_party(store, t.get("party_id") or "") or {}
            rendered = render_template(tpl, build_comm_context(t, party, ctx.fmt_inr))
            rec = {
                "id": f"COM-{len(store['communications']) + 1:05d}",
                "template_key": tpl["key"],
                "template_id": tpl["id"],
                "task_id": tid,
                "party_id": party.get("id"),
                "party": t.get("party"),
                "entity": t.get("entity"),
                "channel": tpl.get("channel") or "in_app",
                "subject": rendered["subject"],
                "body": rendered["body"],
                "status": "draft",
                "created_at": _now(),
                "created_by": ctx.actor.get("email") or "agent",
            }
            store["communications"].insert(0, rec)
            return {"ok": True, "summary": f"Draft {tpl['key']} for {tid}", "communication": rec}

        if name == "list_promises":
            seed_phase2(store)
            status = args.get("status")
            items = store["promises"]
            if status:
                items = [p for p in items if p.get("status") == status]
            return {
                "ok": True,
                "summary": f"{len(items)} promises",
                "items": items[: int(args.get("limit") or 100)],
                "broken_count": broken_promise_count(store),
            }

        if name == "monitor_promises":
            seed_phase2(store)
            result = monitor_promises(store)
            return {"ok": True, "summary": f"Newly broken: {result['newly_broken']}", **result}

        if name == "promote_disputes":
            seed_phase3(store)
            created = promote_disputes_from_keywords(store, limit=int(args.get("limit") or 40))
            return {"ok": True, "summary": f"Promoted {len(created)} disputes", "items": created}

        if name == "list_disputes":
            seed_phase3(store)
            status = args.get("status")
            items = store.get("dispute_cases") or []
            if status:
                items = [d for d in items if d.get("status") == status]
            return {"ok": True, "summary": f"{len(items)} disputes", "items": items[: int(args.get("limit") or 50)]}

        if name == "list_waivers":
            seed_phase3(store)
            status = args.get("status")
            items = store.get("waiver_requests") or []
            if status:
                items = [w for w in items if w.get("status") == status]
            return {"ok": True, "summary": f"{len(items)} waivers", "items": items[: int(args.get("limit") or 50)]}

        if name == "promote_exits":
            seed_phase3(store)
            created = promote_exits_from_keywords(store, limit=int(args.get("limit") or 40))
            return {"ok": True, "summary": f"Promoted {len(created)} exits", "items": created}

        if name == "list_exits":
            seed_phase3(store)
            items = store.get("exit_cases") or []
            status = args.get("status")
            if status:
                items = [e for e in items if e.get("status") == status]
            incomplete = [e for e in items if e.get("status") == "open" and not exit_checklist_complete(e)]
            return {
                "ok": True,
                "summary": f"{len(items)} exits · {len(incomplete)} checklist incomplete",
                "items": items[: int(args.get("limit") or 50)],
                "incomplete": incomplete[:20],
            }

        if name == "promote_litigation":
            seed_phase3(store)
            created = promote_litigation_from_keywords(store, limit=int(args.get("limit") or 40))
            return {"ok": True, "summary": f"Promoted {len(created)} litigation cases", "items": created}

        if name == "list_litigation_cases":
            seed_phase3(store)
            items = store.get("litigation_cases") or []
            status = args.get("status")
            if status:
                items = [c for c in items if c.get("status") == status]
            return {"ok": True, "summary": f"{len(items)} litigation cases", "items": items[: int(args.get("limit") or 50)]}

        if name == "list_hearings_due":
            seed_phase3(store)
            days = int(args.get("days") or 7)
            items = hearings_within_days(store, days=days)
            return {"ok": True, "summary": f"{len(items)} hearings within {days}d", "items": items}

        if name == "list_sd_overcoverage":
            items = sd_overcoverage_list(store.get("parties") or [], limit=int(args.get("limit") or 50))
            return {"ok": True, "summary": f"{len(items)} SD > net_os", "items": items}

        if name == "list_sd_adjustments":
            seed_phase3(store)
            items = store.get("sd_adjustments") or []
            status = args.get("status")
            if status:
                items = [a for a in items if a.get("status") == status]
            return {"ok": True, "summary": f"{len(items)} SD adjustments", "items": items[: int(args.get("limit") or 50)]}

        if name == "recommend_provisions":
            seed_phase4(store)
            created = generate_recommendations(
                store,
                party_id=args.get("party_id"),
                limit=int(args.get("limit") or 40),
                min_gap=float(args.get("min_gap") or 1.0),
            )
            return {"ok": True, "summary": f"{len(created)} provision recommendations", "items": created}

        if name == "list_provisions":
            seed_phase4(store)
            status = args.get("status")
            items = store.get("provision_recommendations") or []
            if status:
                items = [r for r in items if r.get("status") == status]
            return {"ok": True, "summary": f"{len(items)} recommendations", "items": items[: int(args.get("limit") or 50)]}

        if name == "run_forecast":
            seed_phase4(store)
            forecast = run_forecast_rules(store, as_of=args.get("as_of"))
            return {"ok": True, "summary": f"Forecast {forecast['id']} base {forecast['components_total']}", "forecast": forecast}

        if name == "list_forecasts":
            seed_phase4(store)
            items = store.get("forecasts") or []
            return {"ok": True, "summary": f"{len(items)} forecasts", "items": items[: int(args.get("limit") or 10)]}

        if name == "list_invoice_extracts":
            seed_phase4(store)
            ensure_invoice_extract_store(store)
            items = list(store.get("invoice_extracts") or [])
            items = filter_by_entity(items, actor)
            status = args.get("status")
            if status:
                items = [e for e in items if e.get("status") == status]
            return {
                "ok": True,
                "summary": f"{len(items)} invoice extracts",
                "items": items[: int(args.get("limit") or 50)],
                "total": len(items),
            }

        if name == "get_invoice_extract":
            seed_phase4(store)
            ensure_invoice_extract_store(store)
            eid = args.get("extract_id") or args.get("id")
            rec = next((e for e in (store.get("invoice_extracts") or []) if e.get("id") == eid), None)
            if not rec:
                return {"ok": False, "summary": "Extract not found", "items": []}
            scoped = filter_by_entity([rec], actor)
            if not scoped:
                return {"ok": False, "summary": "Outside entity scope", "items": []}
            return {"ok": True, "summary": f"Extract {eid}", "items": scoped}

        # ---- Write / proposal-executing tools (HITL) ----
        if name == "propose_execute_nba":
            if args.get("_execute"):
                return _execute_nba(store, args, ctx)
            return {"ok": True, "summary": "NBA execution proposed", "proposal": True}

        if name == "execute_nba":
            return _execute_nba(store, args, ctx)

        if name == "propose_deliver_comm":
            if args.get("_execute"):
                return _deliver_comm(store, args, ctx)
            return {"ok": True, "summary": "Comm delivery proposed", "proposal": True}

        if name == "deliver_comm":
            return _deliver_comm(store, args, ctx)

        if name == "propose_create_task_from_recommendation":
            if args.get("_execute"):
                return _create_task_from_recommendation(store, args, ctx)
            return {"ok": True, "summary": "Follow-up task creation proposed", "proposal": True}

        if name == "create_task_from_recommendation":
            return _create_task_from_recommendation(store, args, ctx)

        if name == "propose_escalate":
            # Actual escalate when called from approval
            if args.get("_execute"):
                return _escalate_task(store, args, ctx)
            return {"ok": True, "summary": "Escalation proposed", "proposal": True}

        if name == "escalate_task":
            return _escalate_task(store, args, ctx)

        if name == "propose_request_evidence":
            if args.get("_execute"):
                return _request_evidence(store, args, ctx)
            return {"ok": True, "summary": "Evidence request proposed", "proposal": True}

        if name == "request_evidence":
            return _request_evidence(store, args, ctx)

        if name == "propose_assign":
            if args.get("_execute"):
                return _assign_task(store, args, ctx)
            return {"ok": True, "summary": "Assignment proposed", "proposal": True}

        if name == "assign_task":
            return _assign_task(store, args, ctx)

        if name == "propose_comment":
            if args.get("_execute"):
                return _add_comment(store, args, ctx)
            return {"ok": True, "summary": "Comment proposed", "proposal": True}

        if name == "add_comment":
            return _add_comment(store, args, ctx)

        if name == "propose_notify":
            if args.get("_execute"):
                return _notify(store, args, ctx)
            return {"ok": True, "summary": "Notification proposed", "proposal": True}

        if name == "notify":
            return _notify(store, args, ctx)

        if name == "propose_mark_evidence_reviewed":
            if args.get("_execute"):
                return _mark_evidence(store, args, ctx)
            return {"ok": True, "summary": "Evidence review decision proposed", "proposal": True}

        if name == "mark_evidence_reviewed":
            return _mark_evidence(store, args, ctx)

        return {"ok": False, "error": f"Unknown tool: {name}"}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def _escalate_task(store: Dict[str, Any], args: Dict[str, Any], ctx: ToolContext) -> Dict[str, Any]:
    t = _find_task(store, args.get("task_id") or "")
    if not t:
        return {"ok": False, "error": "Task not found"}
    level = args.get("target_level") or "L3"
    reason = args.get("reason") or "Agent-recommended escalation"
    t["escalation_level"] = level
    store["audit_trail"].append({
        "id": f"AT-{len(store['audit_trail'])+1:05d}",
        "event": "Task Escalated",
        "task_id": t["id"],
        "actor": ctx.actor.get("email") or "agent",
        "at": _now(),
        "details": f"Escalated to {level}: {reason}",
    })
    store["notifications"].append({
        "id": f"NOT-{len(store['notifications'])+1:05d}",
        "type": "Escalation",
        "task_id": t["id"],
        "severity": t.get("severity"),
        "title": f"Escalated {t.get('party', '')[:40]} → {level}",
        "recipients": ["Department Head", "CFO"],
        "created_at": _now(),
        "read": False,
    })
    return {"ok": True, "summary": f"{t['id']} escalated to {level}"}


def _request_evidence(store: Dict[str, Any], args: Dict[str, Any], ctx: ToolContext) -> Dict[str, Any]:
    t = _find_task(store, args.get("task_id") or "")
    if not t:
        return {"ok": False, "error": "Task not found"}
    note = args.get("note") or "Please upload required supporting evidence."
    store["notifications"].append({
        "id": f"NOT-{len(store['notifications'])+1:05d}",
        "type": "Evidence Request",
        "task_id": t["id"],
        "severity": t.get("severity") or "Medium",
        "title": f"Evidence requested — {t.get('party', '')[:40]}",
        "recipients": [t.get("current_owner") or "Delegate"],
        "created_at": _now(),
        "read": False,
        "body": note,
    })
    store["comments"].append({
        "id": f"CMT-{len(store['comments'])+1:05d}",
        "task_id": t["id"],
        "author": ctx.actor.get("name") or "Agent",
        "body": f"[Evidence request] {note}",
        "at": _now(),
    })
    t["comments_count"] = (t.get("comments_count") or 0) + 1
    store["audit_trail"].append({
        "id": f"AT-{len(store['audit_trail'])+1:05d}",
        "event": "Evidence Requested",
        "task_id": t["id"],
        "actor": ctx.actor.get("email") or "agent",
        "at": _now(),
        "details": note,
    })
    return {"ok": True, "summary": f"Evidence requested on {t['id']}"}


def _assign_task(store: Dict[str, Any], args: Dict[str, Any], ctx: ToolContext) -> Dict[str, Any]:
    t = _find_task(store, args.get("task_id") or "")
    if not t:
        return {"ok": False, "error": "Task not found"}
    owner = args.get("owner") or t.get("delegate") or t.get("current_owner")
    t["current_owner"] = owner
    store["audit_trail"].append({
        "id": f"AT-{len(store['audit_trail'])+1:05d}",
        "event": "Task Assigned",
        "task_id": t["id"],
        "actor": ctx.actor.get("email") or "agent",
        "at": _now(),
        "details": f"Assigned to {owner}",
    })
    return {"ok": True, "summary": f"{t['id']} assigned to {owner}"}


def _add_comment(store: Dict[str, Any], args: Dict[str, Any], ctx: ToolContext) -> Dict[str, Any]:
    tid = args.get("task_id") or ""
    body = args.get("body") or ""
    if not tid or not body:
        return {"ok": False, "error": "task_id and body required"}
    store["comments"].append({
        "id": f"CMT-{len(store['comments'])+1:05d}",
        "task_id": tid,
        "author": ctx.actor.get("name") or "Agent",
        "body": body,
        "at": _now(),
    })
    t = _find_task(store, tid)
    if t:
        t["comments_count"] = (t.get("comments_count") or 0) + 1
    return {"ok": True, "summary": f"Comment added to {tid}"}


def _notify(store: Dict[str, Any], args: Dict[str, Any], ctx: ToolContext) -> Dict[str, Any]:
    title = args.get("title") or "Agent notification"
    store["notifications"].append({
        "id": f"NOT-{len(store['notifications'])+1:05d}",
        "type": args.get("type") or "Agent",
        "task_id": args.get("task_id"),
        "severity": args.get("severity") or "Medium",
        "title": title,
        "recipients": args.get("recipients") or ["Team Lead"],
        "created_at": _now(),
        "read": False,
    })
    return {"ok": True, "summary": f"Notified: {title}"}


def _mark_evidence(store: Dict[str, Any], args: Dict[str, Any], ctx: ToolContext) -> Dict[str, Any]:
    tid = args.get("task_id") or ""
    t = _find_task(store, tid)
    if not t:
        return {"ok": False, "error": "Task not found"}
    decision = args.get("decision") or "reviewed"
    score = args.get("score")
    if score is not None:
        t["evidence_sufficiency_score"] = score
    note = args.get("note") or f"Evidence pack marked {decision} by agent workflow"
    store["comments"].append({
        "id": f"CMT-{len(store['comments'])+1:05d}",
        "task_id": tid,
        "author": ctx.actor.get("name") or "Agent",
        "body": f"[Evidence {decision}] {note}",
        "at": _now(),
    })
    store["audit_trail"].append({
        "id": f"AT-{len(store['audit_trail'])+1:05d}",
        "event": "Evidence Pack Reviewed",
        "task_id": tid,
        "actor": ctx.actor.get("email") or "agent",
        "at": _now(),
        "details": f"{decision}: {note}",
    })
    return {"ok": True, "summary": f"Evidence on {tid} marked {decision}"}


def _execute_nba(store: Dict[str, Any], args: Dict[str, Any], ctx: ToolContext) -> Dict[str, Any]:
    seed_phase2(store)
    nid = args.get("nba_id") or args.get("id") or ""
    rec = next((r for r in store["nba_recommendations"] if r["id"] == nid), None)
    if not rec:
        return {"ok": False, "error": "NBA not found"}
    if rec.get("status") == "executed":
        return {"ok": True, "summary": "Already executed", "recommendation": rec}
    tid = rec.get("task_id")
    t = _find_task(store, tid or "")
    if not t:
        return {"ok": False, "error": "Task not found"}
    action = rec.get("action_type")
    body = (
        f"[NBA] {action} · owner {rec.get('owner_role')} · due {rec.get('due_date')}. "
        f"{rec.get('rationale')}"
    )
    _add_comment(store, {"task_id": tid, "body": body}, ctx)
    if action == "escalate" and rec.get("escalation_level"):
        _escalate_task(store, {
            "task_id": tid,
            "target_level": rec["escalation_level"],
            "reason": f"NBA {nid}: {rec.get('rationale')}",
        }, ctx)
    elif action == "request_evidence":
        _request_evidence(store, {"task_id": tid, "note": body}, ctx)
    elif rec.get("template_key"):
        tpl = next((x for x in store["comm_templates"] if x.get("key") == rec.get("template_key")), None)
        if tpl:
            party = _find_party(store, rec.get("party_id") or "") or {}
            rendered = render_template(tpl, build_comm_context(t, party, ctx.fmt_inr))
            store["communications"].insert(0, {
                "id": f"COM-{len(store['communications']) + 1:05d}",
                "template_key": tpl["key"],
                "task_id": tid,
                "party": t.get("party"),
                "subject": rendered["subject"],
                "body": rendered["body"],
                "status": "draft",
                "channel": rec.get("channel") or "in_app",
                "created_at": _now(),
                "nba_id": nid,
            })
    rec["status"] = "executed"
    rec["executed_at"] = _now()
    rec["executed_by"] = ctx.actor.get("email") or "agent"
    return {"ok": True, "summary": f"NBA {nid} executed ({action})", "recommendation": rec}


def _deliver_comm(store: Dict[str, Any], args: Dict[str, Any], ctx: ToolContext) -> Dict[str, Any]:
    seed_phase2(store)
    cid = args.get("comm_id") or args.get("id") or ""
    rec = next((c for c in store["communications"] if c["id"] == cid), None)
    if not rec:
        return {"ok": False, "error": "Communication not found"}
    tid = rec.get("task_id")
    body = f"[Dunning · {rec.get('template_key')}]\n{rec.get('subject')}\n\n{rec.get('body')}"
    _add_comment(store, {"task_id": tid, "body": body}, ctx)
    _notify(store, {
        "title": rec.get("subject") or "Collections communication",
        "type": "Dunning",
        "task_id": tid,
        "recipients": ["Collections", "Team Lead"],
    }, ctx)
    rec["status"] = "delivered"
    rec["delivered_at"] = _now()
    rec["delivered_by"] = ctx.actor.get("email") or "agent"
    return {"ok": True, "summary": f"Delivered {cid} to task {tid}", "communication": rec}


def _create_task_from_recommendation(store: Dict[str, Any], args: Dict[str, Any], ctx: ToolContext) -> Dict[str, Any]:
    """HITL: spawn a follow-up open task from an NBA recommendation."""
    seed_phase2(store)
    nid = args.get("nba_id") or ""
    rec = next((r for r in store.get("nba_recommendations") or [] if r["id"] == nid), None)
    src = _find_task(store, args.get("task_id") or (rec or {}).get("task_id") or "")
    if not src and not rec:
        return {"ok": False, "error": "NBA or source task required"}
    party_name = (rec or {}).get("party") or (src or {}).get("party") or "Party"
    action = (rec or {}).get("action_type") or args.get("action_type") or "follow_up"
    new_id = f"TSK-{len(store.get('tasks') or []) + 1:05d}"
    task = {
        "id": new_id,
        "title": args.get("title") or f"NBA follow-up: {action} — {party_name}",
        "description": args.get("description") or (rec or {}).get("rationale") or "Created from NBA recommendation",
        "party": party_name,
        "party_id": (rec or {}).get("party_id") or (src or {}).get("party_id"),
        "entity": (src or {}).get("entity") or (rec or {}).get("entity"),
        "status": "Open",
        "priority": (src or {}).get("priority") or "High",
        "severity": (src or {}).get("severity") or "High",
        "risk_level": (src or {}).get("risk_level") or "High",
        "department": (rec or {}).get("owner_role") or (src or {}).get("department") or "Collections",
        "escalation_level": (rec or {}).get("escalation_level") or "L0",
        "sla_consumed_pct": 0,
        "sla_due": (rec or {}).get("due_date") or _now()[:10],
        "exception_id": (src or {}).get("exception_id"),
        "tcode": (src or {}).get("tcode"),
        "financial": (src or {}).get("financial") or {},
        "evidence_required": (src or {}).get("evidence_required") or ["Email trail", "Payment commitment"],
        "evidence_uploaded": [],
        "evidence_sufficiency_score": 0,
        "current_owner": (src or {}).get("current_owner"),
        "department_head": (src or {}).get("department_head"),
        "team_lead": (src or {}).get("team_lead"),
        "delegate": (src or {}).get("delegate"),
        "comments_count": 0,
        "created_from_nba": nid or None,
        "created_at": _now(),
    }
    store["tasks"].insert(0, task)
    store["audit_trail"].append({
        "id": f"AT-{len(store['audit_trail'])+1:05d}",
        "event": "Task Created from NBA",
        "task_id": new_id,
        "actor": ctx.actor.get("email") or "agent",
        "at": _now(),
        "details": f"From {nid or 'manual'}: {action}",
    })
    return {"ok": True, "summary": f"Created {new_id}", "task": task, "href": f"/tasks/{new_id}"}
