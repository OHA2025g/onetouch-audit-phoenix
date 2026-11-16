"""
One Touch Audit — Receivables Assurance & Action Command Center
FastAPI Backend (single-file for simplicity; uses in-memory MongoDB-backed store with seeded enterprise data).
"""
from fastapi import FastAPI, APIRouter, HTTPException, Depends, Header, UploadFile, File, Form
from fastapi.responses import RedirectResponse, Response
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os, json, logging, uuid, hashlib, hmac, base64, math, asyncio, time
from pathlib import Path
from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional, Literal
from datetime import datetime, timezone, timedelta
import httpx

from excel_ingestion import (
    INGESTION_SESSIONS,
    create_session,
    save_upload,
    get_mapping_report,
    validate_session,
    parties_for_commit,
    get_schema,
    FILE_TYPES,
    is_considered,
    considered_parties,
)
from ia_scope_services import (
    create_session as ia_create_session,
    save_upload as ia_save_upload,
    get_mapping_report as ia_get_mapping_report,
    patch_mapping as ia_patch_mapping,
    get_preview as ia_get_preview,
    patch_preview as ia_patch_preview,
    get_schema as ia_get_schema,
    get_session as ia_get_session,
    commit_session_to_mongo as ia_commit_session,
    load_live_pack as ia_load_live,
    list_versions as ia_list_versions,
    get_pack_by_id as ia_get_pack,
    save_live_pack as ia_save_live,
    build_export_xlsx as ia_build_export,
    ensure_data_requirement_questions as ia_ensure_dr_questions,
    get_data_requirements as ia_get_data_requirements,
    save_data_requirements as ia_save_data_requirements,
    add_data_requirement_attachment as ia_add_dr_attachment,
    find_data_requirement_attachment as ia_find_dr_attachment,
    delete_data_requirement_attachment as ia_delete_dr_attachment,
    send_data_requirement_reminders as ia_send_dr_reminders,
    list_data_requirement_reminders as ia_list_dr_reminders,
    send_scheduled_data_requirement_reminders as ia_send_scheduled_dr_reminders,
    collect_pending_data_requirements as ia_collect_pending_dr,
    build_data_submission_dashboard as ia_build_submission_dashboard,
)
from audit_observation_services import (
    list_reports as aor_list_reports,
    get_report as aor_get_report,
    upload_report as aor_upload_report,
    update_observation as aor_update_observation,
    update_report_meta as aor_update_report_meta,
    update_report_section as aor_update_section,
    get_source_file as aor_get_source_file,
    build_structured_export as aor_build_export,
    ensure_cmdcl_sample_report as aor_ensure_cmdcl_sample,
    reparse_report_from_source as aor_reparse_report,
    delete_report as aor_delete_report,
    list_manual_observations as aor_list_manual_observations,
    create_manual_observation as aor_create_manual_observation,
    delete_observation as aor_delete_observation,
    finalize_observation_to_report as aor_finalize_observation,
    get_observation_for_export as aor_get_observation_for_export,
    export_observation_pdf as aor_export_observation_pdf,
    export_observation_docx as aor_export_observation_docx,
    export_observation_png as aor_export_observation_png,
    get_manual_background as aor_get_manual_background,
    save_manual_background as aor_save_manual_background,
    apply_background_to_report as aor_apply_background_to_report,
    get_manual_risk_rating as aor_get_manual_risk_rating,
    save_manual_risk_rating as aor_save_manual_risk_rating,
    apply_risk_rating_to_report as aor_apply_risk_rating_to_report,
    get_manual_distribution as aor_get_manual_distribution,
    save_manual_distribution as aor_save_manual_distribution,
    apply_distribution_to_report as aor_apply_distribution_to_report,
    get_manual_sampling as aor_get_manual_sampling,
    save_manual_sampling as aor_save_manual_sampling,
    apply_sampling_to_report as aor_apply_sampling_to_report,
    get_manual_key_metrics as aor_get_manual_key_metrics,
    save_manual_key_metrics as aor_save_manual_key_metrics,
    apply_key_metrics_to_report as aor_apply_key_metrics_to_report,
    recompute_key_metrics_score as aor_recompute_key_metrics_score,
    get_manual_overall_analysis as aor_get_manual_overall_analysis,
    save_manual_overall_analysis as aor_save_manual_overall_analysis,
    apply_overall_analysis_to_report as aor_apply_overall_analysis_to_report,
    get_manual_area_wise_summary as aor_get_manual_area_wise_summary,
    save_manual_area_wise_summary as aor_save_manual_area_wise_summary,
    apply_area_wise_summary_to_report as aor_apply_area_wise_summary_to_report,
    get_manual_process_improvement as aor_get_manual_process_improvement,
    save_manual_process_improvement as aor_save_manual_process_improvement,
    apply_process_improvement_to_report as aor_apply_process_improvement_to_report,
    get_manual_outstanding_customer as aor_get_manual_outstanding_customer,
    save_manual_outstanding_customer as aor_save_manual_outstanding_customer,
    apply_outstanding_customer_to_report as aor_apply_outstanding_customer_to_report,
    get_manual_vendor_advances as aor_get_manual_vendor_advances,
    save_manual_vendor_advances as aor_save_manual_vendor_advances,
    apply_vendor_advances_to_report as aor_apply_vendor_advances_to_report,
    get_manual_action_taken_summary as aor_get_manual_action_taken_summary,
    save_manual_action_taken_summary as aor_save_manual_action_taken_summary,
    apply_action_taken_summary_to_report as aor_apply_action_taken_summary_to_report,
    get_manual_report_preview as aor_get_manual_report_preview,
    FIELD_LABELS as AOR_FIELD_LABELS,
    REQUIRED_FIELDS as AOR_REQUIRED_FIELDS,
    SAMPLE_CMDCL_FILENAME,
    default_toc as aor_default_toc,
)
from prior_audit_services import (
    list_prior_reports as prior_list,
    get_prior_report as prior_get,
    upload_prior_report as prior_upload,
    update_prior_report as prior_update,
    delete_prior_report as prior_delete,
    build_prior_insights as prior_insights,
)
from risk_rating_calc_services import build_risk_rating_board as risk_rating_board
from observation_closure_services import (
    send_scheduled_observation_closure_reminders as obs_send_scheduled_closure_reminders,
    list_observation_closure_reminders as obs_list_closure_reminders,
    build_closure_tracker_summary as obs_build_closure_tracker,
)
from atr_services import (
    list_packs as atr_list_packs,
    get_pack as atr_get_pack,
    import_atr_bytes as atr_import_bytes,
    ensure_sample_atr_pack as atr_ensure_sample,
    update_atr_item as atr_update_item,
    roll_forward_pack as atr_roll_forward,
    build_atr_dashboard as atr_build_dashboard,
    compute_pack_score as atr_compute_pack_score,
    send_scheduled_atr_reminders as atr_send_scheduled_reminders,
    list_atr_reminders as atr_list_reminders,
    SAMPLE_ATR_FILENAME,
)
from unique_observation_services import (
    list_packs as uo_list_packs,
    get_pack as uo_get_pack,
    import_unique_bytes as uo_import_bytes,
    ensure_sample_unique_pack as uo_ensure_sample,
    update_unique_item as uo_update_item,
    validate_pack_items as uo_validate_items,
    promote_from_aor as uo_promote_from_aor,
    build_unique_dashboard as uo_build_dashboard,
    drill_unique_items as uo_drill,
    build_unique_template_xlsx as uo_build_template,
    list_theme_catalog as uo_theme_catalog,
    SAMPLE_UNIQUE_FILENAME,
)
from analytical_dataset_services import (
    list_dataset_packs as ads_list_packs,
    get_dataset_pack as ads_get_pack,
    import_dataset_bytes as ads_import_bytes,
    ensure_sample_open_exposure as ads_ensure_sample,
    build_dataset_dashboard as ads_build_dashboard,
    variance_open_exposure as ads_variance,
    list_dataset_schemas as ads_list_schemas,
    build_dataset_template_xlsx as ads_build_template,
    DATASET_TYPES,
)
from presentation_services import (
    list_slide_catalog as pres_list_catalog,
    compose_presentation as pres_compose,
    get_presentation_run as pres_get_run,
    build_presentation_pdf_bytes as pres_build_pdf,
    build_presentation_pptx_bytes as pres_build_pptx,
)
from entity_unit_config import (
    load_entity_unit_config as euc_load,
    save_entity_unit_config as euc_save,
)
from kpi_drilldown import VALID_KPI_KEYS, build_kpi_drilldown
from heatmap_drilldown import build_heatmap_drilldown
from agents import (
    approve_actions,
    execute_agent_run,
    get_run,
    list_runs,
    pending_approvals,
    reject_actions,
)
from agents.catalog import AGENT_CATALOG, WORKFLOW_SECTIONS
from dq_service import (
    apply_audit_to_store,
    list_exceptions as list_dq_exceptions,
    resolve_exception,
    ensure_dq_store,
    audit_parties,
)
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
    get_feature_flags,
    feature_enabled,
    can_write_phase2,
    broken_promise_trend,
    extract_ptp_from_comments,
    run_golden_nba_checks,
    phase2_snapshot,
    apply_phase2_snapshot,
)
from phase3_services import (
    seed_phase3,
    phase3_snapshot,
    apply_phase3_snapshot,
    get_phase3_flags,
    promote_disputes_from_keywords,
    promote_exits_from_keywords,
    promote_litigation_from_keywords,
)
from phase3_routes import build_phase3_router
from phase4_services import (
    seed_phase4,
    phase4_snapshot,
    apply_phase4_snapshot,
    get_phase4_flags,
)
from phase4_routes import build_phase4_router
from core_persistence import (
    apply_core_snapshot,
    ensure_core_indexes,
    force_reseed,
    load_core_state,
    load_parties_collection,
    persist_core_and_parties,
    parties_for_mongo,
    replace_core_state,
)
from control_engine import execute_library, get_control_definition, list_executable_definitions
from period_snapshots import (
    AVAILABLE_PERIODS,
    LIVE_PERIOD,
    build_snapshot_doc,
    ensure_seed_period_snapshots,
    list_period_status,
    load_period_snapshots,
    replace_period_snapshot,
    resolve_period_population,
)
from money import add_money, as_float, money, sum_money
from invoice_extract_services import link_extract_to_evidence
from abac_services import (
    enrich_user as abac_enrich_user,
    filter_by_entity,
    assert_entity_access,
    get_abac_flags,
    allowed_entities,
)
from email_services import send_email, email_config_status, smtp_configured
from auth_security import make_token, parse_token, verify_password, demo_mode_enabled
from auth_gate import RequireApiAuthMiddleware
from oidc_services import (
    build_authorization_redirect,
    email_from_token_response,
    exchange_code,
    post_login_url,
    public_config as oidc_public_config,
    require_oidc_config,
    resolve_local_user,
    verify_state,
)
from authz import capabilities_for, can_write, deny_write_detail
from evidence_vault import (
    HashMismatchError,
    append_custody,
    ensure_bucket,
    get_and_verify,
    new_custody_event,
    put_object,
    vault_status,
)
from ingestion_lifecycle import (
    find_duplicate_hashes,
    persist_commit_mongo,
    replay_ingestion_run,
    restore_operational_store,
    reverse_ingestion_run,
    session_file_hashes,
    snapshot_operational_store,
)
from store_authority import maybe_refresh_before_read, store_authority_mode
from optimistic_lock import bump_version, check_expected_version, ensure_version
from idempotency import get_idempotent_response, put_idempotent_response, scoped_idempotency_key
from workflow_outbox import (
    JOB_PTP_MONITOR,
    JOB_SLA_MONITOR,
    JOB_IA_DR_REMINDER,
    JOB_OBS_CLOSURE_REMINDER,
    JOB_ATR_REMINDER,
    drain_outbox,
    enqueue_and_process,
    enqueue_job,
    ensure_outbox_indexes,
    list_jobs,
    outbox_stats,
    poll_interval_seconds,
    ptp_schedule_seconds,
    schedule_dedupe_key,
    sla_schedule_seconds,
    ia_dr_reminder_schedule_seconds,
    obs_closure_reminder_schedule_seconds,
    atr_reminder_schedule_seconds,
)
from workflow_handlers import default_handlers
from observability import current_trace_context, observability_status, setup_observability
from ai_governance import (
    complete_chat,
    deterministic_risk_summary,
    get_prompt,
    heuristic_evidence_score,
    list_prompts,
    make_provenance,
)
from export_services import build_cfo_pdf, build_cfo_xlsx, export_filename
from search_services import search_store
ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# ---------------- DB & App ----------------
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

app = FastAPI(title="One Touch Audit — Receivables Assurance")
api = APIRouter(prefix="/api")

# In-memory cache hydrated from Mongo on startup (Mongo is authoritative SoT for ops state)
STORE: Dict[str, Any] = {
    "users": {},
    "parties": [],
    "exceptions": [],
    "tasks": [],
    "controls": [],
    "control_runs": [],
    "evidence": [],
    "comments": [],
    "audit_trail": [],
    "notifications": [],
    "sla_rules": {},
    "escalation_matrix": [],
    "agent_runs": [],
    "dq_exceptions": [],
    "dq_gate": {},
    "collection_queues": [],
    "reason_classifications": [],
    "promises": [],
    "comm_templates": [],
    "communications": [],
    "nba_recommendations": [],
    "dispute_cases": [],
    "waiver_requests": [],
    "exit_cases": [],
    "litigation_cases": [],
    "sd_adjustments": [],
    "provision_recommendations": [],
    "forecasts": [],
    "period_snapshots": {},  # period -> snapshot doc (Loop 7)
}

# ---------------- Auth ----------------
def _cors_origins() -> List[str]:
    raw = os.environ.get(
        "CORS_ORIGINS",
        "https://localhost:5180,https://127.0.0.1:5180,http://localhost:5180,http://127.0.0.1:5180",
    ).strip()
    origins = [o.strip() for o in raw.split(",") if o.strip()]
    return origins or ["http://localhost:5180"]


def _issue_auth_token(u: dict) -> dict:
    payload = {
        "id": u["id"],
        "email": u["email"],
        "role": u["role"],
        "name": u["name"],
        "department": u.get("department"),
        "entities": list(u.get("entities") or []),
    }
    token = make_token(payload)
    return {"token": token, "user": {k: v for k, v in u.items() if k != "password"}}


def current_user(authorization: Optional[str] = Header(None)) -> dict:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Missing auth")
    data = parse_token(authorization[7:])
    if not data:
        raise HTTPException(401, "Invalid token")
    return abac_enrich_user(data, STORE)


def require_phase2_write(user: dict) -> None:
    if not can_write_phase2(user):
        if not can_write(user):
            raise HTTPException(403, deny_write_detail(user.get("role") or ""))
        raise HTTPException(403, "Role cannot mutate collections / PTP / dunning (SoD)")


def require_write(user: dict) -> None:
    """Platform-wide write gate (External Auditor / AC read-only)."""
    if not can_write(user):
        raise HTTPException(403, deny_write_detail(user.get("role") or ""))


def require_feature(flag: str) -> None:
    if not feature_enabled(flag):
        raise HTTPException(503, f"Feature disabled: {flag}")


_persist_lock = asyncio.Lock()
_outbox_worker_started = False
_main_loop: Optional[asyncio.AbstractEventLoop] = None
_OUTBOX_HANDLERS = default_handlers()


async def persist_phase2_to_mongo() -> None:
    async with _persist_lock:
        snap = phase2_snapshot(STORE)
        await db.phase2_state.replace_one({"_id": "phase2_singleton"}, snap, upsert=True)
        snap3 = phase3_snapshot(STORE)
        await db.phase3_state.replace_one({"_id": "phase3_singleton"}, snap3, upsert=True)
        snap4 = phase4_snapshot(STORE)
        await db.phase4_state.replace_one({"_id": "phase4_singleton"}, snap4, upsert=True)
        # Gate 1: core operational domains (tasks, exceptions, audit, …)
        await persist_core_and_parties(db, STORE, include_parties=False)


def schedule_persist_phase2() -> None:
    """Safe from sync threadpool routes — schedules onto the app event loop.
    Persists phase2/3/4 + core_state (not full parties rewrite).
    """
    try:
        loop = _main_loop
        if loop is None or not loop.is_running():
            try:
                loop = asyncio.get_running_loop()
            except RuntimeError:
                return
        asyncio.run_coroutine_threadsafe(persist_phase2_to_mongo(), loop)
    except Exception:
        logging.exception("schedule_persist_phase2 failed")


async def persist_all_including_parties() -> None:
    async with _persist_lock:
        snap = phase2_snapshot(STORE)
        await db.phase2_state.replace_one({"_id": "phase2_singleton"}, snap, upsert=True)
        snap3 = phase3_snapshot(STORE)
        await db.phase3_state.replace_one({"_id": "phase3_singleton"}, snap3, upsert=True)
        snap4 = phase4_snapshot(STORE)
        await db.phase4_state.replace_one({"_id": "phase4_singleton"}, snap4, upsert=True)
        await persist_core_and_parties(db, STORE, include_parties=True)


async def load_core_from_mongo() -> None:
    """Hydrate parties + core_state from Mongo when present (Gate 1 SoT)."""
    await ensure_core_indexes(db)
    party_count = await db.parties.count_documents({})
    core_doc = await load_core_state(db)

    if force_reseed():
        logging.warning("OTA_FORCE_RESEED=1 — keeping process seed and rewriting Mongo")
        await persist_core_and_parties(db, STORE, include_parties=True)
        return

    if party_count > 0:
        parties = await load_parties_collection(db)
        STORE["parties"] = parties
        if core_doc:
            apply_core_snapshot(STORE, core_doc)
            ensure_dq_store(STORE)
            logging.info(
                "Loaded SoT from Mongo: parties=%s tasks=%s exceptions=%s",
                len(parties),
                len(STORE.get("tasks") or []),
                len(STORE.get("exceptions") or []),
            )
        else:
            rebuild_derived_state(parties)
            ensure_dq_store(STORE)
            apply_audit_to_store(STORE, source="mongo_bootstrap")
            await persist_core_and_parties(db, STORE, include_parties=False)
            logging.info("Loaded parties from Mongo; rebuilt derived state and saved core_state")
    else:
        # Bootstrap empty DB from seed already loaded via load_seed()
        await persist_core_and_parties(db, STORE, include_parties=True)
        logging.info(
            "Bootstrapped Mongo SoT from seed: parties=%s tasks=%s",
            len(STORE.get("parties") or []),
            len(STORE.get("tasks") or []),
        )


async def load_phase2_from_mongo() -> None:
    doc = await db.phase2_state.find_one({"_id": "phase2_singleton"})
    if doc:
        doc.pop("_id", None)
        apply_phase2_snapshot(STORE, doc)
        logging.info(
            "Loaded Phase2 from Mongo: promises=%s comms=%s nba=%s",
            len(STORE.get("promises") or []),
            len(STORE.get("communications") or []),
            len(STORE.get("nba_recommendations") or []),
        )
    else:
        seed_phase2(STORE)
    doc3 = await db.phase3_state.find_one({"_id": "phase3_singleton"})
    if doc3:
        doc3.pop("_id", None)
        apply_phase3_snapshot(STORE, doc3)
        logging.info(
            "Loaded Phase3 from Mongo: disputes=%s exits=%s lit=%s",
            len(STORE.get("dispute_cases") or []),
            len(STORE.get("exit_cases") or []),
            len(STORE.get("litigation_cases") or []),
        )
    else:
        seed_phase3(STORE)
    doc4 = await db.phase4_state.find_one({"_id": "phase4_singleton"})
    if doc4:
        doc4.pop("_id", None)
        apply_phase4_snapshot(STORE, doc4)
        logging.info(
            "Loaded Phase4 from Mongo: provisions=%s forecasts=%s",
            len(STORE.get("provision_recommendations") or []),
            len(STORE.get("forecasts") or []),
        )
    else:
        seed_phase4(STORE)


async def outbox_worker_loop() -> None:
    """Poll Mongo outbox; enqueue scheduled SLA/PTP/IA-DR/obs-closure/ATR ticks; drain pending jobs."""
    poll = poll_interval_seconds()
    sla_every = sla_schedule_seconds()
    ptp_every = ptp_schedule_seconds()
    ia_dr_every = ia_dr_reminder_schedule_seconds()
    obs_closure_every = obs_closure_reminder_schedule_seconds()
    atr_every = atr_reminder_schedule_seconds()
    logging.info(
        "Outbox worker started (poll=%ss sla=%ss ptp=%ss ia_dr=%ss obs_closure=%ss atr=%ss)",
        poll,
        sla_every,
        ptp_every,
        ia_dr_every,
        obs_closure_every,
        atr_every,
    )
    try:
        await ensure_outbox_indexes(db)
    except Exception:
        logging.exception("Outbox index ensure failed")
    while True:
        await asyncio.sleep(poll)
        try:
            # Scheduled enqueue (dedupe_key buckets prevent double schedule fire)
            await enqueue_job(
                db,
                job_type=JOB_SLA_MONITOR,
                dedupe_key=schedule_dedupe_key(JOB_SLA_MONITOR, sla_every),
                payload={"actor": "scheduler", "source": "schedule"},
            )
            if feature_enabled("domain.ptp"):
                await enqueue_job(
                    db,
                    job_type=JOB_PTP_MONITOR,
                    dedupe_key=schedule_dedupe_key(JOB_PTP_MONITOR, ptp_every),
                    payload={"actor": "scheduler", "source": "schedule"},
                )
            # Automated IA data-requirement reminders (async path — not sync outbox handler)
            enq = await enqueue_job(
                db,
                job_type=JOB_IA_DR_REMINDER,
                dedupe_key=schedule_dedupe_key(JOB_IA_DR_REMINDER, ia_dr_every),
                payload={"actor": "scheduler", "source": "schedule"},
            )
            if enq.get("created"):
                try:
                    result = await ia_send_scheduled_dr_reminders(db, STORE, DEMO_USERS)
                    await db.workflow_outbox.update_one(
                        {"job_id": enq["job"]["job_id"]},
                        {"$set": {
                            "status": "completed",
                            "result": result or {"status": "noop"},
                            "updated_at": datetime.now(timezone.utc),
                        }},
                    )
                except Exception:
                    logging.exception("Scheduled IA DR reminder failed")
                    await db.workflow_outbox.update_one(
                        {"job_id": enq["job"]["job_id"]},
                        {"$set": {
                            "status": "failed",
                            "last_error": "ia_dr_reminder_failed",
                            "updated_at": datetime.now(timezone.utc),
                        }},
                    )
            # Automated observation closure reminders (pending MR + action plan due)
            enq_obs = await enqueue_job(
                db,
                job_type=JOB_OBS_CLOSURE_REMINDER,
                dedupe_key=schedule_dedupe_key(JOB_OBS_CLOSURE_REMINDER, obs_closure_every),
                payload={"actor": "scheduler", "source": "schedule"},
            )
            if enq_obs.get("created"):
                try:
                    result = await obs_send_scheduled_closure_reminders(
                        db, STORE, source="schedule", actor={"email": "scheduler"},
                    )
                    await db.workflow_outbox.update_one(
                        {"job_id": enq_obs["job"]["job_id"]},
                        {"$set": {
                            "status": "completed",
                            "result": result or {"status": "noop"},
                            "updated_at": datetime.now(timezone.utc),
                        }},
                    )
                    if result and result.get("sent_count"):
                        schedule_persist_phase2()
                except Exception:
                    logging.exception("Scheduled observation closure reminder failed")
                    await db.workflow_outbox.update_one(
                        {"job_id": enq_obs["job"]["job_id"]},
                        {"$set": {
                            "status": "failed",
                            "last_error": "obs_closure_reminder_failed",
                            "updated_at": datetime.now(timezone.utc),
                        }},
                    )
            # Automated ATR overdue / near-due reminders
            enq_atr = await enqueue_job(
                db,
                job_type=JOB_ATR_REMINDER,
                dedupe_key=schedule_dedupe_key(JOB_ATR_REMINDER, atr_every),
                payload={"actor": "scheduler", "source": "schedule"},
            )
            if enq_atr.get("created"):
                try:
                    result = await atr_send_scheduled_reminders(
                        db, STORE, source="schedule", actor={"email": "scheduler"},
                    )
                    await db.workflow_outbox.update_one(
                        {"job_id": enq_atr["job"]["job_id"]},
                        {"$set": {
                            "status": "completed",
                            "result": result or {"status": "noop"},
                            "updated_at": datetime.now(timezone.utc),
                        }},
                    )
                    if result and result.get("sent_count"):
                        schedule_persist_phase2()
                except Exception:
                    logging.exception("Scheduled ATR reminder failed")
                    await db.workflow_outbox.update_one(
                        {"job_id": enq_atr["job"]["job_id"]},
                        {"$set": {
                            "status": "failed",
                            "last_error": "atr_reminder_failed",
                            "updated_at": datetime.now(timezone.utc),
                        }},
                    )
            await drain_outbox(
                db,
                handlers=_OUTBOX_HANDLERS,
                store=STORE,
                max_jobs=20,
                persist=persist_phase2_to_mongo,
            )
        except Exception:
            logging.exception("Outbox worker tick failed")


async def _run_outbox_job(
    job_type: str,
    *,
    actor: str,
    dedupe_key: Optional[str] = None,
    payload: Optional[Dict[str, Any]] = None,
    inject_fail_after_handler: bool = False,
) -> Dict[str, Any]:
    body = dict(payload or {})
    body.setdefault("actor", actor)
    key = dedupe_key or f"{job_type}:manual:{uuid.uuid4().hex}"
    return await enqueue_and_process(
        db,
        job_type=job_type,
        dedupe_key=key,
        handlers=_OUTBOX_HANDLERS,
        store=STORE,
        payload=body,
        persist=persist_phase2_to_mongo,
        inject_fail_after_handler=inject_fail_after_handler,
    )


# ---------------- Seed Data ----------------
ENTITIES_META = [
    {"code": "PP", "name": "Phoenix Palladium", "city": "Mumbai", "region": "West"},
    {"code": "PMM", "name": "PMC Mumbai", "city": "Mumbai", "region": "West"},
    {"code": "PMP", "name": "PMC Pune", "city": "Pune", "region": "West"},
    {"code": "PMB", "name": "PMC Bangalore", "city": "Bengaluru", "region": "South"},
    {"code": "PMC", "name": "PMC Chennai", "city": "Chennai", "region": "South"},
    {"code": "PCH", "name": "Palladium Chennai", "city": "Chennai", "region": "South"},
    {"code": "PPA", "name": "Phoenix Palassio", "city": "Lucknow", "region": "North"},
    {"code": "PUL", "name": "PUL", "city": "Mumbai", "region": "West"},
    {"code": "PUB", "name": "PUB", "city": "Mumbai", "region": "West"},
    {"code": "PAH", "name": "Palladium Ahmedabad", "city": "Ahmedabad", "region": "West"},
    {"code": "PCI", "name": "Phoenix Citadel", "city": "Indore", "region": "Central"},
    {"code": "MOA", "name": "Mall of Asia", "city": "Bengaluru", "region": "South"},
    {"code": "MOM", "name": "Mall of Millennium", "city": "Pune", "region": "West"},
]

ENTITY_NAMES = {e["code"]: e["name"] for e in ENTITIES_META}

def entity_name(code: str) -> str:
    return ENTITY_NAMES.get(code, code or "")

def party_entity_code(party: Dict[str, Any]) -> str:
    raw = party.get("entity") or ""
    if raw in ENTITY_NAMES:
        return raw
    for em in ENTITIES_META:
        if em["name"] == raw:
            return em["code"]
    return raw

DEMO_USERS = [
    {"id": "u-cfo", "email": "cfo@onetouch.audit", "name": "Nilesh Gupta", "role": "CFO", "department": "Finance", "entities": []},
    {"id": "u-ia", "email": "ia.head@onetouch.audit", "name": "Kaushal Hemani", "role": "Group IA Head", "department": "Internal Audit", "entities": []},
    {"id": "u-ia-tl1", "email": "tl.ia1@onetouch.audit", "name": "Pavithra Rodrigues", "role": "Team Lead", "department": "Internal Audit", "entities": []},
    {"id": "u-ia-tl2", "email": "tl.ia2@onetouch.audit", "name": "Rohit Nair", "role": "Team Lead", "department": "Internal Audit", "entities": []},
    {"id": "u-ia-tm1", "email": "tm.ia1@onetouch.audit", "name": "Divya Menon", "role": "Delegate", "department": "Internal Audit", "entities": []},
    {"id": "u-ia-tm2", "email": "tm.ia2@onetouch.audit", "name": "Aakash Pillai", "role": "Delegate", "department": "Internal Audit", "entities": []},
    {"id": "u-ia-tm3", "email": "tm.ia3@onetouch.audit", "name": "Sonal Gupta", "role": "Delegate", "department": "Internal Audit", "entities": []},
    {"id": "u-fc", "email": "fin.controller@onetouch.audit", "name": "Rajesh Mehta", "role": "Finance Controller", "department": "Finance", "entities": []},
    {"id": "u-leg", "email": "legal@onetouch.audit", "name": "Anita Kapoor", "role": "Legal Manager", "department": "Legal", "entities": ["PP", "PMP", "MOA"]},
    {"id": "u-col", "email": "collection@onetouch.audit", "name": "Vikram Singh", "role": "Collection Manager", "department": "Collections", "entities": ["PP", "PMM"]},
    {"id": "u-lease", "email": "leasing@onetouch.audit", "name": "Neha Patel", "role": "Leasing Manager", "department": "Leasing", "entities": ["PMP", "PMB"]},
    {"id": "u-dh1", "email": "dh.finance@onetouch.audit", "name": "Arun Desai", "role": "Department Head", "department": "Finance", "entities": ["PP", "PMM", "PMP"]},
    {"id": "u-tl1", "email": "tl.collections@onetouch.audit", "name": "Sneha Iyer", "role": "Team Lead", "department": "Collections", "entities": ["PP"]},
    {"id": "u-del1", "email": "delegate1@onetouch.audit", "name": "Karan Reddy", "role": "Delegate", "department": "Collections", "entities": ["PP"]},
    {"id": "u-del2", "email": "delegate2@onetouch.audit", "name": "Meera Joshi", "role": "Delegate", "department": "Legal", "entities": ["PP", "PMP"]},
    {"id": "u-ext", "email": "ext.audit@onetouch.audit", "name": "Sanjay Gupta (BDO)", "role": "External Auditor", "department": "External", "entities": []},
    {"id": "u-ac", "email": "audit.committee@onetouch.audit", "name": "R. Subramanian", "role": "Audit Committee", "department": "Board", "entities": []},
    {"id": "u-admin", "email": "admin@onetouch.audit", "name": "System Admin", "role": "Admin", "department": "IT", "entities": []},
]

CONTROL_LIBRARY = [
    # Completeness
    {"id": "AR-COMP-001", "group": "Completeness", "title": "All entities uploaded ageing file", "severity": "High"},
    {"id": "AR-COMP-002", "group": "Completeness", "title": "Party-wise total matches entity total", "severity": "Critical"},
    {"id": "AR-COMP-003", "group": "Completeness", "title": "All Tcodes mapped to party master", "severity": "Medium"},
    {"id": "AR-COMP-004", "group": "Completeness", "title": "No blank entity", "severity": "High"},
    {"id": "AR-COMP-005", "group": "Completeness", "title": "No blank party", "severity": "High"},
    {"id": "AR-COMP-006", "group": "Completeness", "title": "No blank ageing total", "severity": "High"},
    {"id": "AR-COMP-007", "group": "Completeness", "title": "Reporting pack matches source population", "severity": "Critical"},
    # Accuracy
    {"id": "AR-ACC-001", "group": "Accuracy", "title": "Ageing bucket total equals total", "severity": "Critical"},
    {"id": "AR-ACC-002", "group": "Accuracy", "title": "Net O/s = Total − Prepayment − SD", "severity": "Critical"},
    {"id": "AR-ACC-003", "group": "Accuracy", "title": "Net after provision = Net O/s − Provision", "severity": "Critical"},
    {"id": "AR-ACC-004", "group": "Accuracy", "title": "Provision % correctly calculated", "severity": "High"},
    {"id": "AR-ACC-005", "group": "Accuracy", "title": "SD adjustment valid", "severity": "High"},
    {"id": "AR-ACC-006", "group": "Accuracy", "title": "Prepayment adjustment valid", "severity": "High"},
    {"id": "AR-ACC-007", "group": "Accuracy", "title": "Negative ageing bucket reviewed", "severity": "Medium"},
    {"id": "AR-ACC-008", "group": "Accuracy", "title": "Negative net outstanding reviewed", "severity": "Medium"},
    # Ageing
    {"id": "AR-AGE-001", "group": "Ageing", "title": "Exposure above 90 days", "severity": "High"},
    {"id": "AR-AGE-002", "group": "Ageing", "title": "Exposure above 180 days", "severity": "High"},
    {"id": "AR-AGE-003", "group": "Ageing", "title": "Exposure above 360 days", "severity": "Critical"},
    {"id": "AR-AGE-004", "group": "Ageing", "title": "Exposure above 730 days", "severity": "Critical"},
    {"id": "AR-AGE-005", "group": "Ageing", "title": "Old exposure without provision", "severity": "Critical"},
    {"id": "AR-AGE-006", "group": "Ageing", "title": "Old exposure without recovery plan", "severity": "High"},
    {"id": "AR-AGE-007", "group": "Ageing", "title": "Old exposure without management reason", "severity": "High"},
    {"id": "AR-AGE-008", "group": "Ageing", "title": "Repeated old exposure", "severity": "High"},
    # Provision
    {"id": "AR-PROV-001", "group": "Provision", "title": "Provision required as per ageing policy", "severity": "Critical"},
    {"id": "AR-PROV-002", "group": "Provision", "title": "Provision created but approval missing", "severity": "High"},
    {"id": "AR-PROV-003", "group": "Provision", "title": "Provision lower than policy", "severity": "Critical"},
    {"id": "AR-PROV-004", "group": "Provision", "title": "Fully provided case still open", "severity": "Medium"},
    {"id": "AR-PROV-005", "group": "Provision", "title": "Net after provision still material", "severity": "High"},
    {"id": "AR-PROV-006", "group": "Provision", "title": "Provision reversal without collection evidence", "severity": "High"},
    {"id": "AR-PROV-007", "group": "Provision", "title": "Provision movement not explained", "severity": "Medium"},
    # Evidence
    {"id": "AR-EVD-001", "group": "Evidence", "title": "Missing reason for outstanding", "severity": "High"},
    {"id": "AR-EVD-002", "group": "Evidence", "title": "Missing IA remark", "severity": "High"},
    {"id": "AR-EVD-003", "group": "Evidence", "title": "Litigation remark without legal evidence", "severity": "Critical"},
    {"id": "AR-EVD-004", "group": "Evidence", "title": "F&F remark without F&F working", "severity": "High"},
    {"id": "AR-EVD-005", "group": "Evidence", "title": "Reconciliation remark without reconciliation sheet", "severity": "High"},
    {"id": "AR-EVD-006", "group": "Evidence", "title": "Waiver remark without approval", "severity": "Critical"},
    {"id": "AR-EVD-007", "group": "Evidence", "title": "Follow-up remark without email/call evidence", "severity": "Medium"},
    {"id": "AR-EVD-008", "group": "Evidence", "title": "Fully provided remark without provision approval", "severity": "High"},
    # Workflow
    {"id": "AR-WF-001", "group": "Workflow", "title": "Exception not assigned", "severity": "High"},
    {"id": "AR-WF-002", "group": "Workflow", "title": "Department owner missing", "severity": "Medium"},
    {"id": "AR-WF-003", "group": "Workflow", "title": "Team lead owner missing", "severity": "Medium"},
    {"id": "AR-WF-004", "group": "Workflow", "title": "Delegate owner missing", "severity": "Medium"},
    {"id": "AR-WF-005", "group": "Workflow", "title": "SLA not assigned", "severity": "Medium"},
    {"id": "AR-WF-006", "group": "Workflow", "title": "SLA warning reached", "severity": "High"},
    {"id": "AR-WF-007", "group": "Workflow", "title": "SLA breached", "severity": "Critical"},
    {"id": "AR-WF-008", "group": "Workflow", "title": "Escalation not triggered", "severity": "High"},
    {"id": "AR-WF-009", "group": "Workflow", "title": "Critical case closed without CFO review", "severity": "Critical"},
    {"id": "AR-WF-010", "group": "Workflow", "title": "Reopened case not reassigned", "severity": "High"},
]

# ---------------- Risk Scoring ----------------
def compute_risk_score(p: dict) -> int:
    s = 0
    net = p.get("net_after_provision", 0) or 0
    total = p.get("total", 0) or 0
    if net > 50_000_000: s += 25
    elif net > 10_000_000: s += 18
    elif net > 1_000_000: s += 10
    elif net > 100_000: s += 5
    if (p.get("b_91_180", 0) or 0) > 0: s += 6
    if (p.get("b_181_360", 0) or 0) > 0: s += 10
    if (p.get("b_361_730", 0) or 0) > 0: s += 15
    if (p.get("b_above_730", 0) or 0) > 0: s += 20
    rem = (p.get("ia_remark") or "").lower()
    if "litigation" in rem: s += 12
    if "dispute" in rem: s += 10
    if "f&f" in rem or "exit" in rem: s += 8
    if "waiver" in rem: s += 8
    if "fully provided" in rem: s -= 5
    if not (p.get("reason") or "").strip(): s += 8
    if not (p.get("ia_remark") or "").strip(): s += 6
    if (p.get("provision", 0) or 0) == 0 and net > 1_000_000: s += 8
    if (p.get("security_deposit", 0) or 0) == 0 and total > 5_000_000: s += 4
    return max(0, min(100, s))

def risk_band(s: int) -> str:
    if s <= 30: return "Low"
    if s <= 50: return "Moderate"
    if s <= 70: return "High"
    if s <= 85: return "Very High"
    return "Critical"

# ---------------- Seed Loader ----------------
def _hash_str(*args) -> str:
    return hashlib.md5("|".join(str(a) for a in args).encode()).hexdigest()[:10]

def build_parties_from_raw(raw: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    parties = []
    for i, p in enumerate(raw):
        rs = compute_risk_score(p)
        pid = f"PARTY-{i+1:04d}"
        code = p.get("entity") or ""
        parties.append({
            **p,
            "id": pid,
            "tcode": str(p.get("tcode") or "").strip() or f"T{10000+i}",
            "entity_name": entity_name(code),
            "risk_score": rs,
            "risk_band": risk_band(rs),
            "status": "Open",
        })
    return parties


def rebuild_derived_state(parties: List[Dict[str, Any]]):
    STORE["parties"] = parties
    STORE["users"] = {u["email"]: u for u in DEMO_USERS}
    STORE["controls"] = CONTROL_LIBRARY

    excs = []
    now = datetime.now(timezone.utc)
    # Exceptions / tasks follow the Excel "Consider" portfolio only (same as PPT pack).
    for p in considered_parties(parties):
        net = p.get("net_after_provision", 0) or 0
        tot = p.get("total", 0) or 0
        bucket = "Above 730" if (p.get("b_above_730", 0) or 0) > 0 else (
            "361-730" if (p.get("b_361_730", 0) or 0) > 0 else (
            "181-360" if (p.get("b_181_360", 0) or 0) > 0 else (
            "91-180" if (p.get("b_91_180", 0) or 0) > 0 else "0-90")))

        candidates = []
        if (p.get("b_above_730", 0) or 0) > 0: candidates.append(("AR-AGE-004", "Exposure above 730 days"))
        elif (p.get("b_361_730", 0) or 0) > 0: candidates.append(("AR-AGE-003", "Exposure above 360 days"))
        elif (p.get("b_181_360", 0) or 0) > 0: candidates.append(("AR-AGE-002", "Exposure above 180 days"))
        if not (p.get("reason") or "").strip(): candidates.append(("AR-EVD-001", "Missing reason for outstanding"))
        if not (p.get("ia_remark") or "").strip(): candidates.append(("AR-EVD-002", "Missing IA remark"))
        rem = (p.get("ia_remark") or "").lower()
        if "litigation" in rem: candidates.append(("AR-EVD-003", "Litigation case requires legal evidence"))
        if "f&f" in rem: candidates.append(("AR-EVD-004", "F&F working required"))
        if "waiver" in rem: candidates.append(("AR-EVD-006", "Waiver approval required"))
        if "reconcil" in rem: candidates.append(("AR-EVD-005", "Reconciliation sheet required"))
        if (p.get("provision", 0) or 0) == 0 and net > 1_000_000: candidates.append(("AR-PROV-001", "Provision required as per ageing policy"))

        for cid, reason in candidates[:2]:
            ctrl = next((c for c in CONTROL_LIBRARY if c["id"] == cid), CONTROL_LIBRARY[0])
            eid = f"EXC-{len(excs)+1:05d}"
            sev = ctrl["severity"]
            if p["risk_band"] == "Critical": sev = "Critical"
            dept_map = {
                "litigation": "Legal", "dispute": "Legal", "f&f": "Leasing", "exit": "Leasing",
                "waiver": "Leasing", "reconcil": "Finance",
            }
            rec_dept = "Collections"
            for k, v in dept_map.items():
                if k in rem: rec_dept = v; break
            excs.append({
                "id": eid,
                "control_id": cid,
                "control_title": ctrl["title"],
                "control_group": ctrl["group"],
                "entity": p["entity"],
                "entity_name": p.get("entity_name") or entity_name(p["entity"]),
                "party": p["party"],
                "party_id": p["id"],
                "tcode": p["tcode"],
                "ageing_bucket": bucket,
                "total_outstanding": tot,
                "prepayment": p.get("prepayment", 0),
                "security_deposit": p.get("security_deposit", 0),
                "net_os": p.get("net_os", 0),
                "provision": p.get("provision", 0),
                "net_after_provision": net,
                "reason": reason,
                "ia_remark": p.get("ia_remark", ""),
                "risk_score": p["risk_score"],
                "risk_band": p["risk_band"],
                "severity": sev,
                "recommended_department": rec_dept,
                "evidence_required": ["Legal notice", "Case file"] if "litigation" in rem else (
                    ["F&F working", "Settlement approval"] if "f&f" in rem else (
                    ["Reconciliation sheet", "Email trail"] if "reconcil" in rem else (
                    ["Waiver approval"] if "waiver" in rem else
                    ["Ledger reconciliation", "Collection call log"]))),
                "status": "Open",
                "created_at": (now - timedelta(days=(hash(p["id"]) % 60))).isoformat(),
            })

    STORE["exceptions"] = excs

    tasks = []
    DEPT_HEADS = {"Finance": "u-dh1", "Collections": "u-tl1", "Legal": "u-leg", "Leasing": "u-lease"}
    TEAM_LEADS = {"Finance": "u-fc", "Collections": "u-tl1", "Legal": "u-leg", "Leasing": "u-lease"}
    DELEGATES_ROT = ["u-del1", "u-del2", "u-col", "u-leg"]
    for i, e in enumerate(excs):
        if e["severity"] not in ("Critical", "High"):
            continue
        tid = f"TSK-{len(tasks)+1:05d}"
        dept = e["recommended_department"]
        priority = "P1" if e["severity"] == "Critical" else "P2"
        sla_days = 5 if priority == "P1" else 10
        sla_start = now - timedelta(days=(i % 12))
        sla_due = sla_start + timedelta(days=sla_days)
        consumed = max(0, min(180, int(((now - sla_start).total_seconds() / (sla_due - sla_start).total_seconds()) * 100)))
        esc_level = "L0"
        if consumed >= 150: esc_level = "L5"
        elif consumed >= 120: esc_level = "L4"
        elif consumed >= 100: esc_level = "L3"
        elif consumed >= 90: esc_level = "L2"
        elif consumed >= 75: esc_level = "L1"
        delegate = DELEGATES_ROT[i % len(DELEGATES_ROT)]
        status = "Open"
        if consumed >= 100 and (i % 5 == 0): status = "In Review"
        if (i % 17 == 0): status = "Closed"
        tasks.append({
            "id": tid,
            "exception_id": e["id"],
            "title": f"Remediate: {e['control_title']} — {e['party'][:40]}",
            "description": f"Resolve exception for {e['party']} ({e.get('entity_name') or entity_name(e['entity'])}). Net exposure ₹{e['net_after_provision']/100000:.2f}L. Bucket: {e['ageing_bucket']}. Reason: {e['reason']}",
            "priority": priority,
            "risk_level": e["risk_band"],
            "severity": e["severity"],
            "entity": e["entity"],
            "entity_name": e.get("entity_name") or entity_name(e["entity"]),
            "party": e["party"],
            "party_id": e["party_id"],
            "tcode": e["tcode"],
            "department": dept,
            "department_head": DEPT_HEADS.get(dept, "u-dh1"),
            "team_lead": TEAM_LEADS.get(dept, "u-tl1"),
            "delegate": delegate,
            "current_owner": delegate if status == "Open" else (TEAM_LEADS.get(dept, "u-tl1") if status == "In Review" else "u-cfo"),
            "sla_start": sla_start.isoformat(),
            "sla_due": sla_due.isoformat(),
            "sla_consumed_pct": consumed,
            "escalation_level": esc_level,
            "status": status,
            "evidence_required": e["evidence_required"],
            "evidence_uploaded": [],
            "evidence_sufficiency_score": 0,
            "comments_count": 0,
            "created_at": sla_start.isoformat(),
            "financial": {
                "total_outstanding": e["total_outstanding"],
                "prepayment": e["prepayment"],
                "security_deposit": e["security_deposit"],
                "net_os": e["net_os"],
                "provision": e["provision"],
                "net_after_provision": e["net_after_provision"],
                "risk_score": e["risk_score"],
            },
        })

    STORE["tasks"] = tasks
    STORE["sla_rules"] = {
        "P1": {"calendar_days": 5, "review_days": 2, "closure_days": 1},
        "P2": {"calendar_days": 10, "review_days": 3, "closure_days": 2},
        "P3": {"calendar_days": 20, "review_days": 5, "closure_days": 3},
    }
    STORE["escalation_matrix"] = [
        {"level": "L0", "threshold": 0, "recipients": ["Delegate"]},
        {"level": "L1", "threshold": 75, "recipients": ["Delegate", "Team Lead"]},
        {"level": "L2", "threshold": 90, "recipients": ["Delegate", "Team Lead", "Department Head"]},
        {"level": "L3", "threshold": 100, "recipients": ["Delegate", "Team Lead", "Department Head", "CFO"]},
        {"level": "L4", "threshold": 120, "recipients": ["Department Head", "CFO", "Group IA"]},
        {"level": "L5", "threshold": 150, "recipients": ["CFO", "Group IA", "Audit Committee Secretary"]},
    ]

    notifs = []
    for t in tasks[:20]:
        if t["sla_consumed_pct"] >= 75:
            notifs.append({
                "id": f"NOT-{len(notifs)+1:05d}",
                "type": "SLA Warning",
                "task_id": t["id"],
                "severity": t["severity"],
                "title": f"SLA {t['sla_consumed_pct']}% consumed for {t['party'][:40]}",
                "recipients": ["Delegate", "Team Lead"] if t["sla_consumed_pct"] < 100 else ["Delegate", "Team Lead", "CFO"],
                "created_at": now.isoformat(),
                "read": False,
            })
    STORE["notifications"] = notifs

    at = []
    for t in tasks[:50]:
        at.append({"id": f"AT-{len(at)+1:05d}", "event": "Task Created", "task_id": t["id"], "actor": "system",
                   "at": t["created_at"], "details": f"Auto-created from {t['exception_id']}"})
    STORE["audit_trail"] = at

    n_parties = max(1, len(parties))
    runs = []
    for w in range(8):
        d = (now - timedelta(weeks=7-w)).isoformat()
        for c in CONTROL_LIBRARY:
            failed = max(0, int(40 - w*3 + (hash(c["id"]+str(w)) % 20)))
            runs.append({"id": f"CR-{len(runs)+1:05d}", "control_id": c["id"], "week": f"2026-W{18+w:02d}",
                         "run_at": d, "tested": n_parties, "failed": failed, "passed": n_parties - failed})
    STORE["control_runs"] = runs
    logging.info(f"Rebuilt store: {len(parties)} parties, {len(excs)} exceptions, {len(tasks)} tasks")


def load_seed():
    seed_path = ROOT_DIR / "parties_seed.json"
    raw = json.loads(seed_path.read_text()) if seed_path.exists() else []
    parties = build_parties_from_raw(raw)
    rebuild_derived_state(parties)
    ensure_dq_store(STORE)
    apply_audit_to_store(STORE, source="seed")
    seed_phase2(STORE)
    seed_phase3(STORE)
    seed_phase4(STORE)

load_seed()

# ---------------- Helpers ----------------
def sum_by(items, key, predicate=None):
    """Decimal-safe money sum (JSON float)."""
    return sum_money(items, key, predicate)


def _sla_trend_from_tasks(tasks: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Bucket open SLA breaches by ISO week of due_at / created_at — never invent series."""
    from collections import Counter

    counts: Counter = Counter()
    for t in tasks or []:
        if (t.get("status") or "") == "Closed":
            continue
        if float(t.get("sla_consumed_pct") or 0) < 100:
            continue
        raw = t.get("due_at") or t.get("created_at") or t.get("updated_at") or ""
        week = None
        try:
            dt = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
            iso = dt.isocalendar()
            week = f"{iso[0]}-W{iso[1]:02d}"
        except Exception:
            week = "unknown"
        counts[week] += 1
    series = [{"week": w, "breached": counts[w]} for w in sorted(counts.keys())]
    return {
        "series": series[-8:],
        "synthetic": False,
        "source": "open_tasks_sla_consumed_pct>=100",
    }


def by_entity(items, ent):
    return [i for i in items if i.get("entity") == ent]

def fmt_inr(amount: float) -> str:
    v = float(amount or 0)
    av = abs(v)
    if av >= 1e7:
        return f"₹{(v / 1e7):.2f} Cr"
    if av >= 1e5:
        return f"₹{(v / 1e5):.2f} L"
    if av >= 1e3:
        return f"₹{(v / 1e3):.1f} K"
    return f"₹{v:,.0f}"

def _entity_label(code: str) -> str:
    return entity_name(code)

def _build_cfo_insights_context(metrics: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    parties = STORE["parties"]
    managed = considered_parties(parties)
    tasks = STORE["tasks"]
    excs = STORE["exceptions"]

    # Gross ageing = full register (matches Main.xlsx / Partywise Total).
    # Net / provision = Excel "Consider" rows only (matches PPT pack).
    total_total = sum_by(parties, "total")
    net_os_total = sum_by(managed, "net_os")
    prov_total = sum_by(managed, "provision")
    net_after = sum_by(managed, "net_after_provision")
    exp_360 = sum_by(parties, "b_361_730") + sum_by(parties, "b_above_730")
    exp_730 = sum_by(parties, "b_above_730")

    open_excs = [e for e in excs if e["status"] == "Open"]
    open_tasks = [t for t in tasks if t["status"] != "Closed"]
    breached = [t for t in tasks if t["sla_consumed_pct"] >= 100 and t["status"] != "Closed"]
    pre_breach = [t for t in tasks if 75 <= t["sla_consumed_pct"] < 100 and t["status"] != "Closed"]
    cfo_esc = [t for t in tasks if t["escalation_level"] in ("L3", "L4", "L5") and t["status"] != "Closed"]
    high_risk = [p for p in managed if p["risk_band"] in ("Very High", "Critical")]
    missing_reason = [p for p in managed if not (p.get("reason") or "").strip()]
    missing_ia = [p for p in managed if not (p.get("ia_remark") or "").strip()]
    unprovisioned = [p for p in managed if (p.get("provision", 0) or 0) == 0 and (p.get("net_after_provision", 0) or 0) > 1_000_000]

    entity_exp: Dict[str, Dict[str, Any]] = {}
    for p in managed:
        code = p["entity"]
        entity_exp.setdefault(code, {"entity": code, "entity_name": entity_name(code), "net_after": 0, "high_risk_cases": 0, "parties": 0})
        row = entity_exp[code]
        row["net_after"] += p.get("net_after_provision", 0) or 0
        row["parties"] += 1
        if p["risk_band"] in ("Very High", "Critical"):
            row["high_risk_cases"] += 1
    top_entities = sorted(entity_exp.values(), key=lambda x: -x["net_after"])[:5]
    for row in top_entities:
        row["net_after_fmt"] = fmt_inr(row["net_after"])
        row["share_pct"] = round((row["net_after"] / net_after * 100), 1) if net_after else 0

    top_parties = sorted(managed, key=lambda p: -(p.get("net_after_provision", 0) or 0))[:5]
    top_party_rows = [{
        "party": p["party"],
        "entity": entity_name(p["entity"]),
        "risk_band": p["risk_band"],
        "net_after_provision_fmt": fmt_inr(p.get("net_after_provision", 0) or 0),
        "ia_remark": (p.get("ia_remark") or "").strip() or "Missing",
    } for p in top_parties]

    gap_counts: Dict[str, Dict[str, Any]] = {}
    for e in open_excs:
        title = e.get("control_title") or e.get("reason") or "Unclassified gap"
        cid = e.get("control_id") or ""
        gap_counts.setdefault(
            title,
            {
                "gap": title,
                "control_id": cid,
                "control_group": e.get("control_group") or "",
                "count": 0,
                "severity": e.get("severity", "Medium"),
                "exposure": 0.0,
            },
        )
        gap_counts[title]["count"] += 1
        gap_counts[title]["exposure"] += float(e.get("net_after_provision") or 0)
        if not gap_counts[title].get("control_id") and cid:
            gap_counts[title]["control_id"] = cid
        if e.get("severity") == "Critical":
            gap_counts[title]["severity"] = "Critical"
        elif e.get("severity") == "High" and gap_counts[title]["severity"] != "Critical":
            gap_counts[title]["severity"] = "High"
    control_gaps = sorted(gap_counts.values(), key=lambda g: (-g["count"], g["gap"]))[:6]
    for g in control_gaps:
        g["exposure_fmt"] = fmt_inr(g["exposure"])
        # Prefer library metadata when control_id known
        lib = next((c for c in CONTROL_LIBRARY if c["id"] == g.get("control_id")), None)
        if lib:
            g["control_group"] = lib["group"]
            g["library_severity"] = lib["severity"]


    dept_overdue: Dict[str, int] = {}
    for t in breached:
        dept_overdue[t["department"]] = dept_overdue.get(t["department"], 0) + 1
    dept_overdue_list = sorted(
        [{"department": k, "count": v} for k, v in dept_overdue.items()],
        key=lambda x: -x["count"],
    )[:5]

    kpis = metrics or {}
    if not kpis:
        kpis = {
            "total_debtor_ageing": total_total,
            "net_exposure": net_os_total,
            "provision": prov_total,
            "net_after_provision": net_after,
            "exposure_360": exp_360,
            "exposure_730": exp_730,
            "open_exceptions": len(open_excs),
            "open_tasks": len(open_tasks),
            "sla_breached": len(breached),
            "pre_breach_alerts": len(pre_breach),
            "evidence_pending": sum(1 for t in tasks if not t.get("evidence_uploaded") and t["status"] != "Closed"),
            "cfo_escalations": len(cfo_esc),
            "high_risk_cases": len(high_risk),
        }

    return {
        "as_of": datetime.now(timezone.utc).strftime("%d %b %Y"),
        "portfolio": {
            "parties": len(parties),
            "total_debtor_ageing": fmt_inr(total_total),
            "net_exposure": fmt_inr(net_os_total),
            "provision": fmt_inr(prov_total),
            "net_after_provision": fmt_inr(net_after),
            "exposure_360_plus": fmt_inr(exp_360),
            "exposure_730_plus": fmt_inr(exp_730),
            "high_risk_cases": len(high_risk),
        },
        "workflow": {
            "open_exceptions": len(open_excs),
            "open_tasks": len(open_tasks),
            "sla_breached": len(breached),
            "pre_breach_alerts": len(pre_breach),
            "cfo_escalations": len(cfo_esc),
            "evidence_pending": sum(1 for t in tasks if not t.get("evidence_uploaded") and t["status"] != "Closed"),
        },
        "evidence_gaps": {
            "missing_reason": len(missing_reason),
            "missing_ia_remark": len(missing_ia),
            "unprovisioned_material": len(unprovisioned),
        },
        "top_entities": top_entities,
        "top_parties": top_party_rows,
        "control_gaps": control_gaps,
        "dept_sla_breaches": dept_overdue_list,
        "kpis_raw": kpis,
    }

def _control_gap_explanation(gap: Dict[str, Any]) -> str:
    title = gap.get("gap") or "Control gap"
    group = gap.get("control_group") or "Controls"
    count = gap.get("count") or 0
    sev = gap.get("severity") or "Medium"
    exposure = gap.get("exposure_fmt") or "n/a"
    return (
        f"{title} is an open {group} control failure affecting {count} party exception(s) "
        f"(severity {sev}, combined net after provision {exposure}). "
        f"Drill to the exception register, then open each exception → party → tasks/evidence for remediation."
    )


def _entity_concentration_explanation(row: Dict[str, Any], portfolio_net: str) -> str:
    name = row.get("entity_name") or row.get("entity") or "Entity"
    return (
        f"{name} concentrates {row.get('share_pct', 0)}% of managed net-after-provision "
        f"({row.get('net_after_fmt') or row.get('net_after')}) versus portfolio {portfolio_net}. "
        f"It includes {row.get('high_risk_cases', row.get('high_risk', 0))} Very High/Critical parties "
        f"across {row.get('parties', 'n/a')} consider parties. "
        f"Drill to the party register for this entity, then open party detail for ageing, exceptions, and tasks."
    )


def _build_cfo_insights_fallback(ctx: Dict[str, Any]) -> Dict[str, Any]:
    p = ctx["portfolio"]
    w = ctx["workflow"]
    g = ctx["evidence_gaps"]
    top_ent = ctx["top_entities"][:3]
    top_gaps = ctx["control_gaps"][:4]

    entity_text = ", ".join(
        f"{e['entity_name']} ({e['net_after_fmt']}, {e['high_risk_cases']} high-risk)"
        for e in top_ent
    ) or "No entity concentration identified"

    key_findings = [
        {
            "id": "net_after",
            "title": "Net after provision",
            "detail": (
                f"Net receivables after provision stand at {p['net_after_provision']} "
                f"across {p['parties']} parties."
            ),
            "explanation": (
                "Net after provision is managed Consider-portfolio exposure after security deposit, "
                "prepayment, and provision. It is the residual amount still at risk on the books "
                "and drives provisioning, collection priority, and board reporting."
            ),
            "metric": p["net_after_provision"],
            "href": "/cfo/insights/key_findings/net_after",
            "list_href": "/kpi/net_after_provision",
        },
        {
            "id": "ageing_360",
            "title": "Ageing beyond 360 days",
            "detail": (
                f"Aged exposure beyond 360 days is {p['exposure_360_plus']} "
                f"({p['exposure_730_plus']} beyond 730 days)."
            ),
            "explanation": (
                "Balances older than 360 days signal recovery difficulty and higher expected credit loss. "
                "The 730+ day subset is critical for write-off/litigation review. "
                "Drill into ageing KPI drivers, then party detail for bucket-level amounts and evidence."
            ),
            "metric": p["exposure_360_plus"],
            "href": "/cfo/insights/key_findings/ageing_360",
            "list_href": "/kpi/exposure_360",
        },
        {
            "id": "high_risk",
            "title": "High-risk parties",
            "detail": (
                f"{p['high_risk_cases']} {'party is' if p['high_risk_cases'] == 1 else 'parties are'} "
                f"in Very High or Critical risk bands."
            ),
            "explanation": (
                "Risk bands combine exposure size, ageing buckets, missing reason/IA remark, "
                "and litigation/dispute signals. Critical/Very High parties need CFO visibility "
                "and documented recovery or provision plans."
            ),
            "metric": str(p["high_risk_cases"]),
            "href": "/cfo/insights/key_findings/high_risk",
            "list_href": "/kpi/high_risk_cases",
        },
        {
            "id": "evidence_gaps",
            "title": "Evidence completeness",
            "detail": (
                f"Evidence completeness gaps: {g['missing_reason']} parties without management reason; "
                f"{g['missing_ia_remark']} without IA remark."
            ),
            "explanation": (
                "Missing management reason or IA remark weakens audit defensibility and control testing. "
                "These parties typically also fail Evidence controls (AR-EVD-*). "
                "Drill to exceptions or party register filtered for incomplete documentation."
            ),
            "metric": str(g["missing_reason"] + g["missing_ia_remark"]),
            "href": "/cfo/insights/key_findings/evidence_gaps",
            "list_href": "/exceptions?status=Open&control_id=AR-EVD-001",
        },
        {
            "id": "workflow_load",
            "title": "Open exceptions & tasks",
            "detail": (
                f"Workflow load: {w['open_exceptions']} open exceptions driving "
                f"{w['open_tasks']} active tasks."
            ),
            "explanation": (
                "Each open exception spawns remediation tasks with SLA clocks. "
                "High open counts indicate backlog in ownership, evidence, or escalation. "
                "Drill to open exceptions, then exception detail → linked tasks → party."
            ),
            "metric": str(w["open_exceptions"]),
            "href": "/cfo/insights/key_findings/workflow_load",
            "list_href": "/exceptions?status=Open",
        },
    ]
    if w["sla_breached"]:
        key_findings.append({
            "id": "sla_breached",
            "title": "SLA breaches",
            "detail": f"{w['sla_breached']} tasks have breached SLA and require escalation review.",
            "explanation": (
                "SLA-breached tasks are past due for remediation. They increase regulatory and "
                "reputational risk and should escalate per the L1–L5 matrix. "
                "Drill to overdue tasks, then task → exception → party."
            ),
            "metric": str(w["sla_breached"]),
            "href": "/cfo/insights/key_findings/sla_breached",
            "list_href": "/tasks/overdue",
        })
    if w["cfo_escalations"]:
        key_findings.append({
            "id": "cfo_escalations",
            "title": "CFO escalations",
            "detail": f"{w['cfo_escalations']} cases are escalated to CFO level (L3–L5).",
            "explanation": (
                "L3–L5 escalations require CFO Office adjudication. These are the highest-urgency "
                "workflow items already past department/team lead ownership."
            ),
            "metric": str(w["cfo_escalations"]),
            "href": "/cfo/insights/key_findings/cfo_escalations",
            "list_href": "/escalation",
        })

    priority_actions = []
    if w["cfo_escalations"]:
        priority_actions.append({
            "id": "cfo_escalations",
            "priority": "P1",
            "action": "Review and adjudicate CFO-escalated receivables cases",
            "owner": "CFO Office",
            "metric": f"{w['cfo_escalations']} escalations",
            "href": "/escalation",
            "actions": [
                {"id": "adjudicate", "label": "Adjudicate", "href": "/escalation", "variant": "primary"},
                {"id": "overdue", "label": "View overdue", "href": "/tasks/overdue", "variant": "secondary"},
                {"id": "agent", "label": "Agent pack", "href": "/agents?agent=remediation", "variant": "secondary"},
            ],
        })
    if w["sla_breached"]:
        priority_actions.append({
            "id": "sla_breached",
            "priority": "P1",
            "action": "Clear SLA-breached remediation tasks",
            "owner": "Department Heads",
            "metric": f"{w['sla_breached']} breached",
            "href": "/tasks/overdue",
            "actions": [
                {"id": "clear", "label": "Clear breaches", "href": "/tasks/overdue", "variant": "primary"},
                {"id": "sla", "label": "SLA tracker", "href": "/sla", "variant": "secondary"},
                {"id": "escalate", "label": "Escalate", "href": "/escalation", "variant": "secondary"},
            ],
        })
    if g["missing_reason"] or g["missing_ia_remark"]:
        priority_actions.append({
            "id": "evidence_gaps",
            "priority": "P2",
            "action": "Close evidence gaps on outstanding reasons and IA remarks",
            "owner": "Finance / Collections",
            "metric": f"{g['missing_reason'] + g['missing_ia_remark']} gaps",
            "href": "/reasons",
            "actions": [
                {"id": "reasons", "label": "Review reasons", "href": "/reasons", "variant": "primary"},
                {"id": "exceptions", "label": "Open exceptions", "href": "/exceptions?status=Open&control_id=AR-EVD-001", "variant": "secondary"},
                {"id": "parties", "label": "Party register", "href": "/parties", "variant": "secondary"},
            ],
        })
    if top_gaps:
        gap0 = top_gaps[0]
        cid = gap0.get("control_id") or ""
        gap_key = cid or gap0["gap"]
        gap_list = (
            f"/exceptions?status=Open&control_id={cid}"
            if cid else
            f"/exceptions?status=Open&control_title={gap0['gap']}"
        )
        priority_actions.append({
            "id": "top_control_gap",
            "priority": "P2",
            "action": f"Remediate top control failure: {gap0['gap']}",
            "owner": "Process owners",
            "metric": f"{gap0['count']} cases",
            "href": f"/cfo/insights/control_gaps/{gap_key}",
            "actions": [
                {"id": "drill", "label": "Open cases", "href": f"/cfo/insights/control_gaps/{gap_key}", "variant": "primary"},
                {"id": "register", "label": "Exception register", "href": gap_list, "variant": "secondary"},
                {"id": "failed", "label": "Failed controls", "href": "/controls/failed", "variant": "secondary"},
            ],
        })
    if w["evidence_pending"]:
        priority_actions.append({
            "id": "evidence_pending",
            "priority": "P3",
            "action": "Upload pending supporting evidence for open tasks",
            "owner": "Delegates / Team Leads",
            "metric": f"{w['evidence_pending']} pending",
            "href": "/evidence",
            "actions": [
                {"id": "upload", "label": "Upload evidence", "href": "/evidence", "variant": "primary"},
                {"id": "requests", "label": "Evidence requests", "href": "/evidence/requests", "variant": "secondary"},
                {"id": "tasks", "label": "Open tasks", "href": "/tasks", "variant": "secondary"},
            ],
        })

    cfo_bits = []
    if w["cfo_escalations"]:
        cfo_bits.append(f"{w['cfo_escalations']} CFO escalations")
    if w["sla_breached"]:
        cfo_bits.append(f"{w['sla_breached']} SLA breaches")
    if p["high_risk_cases"]:
        cfo_bits.append(f"{p['high_risk_cases']} high-risk parties")
    cfo_attention = (
        f"Immediate CFO focus: {'; '.join(cfo_bits)}."
        if cfo_bits else
        "Portfolio within tolerance — monitor ageing beyond 360 days and control test outcomes."
    )

    headline = (
        f"Receivables net exposure is {p['net_after_provision']} with {p['exposure_360_plus']} aged beyond 360 days. "
        f"Top concentration: {entity_text}. "
        f"{w['open_exceptions']} open exceptions require structured closure."
    )

    concentration = []
    for e in ctx["top_entities"][:5]:
        code = e["entity"]
        concentration.append({
            "entity": e["entity_name"],
            "entity_code": code,
            "entity_name": e["entity_name"],
            "net_after": e["net_after_fmt"],
            "high_risk": e["high_risk_cases"],
            "parties": e.get("parties"),
            "share_pct": e["share_pct"],
            "explanation": _entity_concentration_explanation(e, p["net_after_provision"]),
            "href": f"/cfo/insights/concentration/{code}",
            "list_href": f"/parties?entity={code}",
        })

    control_gaps_out = []
    for gap in top_gaps:
        cid = gap.get("control_id") or ""
        key = cid or gap["gap"]
        control_gaps_out.append({
            **gap,
            "explanation": _control_gap_explanation(gap),
            "href": f"/cfo/insights/control_gaps/{key}",
            "list_href": (
                f"/exceptions?status=Open&control_id={cid}"
                if cid else
                f"/exceptions?status=Open&control_title={gap['gap']}"
            ),
        })

    return {
        "headline": headline,
        "generated_at": ctx["as_of"],
        "exposure": p,
        "workflow_status": w,
        "key_findings": key_findings,
        "concentration": concentration,
        "top_parties": ctx["top_parties"],
        "control_gaps": control_gaps_out,
        "dept_sla_breaches": ctx["dept_sla_breaches"],
        "priority_actions": priority_actions[:5],
        "cfo_attention": cfo_attention,
    }

def _coerce_key_finding(item: Any, fallback_by_id: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    if isinstance(item, dict) and item.get("detail"):
        fid = item.get("id") or ""
        base = fallback_by_id.get(fid) or {}
        return {**base, **item, "detail": item.get("detail") or base.get("detail") or ""}
    text = str(item or "").strip()
    lower = text.lower()
    matched = None
    for fid, row in fallback_by_id.items():
        tokens = {
            "net_after": ("net after provision", "net receivables"),
            "ageing_360": ("360 days", "730 days", "aged exposure"),
            "high_risk": ("very high", "critical risk", "high-risk"),
            "evidence_gaps": ("management reason", "ia remark", "evidence"),
            "workflow_load": ("open exceptions", "active tasks", "workflow"),
            "sla_breached": ("breached sla", "sla and require"),
            "cfo_escalations": ("cfo level", "l3", "escalated"),
        }.get(fid, ())
        if any(t in lower for t in tokens):
            matched = row
            break
    if matched:
        return {**matched, "detail": text or matched.get("detail")}
    return {
        "id": "custom",
        "title": "Finding",
        "detail": text,
        "explanation": (
            "AI-generated finding from the receivables snapshot. Open the exceptions or party "
            "register to inspect underlying cases."
        ),
        "metric": None,
        "href": "/cfo/insights/key_findings/custom",
        "list_href": "/exceptions?status=Open",
    }


def _normalize_cfo_insights(parsed: Dict[str, Any], ctx: Dict[str, Any]) -> Dict[str, Any]:
    fallback = _build_cfo_insights_fallback(ctx)
    merged = {**fallback, **{k: v for k, v in parsed.items() if v is not None}}
    for key in ("exposure", "workflow_status", "concentration", "control_gaps", "priority_actions", "key_findings", "top_parties", "dept_sla_breaches"):
        if not merged.get(key):
            merged[key] = fallback[key]
    if not merged.get("headline"):
        merged["headline"] = fallback["headline"]
    if not merged.get("cfo_attention"):
        merged["cfo_attention"] = fallback["cfo_attention"]
    if not merged.get("generated_at"):
        merged["generated_at"] = ctx["as_of"]

    fb_findings = {f["id"]: f for f in fallback["key_findings"] if isinstance(f, dict) and f.get("id")}
    merged["key_findings"] = [_coerce_key_finding(f, fb_findings) for f in (merged.get("key_findings") or [])]

    # Re-attach drill metadata for gaps / concentration if LLM stripped them
    fb_gaps = {(g.get("control_id") or g.get("gap")): g for g in fallback["control_gaps"]}
    enriched_gaps = []
    for g in merged.get("control_gaps") or []:
        if not isinstance(g, dict):
            continue
        key = g.get("control_id") or g.get("gap")
        base = fb_gaps.get(key) or next((x for x in fallback["control_gaps"] if x.get("gap") == g.get("gap")), {})
        row = {**base, **g}
        if not row.get("explanation"):
            row["explanation"] = _control_gap_explanation(row)
        if not row.get("href"):
            cid = row.get("control_id") or ""
            row["href"] = f"/cfo/insights/control_gaps/{cid or row.get('gap')}"
            row["list_href"] = (
                f"/exceptions?status=Open&control_id={cid}"
                if cid else
                f"/exceptions?status=Open&control_title={row.get('gap')}"
            )
        enriched_gaps.append(row)
    merged["control_gaps"] = enriched_gaps or fallback["control_gaps"]

    fb_conc = {c.get("entity_code") or c.get("entity"): c for c in fallback["concentration"]}
    enriched_conc = []
    for c in merged.get("concentration") or []:
        if not isinstance(c, dict):
            continue
        key = c.get("entity_code") or c.get("entity")
        base = fb_conc.get(key) or next(
            (x for x in fallback["concentration"] if x.get("entity") == c.get("entity") or x.get("entity_name") == c.get("entity")),
            {},
        )
        row = {**base, **c}
        code = row.get("entity_code") or ""
        if not code:
            # Resolve display name → code
            for meta_code, meta in ((e["entity"], e) for e in ctx.get("top_entities", [])):
                if entity_name(meta_code) == row.get("entity") or meta.get("entity_name") == row.get("entity"):
                    code = meta_code
                    row["entity_code"] = code
                    row["entity_name"] = meta.get("entity_name") or row.get("entity")
                    break
        if not row.get("explanation"):
            row["explanation"] = _entity_concentration_explanation(
                {
                    "entity_name": row.get("entity_name") or row.get("entity"),
                    "share_pct": row.get("share_pct"),
                    "net_after_fmt": row.get("net_after"),
                    "high_risk_cases": row.get("high_risk"),
                    "parties": row.get("parties"),
                },
                (merged.get("exposure") or {}).get("net_after_provision") or "",
            )
        if code and not row.get("href"):
            row["href"] = f"/cfo/insights/concentration/{code}"
            row["list_href"] = f"/parties?entity={code}"
        enriched_conc.append(row)
    merged["concentration"] = enriched_conc or fallback["concentration"]

    # Ensure every priority action has actionable buttons (LLM may strip them)
    fb_actions = {a.get("id") or a.get("action"): a for a in fallback.get("priority_actions") or []}
    enriched_pa = []
    for a in merged.get("priority_actions") or []:
        if not isinstance(a, dict):
            continue
        key = a.get("id") or a.get("action")
        base = fb_actions.get(key) or next(
            (x for x in (fallback.get("priority_actions") or []) if x.get("action") == a.get("action")),
            {},
        )
        row = {**base, **a}
        if not row.get("actions"):
            row["actions"] = base.get("actions") or (
                [{"id": "open", "label": "Take action", "href": row.get("href") or "/cfo", "variant": "primary"}]
                if row.get("href") else []
            )
        if not row.get("href") and row.get("actions"):
            row["href"] = row["actions"][0].get("href")
        enriched_pa.append(row)
    merged["priority_actions"] = enriched_pa or fallback.get("priority_actions") or []
    return merged


def _party_drill_row(p: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": p.get("id"),
        "href": f"/parties/{p.get('id')}",
        "party": p.get("party"),
        "entity": p.get("entity"),
        "entity_name": entity_name(p.get("entity")),
        "risk_band": p.get("risk_band"),
        "net_after_provision": p.get("net_after_provision") or 0,
        "net_after_provision_fmt": fmt_inr(p.get("net_after_provision") or 0),
        "total": p.get("total") or 0,
        "b_361_730": p.get("b_361_730") or 0,
        "b_above_730": p.get("b_above_730") or 0,
        "reason": (p.get("reason") or "").strip() or "Missing",
        "ia_remark": (p.get("ia_remark") or "").strip() or "Missing",
    }


def _exception_drill_row(e: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": e.get("id"),
        "href": f"/exceptions/{e.get('id')}",
        "party_href": f"/parties/{e.get('party_id')}" if e.get("party_id") else None,
        "party": e.get("party"),
        "party_id": e.get("party_id"),
        "entity": e.get("entity"),
        "entity_name": entity_name(e.get("entity")),
        "control_id": e.get("control_id"),
        "control_title": e.get("control_title"),
        "severity": e.get("severity"),
        "status": e.get("status"),
        "ageing_bucket": e.get("ageing_bucket"),
        "net_after_provision": e.get("net_after_provision") or 0,
        "net_after_provision_fmt": fmt_inr(e.get("net_after_provision") or 0),
        "risk_band": e.get("risk_band"),
    }


def _task_drill_row(t: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": t.get("id"),
        "href": f"/tasks/{t.get('id')}",
        "title": t.get("title"),
        "department": t.get("department"),
        "current_owner": t.get("current_owner"),
        "status": t.get("status"),
        "priority": t.get("priority"),
        "sla_consumed_pct": t.get("sla_consumed_pct"),
        "escalation_level": t.get("escalation_level"),
        "exception_id": t.get("exception_id"),
        "exception_href": f"/exceptions/{t.get('exception_id')}" if t.get("exception_id") else None,
    }


def build_cfo_insight_drill(section: str, key: str) -> Dict[str, Any]:
    """Deepest drill payload for Key Findings / Control Gaps / Entity Concentration."""
    ctx = _build_cfo_insights_context()
    insights = _build_cfo_insights_fallback(ctx)
    parties = considered_parties(STORE["parties"])
    all_parties = STORE["parties"]
    open_excs = [e for e in STORE["exceptions"] if e["status"] == "Open"]
    tasks = STORE["tasks"]
    section = (section or "").strip().lower()
    key = (key or "").strip()

    if section in ("key_findings", "key-findings"):
        finding = next((f for f in insights["key_findings"] if f.get("id") == key), None)
        if not finding and key == "custom":
            finding = {
                "id": "custom",
                "title": "Finding",
                "detail": "Custom insight",
                "explanation": "Open exceptions for underlying cases.",
                "list_href": "/exceptions?status=Open",
            }
        if not finding:
            raise HTTPException(404, f"Unknown key finding: {key}")

        rows: List[Dict[str, Any]] = []
        row_kind = "parties"
        if key == "net_after":
            rows = [_party_drill_row(p) for p in sorted(parties, key=lambda x: -(x.get("net_after_provision") or 0))[:100]]
        elif key == "ageing_360":
            aged = [p for p in all_parties if (p.get("b_361_730") or 0) + (p.get("b_above_730") or 0) > 0]
            rows = [_party_drill_row(p) for p in sorted(aged, key=lambda x: -((x.get("b_361_730") or 0) + (x.get("b_above_730") or 0)))[:100]]
        elif key == "high_risk":
            hr = [p for p in parties if p.get("risk_band") in ("Very High", "Critical")]
            rows = [_party_drill_row(p) for p in sorted(hr, key=lambda x: -(x.get("net_after_provision") or 0))[:100]]
        elif key == "evidence_gaps":
            gap_parties = [
                p for p in parties
                if not (p.get("reason") or "").strip() or not (p.get("ia_remark") or "").strip()
            ]
            rows = [_party_drill_row(p) for p in sorted(gap_parties, key=lambda x: -(x.get("net_after_provision") or 0))[:100]]
        elif key == "workflow_load":
            row_kind = "exceptions"
            rows = [_exception_drill_row(e) for e in sorted(open_excs, key=lambda x: -(x.get("net_after_provision") or 0))[:100]]
        elif key == "sla_breached":
            row_kind = "tasks"
            breached = [t for t in tasks if (t.get("sla_consumed_pct") or 0) >= 100 and t.get("status") != "Closed"]
            rows = [_task_drill_row(t) for t in breached[:100]]
        elif key == "cfo_escalations":
            row_kind = "tasks"
            esc = [t for t in tasks if t.get("escalation_level") in ("L3", "L4", "L5") and t.get("status") != "Closed"]
            rows = [_task_drill_row(t) for t in esc[:100]]
        else:
            row_kind = "exceptions"
            rows = [_exception_drill_row(e) for e in open_excs[:100]]

        return {
            "section": "key_findings",
            "section_label": "Key Findings",
            "key": key,
            "title": finding.get("title") or finding.get("id"),
            "summary": finding.get("detail"),
            "explanation": finding.get("explanation"),
            "metric": finding.get("metric"),
            "list_href": finding.get("list_href"),
            "breadcrumb": ["CFO", "AI Insights", "Key Findings", finding.get("title") or key],
            "row_kind": row_kind,
            "rows": rows,
            "total": len(rows),
            "deepest_hint": (
                "Click a row to open party / exception / task detail — the deepest assurance record."
            ),
        }

    if section in ("control_gaps", "control-gaps"):
        gap = next(
            (
                g for g in insights["control_gaps"]
                if (g.get("control_id") or "") == key or (g.get("gap") or "") == key
            ),
            None,
        )
        if not gap:
            # Fall back to live aggregation
            live = [g for g in ctx["control_gaps"] if (g.get("control_id") or "") == key or (g.get("gap") or "") == key]
            gap = live[0] if live else None
        if not gap:
            raise HTTPException(404, f"Unknown control gap: {key}")
        cid = gap.get("control_id") or ""
        title = gap.get("gap") or ""
        matched = [
            e for e in open_excs
            if (cid and e.get("control_id") == cid) or (not cid and e.get("control_title") == title)
        ]
        lib = next((c for c in CONTROL_LIBRARY if c["id"] == cid), None)
        return {
            "section": "control_gaps",
            "section_label": "Control Gaps",
            "key": key,
            "title": title,
            "summary": f"{gap.get('count', len(matched))} open exceptions · {gap.get('severity', 'Medium')} severity",
            "explanation": gap.get("explanation") or _control_gap_explanation(gap),
            "metric": gap.get("count"),
            "control_id": cid,
            "control_group": gap.get("control_group") or (lib or {}).get("group"),
            "library_severity": (lib or {}).get("severity"),
            "list_href": gap.get("list_href") or (
                f"/exceptions?status=Open&control_id={cid}" if cid else f"/exceptions?status=Open&control_title={title}"
            ),
            "breadcrumb": ["CFO", "AI Insights", "Control Gaps", title],
            "row_kind": "exceptions",
            "rows": [_exception_drill_row(e) for e in sorted(matched, key=lambda x: -(x.get("net_after_provision") or 0))],
            "total": len(matched),
            "deepest_hint": "Open an exception for control failure detail, then jump to the party record.",
        }

    if section in ("concentration", "entity_concentration", "entity-concentration"):
        row = next(
            (
                c for c in insights["concentration"]
                if (c.get("entity_code") or "") == key or (c.get("entity") or "") == key
            ),
            None,
        )
        if not row:
            live = next((e for e in ctx["top_entities"] if e.get("entity") == key), None)
            if live:
                row = {
                    "entity_code": live["entity"],
                    "entity": live["entity_name"],
                    "entity_name": live["entity_name"],
                    "net_after": live["net_after_fmt"],
                    "share_pct": live["share_pct"],
                    "high_risk": live["high_risk_cases"],
                    "parties": live.get("parties"),
                    "explanation": _entity_concentration_explanation(live, ctx["portfolio"]["net_after_provision"]),
                    "list_href": f"/parties?entity={live['entity']}",
                }
        if not row:
            raise HTTPException(404, f"Unknown entity concentration: {key}")
        code = row.get("entity_code") or key
        entity_parties = [p for p in parties if p.get("entity") == code]
        return {
            "section": "concentration",
            "section_label": "Entity Concentration",
            "key": code,
            "title": row.get("entity_name") or row.get("entity") or code,
            "summary": (
                f"{row.get('net_after')} net after provision · {row.get('share_pct')}% of portfolio · "
                f"{row.get('high_risk', 0)} high-risk"
            ),
            "explanation": row.get("explanation") or _entity_concentration_explanation(
                {
                    "entity_name": row.get("entity_name") or row.get("entity"),
                    "share_pct": row.get("share_pct"),
                    "net_after_fmt": row.get("net_after"),
                    "high_risk_cases": row.get("high_risk"),
                    "parties": row.get("parties"),
                },
                ctx["portfolio"]["net_after_provision"],
            ),
            "metric": row.get("net_after"),
            "list_href": row.get("list_href") or f"/parties?entity={code}",
            "breadcrumb": ["CFO", "AI Insights", "Entity Concentration", row.get("entity_name") or code],
            "row_kind": "parties",
            "rows": [_party_drill_row(p) for p in sorted(entity_parties, key=lambda x: -(x.get("net_after_provision") or 0))],
            "total": len(entity_parties),
            "deepest_hint": "Open a party for ageing buckets, exceptions, tasks, and evidence — the deepest level.",
        }

    raise HTTPException(400, f"Unknown section: {section}")


# ---------------- API: Auth ----------------
class LoginIn(BaseModel):
    email: str
    password: str


class DemoLoginIn(BaseModel):
    email: str


@api.post("/auth/login")
def login(body: LoginIn):
    u = STORE["users"].get(body.email)
    if not u or not verify_password(body.password):
        raise HTTPException(401, "Invalid credentials")
    return _issue_auth_token(u)


@api.post("/auth/demo-login")
def demo_login(body: DemoLoginIn):
    if not demo_mode_enabled():
        raise HTTPException(
            status_code=403,
            detail={"code": "demo_disabled", "message": "Demo login disabled (OTA_DEMO_MODE=0)"},
        )
    u = STORE["users"].get(body.email)
    if not u:
        raise HTTPException(401, "Invalid credentials")
    return _issue_auth_token(u)


@api.get("/auth/demo-config")
def demo_config():
    return {"demo_mode": demo_mode_enabled()}


@api.get("/auth/oidc/config")
def auth_oidc_config():
    """Public: whether SSO is enabled (staging Keycloak overlay)."""
    return oidc_public_config()


@api.get("/auth/oidc/login")
def auth_oidc_login():
    ok, err = require_oidc_config()
    if not ok:
        raise HTTPException(status_code=503, detail={"code": err or "oidc_unavailable"})
    return RedirectResponse(url=build_authorization_redirect(), status_code=302)


@api.get("/auth/oidc/callback")
def auth_oidc_callback(code: Optional[str] = None, state: Optional[str] = None, error: Optional[str] = None):
    """Keycloak redirect target — exchange code, mint app JWT, bounce to SPA."""
    ok, err = require_oidc_config()
    if not ok:
        raise HTTPException(status_code=503, detail={"code": err or "oidc_unavailable"})
    if error:
        raise HTTPException(status_code=400, detail={"code": "oidc_provider_error", "message": error})
    if not code or not state or not verify_state(state):
        raise HTTPException(status_code=400, detail={"code": "oidc_invalid_state_or_code"})
    try:
        tokens = exchange_code(code)
    except Exception as exc:
        logging.exception("OIDC token exchange failed")
        raise HTTPException(status_code=502, detail={"code": "oidc_token_exchange_failed", "message": str(exc)[:120]})
    email = email_from_token_response(tokens)
    if not email:
        raise HTTPException(status_code=401, detail={"code": "oidc_email_missing"})
    u = resolve_local_user(STORE, email)
    if not u:
        raise HTTPException(
            status_code=403,
            detail={"code": "oidc_user_not_provisioned", "message": f"No local user for {email}"},
        )
    issued = _issue_auth_token(u)
    return RedirectResponse(url=post_login_url(issued["token"]), status_code=302)


@api.get("/auth/me")
def me(user=Depends(current_user)):
    full = abac_enrich_user(user, STORE)
    view = {k: v for k, v in full.items() if k != "password"}
    return {"user": view, "capabilities": capabilities_for(full)}


@api.get("/auth/capabilities")
def auth_capabilities(user=Depends(current_user)):
    full = abac_enrich_user(user, STORE)
    return {"capabilities": capabilities_for(full)}


@api.get("/auth/users")
def all_users(user=Depends(current_user)):
    return {"users": [{k: v for k, v in u.items() if k != "password"} for u in DEMO_USERS]}

# ---------------- API: Dashboards ----------------
# LIVE_PERIOD / AVAILABLE_PERIODS imported from period_snapshots (Loop 7)
DEPARTMENTS = ["Finance", "Collections", "Legal", "Leasing", "Internal Audit"]
# Partywise.xlsx "Consider/No consider" — global CFO reporting filter
CONSIDER_FILTERS = {
    "all": "All (gross + managed)",
    "consider": "Consider",
    "not_consider": "No consider",
}
COST_CENTER_REGIONS = {
    "west": "West",
    "south": "South",
    "north": "North",
    "central": "Central",
}


def _entity_codes_for_region(region: str) -> set:
    return {e["code"] for e in ENTITIES_META if e.get("region") == region}


def _filter_cfo_context(
    entity: Optional[str] = None,
    period: Optional[str] = None,
    department: Optional[str] = None,
    cost_center: Optional[str] = None,
    consider: Optional[str] = None,
    process: Optional[str] = None,  # legacy URL param ignored
):
    """Apply reporting-context filters. Returns (parties, tasks, excs, meta)."""
    period = (period or LIVE_PERIOD).strip()
    entity = (entity or "").strip() or None
    department = (department or "").strip() or None
    cost_center = (cost_center or "").strip().lower() or None
    # Prefer new consider filter; ignore legacy process=
    consider = (consider or "all").strip().lower() or "all"
    if consider not in CONSIDER_FILTERS:
        consider = "all"

    parties, tasks, excs, period_meta = resolve_period_population(
        period,
        STORE["parties"],
        STORE["tasks"],
        STORE["exceptions"],
        STORE.get("period_snapshots") or {},
    )

    if period_meta.get("snapshot_missing"):
        return [], [], [], {
            "entity": entity,
            "period": period,
            "department": department,
            "cost_center": cost_center,
            "consider": consider if consider != "all" else None,
            "snapshot_missing": True,
            "live_period": LIVE_PERIOD,
            "snapshot_id": None,
            "as_of": None,
            "lineage": period_meta.get("lineage"),
        }

    if cost_center and cost_center in COST_CENTER_REGIONS:
        region_codes = _entity_codes_for_region(COST_CENTER_REGIONS[cost_center])
        parties = [p for p in parties if p.get("entity") in region_codes]
        tasks = [t for t in tasks if t.get("entity") in region_codes]
        excs = [e for e in excs if e.get("entity") in region_codes]

    if entity:
        parties = [p for p in parties if p.get("entity") == entity]
        tasks = [t for t in tasks if t.get("entity") == entity]
        excs = [e for e in excs if e.get("entity") == entity]

    if department:
        tasks = [t for t in tasks if t.get("department") == department]
        excs = [e for e in excs if e.get("recommended_department") == department]

    # Partywise "Consider/No consider" column
    if consider == "consider":
        parties = [p for p in parties if is_considered(p)]
    elif consider == "not_consider":
        parties = [p for p in parties if not is_considered(p)]

    if consider in ("consider", "not_consider"):
        party_ids = {p.get("id") for p in parties}
        party_keys = {(p.get("entity"), p.get("party")) for p in parties}
        tasks = [
            t for t in tasks
            if t.get("party_id") in party_ids
            or (t.get("entity"), t.get("party")) in party_keys
        ]
        excs = [
            e for e in excs
            if e.get("party_id") in party_ids
            or (e.get("entity"), e.get("party")) in party_keys
        ]

    return parties, tasks, excs, {
        "entity": entity,
        "period": period,
        "department": department,
        "cost_center": cost_center,
        "consider": consider if consider != "all" else None,
        "snapshot_missing": False,
        "live_period": LIVE_PERIOD,
        "snapshot_id": period_meta.get("snapshot_id"),
        "as_of": period_meta.get("as_of"),
        "snapshot_source": period_meta.get("snapshot_source"),
        "lineage": period_meta.get("lineage"),
    }


@api.get("/periods")
def list_periods(user=Depends(current_user)):
    """List reporting periods with live / available / missing snapshot status."""
    return {
        "live_period": LIVE_PERIOD,
        "periods": list_period_status(STORE.get("period_snapshots") or {}),
    }


@api.get("/periods/{period}")
def get_period(period: str, user=Depends(current_user)):
    period = (period or "").strip()
    if period == LIVE_PERIOD:
        return {
            "period": period,
            "status": "live",
            "snapshot_id": f"LIVE-{LIVE_PERIOD}",
            "party_count": len(STORE.get("parties") or []),
            "as_of": datetime.now(timezone.utc).isoformat(),
            "snapshot_missing": False,
        }
    snap = (STORE.get("period_snapshots") or {}).get(period)
    if not snap:
        return {
            "period": period,
            "status": "missing",
            "snapshot_id": None,
            "party_count": 0,
            "as_of": None,
            "snapshot_missing": True,
        }
    return {
        "period": period,
        "status": "available",
        "snapshot_id": snap.get("snapshot_id"),
        "party_count": snap.get("party_count") or len(snap.get("parties") or []),
        "as_of": snap.get("as_of"),
        "source": snap.get("source"),
        "snapshot_missing": False,
    }


@api.post("/periods/{period}/capture")
def capture_period_snapshot(period: str, user=Depends(current_user)):
    """Capture current live parties as a frozen snapshot for `period` (non-live only)."""
    period = (period or "").strip()
    if not period:
        raise HTTPException(400, "period required")
    if period == LIVE_PERIOD:
        raise HTTPException(400, f"Cannot capture over live period {LIVE_PERIOD}")
    doc = build_snapshot_doc(
        period,
        STORE.get("parties") or [],
        tasks=[],
        exceptions=[],
        source="capture",
        as_of=datetime.now(timezone.utc).isoformat(),
        scale=None,
    )
    STORE.setdefault("period_snapshots", {})[period] = doc

    async def _persist():
        await replace_period_snapshot(db, doc)

    try:
        loop = _main_loop
        if loop is not None and loop.is_running():
            asyncio.run_coroutine_threadsafe(_persist(), loop)
    except Exception:
        logging.exception("period snapshot persist schedule failed")

    STORE["audit_trail"].append({
        "id": f"AT-{len(STORE['audit_trail'])+1:05d}",
        "ts": datetime.now(timezone.utc).isoformat(),
        "actor": user.get("email"),
        "action": "period_snapshot_capture",
        "period": period,
        "snapshot_id": doc["snapshot_id"],
        "party_count": doc["party_count"],
    })
    schedule_persist_phase2()
    return {
        "status": "ok",
        "period": period,
        "snapshot_id": doc["snapshot_id"],
        "party_count": doc["party_count"],
        "as_of": doc["as_of"],
    }


@api.get("/dashboard/cfo")
async def cfo_dashboard(
    entity: Optional[str] = None,
    period: Optional[str] = None,
    department: Optional[str] = None,
    cost_center: Optional[str] = None,
    consider: Optional[str] = None,
    process: Optional[str] = None,
):
    await maybe_refresh_before_read(db, STORE)
    return _build_cfo_dashboard(
        entity=entity,
        period=period,
        department=department,
        cost_center=cost_center,
        consider=consider,
        process=process,
    )


def _build_cfo_dashboard(
    entity: Optional[str] = None,
    period: Optional[str] = None,
    department: Optional[str] = None,
    cost_center: Optional[str] = None,
    consider: Optional[str] = None,
    process: Optional[str] = None,
) -> Dict[str, Any]:
    parties, tasks, excs, filters = _filter_cfo_context(
        entity=entity, period=period, department=department,
        cost_center=cost_center, consider=consider, process=process,
    )
    consider_mode = (consider or "all").strip().lower() or "all"
    if consider_mode not in CONSIDER_FILTERS:
        consider_mode = "all"
    # Default (all): net KPIs stay on Excel Consider portfolio. Explicit filter scopes money tiles too.
    if consider_mode == "all":
        managed = considered_parties(parties)
    else:
        managed = parties

    total_total = sum_by(parties, "total")
    exp_90 = sum_by(parties, "b_91_180") + sum_by(parties, "b_181_360") + sum_by(parties, "b_361_730") + sum_by(parties, "b_above_730")
    exp_180 = sum_by(parties, "b_181_360") + sum_by(parties, "b_361_730") + sum_by(parties, "b_above_730")
    exp_360 = sum_by(parties, "b_361_730") + sum_by(parties, "b_above_730")
    exp_730 = sum_by(parties, "b_above_730")
    net_os_total = sum_by(managed, "net_os")
    prov_total = sum_by(managed, "provision")
    net_after = sum_by(managed, "net_after_provision")

    open_excs = [e for e in excs if e["status"] == "Open"]
    open_tasks = [t for t in tasks if t["status"] != "Closed"]
    breached = [t for t in tasks if t["sla_consumed_pct"] >= 100 and t["status"] != "Closed"]
    pre_breach = [t for t in tasks if 75 <= t["sla_consumed_pct"] < 100 and t["status"] != "Closed"]
    cfo_esc = [t for t in tasks if t["escalation_level"] in ("L3", "L4", "L5") and t["status"] != "Closed"]
    closed_month = [t for t in tasks if t["status"] == "Closed"]

    entity_exp = {}
    managed_ids = {p.get("id") for p in managed}
    for p in parties:
        e = p["entity"]
        entity_exp.setdefault(e, {"entity": e, "entity_name": entity_name(e), "total": 0, "net_os": 0, "provision": 0, "net_after": 0, "parties": 0,
                                  "managed_parties": 0, "exp_90": 0, "exp_180": 0, "exp_360": 0, "exp_730": 0, "high_risk_cases": 0})
        d = entity_exp[e]
        d["total"] = add_money(d["total"], p.get("total"))
        d["parties"] += 1
        d["exp_90"] = add_money(d["exp_90"], p.get("b_91_180"), p.get("b_181_360"), p.get("b_361_730"), p.get("b_above_730"))
        d["exp_180"] = add_money(d["exp_180"], p.get("b_181_360"), p.get("b_361_730"), p.get("b_above_730"))
        d["exp_360"] = add_money(d["exp_360"], p.get("b_361_730"), p.get("b_above_730"))
        d["exp_730"] = add_money(d["exp_730"], p.get("b_above_730"))
        if p.get("id") in managed_ids:
            d["net_os"] = add_money(d["net_os"], p.get("net_os"))
            d["provision"] = add_money(d["provision"], p.get("provision"))
            d["net_after"] = add_money(d["net_after"], p.get("net_after_provision"))
            d["managed_parties"] += 1
            if p["risk_band"] in ("Very High", "Critical"): d["high_risk_cases"] += 1

    entity_list = sorted(entity_exp.values(), key=lambda x: -x["net_after"])

    bands = ["Low", "Moderate", "High", "Very High", "Critical"]
    heatmap = []
    for e in entity_list:
        row = {"entity": e["entity"], "entity_name": e["entity_name"]}
        for b in bands:
            row[b] = len([p for p in managed if p["entity"] == e["entity"] and p["risk_band"] == b])
        heatmap.append(row)

    top20 = sorted(managed, key=lambda p: -float(money(p.get("net_after_provision"))))[:20]

    sla_pack = _sla_trend_from_tasks(tasks)
    sla_trend = sla_pack["series"]

    dept_overdue = {}
    for t in tasks:
        if t["sla_consumed_pct"] >= 100 and t["status"] != "Closed":
            d = t["department"]
            dept_overdue[d] = dept_overdue.get(d, 0) + 1
    dept_overdue_list = [{"department": k, "count": v} for k, v in dept_overdue.items()]

    net_source = {
        "all": "Partywise/PPT rows where Consider/No consider = Consider (default managed portfolio)",
        "consider": "Partywise rows where Consider/No consider = Consider",
        "not_consider": "Partywise rows where Consider/No consider ≠ Consider",
    }.get(consider_mode, "Partywise Consider portfolio")

    return {
        "kpis": {
            "total_debtor_ageing": total_total,
            "net_exposure": net_os_total,
            "provision": prov_total,
            "net_after_provision": net_after,
            "exposure_90": exp_90,
            "exposure_180": exp_180,
            "exposure_360": exp_360,
            "exposure_730": exp_730,
            "open_exceptions": len(open_excs),
            "open_tasks": len(open_tasks),
            "sla_breached": len(breached),
            "pre_breach_alerts": len(pre_breach),
            "evidence_pending": sum(1 for t in tasks if not t["evidence_uploaded"] and t["status"] != "Closed"),
            "cfo_escalations": len(cfo_esc),
            "closed_month": len(closed_month),
            "high_risk_cases": len([p for p in managed if p["risk_band"] in ("Very High", "Critical")]),
            "parties_total": len(parties),
            "parties_considered": len(managed),
        },
        "entity_exposure": entity_list,
        "heatmap": heatmap,
        "top20": top20,
        "sla_trend": sla_trend,
        "sla_trend_meta": {"synthetic": sla_pack["synthetic"], "source": sla_pack["source"]},
        "dept_overdue": dept_overdue_list,
        "ageing_waterfall": [
            {"bucket": "0-30", "amount": sum_by(parties, "b_0_30")},
            {"bucket": "31-60", "amount": sum_by(parties, "b_31_60")},
            {"bucket": "61-90", "amount": sum_by(parties, "b_61_90")},
            {"bucket": "91-180", "amount": sum_by(parties, "b_91_180")},
            {"bucket": "181-360", "amount": sum_by(parties, "b_181_360")},
            {"bucket": "361-730", "amount": sum_by(parties, "b_361_730")},
            {"bucket": "Above 730", "amount": sum_by(parties, "b_above_730")},
        ],
        "portfolio": {
            "all_parties": len(parties),
            "considered_parties": len(managed),
            "gross_source": "Partywise.xlsx Total (= Main.xlsx Total)",
            "net_source": net_source,
        },
        "filters": {
            **filters,
            "options": {
                "entities": [{"code": e["code"], "name": e["name"], "region": e["region"]} for e in ENTITIES_META],
                "periods": AVAILABLE_PERIODS,
                "departments": DEPARTMENTS,
                "cost_centers": [{"code": k, "name": f"{v} region"} for k, v in COST_CENTER_REGIONS.items()],
                "consider_options": [
                    {"code": code, "name": label} for code, label in CONSIDER_FILTERS.items()
                ],
            },
        },
        "lineage": filters.get("lineage") or {
            "snapshot_id": filters.get("snapshot_id"),
            "period": filters.get("period"),
            "as_of": filters.get("as_of"),
            "formula_id": "cfo_dashboard_v1",
            "population": "parties",
            "exclusions": [],
            "live": filters.get("period") == LIVE_PERIOD and not filters.get("snapshot_missing"),
            "snapshot_missing": bool(filters.get("snapshot_missing")),
        },
    }


def _cfo_export_payload(
    entity: Optional[str] = None,
    period: Optional[str] = None,
    department: Optional[str] = None,
    cost_center: Optional[str] = None,
    consider: Optional[str] = None,
) -> Dict[str, Any]:
    dash = _build_cfo_dashboard(
        entity=entity,
        period=period,
        department=department,
        cost_center=cost_center,
        consider=consider,
    )
    kpis = dash.get("kpis") or {}
    # Prefer human-readable INR where available on nested portfolio context
    pretty = {}
    for k, v in kpis.items():
        if isinstance(v, (int, float)) and k not in (
            "open_exceptions", "open_tasks", "sla_breached", "pre_breach_alerts",
            "cfo_escalations", "closed_month", "high_risk_cases",
            "parties_total", "parties_considered", "evidence_pending",
        ):
            pretty[k] = fmt_inr(v)
        else:
            pretty[k] = v

    # Ordered tiles matching CFO Command Center UI
    kpi_tiles = [
        {"label": "Total Debtor Ageing", "value": pretty.get("total_debtor_ageing"), "sub": "Gross · all parties"},
        {"label": "Net Exposure", "value": pretty.get("net_exposure"), "sub": "Consider · after SD/prepay"},
        {"label": "Provision", "value": pretty.get("provision"), "sub": "Consider portfolio"},
        {"label": "Net After Provision", "value": pretty.get("net_after_provision"), "sub": "Consider portfolio"},
        {
            "label": "Exposure > 360d",
            "value": pretty.get("exposure_360"),
            "sub": f"{pretty.get('exposure_730')} > 730d",
        },
        {"label": "High-Risk Cases", "value": pretty.get("high_risk_cases"), "sub": "Consider · VH + Critical"},
        {"label": "Open Exceptions", "value": pretty.get("open_exceptions"), "sub": ""},
        {"label": "Open Tasks", "value": pretty.get("open_tasks"), "sub": ""},
        {"label": "SLA Breached", "value": pretty.get("sla_breached"), "sub": ""},
        {"label": "Pre-Breach Alerts", "value": pretty.get("pre_breach_alerts"), "sub": ""},
        {"label": "Evidence Pending", "value": pretty.get("evidence_pending"), "sub": ""},
        {"label": "CFO Escalations", "value": pretty.get("cfo_escalations"), "sub": ""},
    ]

    top = []
    for p in dash.get("top20") or []:
        top.append({
            "party": p.get("party"),
            "entity": p.get("entity"),
            "risk_band": p.get("risk_band"),
            "net_after_provision": p.get("net_after_provision"),
            "net_after_provision_fmt": fmt_inr(p.get("net_after_provision")),
            "ia_remark": p.get("ia_remark"),
        })
    filt = {
        "entity": entity or "",
        "period": period or "",
        "department": department or "",
        "cost_center": cost_center or "",
        "consider": consider or "",
    }

    # Same deterministic briefing the UI "Generate" path uses (use_llm=false)
    insights = _build_cfo_insights_fallback(_build_cfo_insights_context(metrics=kpis))

    return {
        "kpis": pretty,
        "kpi_tiles": kpi_tiles,
        "insights": insights,
        "priority_actions": insights.get("priority_actions") or [],
        "top_parties": top,
        "lineage": dash.get("lineage") or {},
        "filters": filt,
    }


@api.get("/exports/cfo.xlsx")
def export_cfo_xlsx(
    entity: Optional[str] = None,
    period: Optional[str] = None,
    department: Optional[str] = None,
    cost_center: Optional[str] = None,
    consider: Optional[str] = None,
    user=Depends(current_user),
):
    payload = _cfo_export_payload(entity, period, department, cost_center, consider)
    data = build_cfo_xlsx(
        kpis=payload["kpis"],
        top_parties=payload["top_parties"],
        lineage=payload["lineage"],
        filters=payload["filters"],
    )
    name = export_filename("dashboard", "xlsx")
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )


@api.get("/exports/cfo.pdf")
def export_cfo_pdf(
    entity: Optional[str] = None,
    period: Optional[str] = None,
    department: Optional[str] = None,
    cost_center: Optional[str] = None,
    consider: Optional[str] = None,
    user=Depends(current_user),
):
    payload = _cfo_export_payload(entity, period, department, cost_center, consider)
    data = build_cfo_pdf(
        kpis=payload["kpis"],
        kpi_tiles=payload.get("kpi_tiles"),
        insights=payload.get("insights"),
        priority_actions=payload.get("priority_actions"),
        top_parties=payload["top_parties"],
        lineage=payload["lineage"],
        filters=payload["filters"],
        title="OneTouch Audit - Audit Readiness",
    )
    name = export_filename("dashboard", "pdf")
    return Response(
        content=data,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )


@api.get("/search")
def global_search(q: str = "", limit: int = 25, user=Depends(current_user)):
    return search_store(STORE, q, limit=min(50, max(1, limit)))


@api.post("/notifications/{nid}/read")
def mark_notification_read(nid: str, user=Depends(current_user)):
    n = next((x for x in STORE.get("notifications") or [] if x.get("id") == nid), None)
    if not n:
        raise HTTPException(404, "Notification not found")
    n["read"] = True
    schedule_persist_phase2()
    return {"notification": n}


@api.post("/notifications/read-all")
def mark_all_notifications_read(user=Depends(current_user)):
    updated = 0
    for n in STORE.get("notifications") or []:
        if not n.get("read"):
            n["read"] = True
            updated += 1
    if updated:
        schedule_persist_phase2()
    return {"updated": updated}

@api.get("/dashboard/kpi/{kpi_key}")
def kpi_drilldown(kpi_key: str, entity: Optional[str] = None):
    if kpi_key not in VALID_KPI_KEYS:
        raise HTTPException(404, f"Unknown KPI: {kpi_key}")
    try:
        return build_kpi_drilldown(
            kpi_key,
            STORE["parties"],
            STORE["exceptions"],
            STORE["tasks"],
            ENTITY_NAMES,
            fmt_inr,
            entity=entity,
        )
    except ValueError as e:
        raise HTTPException(400, str(e))


@api.get("/dashboard/heatmap/drill")
def heatmap_drill(entity: Optional[str] = None, band: Optional[str] = None):
    if not entity and not band:
        raise HTTPException(400, "Provide entity and/or band")
    try:
        return build_heatmap_drilldown(
            STORE["parties"],
            ENTITY_NAMES,
            fmt_inr,
            entity=entity,
            band=band,
        )
    except ValueError as e:
        raise HTTPException(400, str(e))

# ---------------- API: Parties / Ageing ----------------
@api.get("/parties")
async def list_parties(
    entity: Optional[str] = None,
    risk: Optional[str] = None,
    risk_high: Optional[int] = None,
    search: Optional[str] = None,
    limit: int = 500,
    user=Depends(current_user),
):
    await maybe_refresh_before_read(db, STORE)
    items = filter_by_entity(STORE["parties"], user, party_entity_code)
    if entity:
        # Accept code or full name (heatmap / related links)
        name = ENTITY_NAMES.get(entity)
        items = [
            p for p in items
            if p["entity"] == entity
            or p.get("entity_name") == entity
            or (name and (p["entity"] == name or p.get("entity_name") == name))
            or ENTITY_NAMES.get(p["entity"]) == entity
        ]
    if risk_high:
        items = [p for p in items if p["risk_band"] in ("Very High", "Critical")]
    elif risk:
        bands = [b.strip() for b in risk.split(",") if b.strip()]
        if len(bands) > 1:
            items = [p for p in items if p["risk_band"] in bands]
        else:
            items = [p for p in items if p["risk_band"] == risk]
    if search:
        s = search.lower()
        items = [p for p in items if s in (p["party"] or "").lower() or s in (p["entity"] or "").lower() or s in (p.get("entity_name") or "").lower() or s in str(p.get("tcode", "")).lower()]
    return {
        "items": items[:limit],
        "total": len(items),
        "entity_scope": sorted(allowed_entities(user)) if allowed_entities(user) is not None else None,
    }

@api.get("/parties/{pid}")
def get_party(pid: str, user=Depends(current_user)):
    p = next((p for p in STORE["parties"] if p["id"] == pid), None)
    if not p: raise HTTPException(404, "Party not found")
    try:
        assert_entity_access(p, user, party_entity_code)
    except PermissionError as e:
        raise HTTPException(403, str(e))
    related_excs = [e for e in STORE["exceptions"] if e["party_id"] == pid]
    related_tasks = [t for t in STORE["tasks"] if t["party_id"] == pid]
    return {"party": p, "exceptions": related_excs, "tasks": related_tasks}

@api.get("/entities")
def list_entities(user=Depends(current_user)):
    parties = filter_by_entity(STORE["parties"], user, party_entity_code)
    scope = allowed_entities(user)
    out = []
    for em in ENTITIES_META:
        if scope is not None and em["code"] not in scope:
            continue
        ep = [p for p in parties if party_entity_code(p) == em["code"]]
        if not ep: continue
        out.append({
            **em,
            "parties_count": len(ep),
            "total": sum_by(ep, "total"),
            "net_os": sum_by(ep, "net_os"),
            "provision": sum_by(ep, "provision"),
            "net_after_provision": sum_by(ep, "net_after_provision"),
            "exp_90": sum(((p.get("b_91_180", 0) or 0) + (p.get("b_181_360", 0) or 0) + (p.get("b_361_730", 0) or 0) + (p.get("b_above_730", 0) or 0)) for p in ep),
            "high_risk": len([p for p in ep if p["risk_band"] in ("Very High", "Critical")]),
        })
    return {"items": out, "entity_scope": sorted(scope) if scope is not None else None}

@api.get("/ageing/summary")
def ageing_summary():
    parties = STORE["parties"]
    return {
        "buckets": [
            {"bucket": "0-30", "amount": sum_by(parties, "b_0_30"), "count": sum(1 for p in parties if (p.get("b_0_30", 0) or 0) > 0)},
            {"bucket": "31-60", "amount": sum_by(parties, "b_31_60"), "count": sum(1 for p in parties if (p.get("b_31_60", 0) or 0) > 0)},
            {"bucket": "61-90", "amount": sum_by(parties, "b_61_90"), "count": sum(1 for p in parties if (p.get("b_61_90", 0) or 0) > 0)},
            {"bucket": "91-180", "amount": sum_by(parties, "b_91_180"), "count": sum(1 for p in parties if (p.get("b_91_180", 0) or 0) > 0)},
            {"bucket": "181-360", "amount": sum_by(parties, "b_181_360"), "count": sum(1 for p in parties if (p.get("b_181_360", 0) or 0) > 0)},
            {"bucket": "361-730", "amount": sum_by(parties, "b_361_730"), "count": sum(1 for p in parties if (p.get("b_361_730", 0) or 0) > 0)},
            {"bucket": "Above 730", "amount": sum_by(parties, "b_above_730"), "count": sum(1 for p in parties if (p.get("b_above_730", 0) or 0) > 0)},
        ]
    }

# ---------------- API: Controls ----------------
@api.get("/controls/library")
def control_library():
    items = []
    for c in STORE["controls"]:
        defn = get_control_definition(c["id"])
        row = dict(c)
        if defn:
            row["version"] = defn.get("version")
            row["executable"] = True
            row["population"] = defn.get("population")
            row["formula"] = defn.get("formula")
        else:
            row["version"] = None
            row["executable"] = False
            row["population"] = None
            row["formula"] = None
        items.append(row)
    return {
        "items": items,
        "executable_count": len(list_executable_definitions()),
        "engine_version": "1.0.0",
    }

@api.post("/controls/run")
async def run_controls(
    user=Depends(current_user),
    idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key"),
):
    from idempotency import scoped_idempotency_key, get_idempotent_response, put_idempotent_response
    
    # Check idempotency (Loop 22)
    scoped = scoped_idempotency_key("controls_run", user.get("email", "system"), idempotency_key) if idempotency_key else None
    if scoped:
        cached = await get_idempotent_response(db, scoped)
        if cached is not None:
            return cached
    
    parties = STORE.get("parties") or []
    snaps = STORE.get("period_snapshots") or {}
    prior_parties: List[Dict[str, Any]] = []
    prior_period = None
    for cand in ("2026-01", "2025-12"):
        doc = snaps.get(cand) if isinstance(snaps, dict) else None
        if isinstance(doc, dict) and (doc.get("parties") or []):
            prior_parties = list(doc.get("parties") or [])
            prior_period = cand
            break
    pack = STORE.get("reporting_pack") or {}
    ctx = {
        "tasks": STORE.get("tasks") or [],
        "exceptions": STORE.get("exceptions") or [],
        "prior_parties": prior_parties,
        "prior_period": prior_period,
        "expected_party_count": pack.get("party_count"),
        "pack_source": pack.get("source"),
        "provision_approvals": STORE.get("provision_recommendations") or [],
        "evidence": STORE.get("evidence") or [],
    }
    results, summary = execute_library(
        STORE.get("controls") or CONTROL_LIBRARY,
        parties,
        actor=user.get("email", "system"),
        ctx=ctx,
    )
    STORE["control_runs"].extend(results)
    # Cap in-memory history (~5 full library runs × ~48 controls).
    max_control_runs = 240
    if len(STORE["control_runs"]) > max_control_runs:
        STORE["control_runs"] = STORE["control_runs"][-max_control_runs:]
    STORE["audit_trail"].append({
        "id": f"AT-{len(STORE['audit_trail'])+1:05d}",
        "event": "Controls Re-Run",
        "actor": user.get("email", "system"),
        "at": datetime.now(timezone.utc).isoformat(),
        "details": (
            f"engine={summary['engine_version']} executed={summary['executed']} "
            f"not_executable={summary['not_executable']} failed_rows={summary['total_failed']}"
        ),
    })
    schedule_persist_phase2()
    # Slim POST payload: omit failed_records (kept in STORE for GET /controls/runs).
    slim_runs = [
        {k: v for k, v in r.items() if k != "failed_records"}
        for r in results
    ]
    response = {
        "status": "ok",
        "summary": summary,
        "runs": slim_runs,
        "total_failed": summary["total_failed"],
    }
    
    # Store idempotent response
    if scoped:
        await put_idempotent_response(db, scoped, response, ttl_hours=24)
    
    return response

@api.get("/controls/runs")
def control_runs(control_id: Optional[str] = None):
    runs = STORE["control_runs"]
    if control_id: runs = [r for r in runs if r["control_id"] == control_id]
    # Slim list payload — full failed_records available via GET /controls/runs/{run_id}
    items = sorted(runs, key=lambda x: x["run_at"], reverse=True)[:200]
    return {"items": [{k: v for k, v in r.items() if k != "failed_records"} for r in items]}

@api.get("/controls/failed")
def failed_controls():
    grouped = {}
    for e in STORE["exceptions"]:
        cid = e["control_id"]
        grouped.setdefault(cid, {"control_id": cid, "control_title": e["control_title"], "group": e["control_group"], "count": 0, "exposure": 0})
        grouped[cid]["count"] += 1
        grouped[cid]["exposure"] += e["net_after_provision"]
    items = sorted(grouped.values(), key=lambda x: -x["count"])
    return {"items": items}


def _slim_control_run(run: Dict[str, Any]) -> Dict[str, Any]:
    """List/summary view — omit bulky failed_records arrays."""
    return {k: v for k, v in run.items() if k != "failed_records"}


@api.get("/controls/{control_id}")
def control_detail(control_id: str):
    """Drill-down for one control: definition, run history, exceptions, latest failures."""
    lib = next((c for c in (STORE.get("controls") or CONTROL_LIBRARY) if c.get("id") == control_id), None)
    if not lib:
        raise HTTPException(404, f"Control {control_id} not found")
    defn = get_control_definition(control_id)
    control = dict(lib)
    if defn:
        control.update({
            "version": defn.get("version"),
            "executable": bool(defn.get("executable")),
            "population": defn.get("population"),
            "formula": defn.get("formula"),
            "tolerance": defn.get("tolerance"),
            "owner": defn.get("owner"),
            "mode": defn.get("mode"),
            "blocked_reason": defn.get("blocked_reason"),
        })
    else:
        control.update({
            "version": None,
            "executable": False,
            "population": None,
            "formula": None,
            "tolerance": None,
            "owner": None,
            "mode": None,
            "blocked_reason": "Evaluator not yet implemented for this control ID",
        })

    runs_raw = sorted(
        [r for r in (STORE.get("control_runs") or []) if r.get("control_id") == control_id],
        key=lambda x: x.get("run_at") or "",
        reverse=True,
    )
    latest = runs_raw[0] if runs_raw else None
    exceptions = [
        e for e in (STORE.get("exceptions") or [])
        if e.get("control_id") == control_id
    ]
    exceptions = sorted(exceptions, key=lambda e: -(e.get("net_after_provision") or 0))[:100]
    failed_records = list((latest or {}).get("failed_records") or [])[:200]
    return {
        "control": control,
        "latest_run": _slim_control_run(latest) if latest else None,
        "runs": [_slim_control_run(r) for r in runs_raw[:50]],
        "failed_records": failed_records,
        "exceptions": exceptions,
        "summary": {
            "run_count": len(runs_raw),
            "exception_count": sum(1 for e in (STORE.get("exceptions") or []) if e.get("control_id") == control_id),
            "latest_failed": (latest or {}).get("failed") or 0,
            "latest_tested": (latest or {}).get("tested") or 0,
            "latest_passed": (latest or {}).get("passed") or 0,
            "monetary_exposure": (latest or {}).get("monetary_exposure") or 0,
        },
    }


@api.get("/controls/runs/{run_id}")
def control_run_detail(run_id: str):
    """Drill-down for one control run including failed records."""
    run = next((r for r in (STORE.get("control_runs") or []) if r.get("id") == run_id), None)
    if not run:
        raise HTTPException(404, f"Control run {run_id} not found")
    cid = run.get("control_id")
    lib = next((c for c in (STORE.get("controls") or CONTROL_LIBRARY) if c.get("id") == cid), None)
    defn = get_control_definition(cid) if cid else None
    control = dict(lib) if lib else {"id": cid, "title": run.get("control_title"), "group": run.get("control_group"), "severity": run.get("severity")}
    if defn:
        control.update({
            "version": defn.get("version"),
            "executable": bool(defn.get("executable")),
            "population": defn.get("population"),
            "formula": defn.get("formula"),
            "tolerance": defn.get("tolerance"),
            "owner": defn.get("owner"),
        })
    exceptions = [
        e for e in (STORE.get("exceptions") or [])
        if e.get("control_id") == cid
    ][:50]
    return {
        "run": run,
        "control": control,
        "failed_records": list(run.get("failed_records") or [])[:200],
        "exceptions": exceptions,
    }

# ---------------- API: Exceptions ----------------
@api.get("/exceptions")
def list_exceptions(
    severity: Optional[str] = None,
    entity: Optional[str] = None,
    status: Optional[str] = None,
    control_id: Optional[str] = None,
    control_title: Optional[str] = None,
    limit: int = 500,
):
    items = STORE["exceptions"]
    if severity: items = [e for e in items if e["severity"] == severity]
    if entity: items = [e for e in items if e["entity"] == entity]
    if status: items = [e for e in items if e["status"] == status]
    if control_id: items = [e for e in items if e.get("control_id") == control_id]
    if control_title: items = [e for e in items if e.get("control_title") == control_title]
    return {"items": items[:limit], "total": len(items)}

@api.get("/exceptions/{eid}")
def get_exception(eid: str):
    e = next((e for e in STORE["exceptions"] if e["id"] == eid), None)
    if not e: raise HTTPException(404)
    tasks = [t for t in STORE["tasks"] if t["exception_id"] == eid]
    return {"exception": e, "tasks": tasks}


class ExceptionPatchIn(BaseModel):
    status: Optional[str] = None
    note: Optional[str] = None
    expected_version: Optional[int] = None


@api.patch("/exceptions/{eid}")
def patch_exception(eid: str, body: ExceptionPatchIn, user=Depends(current_user)):
    e = next((x for x in STORE["exceptions"] if x["id"] == eid), None)
    if not e:
        raise HTTPException(404, "Exception not found")
    ensure_version(e)
    try:
        check_expected_version(e, body.expected_version)
    except ValueError as exc:
        raise HTTPException(
            409,
            detail={
                "code": "version_conflict",
                "message": str(exc),
                "current_version": int(e.get("_version") or 1),
                "expected_version": body.expected_version,
            },
        )
    if body.status:
        e["status"] = body.status
    if body.note is not None:
        e["resolution_note"] = body.note
    bump_version(e)
    STORE["audit_trail"].append({
        "id": f"AT-{len(STORE['audit_trail'])+1:05d}",
        "event": "Exception Updated",
        "actor": user.get("email"),
        "at": datetime.now(timezone.utc).isoformat(),
        "details": f"{eid} status={e.get('status')} v={e.get('_version')}",
    })
    schedule_persist_phase2()
    return {"exception": e}

# ---------------- API: Tasks ----------------
@api.get("/dashboard/tasks")
def task_management_dashboard(user=Depends(current_user)):
    """Dedicated Task Management Dashboard payload (KPIs + work queues)."""
    tasks = STORE.get("tasks") or []
    open_tasks = [t for t in tasks if t.get("status") != "Closed"]
    closed = [t for t in tasks if t.get("status") == "Closed"]
    in_review = [t for t in tasks if t.get("status") == "In Review"]
    breached = [t for t in open_tasks if (t.get("sla_consumed_pct") or 0) >= 100]
    pre_breach = [t for t in open_tasks if 75 <= (t.get("sla_consumed_pct") or 0) < 100]
    critical_breach = [t for t in open_tasks if (t.get("sla_consumed_pct") or 0) >= 150]
    on_track = [t for t in open_tasks if (t.get("sla_consumed_pct") or 0) < 50]
    warning = [t for t in open_tasks if 50 <= (t.get("sla_consumed_pct") or 0) < 75]
    evidence_pending = [t for t in open_tasks if not (t.get("evidence_uploaded") or [])]
    cfo_esc = [t for t in open_tasks if t.get("escalation_level") in ("L3", "L4", "L5")]
    p1 = [t for t in open_tasks if t.get("priority") == "P1"]
    uid = (user or {}).get("id")
    my_open = [t for t in open_tasks if t.get("current_owner") == uid] if uid else []

    def slim(t: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "id": t.get("id"),
            "title": t.get("title"),
            "party": t.get("party"),
            "entity": t.get("entity"),
            "department": t.get("department"),
            "priority": t.get("priority"),
            "severity": t.get("severity"),
            "status": t.get("status"),
            "sla_consumed_pct": t.get("sla_consumed_pct"),
            "escalation_level": t.get("escalation_level"),
            "current_owner": t.get("current_owner"),
            "due_date": t.get("due_date"),
        }

    def top_by_sla(rows: List[Dict[str, Any]], n: int = 12) -> List[Dict[str, Any]]:
        ranked = sorted(rows, key=lambda t: -(float(t.get("sla_consumed_pct") or 0)))
        return [slim(t) for t in ranked[:n]]

    by_dept: Dict[str, Dict[str, int]] = {}
    for t in open_tasks:
        d = t.get("department") or "Unassigned"
        row = by_dept.setdefault(d, {"department": d, "open": 0, "breached": 0, "pre_breach": 0, "p1": 0})
        row["open"] += 1
        pct = float(t.get("sla_consumed_pct") or 0)
        if pct >= 100:
            row["breached"] += 1
        elif pct >= 75:
            row["pre_breach"] += 1
        if t.get("priority") == "P1":
            row["p1"] += 1
    dept_breakdown = sorted(by_dept.values(), key=lambda r: (-r["breached"], -r["open"]))

    by_priority = []
    for pri in ("P1", "P2", "P3"):
        subset = [t for t in open_tasks if t.get("priority") == pri]
        by_priority.append({
            "priority": pri,
            "open": len(subset),
            "breached": len([t for t in subset if (t.get("sla_consumed_pct") or 0) >= 100]),
            "pre_breach": len([t for t in subset if 75 <= (t.get("sla_consumed_pct") or 0) < 100]),
        })

    by_status = [
        {"status": "Open", "count": len([t for t in tasks if t.get("status") == "Open"])},
        {"status": "In Review", "count": len(in_review)},
        {"status": "Closed", "count": len(closed)},
    ]

    return {
        "kpis": {
            "open_tasks": len(open_tasks),
            "my_tasks": len(my_open),
            "in_review": len(in_review),
            "closed": len(closed),
            "sla_breached": len(breached),
            "pre_breach": len(pre_breach),
            "critical_breach": len(critical_breach),
            "on_track": len(on_track),
            "warning": len(warning),
            "evidence_pending": len(evidence_pending),
            "cfo_escalations": len(cfo_esc),
            "p1_open": len(p1),
            "total": len(tasks),
        },
        "by_department": dept_breakdown[:12],
        "by_priority": by_priority,
        "by_status": by_status,
        "queues": {
            "overdue": top_by_sla(breached),
            "pre_breach": top_by_sla(pre_breach),
            "escalations": top_by_sla(cfo_esc),
            "evidence_pending": top_by_sla(evidence_pending),
            "my_tasks": top_by_sla(my_open),
        },
        "views": [
            {"label": "My Tasks", "path": "/tasks/my", "count": len(my_open)},
            {"label": "All Open", "path": "/tasks", "count": len(open_tasks)},
            {"label": "Overdue", "path": "/tasks/overdue", "count": len(breached)},
            {"label": "Delegate Board", "path": "/tasks/delegate-board", "count": None},
            {"label": "SLA Tracker", "path": "/sla", "count": None},
            {"label": "Escalation Center", "path": "/escalation", "count": len(cfo_esc)},
            {"label": "Approvals", "path": "/approvals", "count": None},
            {"label": "Closed", "path": "/tasks/closed", "count": len(closed)},
        ],
    }


@api.get("/tasks")
def list_tasks(status: Optional[str] = None, priority: Optional[str] = None,
               department: Optional[str] = None, owner: Optional[str] = None,
               sla: Optional[str] = None, escalation: Optional[str] = None,
               evidence: Optional[str] = None, limit: int = 500):
    items = STORE["tasks"]
    if status: items = [t for t in items if t["status"] == status]
    if priority: items = [t for t in items if t["priority"] == priority]
    if department: items = [t for t in items if t["department"] == department]
    if owner: items = [t for t in items if t["current_owner"] == owner]
    if sla == "breached": items = [t for t in items if t["sla_consumed_pct"] >= 100]
    if sla == "pre_breach": items = [t for t in items if 75 <= t["sla_consumed_pct"] < 100 and t["status"] != "Closed"]
    if sla == "overdue": items = [t for t in items if t["sla_consumed_pct"] >= 100 and t["status"] != "Closed"]
    if escalation in ("L3+", "cfo"):
        items = [t for t in items if t.get("escalation_level") in ("L3", "L4", "L5") and t["status"] != "Closed"]
    elif escalation:
        items = [t for t in items if t.get("escalation_level") == escalation]
    if evidence == "pending":
        items = [t for t in items if not (t.get("evidence_uploaded") or []) and t["status"] != "Closed"]
    return {"items": items[:limit], "total": len(items)}

@api.get("/tasks/{tid}")
def get_task(tid: str):
    t = next((t for t in STORE["tasks"] if t["id"] == tid), None)
    if not t: raise HTTPException(404)
    excs = [e for e in STORE["exceptions"] if e["id"] == t["exception_id"]]
    comments = [c for c in STORE["comments"] if c["task_id"] == tid]
    evidence = [ev for ev in STORE["evidence"] if ev["task_id"] == tid]
    trail = [a for a in STORE["audit_trail"] if a.get("task_id") == tid]
    return {"task": t, "exception": excs[0] if excs else None, "comments": comments, "evidence": evidence, "audit_trail": trail}

class TaskUpdate(BaseModel):
    status: Optional[str] = None
    delegate: Optional[str] = None
    team_lead: Optional[str] = None
    department_head: Optional[str] = None
    priority: Optional[str] = None
    notes: Optional[str] = None
    expected_version: Optional[int] = None

@api.patch("/tasks/{tid}")
def update_task(tid: str, body: TaskUpdate, user=Depends(current_user)):
    t = next((t for t in STORE["tasks"] if t["id"] == tid), None)
    if not t: raise HTTPException(404)
    current_ver = int(t.get("_version") or 0)
    if body.expected_version is not None and body.expected_version != current_ver:
        raise HTTPException(
            409,
            detail={
                "code": "version_conflict",
                "message": "Task was modified by another request",
                "current_version": current_ver,
                "expected_version": body.expected_version,
            },
        )
    updates = body.dict(exclude_none=True)
    updates.pop("expected_version", None)
    for k, v in updates.items():
        if k == "notes": continue
        t[k] = v
    if updates.get("delegate"): t["current_owner"] = updates["delegate"]
    if updates.get("status") == "Closed":
        t["closed_at"] = datetime.now(timezone.utc).isoformat()
    t["_version"] = current_ver + 1
    STORE["audit_trail"].append({"id": f"AT-{len(STORE['audit_trail'])+1:05d}", "event": "Task Updated",
                                   "task_id": tid, "actor": user["email"], "at": datetime.now(timezone.utc).isoformat(),
                                   "details": json.dumps(updates)})
    schedule_persist_phase2()
    return {"task": t}

class AssignIn(BaseModel):
    delegate: Optional[str] = None
    team_lead: Optional[str] = None
    department_head: Optional[str] = None
    note: Optional[str] = None

@api.post("/tasks/{tid}/assign")
async def assign_task(
    tid: str,
    body: AssignIn,
    user=Depends(current_user),
    idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key"),
):
    scoped = f"assign:{tid}:{idempotency_key}" if idempotency_key else None
    if scoped:
        cached = await get_idempotent_response(db, scoped)
        if cached is not None:
            return cached
    t = next((t for t in STORE["tasks"] if t["id"] == tid), None)
    if not t: raise HTTPException(404)
    ensure_version(t)
    chain = []
    if body.department_head:
        t["department_head"] = body.department_head; chain.append(f"DH→{body.department_head}")
    if body.team_lead:
        t["team_lead"] = body.team_lead; chain.append(f"TL→{body.team_lead}")
    if body.delegate:
        t["delegate"] = body.delegate
        t["current_owner"] = body.delegate
        chain.append(f"DEL→{body.delegate}")
    bump_version(t)
    STORE["audit_trail"].append({"id": f"AT-{len(STORE['audit_trail'])+1:05d}", "event": "Task Assigned",
                                   "task_id": tid, "actor": user["email"], "at": datetime.now(timezone.utc).isoformat(),
                                   "details": " | ".join(chain) + (f" — {body.note}" if body.note else "")})
    schedule_persist_phase2()
    result = {"task": t}
    if scoped:
        await put_idempotent_response(db, scoped, result)
    return result

class EscalateIn(BaseModel):
    reason: str
    target_level: Optional[str] = "L3"

@api.post("/tasks/{tid}/escalate")
async def escalate_task(
    tid: str,
    body: EscalateIn,
    user=Depends(current_user),
    idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key"),
):
    if idempotency_key:
        scoped = f"escalate:{tid}:{idempotency_key}"
        cached = await get_idempotent_response(db, scoped)
        if cached is not None:
            return cached
    t = next((t for t in STORE["tasks"] if t["id"] == tid), None)
    if not t:
        raise HTTPException(404)
    ensure_version(t)
    t["escalation_level"] = body.target_level or "L3"
    bump_version(t)
    STORE["audit_trail"].append({"id": f"AT-{len(STORE['audit_trail'])+1:05d}", "event": "Task Escalated",
                                   "task_id": tid, "actor": user["email"], "at": datetime.now(timezone.utc).isoformat(),
                                   "details": f"Escalated to {t['escalation_level']}: {body.reason}"})
    STORE["notifications"].append({"id": f"NOT-{len(STORE['notifications'])+1:05d}", "type": "Escalation",
                                    "task_id": tid, "severity": t["severity"],
                                    "title": f"Escalated {t['party'][:40]} → {t['escalation_level']}",
                                    "recipients": ["Department Head", "CFO"], "created_at": datetime.now(timezone.utc).isoformat(), "read": False})
    schedule_persist_phase2()
    out = {"task": t}
    if idempotency_key:
        await put_idempotent_response(db, f"escalate:{tid}:{idempotency_key}", out, ttl_hours=24)
    return out

class CommentIn(BaseModel):
    body: str

@api.post("/tasks/{tid}/comments")
async def add_comment(
    tid: str,
    body: CommentIn,
    user=Depends(current_user),
    idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key"),
):
    if idempotency_key:
        cached = await get_idempotent_response(db, f"comment:{tid}:{idempotency_key}")
        if cached is not None:
            return cached
    c = {"id": f"CMT-{len(STORE['comments'])+1:05d}", "task_id": tid, "author": user["name"],
         "author_role": user["role"], "body": body.body, "at": datetime.now(timezone.utc).isoformat(),
         "_version": 1}
    STORE["comments"].append(c)
    t = next((t for t in STORE["tasks"] if t["id"] == tid), None)
    if t:
        t["comments_count"] = t.get("comments_count", 0) + 1
        ensure_version(t)
        bump_version(t)
    STORE["audit_trail"].append({"id": f"AT-{len(STORE['audit_trail'])+1:05d}", "event": "Comment Added",
                                   "task_id": tid, "actor": user["email"], "at": c["at"], "details": body.body[:200]})
    schedule_persist_phase2()
    result = {"comment": c}
    if idempotency_key:
        await put_idempotent_response(db, f"comment:{tid}:{idempotency_key}", result)
    return result

# ---------------- API: Evidence ----------------
class EvidenceIn(BaseModel):
    name: str
    doc_type: str
    note: Optional[str] = None
    extract_id: Optional[str] = None

@api.post("/tasks/{tid}/evidence")
async def upload_evidence(
    tid: str,
    body: EvidenceIn,
    user=Depends(current_user),
    idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key"),
):
    """Metadata-only evidence register (no file bytes). Prefer /evidence/file for vaulted uploads."""
    scoped = f"evidence:{tid}:{idempotency_key}" if idempotency_key else None
    if scoped:
        cached = await get_idempotent_response(db, scoped)
        if cached is not None:
            return cached
    t = next((t for t in STORE["tasks"] if t["id"] == tid), None)
    if not t: raise HTTPException(404)
    ev = {"id": f"EVD-{len(STORE['evidence'])+1:05d}", "task_id": tid, "name": body.name,
          "doc_type": body.doc_type, "note": body.note or "", "uploaded_by": user["name"],
          "uploaded_at": datetime.now(timezone.utc).isoformat(),
          "ai_review": None, "sufficiency_score": None, "extract_id": None, "structured": None,
          "vaulted": False, "sha256": None, "object_key": None, "custody_chain": [],
          "_version": 1}
    if body.extract_id:
        link_extract_to_evidence(STORE, evidence=ev, extract_id=body.extract_id)
    append_custody(ev, new_custody_event(
        action="metadata_registered",
        actor=user.get("email") or user.get("name") or "unknown",
        details=f"{body.doc_type}: {body.name} (no file bytes)",
    ))
    STORE["evidence"].append(ev)
    t.setdefault("evidence_uploaded", []).append(ev["id"])
    STORE["audit_trail"].append({"id": f"AT-{len(STORE['audit_trail'])+1:05d}", "event": "Evidence Uploaded",
                                   "task_id": tid, "actor": user["email"], "at": ev["uploaded_at"], "details": f"{body.doc_type}: {body.name}"})
    schedule_persist_phase2()
    result = {"evidence": ev}
    if scoped:
        await put_idempotent_response(db, scoped, result)
    return result


@api.post("/tasks/{tid}/evidence/file")
async def upload_evidence_file(
    tid: str,
    file: UploadFile = File(...),
    doc_type: str = Form("Other"),
    note: Optional[str] = Form(None),
    user=Depends(current_user),
    idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key"),
):
    """Upload evidence file bytes to MinIO/local vault with SHA-256 + CoC."""
    scoped = f"evidence_file:{tid}:{idempotency_key}" if idempotency_key else None
    if scoped:
        cached = await get_idempotent_response(db, scoped)
        if cached is not None:
            return cached
    t = next((t for t in STORE["tasks"] if t["id"] == tid), None)
    if not t:
        raise HTTPException(404, "Task not found")
    raw = await file.read()
    if not raw:
        raise HTTPException(400, "Empty file")
    if len(raw) > 25 * 1024 * 1024:
        raise HTTPException(413, "File too large (max 25MB)")
    evid = f"EVD-{len(STORE['evidence'])+1:05d}"
    filename = file.filename or "upload.bin"
    content_type = file.content_type or "application/octet-stream"
    try:
        stored = put_object(
            evidence_id=evid,
            filename=filename,
            data=raw,
            content_type=content_type,
        )
    except Exception as exc:  # noqa: BLE001
        logging.exception("Evidence vault put failed")
        raise HTTPException(503, f"Evidence vault unavailable: {exc}") from exc

    actor = user.get("email") or user.get("name") or "unknown"
    ev = {
        "id": evid,
        "task_id": tid,
        "name": filename,
        "doc_type": doc_type,
        "note": note or "",
        "uploaded_by": user.get("name"),
        "uploaded_at": datetime.now(timezone.utc).isoformat(),
        "ai_review": None,
        "sufficiency_score": None,
        "extract_id": None,
        "structured": None,
        "vaulted": True,
        "sha256": stored["sha256"],
        "size": stored["size"],
        "content_type": stored["content_type"],
        "object_key": stored["object_key"],
        "storage_backend": stored["backend"],
        "bucket": stored.get("bucket"),
        "custody_chain": [],
        "_version": 1,
    }
    append_custody(ev, new_custody_event(
        action="uploaded",
        actor=actor,
        details=f"Stored via {stored['backend']} key={stored['object_key']}",
        sha256=stored["sha256"],
        ok=True,
    ))
    STORE["evidence"].append(ev)
    t.setdefault("evidence_uploaded", []).append(ev["id"])
    STORE["audit_trail"].append({
        "id": f"AT-{len(STORE['audit_trail'])+1:05d}",
        "event": "Evidence File Uploaded",
        "task_id": tid,
        "actor": actor,
        "at": ev["uploaded_at"],
        "details": f"{doc_type}: {filename} sha256={stored['sha256'][:16]}…",
    })
    schedule_persist_phase2()
    result = {"evidence": ev}
    if scoped:
        await put_idempotent_response(db, scoped, result)
    return result


@api.get("/evidence/vault/status")
def evidence_vault_status(user=Depends(current_user)):
    return vault_status()


@api.get("/evidence/{evid}")
def get_evidence(evid: str, user=Depends(current_user)):
    ev = next((e for e in STORE["evidence"] if e["id"] == evid), None)
    if not ev:
        raise HTTPException(404, "Evidence not found")
    return {"evidence": ev}


@api.get("/evidence/{evid}/custody")
def get_evidence_custody(evid: str, user=Depends(current_user)):
    ev = next((e for e in STORE["evidence"] if e["id"] == evid), None)
    if not ev:
        raise HTTPException(404, "Evidence not found")
    return {
        "evidence_id": evid,
        "sha256": ev.get("sha256"),
        "vaulted": bool(ev.get("vaulted")),
        "custody_chain": list(ev.get("custody_chain") or []),
    }


@api.get("/evidence/{evid}/download")
def download_evidence(evid: str, user=Depends(current_user)):
    ev = next((e for e in STORE["evidence"] if e["id"] == evid), None)
    if not ev:
        raise HTTPException(404, "Evidence not found")
    if not ev.get("vaulted") or not ev.get("object_key"):
        raise HTTPException(404, "No vaulted file for this evidence record")
    actor = user.get("email") or user.get("name") or "unknown"
    try:
        data = get_and_verify(
            ev["object_key"],
            ev.get("sha256") or "",
            backend=ev.get("storage_backend"),
            bucket=ev.get("bucket"),
        )
    except FileNotFoundError as exc:
        append_custody(ev, new_custody_event(
            action="download_failed",
            actor=actor,
            details=str(exc),
            sha256=ev.get("sha256"),
            ok=False,
        ))
        schedule_persist_phase2()
        raise HTTPException(404, "Evidence object missing from vault") from exc
    except HashMismatchError as exc:
        append_custody(ev, new_custody_event(
            action="hash_mismatch",
            actor=actor,
            details=f"expected={exc.expected} actual={exc.actual}",
            sha256=ev.get("sha256"),
            ok=False,
        ))
        schedule_persist_phase2()
        raise HTTPException(
            status_code=409,
            detail={
                "code": "hash_mismatch",
                "message": "Stored file SHA-256 does not match registered digest",
                "expected": exc.expected,
                "actual": exc.actual,
            },
        ) from exc

    append_custody(ev, new_custody_event(
        action="downloaded",
        actor=actor,
        details="Integrity verified",
        sha256=ev.get("sha256"),
        ok=True,
    ))
    schedule_persist_phase2()
    headers = {
        "Content-Disposition": f'attachment; filename="{ev.get("name") or evid}"',
        "X-Content-SHA256": ev.get("sha256") or "",
    }
    return Response(
        content=data,
        media_type=ev.get("content_type") or "application/octet-stream",
        headers=headers,
    )


@api.post("/evidence/{evid}/ai-review")
async def ai_review_evidence(evid: str, user=Depends(current_user)):
    ev = next((e for e in STORE["evidence"] if e["id"] == evid), None)
    if not ev: raise HTTPException(404)
    t = next((t for t in STORE["tasks"] if t["id"] == ev["task_id"]), None)
    result = await mistral_evidence_review(ev, t)
    ev["ai_review"] = result["narrative"]
    ev["sufficiency_score"] = result["score"]
    ev["ai_provenance"] = result.get("provenance")
    if t:
        scores = [e["sufficiency_score"] for e in STORE["evidence"] if e["task_id"] == t["id"] and e["sufficiency_score"] is not None]
        t["evidence_sufficiency_score"] = int(sum(scores)/len(scores)) if scores else 0
    src = (result.get("provenance") or {}).get("source", "unknown")
    STORE["audit_trail"].append({"id": f"AT-{len(STORE['audit_trail'])+1:05d}", "event": "AI Evidence Review",
                                   "task_id": ev["task_id"], "actor": "AI", "at": datetime.now(timezone.utc).isoformat(),
                                   "details": f"Score {result['score']} [{src}] — {result['narrative'][:150]}"})
    schedule_persist_phase2()
    return {"evidence": ev, "provenance": result.get("provenance")}

# ---------------- API: SLA & Escalation ----------------
@api.get("/sla/status")
def sla_status():
    tasks = STORE["tasks"]
    return {
        "total": len(tasks),
        "on_track": len([t for t in tasks if t["sla_consumed_pct"] < 50 and t["status"] != "Closed"]),
        "warning": len([t for t in tasks if 50 <= t["sla_consumed_pct"] < 75 and t["status"] != "Closed"]),
        "pre_breach": len([t for t in tasks if 75 <= t["sla_consumed_pct"] < 100 and t["status"] != "Closed"]),
        "breached": len([t for t in tasks if t["sla_consumed_pct"] >= 100 and t["status"] != "Closed"]),
        "critical_breach": len([t for t in tasks if t["sla_consumed_pct"] >= 150 and t["status"] != "Closed"]),
        "closed": len([t for t in tasks if t["status"] == "Closed"]),
        "rules": STORE["sla_rules"],
        "matrix": STORE["escalation_matrix"],
    }

@api.post("/sla/run-monitor")
async def run_sla_monitor(user=Depends(current_user)):
    """Enqueue + process SLA monitor via durable outbox (at-most-once)."""
    outcome = await _run_outbox_job(
        JOB_SLA_MONITOR,
        actor=user.get("email") or "user",
        payload={"source": "api"},
    )
    result = outcome.get("result") or {}
    return {
        "triggered": result.get("triggered", 0),
        "touched": result.get("touched"),
        "job_id": outcome.get("job_id"),
        "status": outcome.get("status"),
        "skipped": bool(result.get("skipped")),
        "outbox": outcome,
    }


# ---------------- API: Workflow outbox (Gate 5) ----------------
@api.get("/workflows/outbox/status")
async def workflows_outbox_status(user=Depends(current_user)):
    stats = await outbox_stats(db)
    return {"ok": True, **stats}


@api.get("/workflows/outbox/jobs")
async def workflows_outbox_jobs(
    status: Optional[str] = None,
    job_type: Optional[str] = None,
    limit: int = 50,
    user=Depends(current_user),
):
    items = await list_jobs(db, status=status, job_type=job_type, limit=min(200, max(1, limit)))
    return {"items": items, "count": len(items)}


@api.post("/workflows/outbox/drain")
async def workflows_outbox_drain(max_jobs: int = 10, user=Depends(current_user)):
    """Process pending outbox jobs now (ops / tests)."""
    if not can_write(user):
        raise HTTPException(403, deny_write_detail())
    result = await drain_outbox(
        db,
        handlers=_OUTBOX_HANDLERS,
        store=STORE,
        max_jobs=min(50, max(1, max_jobs)),
        persist=persist_phase2_to_mongo,
    )
    return result


class OutboxEnqueueIn(BaseModel):
    job_type: Literal["sla_monitor", "ptp_monitor"] = "sla_monitor"
    dedupe_key: str
    process: bool = True


@api.post("/workflows/outbox/enqueue")
async def workflows_outbox_enqueue(body: OutboxEnqueueIn, user=Depends(current_user)):
    """Idempotent enqueue by dedupe_key; optionally process immediately."""
    if not can_write(user):
        raise HTTPException(403, deny_write_detail())
    if not body.dedupe_key.strip():
        raise HTTPException(400, "dedupe_key required")
    if body.job_type == JOB_PTP_MONITOR:
        require_feature("domain.ptp")
        require_phase2_write(user)
        _seed_p2()
    if body.process:
        return await _run_outbox_job(
            body.job_type,
            actor=user.get("email") or "user",
            dedupe_key=body.dedupe_key.strip(),
            payload={"source": "api_enqueue"},
        )
    enq = await enqueue_job(
        db,
        job_type=body.job_type,
        dedupe_key=body.dedupe_key.strip(),
        payload={"actor": user.get("email") or "user", "source": "api_enqueue"},
    )
    return {"ok": True, **enq}


class OutboxInjectIn(BaseModel):
    job_type: Literal["sla_monitor", "ptp_monitor"] = "sla_monitor"
    inject_fail_after_handler: bool = True


@api.post("/workflows/outbox/inject-failure")
async def workflows_outbox_inject_failure(body: OutboxInjectIn, user=Depends(current_user)):
    """
    Failure-injection: run a job that mutates then crashes before complete.
    Retry/drain must not double-apply (effect ledger).
    """
    if not can_write(user):
        raise HTTPException(403, deny_write_detail())
    if body.job_type == JOB_PTP_MONITOR:
        require_feature("domain.ptp")
        require_phase2_write(user)
        _seed_p2()
    outcome = await _run_outbox_job(
        body.job_type,
        actor=user.get("email") or "user",
        payload={"source": "inject_failure"},
        inject_fail_after_handler=body.inject_fail_after_handler,
    )
    return outcome


# ---------------- API: Notifications & Audit Trail ----------------
@api.get("/notifications")
def list_notifications(limit: int = 100):
    return {"items": sorted(STORE["notifications"], key=lambda x: x["created_at"], reverse=True)[:limit]}

@api.get("/audit-trail")
def audit_trail(task_id: Optional[str] = None, limit: int = 200):
    items = STORE["audit_trail"]
    if task_id: items = [a for a in items if a.get("task_id") == task_id]
    return {"items": sorted(items, key=lambda x: x["at"], reverse=True)[:limit]}

# ---------------- API: Reports ----------------
@api.get("/reports/audit-committee")
def audit_committee_pack():
    parties = STORE["parties"]
    tasks = STORE["tasks"]
    excs = STORE["exceptions"]
    seed_phase2(STORE)
    seed_phase4(STORE)
    critical = [p for p in parties if p["risk_band"] == "Critical"]
    very_high = [p for p in parties if p["risk_band"] == "Very High"]
    litigation = [p for p in parties if "litigation" in (p.get("ia_remark") or "").lower()]
    fnf = [p for p in parties if "f&f" in (p.get("ia_remark") or "").lower() or "exit" in (p.get("ia_remark") or "").lower()]
    waiver = [p for p in parties if "waiver" in (p.get("ia_remark") or "").lower()]
    promises = STORE.get("promises") or []
    prov_recs = STORE.get("provision_recommendations") or []
    proposed_prov = [r for r in prov_recs if r.get("status") == "proposed"]
    approved_prov = [r for r in prov_recs if r.get("status") == "approved"]
    forecast = (STORE.get("forecasts") or [None])[0]
    forecast_scenarios = {s["name"]: s.get("expected_cash") for s in (forecast or {}).get("scenarios") or []}
    return {
        "critical_exposure": sum_by(critical, "net_after_provision"),
        "critical_count": len(critical),
        "very_high_count": len(very_high),
        "litigation_exposure": sum_by(litigation, "net_after_provision"),
        "litigation_cases": len(litigation),
        "fnf_exposure": sum_by(fnf, "net_after_provision"),
        "fnf_cases": len(fnf),
        "waiver_exposure": sum_by(waiver, "net_after_provision"),
        "waiver_cases": len(waiver),
        "breached_sla": len([t for t in tasks if t["sla_consumed_pct"] >= 100 and t["status"] != "Closed"]),
        "repeat_findings": len([e for e in excs if e["control_id"].startswith("AR-AGE-008")]),
        "provision_gap": sum_by(parties, "net_after_provision"),
        "missing_reason": len([p for p in parties if not (p.get("reason") or "").strip()]),
        "missing_ia_remark": len([p for p in parties if not (p.get("ia_remark") or "").strip()]),
        "ptp_open": sum(1 for p in promises if p.get("status") == "open"),
        "ptp_broken": sum(1 for p in promises if p.get("status") == "broken"),
        "ptp_fulfilled": sum(1 for p in promises if p.get("status") in ("fulfilled", "kept")),
        "top_broken_promises": [p for p in promises if p.get("status") == "broken"][:10],
        "top_litigation": sorted(litigation, key=lambda p: -(p.get("net_after_provision", 0) or 0))[:10],
        "top_critical": sorted(critical + very_high, key=lambda p: -(p.get("net_after_provision", 0) or 0))[:10],
        # Phase 4
        "provision_recs_proposed": len(proposed_prov),
        "provision_recs_approved": len(approved_prov),
        "provision_recs_gap_sum": sum((r.get("gap") or 0) for r in proposed_prov if (r.get("gap") or 0) > 0),
        "top_provision_recs": sorted(proposed_prov, key=lambda r: -(r.get("gap") or 0))[:10],
        "forecast": forecast,
        "forecast_base": forecast_scenarios.get("base"),
        "forecast_best": forecast_scenarios.get("best"),
        "forecast_downside": forecast_scenarios.get("downside"),
    }

@api.get("/reports/legal")
def legal_report():
    parties = STORE["parties"]
    lit = [p for p in parties if "litigation" in (p.get("ia_remark") or "").lower() or "dispute" in (p.get("ia_remark") or "").lower()]
    return {"cases": lit, "total_exposure": sum_by(lit, "net_after_provision"), "count": len(lit)}

@api.get("/reports/fnf")
def fnf_report():
    parties = STORE["parties"]
    items = [p for p in parties if "f&f" in (p.get("ia_remark") or "").lower() or "exit" in (p.get("ia_remark") or "").lower()]
    return {"cases": items, "total_exposure": sum_by(items, "net_after_provision"), "count": len(items)}

@api.get("/reports/missing-evidence")
def missing_evidence():
    parties = STORE["parties"]
    no_reason = [p for p in parties if not (p.get("reason") or "").strip()]
    no_remark = [p for p in parties if not (p.get("ia_remark") or "").strip()]
    return {"no_reason": no_reason, "no_remark": no_remark}

@api.get("/reports/provision")
def provision_report():
    parties = STORE["parties"]
    items = []
    for p in parties:
        net = p.get("net_after_provision", 0) or 0
        prov = p.get("provision", 0) or 0
        old = (p.get("b_361_730", 0) or 0) + (p.get("b_above_730", 0) or 0)
        items.append({**p, "old_exposure": old, "provision_gap": max(0, old - prov)})
    items.sort(key=lambda x: -x["provision_gap"])
    return {"items": items[:200], "total_provision": sum_by(parties, "provision"), "total_gap": sum(i["provision_gap"] for i in items)}

@api.get("/reports/department-performance")
def department_perf():
    tasks = STORE["tasks"]
    grouped = {}
    for t in tasks:
        d = t["department"]
        g = grouped.setdefault(d, {"department": d, "total": 0, "open": 0, "closed": 0, "breached": 0, "avg_sla": 0})
        g["total"] += 1
        if t["status"] == "Closed": g["closed"] += 1
        else: g["open"] += 1
        if t["sla_consumed_pct"] >= 100 and t["status"] != "Closed": g["breached"] += 1
        g["avg_sla"] += t["sla_consumed_pct"]
    for v in grouped.values():
        v["avg_sla"] = round(v["avg_sla"] / max(1, v["total"]), 1)
        v["closure_rate"] = round((v["closed"] / max(1, v["total"])) * 100, 1)
    return {"items": list(grouped.values())}

# ---------------- AI (Mistral + provenance / Loop 17) ----------------
async def mistral_chat(messages: list, json_mode: bool = False, prompt_id: str = "ai.narrative") -> str:
    """Legacy helper — prefer complete_chat for provenance."""
    content, _prov = await complete_chat(messages, prompt_id=prompt_id, json_mode=json_mode)
    return content


async def mistral_evidence_review(ev: dict, task: Optional[dict]) -> dict:
    expected_types = ", ".join(task.get("evidence_required", [])) if task else "any audit-relevant document"
    sys = (
        "You are an expert audit evidence reviewer. Assess whether the uploaded document is sufficient. "
        "Respond ONLY in JSON with keys: score (0-100 integer), narrative (1-2 sentences, plain). "
        "Do not invent financial figures."
    )
    usr = (
        f"Required evidence types: {expected_types}\n"
        f"Uploaded document: name='{ev['name']}', type='{ev['doc_type']}', note='{ev.get('note','')}'.\n"
        f"Assess sufficiency."
    )
    content, prov = await complete_chat(
        [{"role": "system", "content": sys}, {"role": "user", "content": usr}],
        prompt_id="ai.evidence_review",
        json_mode=True,
    )
    if content:
        try:
            parsed = json.loads(content)
            return {
                "score": int(parsed.get("score", 50)),
                "narrative": str(parsed.get("narrative", ""))[:400],
                "provenance": prov,
            }
        except Exception:
            pass
    # Explicit heuristic path — never presented as LLM output
    heur = heuristic_evidence_score(ev, expected_types)
    return heur


@api.get("/ai/prompts")
def ai_prompts(user=Depends(current_user)):
    """Prompt/model registry (Gate 8 provenance)."""
    return {"prompts": list_prompts()}


@api.post("/ai/narrative")
async def ai_narrative(payload: Dict[str, Any], user=Depends(current_user)):
    """
    CFO structured insights.

    Fast by default: builds a grounded deterministic briefing from live store data
    (sub-second). Pass use_llm=true to optionally polish via Mistral (slower).
    """
    context = payload.get("context", "CFO Command Center")
    metrics = payload.get("metrics") or {}
    # Default fast path — LLM adds latency (~5–25s) and is normalized back onto
    # the same deterministic scaffold anyway.
    use_llm = bool(payload.get("use_llm"))
    ctx = _build_cfo_insights_context(metrics if metrics else None)
    prompt_meta = get_prompt("ai.narrative")

    insights = _build_cfo_insights_fallback(ctx)
    prov = make_provenance(
        prompt_id="ai.narrative",
        source="deterministic",
        model=None,
        extra={"mode": "fast"} if not use_llm else None,
    )
    source = "deterministic"

    if use_llm:
        sys = (
            "You are the CFO's receivables assurance copilot for a listed mall operator in India. "
            "Using ONLY the factual snapshot provided, produce structured executive insights. "
            "Do NOT invent numbers, entities, or parties — use exact values from the snapshot. "
            "Never calculate or alter financial totals. "
            "Respond ONLY as JSON with these keys:\n"
            "headline (1 sentence, max 45 words),\n"
            "exposure (object: reuse portfolio fields from snapshot as formatted strings/numbers),\n"
            "workflow_status (object: reuse workflow fields),\n"
            "key_findings (array of 4-6 precise bullet strings with ₹ amounts and counts),\n"
            "concentration (array up to 5: entity, net_after, high_risk, share_pct),\n"
            "top_parties (array up to 3: party, entity, risk_band, net_after_provision_fmt, ia_remark),\n"
            "control_gaps (array up to 5: gap, count, severity),\n"
            "dept_sla_breaches (array: department, count),\n"
            "priority_actions (array of 3-5: priority P1/P2/P3, action, owner, metric),\n"
            "cfo_attention (1 sentence on what the CFO must act on today)."
        )
        usr = f"Context: {context}\nFactual snapshot:\n{json.dumps(ctx, default=str)[:6000]}"
        content, llm_prov = await complete_chat(
            [{"role": "system", "content": sys}, {"role": "user", "content": usr}],
            prompt_id="ai.narrative",
            json_mode=True,
        )
        prov = llm_prov
        if content:
            try:
                parsed = json.loads(content)
                if isinstance(parsed, dict):
                    insights = _normalize_cfo_insights(parsed, ctx)
                    source = prov.get("source") or "mistral"
            except Exception:
                logging.warning("CFO insights JSON parse failed; using deterministic fallback")
                prov = make_provenance(
                    prompt_id="ai.narrative",
                    source="deterministic",
                    model=prov.get("model"),
                    extra={"llm_error": "json_parse"},
                )
                source = "deterministic"
        else:
            prov = make_provenance(prompt_id="ai.narrative", source="deterministic", model=None)
            source = "deterministic"

        if source == "deterministic" and prov.get("source") != "deterministic":
            prov = make_provenance(prompt_id="ai.narrative", source="deterministic", model=prov.get("model"))

    narrative = insights["headline"]
    insights["provenance"] = prov
    return {
        "narrative": narrative,
        "insights": insights,
        "provenance": prov,
        "prompt_version": prompt_meta["version"],
        "mode": "llm" if use_llm and source != "deterministic" else "fast",
    }


@api.get("/ai/insights/drill")
def ai_insights_drill(
    section: str,
    key: str,
    user=Depends(current_user),
):
    """Deepest-level drill for CFO AI Insights sections."""
    return build_cfo_insight_drill(section, key)


@api.post("/ai/risk-summary")
async def ai_risk_summary(payload: Dict[str, Any], user=Depends(current_user)):
    party = payload.get("party") or {}
    prompt_meta = get_prompt("ai.risk_summary")
    sys = (
        "You are a risk analyst. Output a 2-sentence risk assessment for the party "
        "(focus on ageing, exposure, recovery, provision). "
        "Use only figures present in the party JSON — do not recalculate money."
    )
    usr = f"Party: {json.dumps(party)[:1500]}"
    text, prov = await complete_chat(
        [{"role": "system", "content": sys}, {"role": "user", "content": usr}],
        prompt_id="ai.risk_summary",
    )
    if not text:
        text = deterministic_risk_summary(party, fmt_inr)
        prov = make_provenance(prompt_id="ai.risk_summary", source="deterministic", model=None)
    return {
        "summary": text,
        "provenance": prov,
        "prompt_version": prompt_meta["version"],
    }


@api.post("/ai/cfo-memo")
async def ai_cfo_memo(payload: Dict[str, Any], user=Depends(current_user)):
    prompt_meta = get_prompt("ai.cfo_memo")
    sys = (
        "You are a CFO drafting a formal memo for the audit committee. "
        "Output 4-5 short paragraphs covering exposure, risk concentration, control failures, "
        "remediation plan, and ask. Use ONLY numbers from the snapshot — never invent figures "
        "and never compute new financial totals."
    )
    usr = f"Snapshot: {json.dumps(payload)[:1500]}"
    text, prov = await complete_chat(
        [{"role": "system", "content": sys}, {"role": "user", "content": usr}],
        prompt_id="ai.cfo_memo",
    )
    if not text:
        ctx = _build_cfo_insights_context(payload if isinstance(payload, dict) else None)
        port = ctx.get("portfolio") or {}
        wf = ctx.get("workflow") or {}
        text = (
            "MEMO — RECEIVABLES EXPOSURE & REMEDIATION\n\n"
            f"The Group's receivables portfolio shows a total debtor balance of {port.get('total_debtor_ageing', '—')} "
            f"with concentration across mall entities. Exposure aged beyond 360 days stands at "
            f"{port.get('exposure_360_plus', '—')}, representing a principal area of audit committee focus.\n\n"
            f"Managed net exposure (Consider portfolio) is {port.get('net_exposure', '—')}, "
            f"with {port.get('provision', '—')} provisioned and "
            f"{port.get('net_after_provision', '—')} residual after provision.\n\n"
            f"Control testing / exception routing shows {wf.get('open_exceptions', 0)} open exceptions and {wf.get('open_tasks', 0)} open tasks "
            f"({wf.get('sla_breached', 0)} SLA-breached). Evidence gaps and provision adequacy remain priority remediation themes.\n\n"
            "Remediation plan: (1) close legal evidence gaps on litigation cases within SLA, (2) finalize F&F workings for exited brands, "
            "(3) review provisions for fully-aged buckets, (4) escalate breached items to Department Heads.\n\n"
            f"We seek the Committee's endorsement of the current {port.get('provision', '—')} "
            "provisioning stance and continued oversight of residual net exposure after provision."
        )
        prov = make_provenance(prompt_id="ai.cfo_memo", source="deterministic", model=None)
    return {
        "memo": text,
        "provenance": prov,
        "prompt_version": prompt_meta["version"],
    }


# ---------------- Agents (tool-using workflows + HITL) ----------------
AGENT_IDS = [
    "controls_run", "dq_gate", "ingestion",
    "evidence", "reason_intelligence",
    "remediation", "prioritisation", "sla_watch", "investigate",
    "nba", "dunning", "ptp_monitor",
    "dispute_waiver", "exit_fnf", "litigation_mgmt", "lease_sd",
    "provision", "forecast", "invoice_extract",
    "ac_pack", "portfolio_qa",
]


class AgentRunIn(BaseModel):
    agent: str
    goal: Optional[str] = None
    params: Optional[Dict[str, Any]] = None


class AgentApproveIn(BaseModel):
    action_ids: Optional[List[str]] = None


class AgentRejectIn(BaseModel):
    action_ids: Optional[List[str]] = None
    reason: Optional[str] = ""


@api.get("/agents/catalog")
def agents_catalog(section: Optional[str] = None):
    agents = AGENT_CATALOG
    if section:
        agents = [a for a in agents if a.get("section") == section]
    return {
        "agents": agents,
        "sections": WORKFLOW_SECTIONS,
        "howto": {
            "title": "How to use agents",
            "steps": [
                "Open Workflow Automation for Controls / Evidence / Remediation, or Agent Workbench for the full catalog.",
                "Read Purpose / What it does / What you achieve before running.",
                "Run the Data Quality Gate first if write-agents are blocked.",
                "If an agent proposes write-actions, Approve or Reject them (HITL).",
                "Use deep links in the result to verify numbers on existing pages.",
            ],
            "note": "Agents never invent history. Answers come from the current loaded parties, tasks, and exceptions. Financial math is deterministic.",
        },
    }


@api.post("/agents/run")
async def agents_run(
    body: AgentRunIn,
    user=Depends(current_user),
    idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key"),
):
    if body.agent not in AGENT_IDS:
        raise HTTPException(400, f"Unknown agent. Choose from {AGENT_IDS}")
    
    # Check idempotency (Loop 22)
    scoped = scoped_idempotency_key("agents_run", body.agent, user.get("email", "system"), idempotency_key) if idempotency_key else None
    if scoped:
        cached = await get_idempotent_response(db, scoped)
        if cached is not None:
            return cached
    
    run = execute_agent_run(
        STORE,
        agent=body.agent,
        params=body.params or {},
        goal=body.goal,
        actor=user,
        fmt_inr=fmt_inr,
        entity_names=ENTITY_NAMES,
    )
    schedule_persist_phase2()
    response = {"run": run}
    
    # Store idempotent response
    if scoped:
        await put_idempotent_response(db, scoped, response, ttl_hours=24)
    
    return response


@api.get("/agents/runs")
def agents_list_runs(limit: int = 50, agent: Optional[str] = None, user=Depends(current_user)):
    return {"items": list_runs(STORE, limit=limit, agent=agent), "total": len(STORE.get("agent_runs") or [])}


@api.get("/agents/runs/{run_id}")
def agents_get_run(run_id: str, user=Depends(current_user)):
    run = get_run(STORE, run_id)
    if not run:
        raise HTTPException(404, "Run not found")
    return {"run": run}


@api.get("/agents/approvals")
def agents_approvals(user=Depends(current_user)):
    return {"items": pending_approvals(STORE)}


@api.post("/agents/runs/{run_id}/approve")
async def agents_approve(
    run_id: str,
    body: AgentApproveIn,
    user=Depends(current_user),
    idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key"),
):
    scoped = f"agent_approve:{run_id}:{idempotency_key}" if idempotency_key else None
    if scoped:
        cached = await get_idempotent_response(db, scoped)
        if cached is not None:
            return cached
    try:
        result = approve_actions(
            STORE, run_id, body.action_ids, user,
            fmt_inr=fmt_inr, entity_names=ENTITY_NAMES,
        )
        schedule_persist_phase2()
        if scoped:
            await put_idempotent_response(db, scoped, result)
        return result
    except ValueError as e:
        raise HTTPException(404, str(e))


@api.post("/agents/runs/{run_id}/reject")
async def agents_reject(
    run_id: str,
    body: AgentRejectIn,
    user=Depends(current_user),
    idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key"),
):
    scoped = f"agent_reject:{run_id}:{idempotency_key}" if idempotency_key else None
    if scoped:
        cached = await get_idempotent_response(db, scoped)
        if cached is not None:
            return cached
    try:
        result = reject_actions(STORE, run_id, body.action_ids, user, reason=body.reason or "")
        schedule_persist_phase2()
        if scoped:
            await put_idempotent_response(db, scoped, result)
        return result
    except ValueError as e:
        raise HTTPException(404, str(e))


# ---------------- Phase 1: DQ / Finance / Queues ----------------
class DqResolveIn(BaseModel):
    status: Literal["resolved", "waived"] = "resolved"
    note: Optional[str] = ""
    expected_version: Optional[int] = None


@api.post("/dq/audit")
def dq_audit(user=Depends(current_user)):
    return apply_audit_to_store(STORE, source="store")


@api.get("/dq/gate")
def dq_gate_status():
    ensure_dq_store(STORE)
    if not (STORE.get("dq_gate") or {}).get("updated_at"):
        apply_audit_to_store(STORE, source="store")
    return {"gate": STORE.get("dq_gate")}


@api.get("/dq/exceptions")
def dq_exceptions(severity: Optional[str] = None, status: str = "open", limit: int = 200):
    ensure_dq_store(STORE)
    items = list_dq_exceptions(STORE, severity=severity, status=status, limit=limit)
    return {"items": items, "total": len(items), "gate": STORE.get("dq_gate")}


@api.patch("/dq/exceptions/{eid}")
async def dq_resolve(
    eid: str,
    body: DqResolveIn,
    user=Depends(current_user),
    idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key"),
):
    scoped = f"dq_resolve:{eid}:{idempotency_key}" if idempotency_key else None
    if scoped:
        cached = await get_idempotent_response(db, scoped)
        if cached is not None:
            return cached
    try:
        e = resolve_exception(
            STORE,
            eid,
            body.status,
            body.note or "",
            expected_version=body.expected_version,
        )
    except ValueError as exc:
        raise HTTPException(
            409,
            detail={
                "code": "version_conflict",
                "message": str(exc),
                "expected_version": body.expected_version,
            },
        ) from exc
    if not e:
        raise HTTPException(404, "Exception not found")
    out = {"exception": e, "gate": STORE.get("dq_gate")}
    STORE["audit_trail"].insert(0, {
        "id": f"AT-{uuid.uuid4().hex[:8].upper()}",
        "at": datetime.now(timezone.utc).isoformat(),
        "actor": user.get("email"),
        "action": f"dq_{body.status}",
        "entity_type": "dq_exception",
        "entity_id": eid,
        "details": body.note or "",
    })
    if scoped:
        await put_idempotent_response(db, scoped, out)
    return out

@api.get("/finance/exposure/party/{pid}")
def finance_party_exposure(pid: str):
    p = next((x for x in STORE["parties"] if x["id"] == pid), None)
    if not p:
        raise HTTPException(404, "Party not found")
    return {"exposure": calc_party_exposure(p)}


@api.get("/finance/exposure/entity/{entity}")
def finance_entity_exposure(entity: str):
    return {"exposure": calc_entity_exposure(STORE["parties"], entity)}


@api.post("/collections/queues/build")
async def collections_queue_build(
    horizon: str = "daily",
    top_n: int = 15,
    user=Depends(current_user),
    idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key"),
):
    scoped = scoped_idempotency_key("cq_build", horizon, str(top_n), user.get("email", ""), idempotency_key) if idempotency_key else None
    if scoped:
        cached = await get_idempotent_response(db, scoped)
        if cached is not None:
            return cached
    scoped_parties = filter_by_entity(STORE["parties"], user, party_entity_code)
    scoped_tasks = filter_by_entity(STORE["tasks"], user, party_entity_code)
    queue = build_collection_queue(
        scoped_parties, scoped_tasks, top_n=top_n, horizon=horizon, store=STORE
    )
    snap = {
        "id": f"CQ-{horizon[:1].upper()}-{len(STORE.get('collection_queues') or []) + 1:04d}",
        "as_of": datetime.now(timezone.utc).isoformat(),
        "built_by": user.get("email"),
        "entity_scope": sorted(allowed_entities(user)) if allowed_entities(user) is not None else None,
        "_version": 1,
        **queue,
    }
    STORE.setdefault("collection_queues", []).insert(0, snap)
    STORE["collection_queues"] = STORE["collection_queues"][:20]
    out = {"queue": snap}
    if scoped:
        await put_idempotent_response(db, scoped, out)
    return out


@api.get("/collections/queues/latest")
def collections_queue_latest(horizon: Optional[str] = None):
    items = STORE.get("collection_queues") or []
    if horizon:
        items = [q for q in items if q.get("horizon") == horizon]
    return {"queue": items[0] if items else None, "items": items[:5]}


# ---------------- Reason Intelligence (HITL accept/reject) ----------------
class ReasonClassifyIn(BaseModel):
    party_id: Optional[str] = None
    limit: int = 25
    missing_only: bool = True


class ReasonDecisionIn(BaseModel):
    edited_code: Optional[str] = None
    edited_reason: Optional[str] = None
    apply_to_party: bool = True
    note: Optional[str] = ""


def _ensure_reasons():
    STORE.setdefault("reason_classifications", [])


def _classify_one_party(p: Dict[str, Any]) -> Dict[str, Any]:
    result = classify_reason(p.get("reason") or "", p.get("ia_remark") or "")
    # High confidence → proposed (ready to accept); else needs_review
    status = result.get("status") or "needs_review"
    if result.get("confidence", 0) >= 0.7 and status == "proposed":
        status = "proposed"
    elif result.get("confidence", 0) >= 0.7:
        status = "proposed"
    rec = {
        "id": f"RC-{uuid.uuid4().hex[:8].upper()}",
        "party_id": p["id"],
        "party": p.get("party"),
        "entity": p.get("entity"),
        "source_reason": p.get("reason") or "",
        "source_ia_remark": p.get("ia_remark") or "",
        "code": result["code"],
        "proposed_reason": result["proposed_reason"],
        "confidence": result["confidence"],
        "matched_keywords": result.get("matched_keywords") or [],
        "method": result.get("method") or "keyword_rules",
        "rule_pack_version": result.get("rule_pack_version"),
        "prompt_id": result.get("prompt_id") or "rules.reason_classify",
        "status": status if status in ("proposed", "needs_review") else "needs_review",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "reviewed_at": None,
        "reviewed_by": None,
        "_version": 1,
    }
    return rec


@api.post("/reasons/classify")
def reasons_classify(body: ReasonClassifyIn, user=Depends(current_user)):
    _ensure_reasons()
    created = []
    if body.party_id:
        p = next((x for x in STORE["parties"] if x["id"] == body.party_id), None)
        if not p:
            raise HTTPException(404, "Party not found")
        targets = [p]
    else:
        parties = STORE["parties"]
        if body.missing_only:
            parties = [
                p for p in parties
                if not str(p.get("reason") or "").strip()
                or any(g in str(p.get("reason") or "").lower() for g in ("follow-up", "follow up", "wip"))
            ]
        parties = sorted(parties, key=lambda p: -(p.get("net_after_provision") or 0))
        targets = parties[: max(1, min(body.limit, 100))]

    for p in targets:
        # Replace prior open classification for same party
        STORE["reason_classifications"] = [
            r for r in STORE["reason_classifications"]
            if not (r.get("party_id") == p["id"] and r.get("status") in ("proposed", "needs_review"))
        ]
        rec = _classify_one_party(p)
        STORE["reason_classifications"].insert(0, rec)
        created.append(rec)

    STORE["reason_classifications"] = STORE["reason_classifications"][:500]
    return {
        "items": created,
        "total": len(created),
        "counts": {
            "proposed": sum(1 for r in created if r["status"] == "proposed"),
            "needs_review": sum(1 for r in created if r["status"] == "needs_review"),
        },
    }


@api.get("/reasons")
def reasons_list(status: Optional[str] = "needs_review", limit: int = 100):
    _ensure_reasons()
    items = STORE["reason_classifications"]
    if status:
        items = [r for r in items if r.get("status") == status]
    return {
        "items": items[:limit],
        "total": len(items),
        "all_counts": {
            "needs_review": sum(1 for r in STORE["reason_classifications"] if r.get("status") == "needs_review"),
            "proposed": sum(1 for r in STORE["reason_classifications"] if r.get("status") == "proposed"),
            "accepted": sum(1 for r in STORE["reason_classifications"] if r.get("status") == "accepted"),
            "rejected": sum(1 for r in STORE["reason_classifications"] if r.get("status") == "rejected"),
        },
    }


@api.post("/reasons/{rid}/accept")
async def reasons_accept(
    rid: str,
    body: ReasonDecisionIn,
    user=Depends(current_user),
    idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key"),
):
    scoped = f"reason_accept:{rid}:{idempotency_key}" if idempotency_key else None
    if scoped:
        cached = await get_idempotent_response(db, scoped)
        if cached is not None:
            return cached
    _ensure_reasons()
    rec = next((r for r in STORE["reason_classifications"] if r["id"] == rid), None)
    if not rec:
        raise HTTPException(404, "Classification not found")
    if rec.get("status") in ("accepted", "rejected"):
        raise HTTPException(409, "Already decided")

    code = body.edited_code or rec.get("code")
    reason_text = body.edited_reason or rec.get("proposed_reason")
    rec["code"] = code
    rec["proposed_reason"] = reason_text
    rec["status"] = "accepted"
    rec["reviewed_at"] = datetime.now(timezone.utc).isoformat()
    rec["reviewed_by"] = user.get("email")
    rec["review_note"] = body.note or ""
    ensure_version(rec)
    bump_version(rec)

    if body.apply_to_party:
        p = next((x for x in STORE["parties"] if x["id"] == rec.get("party_id")), None)
        if p:
            # Persist accepted structured reason onto party register
            p["reason"] = reason_text
            p["reason_code"] = code
            ensure_version(p)
            bump_version(p)

    STORE["audit_trail"].insert(0, {
        "id": f"AT-{uuid.uuid4().hex[:8].upper()}",
        "at": datetime.now(timezone.utc).isoformat(),
        "actor": user.get("email"),
        "action": "reason_accepted",
        "entity_type": "reason_classification",
        "entity_id": rid,
        "details": f"{rec.get('party')}: {code}",
    })
    out = {"classification": rec}
    if scoped:
        await put_idempotent_response(db, scoped, out)
    return out


@api.post("/reasons/{rid}/reject")
async def reasons_reject(
    rid: str,
    body: ReasonDecisionIn,
    user=Depends(current_user),
    idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key"),
):
    scoped = f"reason_reject:{rid}:{idempotency_key}" if idempotency_key else None
    if scoped:
        cached = await get_idempotent_response(db, scoped)
        if cached is not None:
            return cached
    _ensure_reasons()
    rec = next((r for r in STORE["reason_classifications"] if r["id"] == rid), None)
    if not rec:
        raise HTTPException(404, "Classification not found")
    if rec.get("status") in ("accepted", "rejected"):
        raise HTTPException(409, "Already decided")
    rec["status"] = "rejected"
    rec["reviewed_at"] = datetime.now(timezone.utc).isoformat()
    rec["reviewed_by"] = user.get("email")
    rec["review_note"] = body.note or "Rejected from review queue"
    ensure_version(rec)
    bump_version(rec)
    STORE["audit_trail"].insert(0, {
        "id": f"AT-{uuid.uuid4().hex[:8].upper()}",
        "at": datetime.now(timezone.utc).isoformat(),
        "actor": user.get("email"),
        "action": "reason_rejected",
        "entity_type": "reason_classification",
        "entity_id": rid,
        "details": body.note or "",
    })
    out = {"classification": rec}
    if scoped:
        await put_idempotent_response(db, scoped, out)
    return out


# ---------------- Phase 2 — NBA / PTP / Comms ----------------
class PromiseIn(BaseModel):
    task_id: Optional[str] = None
    party_id: Optional[str] = None
    promised_amount: Optional[float] = None
    promised_date: str
    channel: str = "verbal"
    note: Optional[str] = ""
    source: str = "manual"


class PromisePatchIn(BaseModel):
    status: Literal["open", "fulfilled", "broken", "cancelled", "kept"]
    note: Optional[str] = ""
    expected_version: Optional[int] = None


class PromiseFulfilIn(BaseModel):
    actual_amount: Optional[float] = None
    actual_date: Optional[str] = None
    note: Optional[str] = ""


class NbaRecommendIn(BaseModel):
    task_id: Optional[str] = None
    party_id: Optional[str] = None
    limit: int = 20


class CommDraftIn(BaseModel):
    template_key: str
    task_id: str
    party_id: Optional[str] = None
    channel: Optional[str] = None


class CommTemplateIn(BaseModel):
    key: str
    subject: str
    body: str
    channel: str = "in_app"
    tokens: Optional[List[str]] = None
    active: bool = True


class CommRejectIn(BaseModel):
    note: Optional[str] = ""


class PtpExtractConfirmIn(BaseModel):
    task_id: str
    promised_date: str
    promised_amount: Optional[float] = None
    channel: str = "comment_extract"
    note: Optional[str] = ""
    source_comment_id: Optional[str] = None


def _seed_p2():
    seed_phase2(STORE)


def _find_template(key: str) -> Optional[Dict[str, Any]]:
    _seed_p2()
    return next((t for t in STORE["comm_templates"] if t.get("key") == key or t.get("id") == key), None)


def _touch_phase2():
    schedule_persist_phase2()


@api.get("/config/feature-flags")
def feature_flags():
    flags = get_feature_flags()
    flags.update(get_phase3_flags())
    flags.update(get_phase4_flags())
    flags.update(get_abac_flags())
    return {"flags": flags, "email": email_config_status()}


@api.get("/config/email")
def email_config(user=Depends(current_user)):
    return email_config_status()

@api.get("/nba/golden-check")
def nba_golden_check(user=Depends(current_user)):
    return run_golden_nba_checks()


@api.get("/promises")
def promises_list(
    status: Optional[str] = None,
    task_id: Optional[str] = None,
    party_id: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    limit: int = 100,
):
    _seed_p2()
    items = list(STORE["promises"])
    if status:
        # kept is alias of fulfilled
        if status == "kept":
            items = [p for p in items if p.get("status") in ("fulfilled", "kept")]
        else:
            items = [p for p in items if p.get("status") == status]
    if task_id:
        items = [p for p in items if p.get("task_id") == task_id]
    if party_id:
        items = [p for p in items if p.get("party_id") == party_id]
    if date_from:
        items = [p for p in items if (p.get("promised_date") or "") >= date_from[:10]]
    if date_to:
        items = [p for p in items if (p.get("promised_date") or "") <= date_to[:10]]
    return {
        "items": items[:limit],
        "total": len(items),
        "counts": {
            "open": sum(1 for p in STORE["promises"] if p.get("status") == "open"),
            "fulfilled": sum(1 for p in STORE["promises"] if p.get("status") in ("fulfilled", "kept")),
            "broken": sum(1 for p in STORE["promises"] if p.get("status") == "broken"),
            "cancelled": sum(1 for p in STORE["promises"] if p.get("status") == "cancelled"),
        },
        "trend": broken_promise_trend(STORE),
    }


@api.get("/promises/trend")
def promises_trend(days: int = 14):
    _seed_p2()
    return broken_promise_trend(STORE, days=max(7, min(days, 90)))


@api.post("/promises")
def promises_create(body: PromiseIn, user=Depends(current_user)):
    require_feature("domain.ptp")
    require_phase2_write(user)
    _seed_p2()
    if body.promised_amount is not None and body.promised_amount <= 0:
        raise HTTPException(422, "promised_amount must be > 0 when provided")
    t = None
    if body.task_id:
        t = next((x for x in STORE["tasks"] if x["id"] == body.task_id), None)
        if not t:
            raise HTTPException(404, "Task not found")
    elif body.party_id:
        open_for_party = [
            x for x in STORE["tasks"]
            if x.get("party_id") == body.party_id and x.get("status") != "Closed"
        ]
        t = open_for_party[0] if open_for_party else None
        if not t:
            raise HTTPException(422, "No open task for party — pass task_id")
    else:
        raise HTTPException(422, "task_id or party_id required")

    party = None
    if body.party_id:
        party = next((x for x in STORE["parties"] if x["id"] == body.party_id), None)
    if not party:
        party = next((x for x in STORE["parties"] if x.get("id") == t.get("party_id")), None)
    if not party:
        party = next(
            (x for x in STORE["parties"] if x.get("party") == t.get("party") and x.get("entity") == t.get("entity")),
            None,
        )
    rec = {
        "id": f"PTP-{uuid.uuid4().hex[:8].upper()}",
        "task_id": t["id"],
        "party_id": (party or {}).get("id") or body.party_id or t.get("party_id"),
        "party": t.get("party") or (party or {}).get("party"),
        "entity": t.get("entity") or (party or {}).get("entity"),
        "promised_amount": body.promised_amount,
        "promised_date": body.promised_date[:10],
        "commitment_date": datetime.now(timezone.utc).date().isoformat(),
        "channel": body.channel,
        "source": body.source or "manual",
        "note": body.note or "",
        "status": "open",
        "owner_id": user.get("id") or user.get("email"),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "created_by": user.get("email"),
        "broken_at": None,
        "fulfilled_at": None,
        "actual_amount": None,
        "actual_date": None,
    }
    STORE["promises"].insert(0, rec)
    STORE["comments"].insert(0, {
        "id": f"CMT-{uuid.uuid4().hex[:8].upper()}",
        "task_id": t["id"],
        "author": user.get("name") or user.get("email"),
        "author_role": user.get("role"),
        "body": (
            f"[PTP] Promise captured · ₹{body.promised_amount or 'TBD'} by {rec['promised_date']} "
            f"via {body.channel}. {body.note or ''}"
        ).strip(),
        "at": datetime.now(timezone.utc).isoformat(),
    })
    STORE["audit_trail"].insert(0, {
        "id": f"AT-{uuid.uuid4().hex[:8].upper()}",
        "at": datetime.now(timezone.utc).isoformat(),
        "actor": user.get("email"),
        "action": "ptp_created",
        "entity_type": "promise",
        "entity_id": rec["id"],
        "details": f"{rec['party']} · {rec['promised_date']}",
        "event": "PTP Created",
        "task_id": t["id"],
    })
    _touch_phase2()
    return {"promise": rec}


@api.patch("/promises/{pid}")
def promises_patch(pid: str, body: PromisePatchIn, user=Depends(current_user)):
    require_feature("domain.ptp")
    require_phase2_write(user)
    _seed_p2()
    rec = next((p for p in STORE["promises"] if p["id"] == pid), None)
    if not rec:
        raise HTTPException(404, "Promise not found")
    if rec.get("status") in ("fulfilled", "kept", "cancelled"):
        raise HTTPException(409, "Already terminal status")
    
    # Optimistic lock check (Loop 22)
    ensure_version(rec)
    try:
        check_expected_version(rec, body.expected_version)
    except ValueError as e:
        current_ver = int(rec.get("_version") or 1)
        raise HTTPException(
            409,
            detail={
                "code": "version_conflict",
                "message": "Promise was modified by another request",
                "current_version": current_ver,
                "expected_version": body.expected_version,
            },
        ) from e
    
    status = "fulfilled" if body.status == "kept" else body.status
    rec["status"] = status
    rec["updated_at"] = datetime.now(timezone.utc).isoformat()
    rec["updated_by"] = user.get("email")
    if body.note:
        rec["note"] = ((rec.get("note") or "") + " | " + body.note).strip(" |")
    if status == "broken":
        rec["broken_at"] = datetime.now(timezone.utc).isoformat()
    if status == "fulfilled":
        rec["fulfilled_at"] = datetime.now(timezone.utc).isoformat()
    
    bump_version(rec)
    
    STORE["audit_trail"].insert(0, {
        "id": f"AT-{uuid.uuid4().hex[:8].upper()}",
        "at": datetime.now(timezone.utc).isoformat(),
        "actor": user.get("email"),
        "action": f"ptp_{status}",
        "entity_type": "promise",
        "entity_id": pid,
        "details": body.note or status,
        "event": f"PTP {status.title()}",
        "task_id": rec.get("task_id"),
    })
    _touch_phase2()
    return {"promise": rec}


@api.post("/promises/{pid}/fulfil")
def promises_fulfil(pid: str, body: PromiseFulfilIn, user=Depends(current_user)):
    require_feature("domain.ptp")
    require_phase2_write(user)
    _seed_p2()
    rec = next((p for p in STORE["promises"] if p["id"] == pid), None)
    if not rec:
        raise HTTPException(404, "Promise not found")
    if rec.get("status") in ("fulfilled", "kept", "cancelled"):
        raise HTTPException(409, "Already terminal status")
    if body.actual_amount is not None and body.actual_amount <= 0:
        raise HTTPException(422, "actual_amount must be > 0")
    rec["status"] = "fulfilled"
    rec["fulfilled_at"] = datetime.now(timezone.utc).isoformat()
    rec["actual_amount"] = body.actual_amount if body.actual_amount is not None else rec.get("promised_amount")
    rec["actual_date"] = (body.actual_date or datetime.now(timezone.utc).date().isoformat())[:10]
    rec["updated_by"] = user.get("email")
    if body.note:
        rec["note"] = ((rec.get("note") or "") + " | " + body.note).strip(" |")
    STORE["audit_trail"].insert(0, {
        "id": f"AT-{uuid.uuid4().hex[:8].upper()}",
        "at": datetime.now(timezone.utc).isoformat(),
        "actor": user.get("email"),
        "action": "ptp_fulfilled",
        "entity_type": "promise",
        "entity_id": pid,
        "details": f"actual={rec.get('actual_amount')} on {rec.get('actual_date')}",
        "event": "PTP Fulfilled",
        "task_id": rec.get("task_id"),
    })
    _touch_phase2()
    return {"promise": rec}


async def _run_ptp_monitor(user: dict):
    require_feature("domain.ptp")
    require_phase2_write(user)
    _seed_p2()
    outcome = await _run_outbox_job(
        JOB_PTP_MONITOR,
        actor=user.get("email") or "user",
        payload={"source": "api"},
    )
    result = outcome.get("result") or {}
    return {
        "scanned": result.get("scanned", 0),
        "newly_broken": result.get("newly_broken", 0),
        "items": result.get("items") or [],
        "job_id": outcome.get("job_id"),
        "status": outcome.get("status"),
        "skipped": bool(result.get("skipped")),
        "outbox": outcome,
    }


@api.post("/promises/monitor")
async def promises_monitor(user=Depends(current_user)):
    return await _run_ptp_monitor(user)


@api.post("/promises/monitor/run")
async def promises_monitor_run(user=Depends(current_user)):
    """Spec alias for /promises/monitor."""
    return await _run_ptp_monitor(user)


@api.get("/promises/extract/{task_id}")
def promises_extract_preview(task_id: str, user=Depends(current_user)):
    require_feature("domain.ptp")
    _seed_p2()
    t = next((x for x in STORE["tasks"] if x["id"] == task_id), None)
    if not t:
        raise HTTPException(404, "Task not found")
    comments = [c for c in STORE.get("comments") or [] if c.get("task_id") == task_id]
    return {"candidates": extract_ptp_from_comments(comments, t), "task_id": task_id}


@api.post("/promises/extract/confirm")
def promises_extract_confirm(body: PtpExtractConfirmIn, user=Depends(current_user)):
    """HITL confirm of comment-extracted PTP."""
    return promises_create(
        PromiseIn(
            task_id=body.task_id,
            promised_date=body.promised_date,
            promised_amount=body.promised_amount,
            channel=body.channel or "comment_extract",
            note=body.note or f"Confirmed from comment {body.source_comment_id or ''}".strip(),
            source="comment_extract",
        ),
        user=user,
    )


@api.get("/comms/templates")
def comms_templates():
    _seed_p2()
    return {"templates": STORE["comm_templates"]}


@api.post("/comms/templates")
def comms_templates_upsert(body: CommTemplateIn, user=Depends(current_user)):
    require_feature("agents.dunning")
    require_phase2_write(user)
    _seed_p2()
    existing = next((t for t in STORE["comm_templates"] if t.get("key") == body.key), None)
    if existing:
        existing.update({
            "subject": body.subject,
            "body": body.body,
            "channel": body.channel,
            "tokens": body.tokens or existing.get("tokens") or [],
            "active": body.active,
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "updated_by": user.get("email"),
        })
        tpl = existing
    else:
        tpl = {
            "id": f"TPL-{uuid.uuid4().hex[:8].upper()}",
            "key": body.key,
            "subject": body.subject,
            "body": body.body,
            "channel": body.channel,
            "tokens": body.tokens or [],
            "active": body.active,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "created_by": user.get("email"),
        }
        STORE["comm_templates"].append(tpl)
    _touch_phase2()
    return {"template": tpl}


@api.get("/comms")
def comms_list(status: Optional[str] = None, task_id: Optional[str] = None, limit: int = 100):
    _seed_p2()
    items = STORE["communications"]
    if status:
        items = [c for c in items if c.get("status") == status]
    if task_id:
        items = [c for c in items if c.get("task_id") == task_id]
    return {"items": items[:limit], "total": len(items)}


@api.post("/comms/draft")
def comms_draft(body: CommDraftIn, user=Depends(current_user)):
    require_feature("agents.dunning")
    require_phase2_write(user)
    _seed_p2()
    tpl = _find_template(body.template_key)
    if not tpl or not tpl.get("active", True):
        raise HTTPException(404, "Template not found or inactive")
    t = next((x for x in STORE["tasks"] if x["id"] == body.task_id), None)
    if not t:
        raise HTTPException(404, "Task not found")
    party = None
    if body.party_id:
        party = next((x for x in STORE["parties"] if x["id"] == body.party_id), None)
    if not party:
        party = next((x for x in STORE["parties"] if x.get("id") == t.get("party_id")), None)
    rendered = render_template(tpl, build_comm_context(t, party, fmt_inr))
    rec = {
        "id": f"COM-{uuid.uuid4().hex[:8].upper()}",
        "template_key": tpl["key"],
        "template_id": tpl["id"],
        "task_id": body.task_id,
        "party_id": (party or {}).get("id"),
        "party": t.get("party"),
        "entity": t.get("entity"),
        "channel": body.channel or tpl.get("channel") or "in_app",
        "subject": rendered["subject"],
        "body": rendered["body"],
        "status": "draft",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "created_by": user.get("email"),
        "approved_at": None,
        "delivered_at": None,
        "rejected_at": None,
    }
    STORE["communications"].insert(0, rec)
    STORE["communications"] = STORE["communications"][:300]
    _touch_phase2()
    return {"communication": rec}


@api.post("/comms/{cid}/approve")
def comms_approve(cid: str, user=Depends(current_user)):
    require_feature("agents.dunning")
    require_phase2_write(user)
    _seed_p2()
    rec = next((c for c in STORE["communications"] if c["id"] == cid), None)
    if not rec:
        raise HTTPException(404, "Communication not found")
    if rec.get("status") not in ("draft", "rejected"):
        raise HTTPException(409, f"Cannot approve from status {rec.get('status')}")
    rec["status"] = "approved"
    rec["approved_at"] = datetime.now(timezone.utc).isoformat()
    rec["approved_by"] = user.get("email")
    _touch_phase2()
    return {"communication": rec}


@api.post("/comms/{cid}/reject")
def comms_reject(cid: str, body: CommRejectIn, user=Depends(current_user)):
    require_feature("agents.dunning")
    require_phase2_write(user)
    _seed_p2()
    rec = next((c for c in STORE["communications"] if c["id"] == cid), None)
    if not rec:
        raise HTTPException(404, "Communication not found")
    if rec.get("status") in ("delivered", "queued_email"):
        raise HTTPException(409, "Already delivered — cannot reject")
    rec["status"] = "rejected"
    rec["rejected_at"] = datetime.now(timezone.utc).isoformat()
    rec["rejected_by"] = user.get("email")
    rec["reject_note"] = body.note or ""
    STORE["audit_trail"].insert(0, {
        "id": f"AT-{uuid.uuid4().hex[:8].upper()}",
        "at": datetime.now(timezone.utc).isoformat(),
        "actor": user.get("email"),
        "action": "comm_rejected",
        "entity_type": "communication",
        "entity_id": cid,
        "details": body.note or "rejected",
        "event": "Comm Rejected",
        "task_id": rec.get("task_id"),
    })
    _touch_phase2()
    return {"communication": rec}


@api.post("/comms/{cid}/deliver")
def comms_deliver(cid: str, user=Depends(current_user)):
    """HITL deliver — comment + notify; email channel queues stub when SMTP flag off."""
    require_feature("agents.dunning")
    require_phase2_write(user)
    _seed_p2()
    rec = next((c for c in STORE["communications"] if c["id"] == cid), None)
    if not rec:
        raise HTTPException(404, "Communication not found")
    if rec.get("status") == "rejected":
        raise HTTPException(409, "Rejected draft cannot be delivered")
    if rec.get("status") not in ("approved", "draft"):
        raise HTTPException(409, "Approve draft before deliver")
    if rec.get("status") == "draft":
        rec["status"] = "approved"
        rec["approved_at"] = datetime.now(timezone.utc).isoformat()
        rec["approved_by"] = user.get("email")
    tid = rec.get("task_id")
    channel = (rec.get("channel") or "in_app").lower()
    body_txt = f"[Dunning · {rec.get('template_key')}]\n{rec.get('subject')}\n\n{rec.get('body')}"
    STORE["comments"].insert(0, {
        "id": f"CMT-{uuid.uuid4().hex[:8].upper()}",
        "task_id": tid,
        "author": user.get("name") or user.get("email"),
        "author_role": user.get("role"),
        "body": body_txt,
        "at": datetime.now(timezone.utc).isoformat(),
    })
    STORE["notifications"].insert(0, {
        "id": f"NOT-{uuid.uuid4().hex[:8].upper()}",
        "type": "Dunning",
        "task_id": tid,
        "severity": "Medium",
        "title": rec.get("subject") or "Collections communication",
        "recipients": ["Collections", "Team Lead"],
        "created_at": datetime.now(timezone.utc).isoformat(),
        "read": False,
        "body": rec.get("body"),
    })
    if channel == "email":
        if not feature_enabled("integrations.email_send"):
            rec["status"] = "queued_email"
            rec["email_queue_note"] = "integrations.email_send=false — held as queued_email (in-app copy delivered)"
            rec["email_transport"] = email_config_status()
        else:
            # Prefer party contact; fall back to actor for demo auditability (never pretend sent)
            to_addr = (rec.get("to_email") or "").strip()
            if not to_addr:
                party = next((p for p in STORE["parties"] if p.get("id") == rec.get("party_id")), None)
                to_addr = (party or {}).get("email") or ""
            if not to_addr or "@" not in to_addr:
                rec["status"] = "queued_email"
                rec["email_queue_note"] = "No recipient email on party/draft — held as queued_email"
                rec["email_transport"] = email_config_status()
            elif not smtp_configured():
                rec["status"] = "queued_email"
                rec["email_queue_note"] = "email_send flag on but SMTP_HOST not set — held as queued_email"
                rec["email_transport"] = email_config_status()
            else:
                ok, detail = send_email(to_addr, rec.get("subject") or "", rec.get("body") or "")
                if ok:
                    rec["status"] = "delivered"
                    rec["email_sent"] = True
                    rec["email_detail"] = detail
                    rec["email_to"] = to_addr
                else:
                    rec["status"] = "queued_email"
                    rec["email_queue_note"] = f"SMTP send failed — queued: {detail}"
                    rec["email_transport"] = email_config_status()
    else:
        rec["status"] = "delivered"
    rec["delivered_at"] = datetime.now(timezone.utc).isoformat()
    rec["delivered_by"] = user.get("email")
    STORE["audit_trail"].insert(0, {
        "id": f"AT-{uuid.uuid4().hex[:8].upper()}",
        "at": datetime.now(timezone.utc).isoformat(),
        "actor": user.get("email"),
        "action": "comm_delivered",
        "entity_type": "communication",
        "entity_id": cid,
        "details": f"{rec.get('template_key')} · {rec['status']}",
        "event": "Comm Delivered",
        "task_id": tid,
    })
    _touch_phase2()
    return {"communication": rec}


@api.post("/nba/recommend")
def nba_recommend(body: NbaRecommendIn, user=Depends(current_user)):
    require_feature("agents.nba")
    require_phase2_write(user)
    _seed_p2()
    created = []
    if body.task_id:
        tasks = [t for t in STORE["tasks"] if t["id"] == body.task_id]
        if not tasks:
            raise HTTPException(404, "Task not found")
    elif body.party_id:
        tasks = [
            t for t in STORE["tasks"]
            if t.get("party_id") == body.party_id and t.get("status") != "Closed"
        ][: max(1, min(body.limit, 50))]
        if not tasks:
            raise HTTPException(404, "No open tasks for party")
    else:
        tasks = sorted(
            [t for t in STORE["tasks"] if t.get("status") != "Closed"],
            key=lambda t: -(t.get("sla_consumed_pct") or 0),
        )[: max(1, min(body.limit, 50))]

    for t in tasks:
        party = next((x for x in STORE["parties"] if x.get("id") == t.get("party_id")), None)
        if not party:
            party = next(
                (x for x in STORE["parties"] if x.get("party") == t.get("party") and x.get("entity") == t.get("entity")),
                {},
            )
        rec = recommend_nba(t, party or {}, STORE)
        STORE["nba_recommendations"] = [
            r for r in STORE["nba_recommendations"]
            if not (r.get("task_id") == t["id"] and r.get("status") == "proposed")
        ]
        STORE["nba_recommendations"].insert(0, rec)
        created.append(rec)

    STORE["nba_recommendations"] = STORE["nba_recommendations"][:200]
    _touch_phase2()
    return {"items": created, "total": len(created)}


@api.get("/nba")
def nba_list(status: Optional[str] = "proposed", limit: int = 50):
    _seed_p2()
    items = STORE["nba_recommendations"]
    if status:
        items = [r for r in items if r.get("status") == status]
    return {"items": items[:limit], "total": len(items)}


def _nba_execute_impl(nid: str, user: dict):
    require_feature("agents.nba")
    require_phase2_write(user)
    _seed_p2()
    rec = next((r for r in STORE["nba_recommendations"] if r["id"] == nid), None)
    if not rec:
        raise HTTPException(404, "NBA recommendation not found")
    if rec.get("status") == "executed":
        raise HTTPException(409, "Already executed")
    tid = rec.get("task_id")
    t = next((x for x in STORE["tasks"] if x["id"] == tid), None)
    if not t:
        raise HTTPException(404, "Task not found")

    action = rec.get("action_type")
    note = (
        f"[NBA] {action} · owner {rec.get('owner_role')} · due {rec.get('due_date')} · "
        f"channel {rec.get('channel')}. Rationale: {rec.get('rationale')}"
    )
    STORE["comments"].insert(0, {
        "id": f"CMT-{uuid.uuid4().hex[:8].upper()}",
        "task_id": tid,
        "author": user.get("name") or user.get("email"),
        "author_role": user.get("role"),
        "body": note,
        "at": datetime.now(timezone.utc).isoformat(),
    })

    if action == "escalate" and rec.get("escalation_level"):
        t["escalation_level"] = rec["escalation_level"]
        STORE["notifications"].insert(0, {
            "id": f"NOT-{uuid.uuid4().hex[:8].upper()}",
            "type": "Escalation",
            "task_id": tid,
            "severity": t.get("severity") or "High",
            "title": f"NBA escalate → {rec['escalation_level']} · {t.get('party', '')[:40]}",
            "recipients": ["Team Lead", "Department Head"],
            "created_at": datetime.now(timezone.utc).isoformat(),
            "read": False,
        })
    elif action == "request_evidence":
        STORE["notifications"].insert(0, {
            "id": f"NOT-{uuid.uuid4().hex[:8].upper()}",
            "type": "Evidence Request",
            "task_id": tid,
            "severity": "Medium",
            "title": f"NBA evidence request · {t.get('party', '')[:40]}",
            "recipients": [t.get("current_owner") or "Delegate"],
            "created_at": datetime.now(timezone.utc).isoformat(),
            "read": False,
            "body": note,
        })
    elif action in ("soft_reminder", "payment_request", "route_legal", "classify_reason", "comment"):
        tpl_key = rec.get("template_key") or "reminder_soft"
        tpl = _find_template(tpl_key)
        if tpl:
            party = next((x for x in STORE["parties"] if x.get("id") == rec.get("party_id")), None)
            rendered = render_template(tpl, build_comm_context(t, party, fmt_inr))
            com = {
                "id": f"COM-{uuid.uuid4().hex[:8].upper()}",
                "template_key": tpl["key"],
                "template_id": tpl["id"],
                "task_id": tid,
                "party_id": rec.get("party_id"),
                "party": t.get("party"),
                "entity": t.get("entity"),
                "channel": rec.get("channel") or "in_app",
                "subject": rendered["subject"],
                "body": rendered["body"],
                "status": "draft",
                "created_at": datetime.now(timezone.utc).isoformat(),
                "created_by": user.get("email"),
                "nba_id": nid,
            }
            STORE["communications"].insert(0, com)

    rec["status"] = "executed"
    rec["executed_at"] = datetime.now(timezone.utc).isoformat()
    rec["executed_by"] = user.get("email")
    STORE["audit_trail"].insert(0, {
        "id": f"AT-{uuid.uuid4().hex[:8].upper()}",
        "at": datetime.now(timezone.utc).isoformat(),
        "actor": user.get("email"),
        "action": "nba_executed",
        "entity_type": "nba",
        "entity_id": nid,
        "details": action,
        "event": "NBA Executed",
        "task_id": tid,
    })
    _touch_phase2()
    return {"recommendation": rec}


@api.post("/nba/{nid}/execute")
def nba_execute(nid: str, user=Depends(current_user)):
    return _nba_execute_impl(nid, user)


@api.post("/nba/{nid}/approve")
def nba_approve(nid: str, user=Depends(current_user)):
    """Spec alias for /nba/{id}/execute."""
    return _nba_execute_impl(nid, user)


# ---------------- Excel Ingestion ----------------
@api.get("/ingestion/schema")
def ingestion_schema():
    return get_schema()

@api.post("/ingestion/session")
def ingestion_create_session(user=Depends(current_user)):
    sid = create_session()
    return {"session_id": sid, "status": "created"}

@api.get("/ingestion/session/{session_id}")
def ingestion_get_session(session_id: str, user=Depends(current_user)):
    session = INGESTION_SESSIONS.get(session_id)
    if not session:
        raise HTTPException(404, "Session not found")
    return {
        "session_id": session_id,
        "status": session["status"],
        "created_at": session["created_at"],
        "files": {
            k: {
                "filename": v["filename"],
                "row_count": v["parsed"]["row_count"],
                "uploaded_at": v["uploaded_at"],
                "sha256": v.get("sha256"),
                "size": v.get("size"),
            }
            for k, v in session["files"].items()
        },
        "validation": session.get("validation"),
        "committed_at": session.get("committed_at"),
    }

@api.post("/ingestion/upload/{session_id}")
async def ingestion_upload(session_id: str, file_type: str = Form(...), file: UploadFile = File(...), user=Depends(current_user)):
    if file_type not in FILE_TYPES:
        raise HTTPException(400, f"file_type must be one of {FILE_TYPES}")
    if session_id not in INGESTION_SESSIONS:
        raise HTTPException(404, "Session not found")
    content = await file.read()
    if not content:
        raise HTTPException(400, "Empty file")
    digest = hashlib.sha256(content).hexdigest()
    # Detect prior commits but do not block staging — commit path still enforces duplicates.
    dups = await find_duplicate_hashes(db, [digest])
    try:
        meta = save_upload(session_id, file_type, file.filename or f"{file_type}.xlsx", content)
    except Exception as e:
        raise HTTPException(400, str(e))
    prior_warning = None
    if dups:
        prior = dups[0]
        prior_warning = {
            "code": "duplicate_file_hash",
            "message": (
                "This file SHA-256 was already committed in a prior ingestion. "
                "You can still map and review it in this session; Push to database "
                "will stay blocked unless a controller overrides with force=true."
            ),
            "sha256": digest,
            "prior_session_id": prior.get("session_id"),
            "prior_filename": prior.get("filename"),
            "committed_at": prior.get("committed_at"),
        }
    return {
        "session_id": session_id,
        "file_type": file_type,
        "filename": meta["filename"],
        "row_count": meta["parsed"]["row_count"],
        "mapping_coverage_pct": meta["parsed"]["mapping"]["coverage_pct"],
        "sha256": meta.get("sha256"),
        "size": meta.get("size"),
        "prior_commit_warning": prior_warning,
    }

@api.get("/ingestion/mapping/{session_id}")
def ingestion_mapping(session_id: str, user=Depends(current_user)):
    try:
        return get_mapping_report(session_id)
    except ValueError as e:
        raise HTTPException(404, str(e))

@api.post("/ingestion/validate/{session_id}")
def ingestion_validate(session_id: str, user=Depends(current_user)):
    try:
        return validate_session(session_id)
    except ValueError as e:
        raise HTTPException(400, str(e))

@api.post("/ingestion/commit/{session_id}")
async def ingestion_commit(
    session_id: str,
    force: bool = False,
    user=Depends(current_user),
):
    session = INGESTION_SESSIONS.get(session_id)
    if not session:
        raise HTTPException(404, "Session not found")
    if session.get("status") == "committed":
        raise HTTPException(
            status_code=409,
            detail={
                "code": "already_committed",
                "message": f"Session {session_id} was already committed",
                "committed_at": session.get("committed_at"),
            },
        )
    try:
        raw_parties = parties_for_commit(session_id)
    except ValueError as e:
        raise HTTPException(400, str(e))

    hashes = session_file_hashes(session)
    if not hashes:
        raise HTTPException(
            400,
            detail={
                "code": "missing_file_hash",
                "message": "Uploaded files lack SHA-256 digests — re-upload files before commit",
            },
        )

    dups = await find_duplicate_hashes(db, [h["sha256"] for h in hashes])
    if dups and not force:
        raise HTTPException(
            status_code=409,
            detail={
                "code": "duplicate_file_hash",
                "message": (
                    "One or more files were already committed in a prior ingestion. "
                    "Refuse to duplicate party load. Controllers may pass force=true "
                    "only with documented override."
                ),
                "duplicates": [
                    {
                        "sha256": d.get("sha256"),
                        "filename": d.get("filename"),
                        "file_type": d.get("file_type"),
                        "prior_session_id": d.get("session_id"),
                        "committed_at": d.get("committed_at"),
                    }
                    for d in dups
                ],
            },
        )

    parties = build_parties_from_raw(raw_parties)

    # Pre-commit DQ formula gate — do not mutate STORE if critical identities fail
    pre = audit_parties(parties, source="ingestion_precommit")
    if pre["summary"].get("blocked") and not force:
        criticals = [e for e in pre["exceptions"] if e.get("severity") == "critical"][:25]
        raise HTTPException(
            status_code=409,
            detail={
                "code": "dq_gate_blocked",
                "message": (
                    f"Commit blocked by DQ formula gate: {pre['summary']['critical']} critical "
                    "identity breaks. Fix Excel or re-validate. Controllers may pass force=true "
                    "only with documented override."
                ),
                "summary": pre["summary"],
                "exceptions": criticals,
            },
        )

    now = datetime.now(timezone.utc).isoformat()
    snap = snapshot_operational_store(STORE)
    applied = None
    try:
        rebuild_derived_state(parties)
        applied = apply_audit_to_store(STORE, source="ingestion")

        # Update local seed backup before MongoDB mutates dicts with _id
        seed_path = ROOT_DIR / "parties_seed.json"
        backup = [
            {k: v for k, v in p.items() if k not in ("id", "risk_score", "risk_band", "status", "_id")}
            for p in parties
        ]
        seed_path.write_text(json.dumps(backup, indent=2))

        run_doc = {
            "session_id": session_id,
            "committed_at": now,
            "committed_by": user.get("email"),
            "party_count": len(parties),
            "source_file": session.get("party_source"),
            "files": list(session["files"].keys()),
            "file_hashes": hashes,
            "validation_score": (session.get("validation") or {}).get("overall_score"),
            "dq_gate": applied.get("summary"),
            "force_override": bool(force),
            "duplicate_override": bool(force and dups),
        }
        await persist_commit_mongo(
            db,
            store=STORE,
            parties=parties,
            session=session,
            session_id=session_id,
            run_doc=run_doc,
            hashes=hashes,
            committed_by=user.get("email"),
            parties_for_mongo_fn=parties_for_mongo,
            replace_core_state_fn=replace_core_state,
            parties_before=list(snap.get("parties") or []),
            operational_before=snap,
        )

        # Loop 20: capture live-period snapshot on successful commit (unlocks AGE-008 / PROV-007)
        snap_doc = build_snapshot_doc(
            LIVE_PERIOD,
            parties,
            tasks=STORE.get("tasks") or [],
            exceptions=STORE.get("exceptions") or [],
            source=f"ingestion:{session_id}",
        )
        await replace_period_snapshot(db, snap_doc)
        STORE.setdefault("period_snapshots", {})[LIVE_PERIOD] = snap_doc
        # Also refresh prior demo periods only if missing (keep seeds)
        STORE["reporting_pack"] = {
            "party_count": len(parties),
            "source": session.get("party_source"),
            "session_id": session_id,
            "committed_at": now,
            "file_hashes": [h.get("sha256") for h in hashes],
        }
    except Exception:
        logging.exception("Ingestion commit failed — rolling back in-memory STORE")
        restore_operational_store(STORE, snap)
        raise HTTPException(
            status_code=500,
            detail={
                "code": "commit_failed",
                "message": "Ingestion commit failed; application state was rolled back",
            },
        )

    session["status"] = "committed"
    session["committed_at"] = now
    session["file_hashes"] = hashes
    STORE["audit_trail"].append({
        "id": f"AT-{len(STORE['audit_trail'])+1:05d}",
        "event": "Excel Ingestion Commit" + (" (force override)" if force else ""),
        "task_id": None,
        "actor": user.get("email"),
        "at": now,
        "details": (
            f"Ingested {len(parties)} parties from {session.get('party_source')} ({session_id}); "
            f"DQ gate {applied.get('summary', {}).get('gate_status')}; "
            f"files={','.join(h['sha256'][:12] for h in hashes)}"
        ),
    })

    return {
        "session_id": session_id,
        "status": "committed",
        "parties": len(parties),
        "exceptions": len(STORE["exceptions"]),
        "tasks": len(STORE["tasks"]),
        "dq_gate": applied.get("gate") or applied.get("summary"),
        "force_override": bool(force),
        "file_hashes": hashes,
        "message": f"Successfully loaded {len(parties)} parties into database and rebuilt application state.",
    }


@api.post("/ingestion/runs/{session_id}/reverse")
async def ingestion_reverse(
    session_id: str,
    confirm: bool = False,
    user=Depends(current_user),
    idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key"),
):
    """
    Reverse an ingestion run — restore state to pre-commit.
    Requires confirm=true query param for safety.
    """
    if not confirm:
        raise HTTPException(
            400,
            detail={
                "code": "confirm_required",
                "message": "Reversing ingestion is destructive. Pass confirm=true to proceed.",
            },
        )

    if idempotency_key:
        scoped = f"ingest_reverse:{session_id}:{idempotency_key}"
        cached = await get_idempotent_response(db, scoped)
        if cached is not None:
            return cached

    result = await reverse_ingestion_run(
        db,
        session_id=session_id,
        store=STORE,
        actor=user.get("email"),
        rebuild_fn=rebuild_derived_state,
        parties_for_mongo_fn=parties_for_mongo,
        replace_core_state_fn=replace_core_state,
    )

    if not result.get("ok"):
        raise HTTPException(
            404 if result.get("error") == "run_not_found" else 400,
            detail=result,
        )

    schedule_persist_phase2()
    if idempotency_key:
        await put_idempotent_response(db, f"ingest_reverse:{session_id}:{idempotency_key}", result, ttl_hours=24)
    return result


@api.post("/ingestion/runs/{session_id}/replay")
async def ingestion_replay(
    session_id: str,
    confirm: bool = False,
    user=Depends(current_user),
    idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key"),
):
    """Full replay — restore committed parties_after snapshot into STORE + Mongo."""
    if not confirm:
        raise HTTPException(
            400,
            detail={
                "code": "confirm_required",
                "message": "Replay overwrites live parties. Pass confirm=true to proceed.",
            },
        )

    if idempotency_key:
        scoped = f"ingest_replay:{session_id}:{idempotency_key}"
        cached = await get_idempotent_response(db, scoped)
        if cached is not None:
            return cached

    result = await replay_ingestion_run(
        db,
        session_id=session_id,
        store=STORE,
        actor=user.get("email"),
        rebuild_fn=rebuild_derived_state,
        parties_for_mongo_fn=parties_for_mongo,
        replace_core_state_fn=replace_core_state,
    )

    if not result.get("ok"):
        error = result.get("error")
        if error == "run_not_found":
            raise HTTPException(404, detail=result)
        if error == "replay_not_available":
            raise HTTPException(501, detail=result)
        raise HTTPException(400, detail=result)

    schedule_persist_phase2()
    if idempotency_key:
        await put_idempotent_response(db, f"ingest_replay:{session_id}:{idempotency_key}", result, ttl_hours=24)
    return result


# ---------------- IA Scope (Operational Work) ----------------
class IaScopeMappingPatch(BaseModel):
    fy: Optional[str] = None
    period: Optional[str] = None
    sheet_map: Optional[Dict[str, Optional[str]]] = None


class IaScopePreviewPatch(BaseModel):
    fy: Optional[str] = None
    period: Optional[str] = None
    pack: Optional[Dict[str, Any]] = None


class IaScopeLivePatch(BaseModel):
    fy: Optional[str] = None
    period: Optional[str] = None
    sheets: Optional[Dict[str, Any]] = None
    pack: Optional[Dict[str, Any]] = None
    reminder_override_emails: Optional[List[str]] = None


class IaScopeDataRequirementSave(BaseModel):
    pack_id: Optional[str] = None
    session_id: Optional[str] = None
    scope_row_index: int
    scope_sr_no: Optional[str] = ""
    scope_label: Optional[str] = ""
    responses: List[Dict[str, Any]] = Field(default_factory=list)


class IaScopeReminderRequest(BaseModel):
    pack_id: str
    scope_row_index: Optional[int] = None
    override_emails: Optional[List[str]] = None
    reminder_override_emails: Optional[List[str]] = None  # persist on pack when provided


@api.get("/ia-scope/schema")
def ia_scope_schema(user=Depends(current_user)):
    schema = ia_get_schema()
    ia_users = [
        {k: v for k, v in u.items() if k != "password"}
        for u in DEMO_USERS
        if (u.get("department") or "") == "Internal Audit"
    ]
    schema["audit_team_leads"] = [
        {"id": u["id"], "name": u["name"], "email": u["email"], "role": u["role"]}
        for u in ia_users
        if u.get("role") in ("Team Lead", "Group IA Head")
    ]
    schema["audit_team_members"] = [
        {"id": u["id"], "name": u["name"], "email": u["email"], "role": u["role"]}
        for u in ia_users
        if u.get("role") == "Delegate"
    ]
    return schema


@api.post("/ia-scope/session")
def ia_scope_create_session(user=Depends(current_user)):
    require_write(user)
    sid = ia_create_session()
    return {"session_id": sid, "status": "created"}


@api.get("/ia-scope/session/{session_id}")
def ia_scope_get_session(session_id: str, user=Depends(current_user)):
    try:
        session = ia_get_session(session_id)
    except ValueError as e:
        raise HTTPException(404, str(e))
    return {
        "session_id": session_id,
        "status": session.get("status"),
        "filename": session.get("filename"),
        "fy": session.get("fy"),
        "period": session.get("period"),
        "excel_sheets": session.get("excel_sheets") or [],
        "mapping": session.get("mapping"),
        "committed_at": session.get("committed_at"),
        "committed_pack_id": session.get("committed_pack_id"),
    }


@api.post("/ia-scope/upload/{session_id}")
async def ia_scope_upload(session_id: str, file: UploadFile = File(...), user=Depends(current_user)):
    require_write(user)
    try:
        ia_get_session(session_id)
    except ValueError as e:
        raise HTTPException(404, str(e))
    content = await file.read()
    if not content:
        raise HTTPException(400, "Empty file")
    try:
        meta = ia_save_upload(session_id, file.filename or "ia_scope.xlsx", content)
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        raise HTTPException(400, f"Failed to parse workbook: {e}")
    return {"session_id": session_id, **meta}


@api.get("/ia-scope/mapping/{session_id}")
def ia_scope_mapping(session_id: str, user=Depends(current_user)):
    try:
        return ia_get_mapping_report(session_id)
    except ValueError as e:
        raise HTTPException(404, str(e))


@api.patch("/ia-scope/mapping/{session_id}")
def ia_scope_patch_mapping(session_id: str, body: IaScopeMappingPatch, user=Depends(current_user)):
    require_write(user)
    try:
        return ia_patch_mapping(session_id, body.model_dump(exclude_none=True))
    except ValueError as e:
        raise HTTPException(400, str(e))


@api.get("/ia-scope/preview/{session_id}")
def ia_scope_preview(session_id: str, user=Depends(current_user)):
    try:
        return ia_get_preview(session_id)
    except ValueError as e:
        raise HTTPException(404, str(e))


@api.patch("/ia-scope/preview/{session_id}")
def ia_scope_patch_preview(session_id: str, body: IaScopePreviewPatch, user=Depends(current_user)):
    require_write(user)
    try:
        return ia_patch_preview(session_id, body.model_dump(exclude_none=True))
    except ValueError as e:
        raise HTTPException(400, str(e))


@api.post("/ia-scope/commit/{session_id}")
async def ia_scope_commit(session_id: str, user=Depends(current_user)):
    require_write(user)
    try:
        result = await ia_commit_session(db, STORE, session_id, user)
    except ValueError as e:
        raise HTTPException(400, str(e))
    return result


@api.get("/ia-scope/live")
async def ia_scope_live(user=Depends(current_user)):
    doc = await ia_load_live(db, STORE)
    if not doc:
        return {"live": None}
    return {"live": doc}


@api.patch("/ia-scope/live")
async def ia_scope_patch_live(body: IaScopeLivePatch, user=Depends(current_user)):
    require_write(user)
    try:
        doc = await ia_save_live(db, STORE, body.model_dump(exclude_none=True), user)
    except ValueError as e:
        raise HTTPException(400, str(e))
    return {"live": doc, "message": "Live IA Scope pack saved"}


@api.get("/ia-scope/versions")
async def ia_scope_versions(
    fy: Optional[str] = None,
    period: Optional[str] = None,
    user=Depends(current_user),
):
    return {"versions": await ia_list_versions(db, fy=fy, period=period)}


@api.get("/ia-scope/packs/{pack_id}")
async def ia_scope_get_pack(pack_id: str, user=Depends(current_user)):
    doc = await ia_get_pack(db, pack_id)
    if not doc:
        raise HTTPException(404, "Pack not found")
    return doc


@api.get("/ia-scope/export.xlsx")
async def ia_scope_export(pack_id: Optional[str] = None, user=Depends(current_user)):
    if pack_id:
        doc = await ia_get_pack(db, pack_id)
    else:
        doc = await ia_load_live(db, STORE)
    if not doc:
        raise HTTPException(404, "No IA Scope pack to export")
    payload = ia_build_export(doc)
    fname = f"IA_Scope_{doc.get('fy')}_{doc.get('period')}_v{doc.get('version')}.xlsx"
    return Response(
        content=payload,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


@api.get("/ia-scope/data-requirements/questions")
async def ia_scope_data_requirement_questions(user=Depends(current_user)):
    questions = await ia_ensure_dr_questions(db)
    return {
        "count": len(questions),
        "questions": [
            {
                "id": q.get("id") or q.get("_id"),
                "sr_no": q.get("sr_no"),
                "area": q.get("area"),
                "particulars": q.get("particulars"),
                "relevant_period": q.get("relevant_period"),
                "source_file": q.get("source_file"),
                "source_sheet": q.get("source_sheet"),
            }
            for q in questions
        ],
    }


@api.get("/ia-scope/data-requirements")
async def ia_scope_get_data_requirements(
    scope_row_index: int,
    pack_id: Optional[str] = None,
    session_id: Optional[str] = None,
    scope_sr_no: Optional[str] = "",
    scope_label: Optional[str] = "",
    user=Depends(current_user),
):
    if pack_id is None and session_id is None:
        raise HTTPException(400, "pack_id or session_id is required")
    try:
        return await ia_get_data_requirements(
            db,
            scope_row_index=scope_row_index,
            pack_id=pack_id,
            session_id=session_id,
            scope_sr_no=scope_sr_no or "",
            scope_label=scope_label or "",
        )
    except ValueError as e:
        raise HTTPException(400, str(e))


@api.put("/ia-scope/data-requirements")
async def ia_scope_put_data_requirements(body: IaScopeDataRequirementSave, user=Depends(current_user)):
    require_write(user)
    if not body.pack_id and not body.session_id:
        raise HTTPException(400, "pack_id or session_id is required")
    try:
        return await ia_save_data_requirements(
            db,
            scope_row_index=body.scope_row_index,
            responses=body.responses,
            user=user,
            pack_id=body.pack_id,
            session_id=body.session_id,
            scope_sr_no=body.scope_sr_no or "",
            scope_label=body.scope_label or "",
        )
    except ValueError as e:
        raise HTTPException(400, str(e))


@api.post("/ia-scope/data-requirements/files")
async def ia_scope_upload_data_requirement_file(
    file: UploadFile = File(...),
    scope_row_index: int = Form(...),
    sr_no: str = Form(...),
    pack_id: Optional[str] = Form(None),
    session_id: Optional[str] = Form(None),
    scope_sr_no: Optional[str] = Form(""),
    scope_label: Optional[str] = Form(""),
    question_id: Optional[str] = Form(""),
    user=Depends(current_user),
):
    """Auditee/IA upload of a document against one data-requirement question."""
    require_write(user)
    if not pack_id and not session_id:
        raise HTTPException(400, "pack_id or session_id is required")
    raw = await file.read()
    try:
        return await ia_add_dr_attachment(
            db,
            scope_row_index=scope_row_index,
            sr_no=sr_no,
            filename=file.filename or "upload.bin",
            data=raw,
            content_type=file.content_type or "application/octet-stream",
            user=user,
            pack_id=pack_id,
            session_id=session_id,
            scope_sr_no=scope_sr_no or "",
            scope_label=scope_label or "",
            question_id=question_id or "",
        )
    except ValueError as e:
        msg = str(e)
        if "too large" in msg.lower():
            raise HTTPException(413, msg)
        raise HTTPException(400, msg)
    except Exception as exc:  # noqa: BLE001
        logging.exception("Data requirement file upload failed")
        raise HTTPException(503, f"Document vault unavailable: {exc}") from exc


@api.get("/ia-scope/data-requirements/files/{file_id}/download")
async def ia_scope_download_data_requirement_file(file_id: str, user=Depends(current_user)):
    found = await ia_find_dr_attachment(db, file_id)
    if not found or not found.get("attachment"):
        raise HTTPException(404, "Attachment not found")
    att = found["attachment"]
    if not att.get("object_key"):
        raise HTTPException(404, "No vaulted file for this attachment")
    try:
        data = get_and_verify(
            att["object_key"],
            att.get("sha256") or "",
            backend=att.get("storage_backend"),
            bucket=att.get("bucket"),
        )
    except FileNotFoundError as exc:
        raise HTTPException(404, "Attachment object missing from vault") from exc
    except HashMismatchError as exc:
        raise HTTPException(409, f"SHA-256 mismatch for attachment: {exc}") from exc
    filename = att.get("name") or "attachment.bin"
    return Response(
        content=data,
        media_type=att.get("content_type") or "application/octet-stream",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@api.delete("/ia-scope/data-requirements/files/{file_id}")
async def ia_scope_delete_data_requirement_file(file_id: str, user=Depends(current_user)):
    require_write(user)
    try:
        return await ia_delete_dr_attachment(db, file_id=file_id, user=user)
    except ValueError as e:
        raise HTTPException(404, str(e))


@api.get("/ia-scope/data-requirements/pending")
async def ia_scope_pending_data_requirements(
    pack_id: str,
    scope_row_index: Optional[int] = None,
    user=Depends(current_user),
):
    doc = await ia_get_pack(db, pack_id)
    if not doc:
        raise HTTPException(404, "Pack not found")
    pending = await ia_collect_pending_dr(db, doc, scope_row_index=scope_row_index)
    return {
        "pack_id": pack_id,
        "pending_count": len(pending),
        "pending": pending,
        "reminder_override_emails": doc.get("reminder_override_emails") or [],
    }


@api.get("/ia-scope/dashboard")
async def ia_scope_submission_dashboard(
    pack_id: Optional[str] = None,
    user=Depends(current_user),
):
    """Pending Requirement List dashboard (Sample 4) + per-scope submission %."""
    if pack_id:
        doc = await ia_get_pack(db, pack_id)
    else:
        doc = await ia_load_live(db, STORE)
    if not doc:
        raise HTTPException(404, "No IA Scope pack found")
    return await ia_build_submission_dashboard(db, doc)


@api.post("/ia-scope/data-requirements/reminders")
async def ia_scope_send_data_requirement_reminders(
    body: IaScopeReminderRequest,
    user=Depends(current_user),
):
    """Send/queue reminder emails for pending data requirements to assignees, leads, and managers."""
    require_write(user)
    doc = await ia_get_pack(db, body.pack_id)
    if not doc:
        raise HTTPException(404, "Pack not found")
    if body.reminder_override_emails is not None:
        try:
            doc = await ia_save_live(
                db,
                STORE,
                {"reminder_override_emails": body.reminder_override_emails},
                user,
            )
        except ValueError:
            # Pack may be archived — still send with request-level overrides
            doc["reminder_override_emails"] = body.reminder_override_emails
    try:
        result = await ia_send_dr_reminders(
            db,
            STORE,
            pack=doc,
            users=DEMO_USERS,
            actor=user,
            scope_row_index=body.scope_row_index,
            override_emails=body.override_emails,
            source="manual",
        )
    except ValueError as e:
        raise HTTPException(400, str(e))
    return result


@api.get("/ia-scope/data-requirements/reminders")
async def ia_scope_list_data_requirement_reminders(
    pack_id: Optional[str] = None,
    limit: int = 20,
    user=Depends(current_user),
):
    return {
        "reminders": await ia_list_dr_reminders(db, pack_id=pack_id, limit=min(limit, 100)),
    }


# ---------------- ATR — Action Taken Report (Agentic AI Reporting) ----------------
class AtrItemPatch(BaseModel):
    person_responsible: Optional[str] = None
    owner_email: Optional[str] = None
    target_date: Optional[str] = None
    revised_target_date: Optional[str] = None
    implementation_due: Optional[str] = None
    owner_status: Optional[str] = None
    auditor_status: Optional[str] = None
    auditor_remarks: Optional[str] = None
    non_closure_reason: Optional[str] = None
    management_response: Optional[str] = None
    classification: Optional[str] = None


class AtrRollForwardRequest(BaseModel):
    target_period: Optional[str] = None


@api.get("/atr/dashboard")
async def atr_dashboard(pack_id: Optional[str] = None, user=Depends(current_user)):
    return await atr_build_dashboard(db, pack_id=pack_id)


@api.get("/atr/packs")
async def atr_packs_list(limit: int = 50, user=Depends(current_user)):
    return {"items": await atr_list_packs(db, limit=min(limit, 100))}


@api.post("/atr/ensure-sample")
async def atr_ensure_sample_endpoint(user=Depends(current_user)):
    require_write(user)
    try:
        return await atr_ensure_sample(db, user)
    except FileNotFoundError as e:
        raise HTTPException(404, str(e))
    except Exception as e:
        logging.exception("ATR sample seed failed")
        raise HTTPException(500, str(e))


@api.post("/atr/upload")
async def atr_upload(
    file: UploadFile = File(...),
    entity: Optional[str] = None,
    period: Optional[str] = None,
    user=Depends(current_user),
):
    require_write(user)
    content = await file.read()
    if not content:
        raise HTTPException(400, "Empty file")
    try:
        return await atr_import_bytes(
            db,
            content=content,
            filename=file.filename or SAMPLE_ATR_FILENAME,
            user=user,
            entity_override=entity,
            period_override=period,
        )
    except Exception as e:
        logging.exception("ATR upload failed")
        raise HTTPException(400, f"Could not parse ATR workbook: {e}")


@api.get("/atr/reminders")
async def atr_reminders_list(limit: int = 50, user=Depends(current_user)):
    return {"reminders": await atr_list_reminders(db, limit=min(limit, 100))}


@api.post("/atr/reminders/run")
async def atr_reminders_run(user=Depends(current_user)):
    require_write(user)
    result = await atr_send_scheduled_reminders(db, STORE, source="manual", actor=user)
    if result.get("sent_count"):
        schedule_persist_phase2()
    return result


@api.get("/atr/packs/{pack_id}")
async def atr_pack_get(pack_id: str, user=Depends(current_user)):
    doc = await atr_get_pack(db, pack_id)
    if not doc:
        raise HTTPException(404, "ATR pack not found")
    return doc


@api.patch("/atr/packs/{pack_id}/items/{item_id}")
async def atr_pack_patch_item(
    pack_id: str,
    item_id: str,
    body: AtrItemPatch,
    user=Depends(current_user),
):
    require_write(user)
    patch = body.model_dump(exclude_unset=True)
    try:
        return await atr_update_item(
            db, pack_id=pack_id, item_id=item_id, patch=patch, user=user,
        )
    except ValueError as e:
        raise HTTPException(404 if "not found" in str(e).lower() else 400, str(e))


@api.post("/atr/packs/{pack_id}/roll-forward")
async def atr_pack_roll_forward(
    pack_id: str,
    body: AtrRollForwardRequest = AtrRollForwardRequest(),
    user=Depends(current_user),
):
    require_write(user)
    try:
        return await atr_roll_forward(
            db,
            pack_id=pack_id,
            user=user,
            target_period=body.target_period,
        )
    except ValueError as e:
        raise HTTPException(404 if "not found" in str(e).lower() else 400, str(e))


@api.post("/atr/packs/{pack_id}/recompute-score")
async def atr_pack_recompute_score(pack_id: str, user=Depends(current_user)):
    require_write(user)
    try:
        return await atr_compute_pack_score(db, pack_id=pack_id)
    except ValueError as e:
        raise HTTPException(404 if "not found" in str(e).lower() else 400, str(e))


# ---------------- Unique Observations (Sample 7 consolidation) ----------------
class UniqueItemPatch(BaseModel):
    qtr: Optional[str] = None
    entity: Optional[str] = None
    unit: Optional[str] = None
    area: Optional[str] = None
    title: Optional[str] = None
    rating: Optional[str] = None
    unique_theme: Optional[str] = None
    observation_text: Optional[str] = None
    implication: Optional[str] = None
    root_cause_theme: Optional[str] = None
    corrective_action: Optional[str] = None
    current_status: Optional[str] = None
    target_closure_date: Optional[str] = None
    owner: Optional[str] = None
    validation_status: Optional[str] = None
    mgmt_focus: Optional[bool] = None


class UniqueValidateRequest(BaseModel):
    item_ids: Optional[List[str]] = None
    validation_status: str = "confirmed"


class UniquePromoteRequest(BaseModel):
    report_id: str
    observation_ids: List[str]
    unique_theme: str
    pack_id: Optional[str] = None


class PresentationComposeRequest(BaseModel):
    pack_type: str = "audit_committee"
    slide_ids: Optional[List[str]] = None
    unique_pack_id: Optional[str] = None
    period: Optional[str] = None
    unit: Optional[str] = None
    entity: Optional[str] = None
    area: Optional[str] = None
    rating: Optional[str] = None
    themes: Optional[List[str]] = None
    max_detail_themes: int = 5


@api.get("/unique-observations/dashboard")
async def unique_observations_dashboard(
    pack_id: Optional[str] = None,
    period: Optional[str] = None,
    unit: Optional[str] = None,
    entity: Optional[str] = None,
    user=Depends(current_user),
):
    return await uo_build_dashboard(db, pack_id=pack_id, period=period, unit=unit, entity=entity)


@api.get("/unique-observations/drill")
async def unique_observations_drill(
    pack_id: Optional[str] = None,
    theme: Optional[str] = None,
    unit: Optional[str] = None,
    entity: Optional[str] = None,
    area: Optional[str] = None,
    rating: Optional[str] = None,
    limit: int = 200,
    user=Depends(current_user),
):
    return await uo_drill(
        db, pack_id=pack_id, theme=theme, unit=unit, entity=entity,
        area=area, rating=rating, limit=min(limit, 500),
    )


@api.get("/unique-observations/themes")
async def unique_observations_themes(pack_id: Optional[str] = None, user=Depends(current_user)):
    return {"themes": await uo_theme_catalog(db, pack_id=pack_id)}


@api.get("/unique-observations/packs")
async def unique_observations_packs(limit: int = 50, user=Depends(current_user)):
    return {"items": await uo_list_packs(db, limit=min(limit, 100))}


@api.post("/unique-observations/ensure-sample")
async def unique_observations_ensure_sample(user=Depends(current_user)):
    require_write(user)
    try:
        return await uo_ensure_sample(db, user)
    except FileNotFoundError as e:
        raise HTTPException(404, str(e))
    except Exception as e:
        logging.exception("Unique sample seed failed")
        raise HTTPException(500, str(e))


@api.post("/unique-observations/upload")
async def unique_observations_upload(
    file: UploadFile = File(...),
    period: Optional[str] = None,
    user=Depends(current_user),
):
    require_write(user)
    content = await file.read()
    if not content:
        raise HTTPException(400, "Empty file")
    try:
        return await uo_import_bytes(
            db, content=content, filename=file.filename or "unique.xlsx", user=user, period_override=period,
        )
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        logging.exception("Unique upload failed")
        raise HTTPException(500, str(e))


@api.get("/unique-observations/template.xlsx")
async def unique_observations_template(user=Depends(current_user)):
    data = uo_build_template([])
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=unique-observations-template.xlsx"},
    )


@api.get("/unique-observations/packs/{pack_id}")
async def unique_observations_pack_get(pack_id: str, user=Depends(current_user)):
    doc = await uo_get_pack(db, pack_id)
    if not doc:
        raise HTTPException(404, "Unique observation pack not found")
    return doc


@api.get("/unique-observations/packs/{pack_id}/export.xlsx")
async def unique_observations_pack_export(pack_id: str, user=Depends(current_user)):
    doc = await uo_get_pack(db, pack_id)
    if not doc:
        raise HTTPException(404, "Unique observation pack not found")
    data = uo_build_template(doc.get("items") or [])
    name = f"unique-observations-{(doc.get('period') or pack_id)}.xlsx"
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={name}"},
    )


@api.patch("/unique-observations/packs/{pack_id}/items/{item_id}")
async def unique_observations_patch_item(
    pack_id: str,
    item_id: str,
    body: UniqueItemPatch,
    user=Depends(current_user),
):
    require_write(user)
    patch = {k: v for k, v in body.model_dump().items() if v is not None}
    try:
        return await uo_update_item(db, pack_id=pack_id, item_id=item_id, patch=patch, user=user)
    except ValueError as e:
        raise HTTPException(404 if "not found" in str(e).lower() else 400, str(e))


@api.post("/unique-observations/packs/{pack_id}/validate")
async def unique_observations_validate(
    pack_id: str,
    body: UniqueValidateRequest,
    user=Depends(current_user),
):
    require_write(user)
    try:
        return await uo_validate_items(
            db, pack_id=pack_id, item_ids=body.item_ids,
            validation_status=body.validation_status, user=user,
        )
    except ValueError as e:
        raise HTTPException(404 if "not found" in str(e).lower() else 400, str(e))


@api.post("/unique-observations/promote-from-aor")
async def unique_observations_promote(body: UniquePromoteRequest, user=Depends(current_user)):
    require_write(user)
    try:
        return await uo_promote_from_aor(
            db,
            report_id=body.report_id,
            observation_ids=body.observation_ids,
            unique_theme=body.unique_theme,
            user=user,
            pack_id=body.pack_id,
        )
    except ValueError as e:
        raise HTTPException(404 if "not found" in str(e).lower() else 400, str(e))


# ---------------- Analytical datasets (Sample 8 Open Exposure, …) ----------------
@api.get("/analytical-datasets/types")
async def analytical_datasets_types(user=Depends(current_user)):
    return {"types": list(DATASET_TYPES), "schemas": ads_list_schemas()}


@api.get("/analytical-datasets/template.xlsx")
async def analytical_datasets_template(dataset_type: str = "custom", user=Depends(current_user)):
    dtype = (dataset_type or "custom").lower()
    if dtype not in DATASET_TYPES:
        raise HTTPException(400, f"Unknown dataset_type: {dataset_type}")
    data = ads_build_template(dtype)
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename=dataset-template-{dtype}.xlsx"},
    )


@api.get("/analytical-datasets/dashboard")
async def analytical_datasets_dashboard(dataset_type: str = "open_exposure", user=Depends(current_user)):
    return await ads_build_dashboard(db, dataset_type=dataset_type)


@api.get("/analytical-datasets/packs")
async def analytical_datasets_packs(
    dataset_type: Optional[str] = None,
    limit: int = 50,
    user=Depends(current_user),
):
    return {"items": await ads_list_packs(db, dataset_type=dataset_type, limit=min(limit, 100))}


@api.post("/analytical-datasets/ensure-sample")
async def analytical_datasets_ensure_sample(user=Depends(current_user)):
    require_write(user)
    try:
        return await ads_ensure_sample(db, user)
    except FileNotFoundError as e:
        raise HTTPException(404, str(e))
    except Exception as e:
        logging.exception("Open Exposure sample seed failed")
        raise HTTPException(500, str(e))


@api.post("/analytical-datasets/upload")
async def analytical_datasets_upload(
    file: UploadFile = File(...),
    dataset_type: str = "open_exposure",
    period: Optional[str] = None,
    as_of_date: Optional[str] = None,
    user=Depends(current_user),
):
    require_write(user)
    content = await file.read()
    if not content:
        raise HTTPException(400, "Empty file")
    try:
        return await ads_import_bytes(
            db, content=content, filename=file.filename or "dataset.xlsx", user=user,
            dataset_type=dataset_type, period=period, as_of_date=as_of_date,
        )
    except Exception as e:
        logging.exception("Analytical dataset upload failed")
        raise HTTPException(500, str(e))


@api.get("/analytical-datasets/packs/{pack_id}")
async def analytical_datasets_pack_get(pack_id: str, user=Depends(current_user)):
    doc = await ads_get_pack(db, pack_id)
    if not doc:
        raise HTTPException(404, "Dataset pack not found")
    return doc


@api.get("/analytical-datasets/variance")
async def analytical_datasets_variance(
    pack_a: str,
    pack_b: str,
    user=Depends(current_user),
):
    try:
        return await ads_variance(db, pack_a_id=pack_a, pack_b_id=pack_b)
    except ValueError as e:
        raise HTTPException(404 if "not found" in str(e).lower() else 400, str(e))


# ---------------- Presentation composer ----------------
@api.get("/presentations/catalog")
async def presentations_catalog(pack_type: Optional[str] = None, user=Depends(current_user)):
    return {"slides": pres_list_catalog(pack_type), "pack_types": ["audit_committee", "management_review", "internal_audit"]}


@api.post("/presentations/compose")
async def presentations_compose(body: PresentationComposeRequest, user=Depends(current_user)):
    require_write(user)
    try:
        return await pres_compose(
            db,
            user=user,
            pack_type=body.pack_type,
            slide_ids=body.slide_ids,
            unique_pack_id=body.unique_pack_id,
            period=body.period,
            unit=body.unit,
            entity=body.entity,
            area=body.area,
            rating=body.rating,
            themes=body.themes,
            max_detail_themes=body.max_detail_themes,
        )
    except Exception as e:
        logging.exception("Presentation compose failed")
        raise HTTPException(500, str(e))


@api.get("/presentations/runs/{run_id}")
async def presentations_run_get(run_id: str, user=Depends(current_user)):
    doc = await pres_get_run(db, run_id)
    if not doc:
        raise HTTPException(404, "Presentation run not found")
    return doc


@api.get("/presentations/runs/{run_id}/export.pdf")
async def presentations_run_pdf(run_id: str, user=Depends(current_user)):
    doc = await pres_get_run(db, run_id)
    if not doc:
        raise HTTPException(404, "Presentation run not found")
    try:
        data = pres_build_pdf(doc)
    except Exception as e:
        logging.exception("Presentation PDF failed")
        raise HTTPException(500, str(e))
    return Response(
        content=data,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=presentation-{run_id}.pdf"},
    )


@api.get("/presentations/runs/{run_id}/export.pptx")
async def presentations_run_pptx(run_id: str, user=Depends(current_user)):
    doc = await pres_get_run(db, run_id)
    if not doc:
        raise HTTPException(404, "Presentation run not found")
    try:
        data = pres_build_pptx(doc)
    except Exception as e:
        logging.exception("Presentation PPTX failed")
        raise HTTPException(500, str(e))
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
        headers={"Content-Disposition": f"attachment; filename=presentation-{run_id}.pptx"},
    )


class EntityUnitMapPut(BaseModel):
    version: Optional[int] = None
    mappings: List[Dict[str, Any]]


@api.get("/config/entity-unit-map")
async def entity_unit_map_get(user=Depends(current_user)):
    return euc_load()


@api.put("/config/entity-unit-map")
async def entity_unit_map_put(body: EntityUnitMapPut, user=Depends(current_user)):
    require_write(user)
    try:
        return euc_save(body.model_dump())
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        logging.exception("Entity-unit config save failed")
        raise HTTPException(500, str(e))


# ---------------- Audit Observation Management (Operational Work) ----------------
class AuditObservationPatch(BaseModel):
    title: Optional[str] = None
    area: Optional[str] = None
    point_type: Optional[str] = None
    risk_rating: Optional[str] = None
    risk_category: Optional[str] = None
    slide_label: Optional[str] = None
    background: Optional[str] = None
    observation: Optional[str] = None
    root_cause: Optional[str] = None
    implication_risk: Optional[str] = None
    implication: Optional[str] = None
    recommendation: Optional[str] = None
    observation_footnotes: Optional[str] = None
    table_amount_note: Optional[str] = None
    auditor: Optional[str] = None
    include_table: Optional[bool] = None
    observation_table: Optional[Dict[str, Any]] = None
    management_response: Optional[Dict[str, Any]] = None
    tables: Optional[List[Dict[str, Any]]] = None
    continuation_pages: Optional[List[Dict[str, Any]]] = None
    workflow_status: Optional[str] = None
    status: Optional[str] = None
    action_plan_status: Optional[str] = None
    unique_theme: Optional[str] = None
    is_unique_candidate: Optional[bool] = None
    unique_pack_item_id: Optional[str] = None
    change_note: Optional[str] = ""


class AuditObservationCreateRequest(BaseModel):
    title: str = ""
    report_id: Optional[str] = None
    area: Optional[str] = ""
    point_type: Optional[str] = "New"
    risk_rating: Optional[str] = "Medium"
    risk_category: Optional[str] = ""
    slide_label: Optional[str] = ""
    background: str = ""
    observation: str = ""
    root_cause: Optional[str] = ""
    implication_risk: Optional[str] = ""
    implication: Optional[str] = ""
    recommendation: Optional[str] = ""
    observation_footnotes: Optional[str] = ""
    table_amount_note: Optional[str] = ""
    auditor: Optional[str] = "N.A. Shah Associates LLP"
    include_table: Optional[bool] = False
    observation_table: Optional[Dict[str, Any]] = None
    management_response: Optional[Dict[str, Any]] = None
    workflow_status: Optional[str] = "draft"
    status: Optional[str] = None
    action_plan_status: Optional[str] = None
    unique_theme: Optional[str] = None
    is_unique_candidate: Optional[bool] = None
    unique_pack_item_id: Optional[str] = None


class AuditObservationFinalizeRequest(BaseModel):
    target_report_id: Optional[str] = None
    report_id: Optional[str] = None


class AuditObservationReportMetaPatch(BaseModel):
    title: Optional[str] = None
    entity: Optional[str] = None
    period: Optional[str] = None
    report_no: Optional[str] = None
    location: Optional[str] = None
    auditor: Optional[str] = None
    draft_date: Optional[str] = None
    final_date: Optional[str] = None
    change_note: Optional[str] = ""


class AuditObservationReparseRequest(BaseModel):
    change_note: Optional[str] = ""


class AuditObservationSectionPatch(BaseModel):
    content: str = ""
    change_note: Optional[str] = ""
    tables: Optional[List[Dict[str, Any]]] = None


class AuditBackgroundFields(BaseModel):
    scope_of_work: Optional[str] = ""
    objectives_of_audit: Optional[str] = ""
    management_responsibility: Optional[str] = ""


class AuditBackgroundSaveRequest(BaseModel):
    background_fields: AuditBackgroundFields
    auditor: Optional[str] = "N.A. Shah Associates LLP"
    target_report_id: Optional[str] = None
    report_id: Optional[str] = None


class AuditRiskRatingRow(BaseModel):
    rating: Optional[str] = ""
    indicator: Optional[str] = ""
    tone: Optional[str] = "low"


class AuditRiskLegendRow(BaseModel):
    label: Optional[str] = ""
    indicator: Optional[str] = ""


class AuditRiskCategoryRow(BaseModel):
    category: Optional[str] = ""
    description: Optional[str] = ""


class AuditRiskRatingFields(BaseModel):
    ratings_intro: Optional[str] = ""
    ratings: Optional[List[AuditRiskRatingRow]] = None
    legends_intro: Optional[str] = ""
    legends: Optional[List[AuditRiskLegendRow]] = None
    methodology_note: Optional[str] = ""
    categories_intro: Optional[str] = ""
    categories: Optional[List[AuditRiskCategoryRow]] = None


class AuditRiskRatingSaveRequest(BaseModel):
    risk_rating_fields: AuditRiskRatingFields
    auditor: Optional[str] = "N.A. Shah Associates LLP"
    target_report_id: Optional[str] = None
    report_id: Optional[str] = None


class AuditDistributionRow(BaseModel):
    report_type: Optional[str] = ""
    recipient: Optional[str] = ""
    designation: Optional[str] = ""


class AuditDistributionFields(BaseModel):
    rows: Optional[List[AuditDistributionRow]] = None
    note: Optional[str] = ""


class AuditDistributionSaveRequest(BaseModel):
    distribution_fields: AuditDistributionFields
    auditor: Optional[str] = "N.A. Shah Associates LLP"
    target_report_id: Optional[str] = None
    report_id: Optional[str] = None


class AuditSamplingRow(BaseModel):
    sr_no: Optional[str] = ""
    area: Optional[str] = ""
    checkpoint: Optional[str] = ""
    pop_count: Optional[str] = "-"
    pop_value: Optional[str] = "-"
    sample_count: Optional[str] = "-"
    sample_value: Optional[str] = "-"
    cov_count: Optional[str] = "-"
    cov_value: Optional[str] = "-"


class AuditSamplingPage(BaseModel):
    label: Optional[str] = ""
    slide_no: Optional[int] = None
    rows: Optional[List[AuditSamplingRow]] = None


class AuditSamplingFields(BaseModel):
    note: Optional[str] = ""
    pages: Optional[List[AuditSamplingPage]] = None


class AuditSamplingSaveRequest(BaseModel):
    sampling_fields: AuditSamplingFields
    auditor: Optional[str] = "N.A. Shah Associates LLP"
    target_report_id: Optional[str] = None
    report_id: Optional[str] = None


class AuditKeyMetricsRow(BaseModel):
    particulars: Optional[str] = ""
    period_a: Optional[str] = ""
    period_b: Optional[str] = ""
    emphasis: Optional[bool] = False


class AuditKeyMetricsFields(BaseModel):
    section_title: Optional[str] = "Audit score"
    period_a_label: Optional[str] = ""
    period_b_label: Optional[str] = ""
    slide_no: Optional[int] = 10
    note: Optional[str] = ""
    rows: Optional[List[AuditKeyMetricsRow]] = None
    score_source: Optional[str] = None
    score_computed_at: Optional[str] = None
    score_overridden_at: Optional[str] = None
    score_breakdown: Optional[Dict[str, Any]] = None
    score_process: Optional[float] = None
    score_action: Optional[float] = None
    score_total: Optional[float] = None
    score_tier: Optional[str] = None


class AuditKeyMetricsSaveRequest(BaseModel):
    key_metrics_fields: AuditKeyMetricsFields
    auditor: Optional[str] = "N.A. Shah Associates LLP"
    target_report_id: Optional[str] = None
    report_id: Optional[str] = None
    mark_manual: Optional[bool] = True


class AuditOverallAnalysisRow(BaseModel):
    area: Optional[str] = ""
    high: Optional[str] = "-"
    medium: Optional[str] = "-"
    low: Optional[str] = "-"
    recommendatory: Optional[str] = "-"
    informative: Optional[str] = "-"
    people: Optional[str] = "-"
    process: Optional[str] = "-"
    system: Optional[str] = "-"
    slide_ref: Optional[str] = ""


class AuditOverallAnalysisFields(BaseModel):
    slide_no: Optional[int] = 11
    note: Optional[str] = ""
    rows: Optional[List[AuditOverallAnalysisRow]] = None


class AuditOverallAnalysisSaveRequest(BaseModel):
    overall_analysis_fields: AuditOverallAnalysisFields
    auditor: Optional[str] = "N.A. Shah Associates LLP"
    target_report_id: Optional[str] = None
    report_id: Optional[str] = None


class AuditAreaWiseSummaryRow(BaseModel):
    sr_no: Optional[str] = ""
    area: Optional[str] = ""
    observation: Optional[str] = ""
    root_cause: Optional[str] = "-"
    risk_rating: Optional[str] = ""
    new_repeat: Optional[str] = ""
    slide_ref: Optional[str] = ""


class AuditAreaWiseSummaryFields(BaseModel):
    slide_no: Optional[int] = 12
    rows: Optional[List[AuditAreaWiseSummaryRow]] = None


class AuditAreaWiseSummarySaveRequest(BaseModel):
    area_wise_summary_fields: AuditAreaWiseSummaryFields
    auditor: Optional[str] = "N.A. Shah Associates LLP"
    target_report_id: Optional[str] = None
    report_id: Optional[str] = None


class AuditProcessImprovementItem(BaseModel):
    slide_title: Optional[str] = "Process Improvement Opportunities"
    slide_no: Optional[int] = 20
    area: Optional[str] = ""
    risk_rating: Optional[str] = "Recommendatory"
    new_repeat: Optional[str] = "New"
    headline: Optional[str] = ""
    background: Optional[str] = ""
    recommendation: Optional[str] = ""
    management_response: Optional[str] = ""
    person_responsible: Optional[str] = ""
    target_date: Optional[str] = ""


class AuditProcessImprovementFields(BaseModel):
    items: Optional[List[AuditProcessImprovementItem]] = None


class AuditProcessImprovementSaveRequest(BaseModel):
    process_improvement_fields: AuditProcessImprovementFields
    auditor: Optional[str] = "N.A. Shah Associates LLP"
    target_report_id: Optional[str] = None
    report_id: Optional[str] = None


class AuditOutstandingAgeingRow(BaseModel):
    ageing: Optional[str] = ""
    amount: Optional[str] = ""
    pct: Optional[str] = ""
    emphasis: Optional[bool] = False


class AuditOutstandingCustomerRow(BaseModel):
    unit_no: Optional[str] = ""
    customer_name: Optional[str] = ""
    amount: Optional[str] = ""
    remarks: Optional[str] = ""


class AuditOutstandingCustomerItem(BaseModel):
    slide_title: Optional[str] = "Outstanding customer due"
    slide_no: Optional[int] = 21
    risk_rating: Optional[str] = "Informative"
    new_repeat: Optional[str] = "Repeat"
    background: Optional[str] = ""
    information: Optional[str] = ""
    ageing_unit: Optional[str] = "(₹ in crores)"
    ageing_rows: Optional[List[AuditOutstandingAgeingRow]] = None
    notes: Optional[List[str]] = None
    top_customers: Optional[List[AuditOutstandingCustomerRow]] = None
    annexure_note: Optional[str] = ""


class AuditOutstandingCustomerFields(BaseModel):
    items: Optional[List[AuditOutstandingCustomerItem]] = None


class AuditOutstandingCustomerSaveRequest(BaseModel):
    outstanding_customer_fields: AuditOutstandingCustomerFields
    auditor: Optional[str] = "N.A. Shah Associates LLP"
    target_report_id: Optional[str] = None
    report_id: Optional[str] = None


class AuditVendorAdvanceRow(BaseModel):
    vendor_name: Optional[str] = ""
    ageing: Optional[str] = ""
    amount: Optional[str] = ""
    amount_last: Optional[str] = ""
    nature: Optional[str] = ""


class AuditVendorAdvanceTable(BaseModel):
    heading: Optional[str] = ""
    rows: Optional[List[AuditVendorAdvanceRow]] = None
    total_amount: Optional[str] = ""
    total_amount_last: Optional[str] = ""


class AuditVendorAdvancesItem(BaseModel):
    slide_title: Optional[str] = "Unadjusted vendor advances"
    slide_no: Optional[int] = 24
    risk_category: Optional[str] = "People & Process"
    risk_rating: Optional[str] = "Medium"
    new_repeat: Optional[str] = "Repeat"
    amount_unit: Optional[str] = "(₹ in lakhs)"
    tables: Optional[List[AuditVendorAdvanceTable]] = None


class AuditVendorAdvancesFields(BaseModel):
    items: Optional[List[AuditVendorAdvancesItem]] = None


class AuditVendorAdvancesSaveRequest(BaseModel):
    vendor_advances_fields: AuditVendorAdvancesFields
    auditor: Optional[str] = "N.A. Shah Associates LLP"
    target_report_id: Optional[str] = None
    report_id: Optional[str] = None


class AuditActionTakenRow(BaseModel):
    area: Optional[str] = ""
    open_prior: Optional[str] = "-"
    implemented: Optional[str] = "-"
    not_due: Optional[str] = "-"
    added_current: Optional[str] = "-"
    open_as_on: Optional[str] = "-"
    emphasis: Optional[bool] = False


class AuditActionTakenSummaryItem(BaseModel):
    slide_title: Optional[str] = "Action taken summary for previous audit observations"
    slide_no: Optional[int] = 33
    status_as_on: Optional[str] = "30-Mar-26"
    group_header: Optional[str] = "Total Observations"
    open_as_on_header: Optional[str] = "Open as on 30-Mar-26\n(A-B-C+D)"
    rows: Optional[List[AuditActionTakenRow]] = None
    annexure_note: Optional[str] = "Refer Annexure 7A for details"
    implemented_heading: Optional[str] = "Points which are implemented"
    implemented_points: Optional[List[str]] = None
    not_implemented_heading: Optional[str] = "Points which are not implemented"
    not_implemented_points: Optional[List[str]] = None


class AuditActionTakenSummaryFields(BaseModel):
    items: Optional[List[AuditActionTakenSummaryItem]] = None


class AuditActionTakenSummarySaveRequest(BaseModel):
    action_taken_summary_fields: AuditActionTakenSummaryFields
    auditor: Optional[str] = "N.A. Shah Associates LLP"
    target_report_id: Optional[str] = None
    report_id: Optional[str] = None


@api.get("/audit-observations/schema")
async def audit_observations_schema(user=Depends(current_user)):
    return {
        "required_fields": [{"id": k, "label": AOR_FIELD_LABELS[k]} for k in AOR_REQUIRED_FIELDS],
        "toc": aor_default_toc(),
        "accepted_types": ["application/pdf", ".pdf"],
        "sample_refs": [
            "Sample 5 - CMDCL_PMCC - Q4'26 - Internal Audit Report.pdf",
            "Sample 5 - PCPL Bangalore_Residential_H2 FY26 Internal Audit Report.pdf",
        ],
    }


# ---------------- Automated risk rating (Operational Work) ----------------
@api.get("/operations/risk-rating")
async def operations_risk_rating(user=Depends(current_user)):
    return await risk_rating_board(db)


# ---------------- Prior years audit archive (Operational Work Step 0) ----------------
class PriorAuditPatch(BaseModel):
    title: Optional[str] = None
    entity: Optional[str] = None
    unit: Optional[str] = None
    location: Optional[str] = None
    period: Optional[str] = None
    fy: Optional[str] = None
    report_no: Optional[str] = None
    auditor: Optional[str] = None
    status: Optional[str] = None
    notes: Optional[str] = None


@api.get("/prior-audits")
async def prior_audits_list(status: Optional[str] = None, limit: int = 100, user=Depends(current_user)):
    return {"items": await prior_list(db, status=status, limit=min(limit, 200))}


@api.get("/prior-audits/insights")
async def prior_audits_insights(user=Depends(current_user)):
    return await prior_insights(db)


@api.post("/prior-audits/upload")
async def prior_audits_upload(file: UploadFile = File(...), user=Depends(current_user)):
    require_write(user)
    content = await file.read()
    if not content:
        raise HTTPException(400, "Empty file")
    try:
        return await prior_upload(
            db,
            filename=file.filename or "prior-audit.pdf",
            data=content,
            content_type=file.content_type or "application/pdf",
            user=user,
        )
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        logging.exception("Prior audit upload failed")
        raise HTTPException(500, str(e))


@api.get("/prior-audits/{report_id}")
async def prior_audits_get(report_id: str, user=Depends(current_user)):
    doc = await prior_get(db, report_id)
    if not doc:
        raise HTTPException(404, "Prior audit report not found")
    return doc


@api.patch("/prior-audits/{report_id}")
async def prior_audits_patch(report_id: str, body: PriorAuditPatch, user=Depends(current_user)):
    require_write(user)
    try:
        return await prior_update(db, report_id, body.model_dump(exclude_unset=True), user)
    except ValueError as e:
        raise HTTPException(404 if "not found" in str(e).lower() else 400, str(e))


@api.delete("/prior-audits/{report_id}")
async def prior_audits_delete(report_id: str, user=Depends(current_user)):
    require_write(user)
    try:
        return await prior_delete(db, report_id)
    except ValueError as e:
        raise HTTPException(404, str(e))


@api.get("/audit-observations")
async def audit_observations_list(limit: int = 50, user=Depends(current_user)):
    return {"items": await aor_list_reports(db, limit=limit)}


@api.post("/audit-observations/ensure/cmdcl-sample")
async def audit_observations_ensure_cmdcl_sample(user=Depends(current_user)):
    """Convert bundled CMDCL Sample 5 PDF into editable report webpage (once)."""
    require_write(user)
    doc = await aor_ensure_cmdcl_sample(db, user)
    if not doc:
        raise HTTPException(404, f"Sample file not found on server ({SAMPLE_CMDCL_FILENAME})")
    return doc


@api.post("/audit-observations/upload")
async def audit_observations_upload(
    file: UploadFile = File(...),
    user=Depends(current_user),
):
    require_write(user)
    raw = await file.read()
    if len(raw) > 25 * 1024 * 1024:
        raise HTTPException(413, "File too large (max 25MB)")
    try:
        return await aor_upload_report(
            db,
            filename=file.filename or "audit-report.pdf",
            data=raw,
            content_type=file.content_type or "application/pdf",
            user=user,
        )
    except ValueError as e:
        raise HTTPException(400, str(e))


@api.get("/audit-observations/manual")
async def audit_observations_list_manual(report_id: Optional[str] = None, user=Depends(current_user)):
    try:
        return await aor_list_manual_observations(db, user, report_id)
    except ValueError as e:
        raise HTTPException(404 if "not found" in str(e).lower() else 400, str(e))


@api.get("/audit-observations/manual/preview")
async def audit_observations_manual_preview(report_id: Optional[str] = None, user=Depends(current_user)):
    """Full New Audit Report workspace (or uploaded report) preview."""
    try:
        return await aor_get_manual_report_preview(db, user, report_id)
    except ValueError as e:
        raise HTTPException(404 if "not found" in str(e).lower() else 400, str(e))


@api.get("/audit-observations/manual/background")
async def audit_observations_get_manual_background(report_id: Optional[str] = None, user=Depends(current_user)):
    try:
        return await aor_get_manual_background(db, user, report_id)
    except ValueError as e:
        raise HTTPException(404 if "not found" in str(e).lower() else 400, str(e))


@api.post("/audit-observations/manual/background")
async def audit_observations_save_manual_background(
    body: AuditBackgroundSaveRequest,
    user=Depends(current_user),
):
    require_write(user)
    payload = body.model_dump()
    try:
        if body.report_id:
            return await aor_save_manual_background(db, payload=payload, user=user, report_id=body.report_id)
        if body.target_report_id:
            return await aor_apply_background_to_report(
                db,
                target_report_id=body.target_report_id,
                payload=payload,
                user=user,
            )
        return await aor_save_manual_background(db, payload=payload, user=user)
    except ValueError as e:
        raise HTTPException(404 if "not found" in str(e).lower() else 400, str(e))


@api.get("/audit-observations/manual/risk-rating")
async def audit_observations_get_manual_risk_rating(report_id: Optional[str] = None, user=Depends(current_user)):
    try:
        return await aor_get_manual_risk_rating(db, user, report_id)
    except ValueError as e:
        raise HTTPException(404 if "not found" in str(e).lower() else 400, str(e))


@api.post("/audit-observations/manual/risk-rating")
async def audit_observations_save_manual_risk_rating(
    body: AuditRiskRatingSaveRequest,
    user=Depends(current_user),
):
    require_write(user)
    payload = body.model_dump()
    try:
        if body.report_id:
            return await aor_save_manual_risk_rating(db, payload=payload, user=user, report_id=body.report_id)
        if body.target_report_id:
            return await aor_apply_risk_rating_to_report(
                db,
                target_report_id=body.target_report_id,
                payload=payload,
                user=user,
            )
        return await aor_save_manual_risk_rating(db, payload=payload, user=user)
    except ValueError as e:
        raise HTTPException(404 if "not found" in str(e).lower() else 400, str(e))


@api.get("/audit-observations/manual/distribution")
async def audit_observations_get_manual_distribution(report_id: Optional[str] = None, user=Depends(current_user)):
    try:
        return await aor_get_manual_distribution(db, user, report_id)
    except ValueError as e:
        raise HTTPException(404 if "not found" in str(e).lower() else 400, str(e))


@api.post("/audit-observations/manual/distribution")
async def audit_observations_save_manual_distribution(
    body: AuditDistributionSaveRequest,
    user=Depends(current_user),
):
    require_write(user)
    payload = body.model_dump()
    try:
        if body.report_id:
            return await aor_save_manual_distribution(db, payload=payload, user=user, report_id=body.report_id)
        if body.target_report_id:
            return await aor_apply_distribution_to_report(
                db,
                target_report_id=body.target_report_id,
                payload=payload,
                user=user,
            )
        return await aor_save_manual_distribution(db, payload=payload, user=user)
    except ValueError as e:
        raise HTTPException(404 if "not found" in str(e).lower() else 400, str(e))


@api.get("/audit-observations/manual/sampling")
async def audit_observations_get_manual_sampling(report_id: Optional[str] = None, user=Depends(current_user)):
    try:
        return await aor_get_manual_sampling(db, user, report_id)
    except ValueError as e:
        raise HTTPException(404 if "not found" in str(e).lower() else 400, str(e))


@api.post("/audit-observations/manual/sampling")
async def audit_observations_save_manual_sampling(
    body: AuditSamplingSaveRequest,
    user=Depends(current_user),
):
    require_write(user)
    payload = body.model_dump()
    try:
        if body.report_id:
            return await aor_save_manual_sampling(db, payload=payload, user=user, report_id=body.report_id)
        if body.target_report_id:
            return await aor_apply_sampling_to_report(
                db,
                target_report_id=body.target_report_id,
                payload=payload,
                user=user,
            )
        return await aor_save_manual_sampling(db, payload=payload, user=user)
    except ValueError as e:
        raise HTTPException(404 if "not found" in str(e).lower() else 400, str(e))


@api.get("/audit-observations/manual/key-metrics")
async def audit_observations_get_manual_key_metrics(report_id: Optional[str] = None, user=Depends(current_user)):
    try:
        return await aor_get_manual_key_metrics(db, user, report_id)
    except ValueError as e:
        raise HTTPException(404 if "not found" in str(e).lower() else 400, str(e))


@api.post("/audit-observations/manual/key-metrics")
async def audit_observations_save_manual_key_metrics(
    body: AuditKeyMetricsSaveRequest,
    user=Depends(current_user),
):
    require_write(user)
    payload = body.model_dump()
    try:
        if body.report_id:
            return await aor_save_manual_key_metrics(db, payload=payload, user=user, report_id=body.report_id)
        if body.target_report_id:
            return await aor_apply_key_metrics_to_report(
                db,
                target_report_id=body.target_report_id,
                payload=payload,
                user=user,
            )
        return await aor_save_manual_key_metrics(db, payload=payload, user=user)
    except ValueError as e:
        raise HTTPException(404 if "not found" in str(e).lower() else 400, str(e))


@api.post("/audit-observations/{report_id}/key-metrics/recompute")
async def audit_observations_recompute_key_metrics(report_id: str, user=Depends(current_user)):
    require_write(user)
    try:
        return await aor_recompute_key_metrics_score(db, report_id=report_id, user=user, force=True)
    except ValueError as e:
        raise HTTPException(404 if "not found" in str(e).lower() else 400, str(e))


@api.get("/audit-observations/manual/overall-analysis")
async def audit_observations_get_manual_overall_analysis(report_id: Optional[str] = None, user=Depends(current_user)):
    try:
        return await aor_get_manual_overall_analysis(db, user, report_id)
    except ValueError as e:
        raise HTTPException(404 if "not found" in str(e).lower() else 400, str(e))


@api.post("/audit-observations/manual/overall-analysis")
async def audit_observations_save_manual_overall_analysis(
    body: AuditOverallAnalysisSaveRequest,
    user=Depends(current_user),
):
    require_write(user)
    payload = body.model_dump()
    try:
        if body.report_id:
            return await aor_save_manual_overall_analysis(db, payload=payload, user=user, report_id=body.report_id)
        if body.target_report_id:
            return await aor_apply_overall_analysis_to_report(
                db,
                target_report_id=body.target_report_id,
                payload=payload,
                user=user,
            )
        return await aor_save_manual_overall_analysis(db, payload=payload, user=user)
    except ValueError as e:
        raise HTTPException(404 if "not found" in str(e).lower() else 400, str(e))


@api.get("/audit-observations/manual/area-wise-summary")
async def audit_observations_get_manual_area_wise_summary(report_id: Optional[str] = None, user=Depends(current_user)):
    try:
        return await aor_get_manual_area_wise_summary(db, user, report_id)
    except ValueError as e:
        raise HTTPException(404 if "not found" in str(e).lower() else 400, str(e))


@api.post("/audit-observations/manual/area-wise-summary")
async def audit_observations_save_manual_area_wise_summary(
    body: AuditAreaWiseSummarySaveRequest,
    user=Depends(current_user),
):
    require_write(user)
    payload = body.model_dump()
    try:
        if body.report_id:
            return await aor_save_manual_area_wise_summary(db, payload=payload, user=user, report_id=body.report_id)
        if body.target_report_id:
            return await aor_apply_area_wise_summary_to_report(
                db,
                target_report_id=body.target_report_id,
                payload=payload,
                user=user,
            )
        return await aor_save_manual_area_wise_summary(db, payload=payload, user=user)
    except ValueError as e:
        raise HTTPException(404 if "not found" in str(e).lower() else 400, str(e))


@api.get("/audit-observations/manual/process-improvement")
async def audit_observations_get_manual_process_improvement(report_id: Optional[str] = None, user=Depends(current_user)):
    try:
        return await aor_get_manual_process_improvement(db, user, report_id)
    except ValueError as e:
        raise HTTPException(404 if "not found" in str(e).lower() else 400, str(e))


@api.post("/audit-observations/manual/process-improvement")
async def audit_observations_save_manual_process_improvement(
    body: AuditProcessImprovementSaveRequest,
    user=Depends(current_user),
):
    require_write(user)
    payload = body.model_dump()
    try:
        if body.report_id:
            return await aor_save_manual_process_improvement(db, payload=payload, user=user, report_id=body.report_id)
        if body.target_report_id:
            return await aor_apply_process_improvement_to_report(
                db,
                target_report_id=body.target_report_id,
                payload=payload,
                user=user,
            )
        return await aor_save_manual_process_improvement(db, payload=payload, user=user)
    except ValueError as e:
        raise HTTPException(404 if "not found" in str(e).lower() else 400, str(e))


@api.get("/audit-observations/manual/outstanding-customer")
async def audit_observations_get_manual_outstanding_customer(report_id: Optional[str] = None, user=Depends(current_user)):
    try:
        return await aor_get_manual_outstanding_customer(db, user, report_id)
    except ValueError as e:
        raise HTTPException(404 if "not found" in str(e).lower() else 400, str(e))


@api.post("/audit-observations/manual/outstanding-customer")
async def audit_observations_save_manual_outstanding_customer(
    body: AuditOutstandingCustomerSaveRequest,
    user=Depends(current_user),
):
    require_write(user)
    payload = body.model_dump()
    try:
        if body.report_id:
            return await aor_save_manual_outstanding_customer(db, payload=payload, user=user, report_id=body.report_id)
        if body.target_report_id:
            return await aor_apply_outstanding_customer_to_report(
                db,
                target_report_id=body.target_report_id,
                payload=payload,
                user=user,
            )
        return await aor_save_manual_outstanding_customer(db, payload=payload, user=user)
    except ValueError as e:
        raise HTTPException(404 if "not found" in str(e).lower() else 400, str(e))


@api.get("/audit-observations/manual/vendor-advances")
async def audit_observations_get_manual_vendor_advances(report_id: Optional[str] = None, user=Depends(current_user)):
    try:
        return await aor_get_manual_vendor_advances(db, user, report_id)
    except ValueError as e:
        raise HTTPException(404 if "not found" in str(e).lower() else 400, str(e))


@api.post("/audit-observations/manual/vendor-advances")
async def audit_observations_save_manual_vendor_advances(
    body: AuditVendorAdvancesSaveRequest,
    user=Depends(current_user),
):
    require_write(user)
    payload = body.model_dump()
    try:
        if body.report_id:
            return await aor_save_manual_vendor_advances(db, payload=payload, user=user, report_id=body.report_id)
        if body.target_report_id:
            return await aor_apply_vendor_advances_to_report(
                db,
                target_report_id=body.target_report_id,
                payload=payload,
                user=user,
            )
        return await aor_save_manual_vendor_advances(db, payload=payload, user=user)
    except ValueError as e:
        raise HTTPException(404 if "not found" in str(e).lower() else 400, str(e))


@api.get("/audit-observations/manual/action-taken-summary")
async def audit_observations_get_manual_action_taken_summary(report_id: Optional[str] = None, user=Depends(current_user)):
    try:
        return await aor_get_manual_action_taken_summary(db, user, report_id)
    except ValueError as e:
        raise HTTPException(404 if "not found" in str(e).lower() else 400, str(e))


@api.post("/audit-observations/manual/action-taken-summary")
async def audit_observations_save_manual_action_taken_summary(
    body: AuditActionTakenSummarySaveRequest,
    user=Depends(current_user),
):
    require_write(user)
    payload = body.model_dump()
    try:
        if body.report_id:
            return await aor_save_manual_action_taken_summary(db, payload=payload, user=user, report_id=body.report_id)
        if body.target_report_id:
            return await aor_apply_action_taken_summary_to_report(
                db,
                target_report_id=body.target_report_id,
                payload=payload,
                user=user,
            )
        return await aor_save_manual_action_taken_summary(db, payload=payload, user=user)
    except ValueError as e:
        raise HTTPException(404 if "not found" in str(e).lower() else 400, str(e))


@api.post("/audit-observations/manual")
async def audit_observations_create_manual(
    body: AuditObservationCreateRequest,
    user=Depends(current_user),
):
    require_write(user)
    try:
        payload = body.model_dump()
        result = await aor_create_manual_observation(
            db,
            payload=payload,
            user=user,
            report_id=payload.get("report_id"),
            store=STORE,
        )
        if (result.get("observation") or {}).get("action_task_id"):
            schedule_persist_phase2()
        return result
    except ValueError as e:
        raise HTTPException(400, str(e))


@api.get("/audit-observations/closure-tracker")
async def audit_observations_closure_tracker(user=Depends(current_user)):
    """Hub summary: pending MR, overdue action plans, last reminder run."""
    return await obs_build_closure_tracker(db, STORE)


@api.get("/audit-observations/closure-reminders")
async def audit_observations_list_closure_reminders(
    observation_id: Optional[str] = None,
    limit: int = 50,
    user=Depends(current_user),
):
    return {
        "reminders": await obs_list_closure_reminders(
            db, observation_id=observation_id, limit=min(limit, 100),
        ),
    }


@api.post("/audit-observations/closure-reminders/run")
async def audit_observations_run_closure_reminders(user=Depends(current_user)):
    """Manual trigger for observation closure reminders (write role)."""
    require_write(user)
    result = await obs_send_scheduled_closure_reminders(
        db, STORE, source="manual", actor=user,
    )
    if result.get("sent_count"):
        schedule_persist_phase2()
    return result


@api.get("/audit-observations/{report_id}")
async def audit_observations_get(report_id: str, user=Depends(current_user)):
    doc = await aor_get_report(db, report_id)
    if not doc:
        raise HTTPException(404, "Report not found")
    return doc


@api.delete("/audit-observations/{report_id}/observations/{observation_id}")
async def audit_observations_delete_observation(
    report_id: str,
    observation_id: str,
    user=Depends(current_user),
):
    require_write(user)
    try:
        return await aor_delete_observation(
            db,
            report_id=report_id,
            observation_id=observation_id,
            user=user,
        )
    except ValueError as e:
        raise HTTPException(404 if "not found" in str(e).lower() else 400, str(e))


@api.delete("/audit-observations/{report_id}")
async def audit_observations_delete(report_id: str, user=Depends(current_user)):
    require_write(user)
    try:
        return await aor_delete_report(db, report_id=report_id, user=user)
    except ValueError as e:
        raise HTTPException(404 if "not found" in str(e).lower() else 400, str(e))


@api.patch("/audit-observations/{report_id}")
async def audit_observations_patch_meta(
    report_id: str,
    body: AuditObservationReportMetaPatch,
    user=Depends(current_user),
):
    require_write(user)
    patch = body.model_dump(exclude_unset=True)
    change_note = patch.pop("change_note", "") or ""
    try:
        return await aor_update_report_meta(
            db,
            report_id=report_id,
            patch=patch,
            user=user,
            change_note=change_note,
        )
    except ValueError as e:
        raise HTTPException(404 if "not found" in str(e).lower() else 400, str(e))


@api.patch("/audit-observations/{report_id}/observations/{observation_id}")
async def audit_observations_patch_observation(
    report_id: str,
    observation_id: str,
    body: AuditObservationPatch,
    user=Depends(current_user),
):
    require_write(user)
    patch = body.model_dump(exclude_unset=True)
    change_note = patch.pop("change_note", "") or ""
    try:
        result = await aor_update_observation(
            db,
            report_id=report_id,
            observation_id=observation_id,
            patch=patch,
            user=user,
            change_note=change_note,
            store=STORE,
        )
        # Persist tasks if an action-plan task was created
        obs_list = result.get("observations") or []
        matched = next((o for o in obs_list if o.get("id") == observation_id), None)
        if matched and matched.get("action_task_id"):
            schedule_persist_phase2()
        return result
    except ValueError as e:
        raise HTTPException(404 if "not found" in str(e).lower() else 400, str(e))


@api.patch("/audit-observations/{report_id}/sections/{section_id}")
async def audit_observations_patch_section(
    report_id: str,
    section_id: str,
    body: AuditObservationSectionPatch,
    user=Depends(current_user),
):
    require_write(user)
    try:
        return await aor_update_section(
            db,
            report_id=report_id,
            section_id=section_id,
            content=body.content or "",
            user=user,
            change_note=body.change_note or "",
            tables=body.tables,
        )
    except ValueError as e:
        raise HTTPException(404 if "not found" in str(e).lower() else 400, str(e))


@api.get("/audit-observations/{report_id}/versions")
async def audit_observations_versions(report_id: str, user=Depends(current_user)):
    doc = await aor_get_report(db, report_id)
    if not doc:
        raise HTTPException(404, "Report not found")
    return {
        "report_id": report_id,
        "version": doc.get("version"),
        "versions": doc.get("versions") or [],
    }


@api.get("/audit-observations/{report_id}/download")
async def audit_observations_download_source(report_id: str, user=Depends(current_user)):
    """Authorized users download the original uploaded audit report PDF."""
    try:
        data, filename, content_type = await aor_get_source_file(db, report_id)
    except ValueError as e:
        raise HTTPException(404, str(e))
    except FileNotFoundError:
        raise HTTPException(404, "Source file missing from vault")
    safe_name = filename.replace('"', "")
    return Response(
        content=data,
        media_type=content_type or "application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{safe_name}"'},
    )


@api.post("/audit-observations/{report_id}/reparse")
async def audit_observations_reparse(
    report_id: str,
    body: AuditObservationReparseRequest,
    user=Depends(current_user),
):
    """Re-convert stored PDF into the editable observation webpage."""
    require_write(user)
    try:
        return await aor_reparse_report(
            db,
            report_id=report_id,
            user=user,
            change_note=body.change_note or "",
        )
    except ValueError as e:
        raise HTTPException(404 if "not found" in str(e).lower() else 400, str(e))


@api.get("/audit-observations/{report_id}/export")
async def audit_observations_export_structured(report_id: str, user=Depends(current_user)):
    """Download the current edited structured observation report as text."""
    doc = await aor_get_report(db, report_id)
    if not doc:
        raise HTTPException(404, "Report not found")
    body = aor_build_export(doc)
    fname = f"{(doc.get('id') or report_id)}-v{doc.get('version') or 1}-observations.txt"
    return Response(
        content=body.encode("utf-8"),
        media_type="text/plain; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


@api.post("/audit-observations/{report_id}/observations/{observation_id}/finalize")
async def audit_observations_finalize(
    report_id: str,
    observation_id: str,
    body: AuditObservationFinalizeRequest,
    user=Depends(current_user),
):
    """Step 3: final save — add observation into a particular report library."""
    require_write(user)
    try:
        target = body.target_report_id or body.report_id or report_id
        result = await aor_finalize_observation(
            db,
            source_report_id=report_id,
            observation_id=observation_id,
            target_report_id=target,
            user=user,
            store=STORE,
        )
        if (result.get("observation") or {}).get("action_task_id"):
            schedule_persist_phase2()
        return result
    except ValueError as e:
        raise HTTPException(404 if "not found" in str(e).lower() else 400, str(e))


@api.get("/audit-observations/{report_id}/observations/{observation_id}/export/{fmt}")
async def audit_observations_export_one(
    report_id: str,
    observation_id: str,
    fmt: str,
    user=Depends(current_user),
):
    """Download a single observation as PDF, Word (.doc), or PNG image."""
    try:
        obs = await aor_get_observation_for_export(db, report_id, observation_id)
    except ValueError as e:
        raise HTTPException(404, str(e))

    fmt_l = (fmt or "").lower().strip()
    slug = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in (obs.get("title") or "observation"))[:60] or "observation"
    try:
        if fmt_l in ("pdf",):
            data = aor_export_observation_pdf(obs)
            return Response(
                content=data,
                media_type="application/pdf",
                headers={"Content-Disposition": f'attachment; filename="{slug}.pdf"'},
            )
        if fmt_l in ("docx", "doc", "word"):
            data = aor_export_observation_docx(obs)
            return Response(
                content=data,
                media_type="application/msword",
                headers={"Content-Disposition": f'attachment; filename="{slug}.doc"'},
            )
        if fmt_l in ("png", "image", "img"):
            data = aor_export_observation_png(obs)
            return Response(
                content=data,
                media_type="image/png",
                headers={"Content-Disposition": f'attachment; filename="{slug}.png"'},
            )
    except ValueError as e:
        raise HTTPException(400, str(e))
    raise HTTPException(400, "Unsupported format. Use pdf, docx, or png.")


# ---------------- Hierarchy / Config ----------------
@api.get("/config/hierarchy")
def hierarchy():
    return {
        "tree": {
            "CFO": ["Department Head"],
            "Department Head": ["Team Lead"],
            "Team Lead": ["Delegate"],
        },
        "users_by_role": {role: [u for u in DEMO_USERS if u["role"] == role] for role in
                          ["CFO", "Group IA Head", "Department Head", "Team Lead", "Delegate", "Finance Controller",
                           "Collection Manager", "Legal Manager", "Leasing Manager", "External Auditor", "Audit Committee", "Admin"]}
    }

@api.get("/config/sla-rules")
def sla_rules(): return {"rules": STORE["sla_rules"]}

@api.get("/config/escalation-matrix")
def escalation_matrix(): return {"matrix": STORE["escalation_matrix"]}

@api.get("/config/risk-rules")
def risk_rules():
    return {"bands": [
        {"band": "Low", "range": "0-30"}, {"band": "Moderate", "range": "31-50"},
        {"band": "High", "range": "51-70"}, {"band": "Very High", "range": "71-85"},
        {"band": "Critical", "range": "86-100"}],
        "drivers": ["Net exposure", "Ageing >90/180/360/730", "Litigation/dispute", "Missing reason/evidence",
                    "Provision gap", "Security deposit coverage", "Repeated unresolved issue", "SLA breach history"]}

# ---------------- Health ----------------
@api.get("/")
def root():
    return {
        "app": "One Touch Audit - Receivables Assurance",
        "status": "live",
        "parties": len(STORE["parties"]),
        "exceptions": len(STORE["exceptions"]),
        "tasks": len(STORE["tasks"]),
        "store_authority": store_authority_mode(),
    }


@api.get("/observability")
def api_observability(user=Depends(current_user)):
    """Auth'd status of metrics/tracing (scrapable /metrics is unauthenticated at app root)."""
    return {"ok": True, **observability_status(), "trace": current_trace_context()}

api.include_router(
    build_phase3_router(
        get_store=lambda: STORE,
        current_user=current_user,
        persist=schedule_persist_phase2,
        fmt_inr=fmt_inr,
    )
)
api.include_router(
    build_phase4_router(
        get_store=lambda: STORE,
        current_user=current_user,
        persist=schedule_persist_phase2,
    )
)
app.include_router(api)


@app.get("/metrics-ready")
def metrics_ready():
    """Liveness hint for scrapers (Prometheus text lives at /metrics)."""
    return {"ok": True, **observability_status(), "trace": current_trace_context()}


# Observability before auth middleware so /metrics stays outside /api JWT gate
setup_observability(app)

# Auth gate outermost after CORS so OPTIONS preflight stays public; all other /api/* need JWT
app.add_middleware(RequireApiAuthMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=_cors_origins(),
    allow_methods=["*"],
    allow_headers=["*"],
)
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')

@app.on_event("startup")
async def startup():
    global _outbox_worker_started, _main_loop
    _main_loop = asyncio.get_running_loop()
    try:
        await load_core_from_mongo()
    except Exception:
        logging.exception("Core Mongo SoT load failed — continuing with process seed")
    try:
        await load_phase2_from_mongo()
    except Exception:
        logging.exception("Phase2 Mongo load failed — using seed templates")
        seed_phase2(STORE)
    try:
        snaps = await ensure_seed_period_snapshots(db, STORE.get("parties") or [])
        STORE["period_snapshots"] = snaps
        logging.info(
            "Period snapshots loaded: %s",
            sorted(snaps.keys()),
        )
    except Exception:
        logging.exception("Period snapshot seed/load failed")
        try:
            STORE["period_snapshots"] = await load_period_snapshots(db)
        except Exception:
            STORE["period_snapshots"] = {}
    try:
        ensure_bucket()
        logging.info("Evidence vault ready: %s", vault_status())
    except Exception:
        logging.exception("Evidence vault init failed — uploads may 503 until MinIO/local is available")
    if not _outbox_worker_started:
        _outbox_worker_started = True
        asyncio.create_task(outbox_worker_loop())


@app.on_event("shutdown")
async def shutdown():
    try:
        await persist_all_including_parties()
    except Exception:
        logging.exception("Mongo persist on shutdown failed")
    client.close()

