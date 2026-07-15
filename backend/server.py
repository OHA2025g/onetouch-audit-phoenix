"""
One Touch Audit — Receivables Assurance & Action Command Center
FastAPI Backend (single-file for simplicity; uses in-memory MongoDB-backed store with seeded enterprise data).
"""
from fastapi import FastAPI, APIRouter, HTTPException, Depends, Header, UploadFile, File, Form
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
    monitor_promises,
    get_feature_flags,
    feature_enabled,
    can_write_phase2,
    broken_promise_trend,
    extract_ptp_from_comments,
    run_golden_nba_checks,
    phase2_snapshot,
    apply_phase2_snapshot,
)
ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# ---------------- DB & App ----------------
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

app = FastAPI(title="One Touch Audit — Receivables Assurance")
api = APIRouter(prefix="/api")

# In-memory cache of computed views (rebuilt at startup, updated as state changes)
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
}

# ---------------- Auth ----------------
JWT_SECRET = os.environ.get('JWT_SECRET', 'dev-secret')

def _b64u(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).decode().rstrip("=")

def make_token(payload: dict) -> str:
    header = _b64u(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode())
    body = _b64u(json.dumps(payload, separators=(",", ":")).encode())
    sig = _b64u(hmac.new(JWT_SECRET.encode(), f"{header}.{body}".encode(), hashlib.sha256).digest())
    return f"{header}.{body}.{sig}"

def parse_token(token: str) -> Optional[dict]:
    try:
        h, b, s = token.split(".")
        expected = _b64u(hmac.new(JWT_SECRET.encode(), f"{h}.{b}".encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(expected, s):
            return None
        return json.loads(base64.urlsafe_b64decode(b + "==").decode())
    except Exception:
        return None

def current_user(authorization: Optional[str] = Header(None)) -> dict:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Missing auth")
    data = parse_token(authorization[7:])
    if not data:
        raise HTTPException(401, "Invalid token")
    return data


def require_phase2_write(user: dict) -> None:
    if not can_write_phase2(user):
        raise HTTPException(403, "Role cannot mutate collections / PTP / dunning (SoD)")


def require_feature(flag: str) -> None:
    if not feature_enabled(flag):
        raise HTTPException(503, f"Feature disabled: {flag}")


_persist_lock = asyncio.Lock()
_ptp_scheduler_started = False


async def persist_phase2_to_mongo() -> None:
    async with _persist_lock:
        snap = phase2_snapshot(STORE)
        await db.phase2_state.replace_one({"_id": "phase2_singleton"}, snap, upsert=True)


def schedule_persist_phase2() -> None:
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            loop.create_task(persist_phase2_to_mongo())
    except Exception:
        logging.exception("schedule_persist_phase2 failed")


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


async def ptp_monitor_scheduler_loop() -> None:
    """Nightly-style loop — interval from OTA_PTP_MONITOR_SECONDS (default 86400)."""
    interval = int(os.environ.get("OTA_PTP_MONITOR_SECONDS", "86400"))
    interval = max(60, interval)
    logging.info("PTP monitor scheduler started (every %ss)", interval)
    while True:
        await asyncio.sleep(interval)
        try:
            if feature_enabled("domain.ptp"):
                result = monitor_promises(STORE)
                if result.get("newly_broken"):
                    STORE["audit_trail"].insert(0, {
                        "id": f"AT-{uuid.uuid4().hex[:8].upper()}",
                        "at": datetime.now(timezone.utc).isoformat(),
                        "actor": "scheduler",
                        "action": "ptp_monitor_scheduled",
                        "entity_type": "promise",
                        "entity_id": "batch",
                        "details": f"newly_broken={result['newly_broken']}",
                        "event": "PTP Monitor (scheduled)",
                    })
                    await persist_phase2_to_mongo()
                    logging.info("Scheduled PTP monitor: newly_broken=%s", result["newly_broken"])
        except Exception:
            logging.exception("PTP monitor scheduler tick failed")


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
    {"id": "u-cfo", "email": "cfo@onetouch.audit", "password": "demo123", "name": "Marion Acheson", "role": "CFO", "department": "Finance"},
    {"id": "u-ia", "email": "ia.head@onetouch.audit", "password": "demo123", "name": "Priya Sharma", "role": "Group IA Head", "department": "Internal Audit"},
    {"id": "u-fc", "email": "fin.controller@onetouch.audit", "password": "demo123", "name": "Rajesh Mehta", "role": "Finance Controller", "department": "Finance"},
    {"id": "u-leg", "email": "legal@onetouch.audit", "password": "demo123", "name": "Anita Kapoor", "role": "Legal Manager", "department": "Legal"},
    {"id": "u-col", "email": "collection@onetouch.audit", "password": "demo123", "name": "Vikram Singh", "role": "Collection Manager", "department": "Collections"},
    {"id": "u-lease", "email": "leasing@onetouch.audit", "password": "demo123", "name": "Neha Patel", "role": "Leasing Manager", "department": "Leasing"},
    {"id": "u-dh1", "email": "dh.finance@onetouch.audit", "password": "demo123", "name": "Arun Desai", "role": "Department Head", "department": "Finance"},
    {"id": "u-tl1", "email": "tl.collections@onetouch.audit", "password": "demo123", "name": "Sneha Iyer", "role": "Team Lead", "department": "Collections"},
    {"id": "u-del1", "email": "delegate1@onetouch.audit", "password": "demo123", "name": "Karan Reddy", "role": "Delegate", "department": "Collections"},
    {"id": "u-del2", "email": "delegate2@onetouch.audit", "password": "demo123", "name": "Meera Joshi", "role": "Delegate", "department": "Legal"},
    {"id": "u-ext", "email": "ext.audit@onetouch.audit", "password": "demo123", "name": "Sanjay Gupta (BDO)", "role": "External Auditor", "department": "External"},
    {"id": "u-ac", "email": "audit.committee@onetouch.audit", "password": "demo123", "name": "R. Subramanian", "role": "Audit Committee", "department": "Board"},
    {"id": "u-admin", "email": "admin@onetouch.audit", "password": "demo123", "name": "System Admin", "role": "Admin", "department": "IT"},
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

load_seed()

# ---------------- Helpers ----------------
def sum_by(items, key, predicate=None):
    return sum((i.get(key, 0) or 0) for i in items if (predicate is None or predicate(i)))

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
        gap_counts.setdefault(title, {"gap": title, "count": 0, "severity": e.get("severity", "Medium")})
        gap_counts[title]["count"] += 1
        if e.get("severity") == "Critical":
            gap_counts[title]["severity"] = "Critical"
        elif e.get("severity") == "High" and gap_counts[title]["severity"] != "Critical":
            gap_counts[title]["severity"] = "High"
    control_gaps = sorted(gap_counts.values(), key=lambda g: (-g["count"], g["gap"]))[:6]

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
        f"Net receivables after provision stand at {p['net_after_provision']} across {p['parties']} parties.",
        f"Aged exposure beyond 360 days is {p['exposure_360_plus']} ({p['exposure_730_plus']} beyond 730 days).",
        (
            f"{p['high_risk_cases']} {'party is' if p['high_risk_cases'] == 1 else 'parties are'} "
            f"in Very High or Critical risk bands."
        ),
        f"Evidence completeness gaps: {g['missing_reason']} parties without management reason; {g['missing_ia_remark']} without IA remark.",
        f"Workflow load: {w['open_exceptions']} open exceptions driving {w['open_tasks']} active tasks.",
    ]
    if w["sla_breached"]:
        key_findings.append(f"{w['sla_breached']} tasks have breached SLA and require escalation review.")
    if w["cfo_escalations"]:
        key_findings.append(f"{w['cfo_escalations']} cases are escalated to CFO level (L3–L5).")

    priority_actions = []
    if w["cfo_escalations"]:
        priority_actions.append({
            "priority": "P1",
            "action": "Review and adjudicate CFO-escalated receivables cases",
            "owner": "CFO Office",
            "metric": f"{w['cfo_escalations']} escalations",
        })
    if w["sla_breached"]:
        priority_actions.append({
            "priority": "P1",
            "action": "Clear SLA-breached remediation tasks",
            "owner": "Department Heads",
            "metric": f"{w['sla_breached']} breached",
        })
    if g["missing_reason"] or g["missing_ia_remark"]:
        priority_actions.append({
            "priority": "P2",
            "action": "Close evidence gaps on outstanding reasons and IA remarks",
            "owner": "Finance / Collections",
            "metric": f"{g['missing_reason'] + g['missing_ia_remark']} gaps",
        })
    if top_gaps:
        priority_actions.append({
            "priority": "P2",
            "action": f"Remediate top control failure: {top_gaps[0]['gap']}",
            "owner": "Process owners",
            "metric": f"{top_gaps[0]['count']} cases",
        })
    if w["evidence_pending"]:
        priority_actions.append({
            "priority": "P3",
            "action": "Upload pending supporting evidence for open tasks",
            "owner": "Delegates / Team Leads",
            "metric": f"{w['evidence_pending']} pending",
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

    return {
        "headline": headline,
        "generated_at": ctx["as_of"],
        "exposure": p,
        "workflow_status": w,
        "key_findings": key_findings,
        "concentration": [{
            "entity": e["entity_name"],
            "net_after": e["net_after_fmt"],
            "high_risk": e["high_risk_cases"],
            "share_pct": e["share_pct"],
        } for e in ctx["top_entities"][:5]],
        "top_parties": ctx["top_parties"],
        "control_gaps": top_gaps,
        "dept_sla_breaches": ctx["dept_sla_breaches"],
        "priority_actions": priority_actions[:5],
        "cfo_attention": cfo_attention,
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
    return merged

# ---------------- API: Auth ----------------
class LoginIn(BaseModel):
    email: str
    password: str

@api.post("/auth/login")
def login(body: LoginIn):
    u = STORE["users"].get(body.email)
    if not u or u["password"] != body.password:
        raise HTTPException(401, "Invalid credentials")
    token = make_token({"id": u["id"], "email": u["email"], "role": u["role"], "name": u["name"], "department": u.get("department")})
    return {"token": token, "user": {k: v for k, v in u.items() if k != "password"}}

@api.get("/auth/me")
def me(user=Depends(current_user)):
    return {"user": user}

@api.get("/auth/users")
def all_users():
    return {"users": [{k: v for k, v in u.items() if k != "password"} for u in DEMO_USERS]}

# ---------------- API: Dashboards ----------------
LIVE_PERIOD = "2026-02"
AVAILABLE_PERIODS = ["2026-02", "2026-01", "2025-12"]
DEPARTMENTS = ["Finance", "Collections", "Legal", "Leasing", "Internal Audit"]
PROCESS_VIEWS = {
    "all": None,
    "ageing": "Ageing",
    "controls": "Completeness",
    "accuracy": "Accuracy",
    "provision": "Provision",
    "evidence": "Evidence",
    "workflow": "Workflow",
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
    process: Optional[str] = None,
):
    """Apply reporting-context filters. Returns (parties, tasks, excs, meta)."""
    period = (period or LIVE_PERIOD).strip()
    entity = (entity or "").strip() or None
    department = (department or "").strip() or None
    cost_center = (cost_center or "").strip().lower() or None
    process = (process or "all").strip().lower() or "all"

    snapshot_missing = period != LIVE_PERIOD
    parties = list(STORE["parties"])
    tasks = list(STORE["tasks"])
    excs = list(STORE["exceptions"])

    if snapshot_missing:
        return [], [], [], {
            "entity": entity,
            "period": period,
            "department": department,
            "cost_center": cost_center,
            "process": process if process != "all" else None,
            "snapshot_missing": True,
            "live_period": LIVE_PERIOD,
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

    process_group = PROCESS_VIEWS.get(process)
    if process_group:
        excs = [e for e in excs if e.get("control_group") == process_group]
        exc_ids = {e["id"] for e in excs}
        tasks = [t for t in tasks if t.get("exception_id") in exc_ids]

    return parties, tasks, excs, {
        "entity": entity,
        "period": period,
        "department": department,
        "cost_center": cost_center,
        "process": process if process != "all" else None,
        "snapshot_missing": False,
        "live_period": LIVE_PERIOD,
    }


@api.get("/dashboard/cfo")
def cfo_dashboard(
    entity: Optional[str] = None,
    period: Optional[str] = None,
    department: Optional[str] = None,
    cost_center: Optional[str] = None,
    process: Optional[str] = None,
):
    parties, tasks, excs, filters = _filter_cfo_context(
        entity=entity, period=period, department=department,
        cost_center=cost_center, process=process,
    )
    managed = considered_parties(parties)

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
    for p in parties:
        e = p["entity"]
        entity_exp.setdefault(e, {"entity": e, "entity_name": entity_name(e), "total": 0, "net_os": 0, "provision": 0, "net_after": 0, "parties": 0,
                                  "managed_parties": 0, "exp_90": 0, "exp_180": 0, "exp_360": 0, "exp_730": 0, "high_risk_cases": 0})
        d = entity_exp[e]
        d["total"] += p.get("total", 0) or 0
        d["parties"] += 1
        d["exp_90"] += (p.get("b_91_180", 0) or 0) + (p.get("b_181_360", 0) or 0) + (p.get("b_361_730", 0) or 0) + (p.get("b_above_730", 0) or 0)
        d["exp_180"] += (p.get("b_181_360", 0) or 0) + (p.get("b_361_730", 0) or 0) + (p.get("b_above_730", 0) or 0)
        d["exp_360"] += (p.get("b_361_730", 0) or 0) + (p.get("b_above_730", 0) or 0)
        d["exp_730"] += p.get("b_above_730", 0) or 0
        if is_considered(p):
            d["net_os"] += p.get("net_os", 0) or 0
            d["provision"] += p.get("provision", 0) or 0
            d["net_after"] += p.get("net_after_provision", 0) or 0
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

    top20 = sorted(managed, key=lambda p: -(p.get("net_after_provision", 0) or 0))[:20]

    open_all = max(1, len([t for t in STORE["tasks"] if t["status"] != "Closed"]))
    scale = max(0.15, len(open_tasks) / open_all) if not filters.get("snapshot_missing") else 0
    sla_trend = []
    for w in range(8):
        base = max(2, int(15 - w + (w % 3)))
        sla_trend.append({"week": f"2026-W{18+w:02d}", "breached": max(0, int(round(base * scale)))})

    dept_overdue = {}
    for t in tasks:
        if t["sla_consumed_pct"] >= 100 and t["status"] != "Closed":
            d = t["department"]
            dept_overdue[d] = dept_overdue.get(d, 0) + 1
    dept_overdue_list = [{"department": k, "count": v} for k, v in dept_overdue.items()]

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
            "net_source": "Partywise/PPT rows where Consider/No consider = Consider",
        },
        "filters": {
            **filters,
            "options": {
                "entities": [{"code": e["code"], "name": e["name"], "region": e["region"]} for e in ENTITIES_META],
                "periods": AVAILABLE_PERIODS,
                "departments": DEPARTMENTS,
                "cost_centers": [{"code": k, "name": f"{v} region"} for k, v in COST_CENTER_REGIONS.items()],
                "processes": [
                    {"code": "all", "name": "All processes"},
                    {"code": "ageing", "name": "Ageing"},
                    {"code": "accuracy", "name": "Accuracy"},
                    {"code": "provision", "name": "Provision"},
                    {"code": "evidence", "name": "Evidence"},
                    {"code": "workflow", "name": "Workflow"},
                    {"code": "controls", "name": "Completeness"},
                ],
            },
        },
    }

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
def list_parties(
    entity: Optional[str] = None,
    risk: Optional[str] = None,
    risk_high: Optional[int] = None,
    search: Optional[str] = None,
    limit: int = 500,
):
    items = STORE["parties"]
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
    return {"items": items[:limit], "total": len(items)}

@api.get("/parties/{pid}")
def get_party(pid: str):
    p = next((p for p in STORE["parties"] if p["id"] == pid), None)
    if not p: raise HTTPException(404, "Party not found")
    related_excs = [e for e in STORE["exceptions"] if e["party_id"] == pid]
    related_tasks = [t for t in STORE["tasks"] if t["party_id"] == pid]
    return {"party": p, "exceptions": related_excs, "tasks": related_tasks}

@api.get("/entities")
def list_entities():
    parties = STORE["parties"]
    out = []
    for em in ENTITIES_META:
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
    return {"items": out}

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
    return {"items": STORE["controls"]}

@api.post("/controls/run")
def run_controls():
    runs = STORE["control_runs"]
    # Add a new run entry
    now = datetime.now(timezone.utc).isoformat()
    new_runs = []
    for c in STORE["controls"]:
        failed = sum(1 for e in STORE["exceptions"] if e["control_id"] == c["id"])
        new_runs.append({"id": f"CR-{len(runs)+len(new_runs)+1:05d}", "control_id": c["id"], "week": "live",
                         "run_at": now, "tested": 306, "failed": failed, "passed": 306 - failed})
    STORE["control_runs"].extend(new_runs)
    STORE["audit_trail"].append({"id": f"AT-{len(STORE['audit_trail'])+1:05d}", "event": "Controls Re-Run",
                                  "actor": "system", "at": now, "details": f"All {len(STORE['controls'])} controls re-tested"})
    return {"status": "ok", "runs": new_runs[-10:], "total_failed": sum(r["failed"] for r in new_runs)}

@api.get("/controls/runs")
def control_runs(control_id: Optional[str] = None):
    runs = STORE["control_runs"]
    if control_id: runs = [r for r in runs if r["control_id"] == control_id]
    return {"items": sorted(runs, key=lambda x: x["run_at"], reverse=True)[:200]}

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

# ---------------- API: Exceptions ----------------
@api.get("/exceptions")
def list_exceptions(severity: Optional[str] = None, entity: Optional[str] = None, status: Optional[str] = None, limit: int = 500):
    items = STORE["exceptions"]
    if severity: items = [e for e in items if e["severity"] == severity]
    if entity: items = [e for e in items if e["entity"] == entity]
    if status: items = [e for e in items if e["status"] == status]
    return {"items": items[:limit], "total": len(items)}

@api.get("/exceptions/{eid}")
def get_exception(eid: str):
    e = next((e for e in STORE["exceptions"] if e["id"] == eid), None)
    if not e: raise HTTPException(404)
    tasks = [t for t in STORE["tasks"] if t["exception_id"] == eid]
    return {"exception": e, "tasks": tasks}

# ---------------- API: Tasks ----------------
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

@api.patch("/tasks/{tid}")
def update_task(tid: str, body: TaskUpdate, user=Depends(current_user)):
    t = next((t for t in STORE["tasks"] if t["id"] == tid), None)
    if not t: raise HTTPException(404)
    updates = body.dict(exclude_none=True)
    for k, v in updates.items():
        if k == "notes": continue
        t[k] = v
    if updates.get("delegate"): t["current_owner"] = updates["delegate"]
    if updates.get("status") == "Closed":
        t["closed_at"] = datetime.now(timezone.utc).isoformat()
    STORE["audit_trail"].append({"id": f"AT-{len(STORE['audit_trail'])+1:05d}", "event": "Task Updated",
                                   "task_id": tid, "actor": user["email"], "at": datetime.now(timezone.utc).isoformat(),
                                   "details": json.dumps(updates)})
    return {"task": t}

class AssignIn(BaseModel):
    delegate: Optional[str] = None
    team_lead: Optional[str] = None
    department_head: Optional[str] = None
    note: Optional[str] = None

@api.post("/tasks/{tid}/assign")
def assign_task(tid: str, body: AssignIn, user=Depends(current_user)):
    t = next((t for t in STORE["tasks"] if t["id"] == tid), None)
    if not t: raise HTTPException(404)
    chain = []
    if body.department_head:
        t["department_head"] = body.department_head; chain.append(f"DH→{body.department_head}")
    if body.team_lead:
        t["team_lead"] = body.team_lead; chain.append(f"TL→{body.team_lead}")
    if body.delegate:
        t["delegate"] = body.delegate
        t["current_owner"] = body.delegate
        chain.append(f"DEL→{body.delegate}")
    STORE["audit_trail"].append({"id": f"AT-{len(STORE['audit_trail'])+1:05d}", "event": "Task Assigned",
                                   "task_id": tid, "actor": user["email"], "at": datetime.now(timezone.utc).isoformat(),
                                   "details": " | ".join(chain) + (f" — {body.note}" if body.note else "")})
    return {"task": t}

class EscalateIn(BaseModel):
    reason: str
    target_level: Optional[str] = "L3"

@api.post("/tasks/{tid}/escalate")
def escalate_task(tid: str, body: EscalateIn, user=Depends(current_user)):
    t = next((t for t in STORE["tasks"] if t["id"] == tid), None)
    if not t: raise HTTPException(404)
    t["escalation_level"] = body.target_level or "L3"
    STORE["audit_trail"].append({"id": f"AT-{len(STORE['audit_trail'])+1:05d}", "event": "Task Escalated",
                                   "task_id": tid, "actor": user["email"], "at": datetime.now(timezone.utc).isoformat(),
                                   "details": f"Escalated to {t['escalation_level']}: {body.reason}"})
    STORE["notifications"].append({"id": f"NOT-{len(STORE['notifications'])+1:05d}", "type": "Escalation",
                                    "task_id": tid, "severity": t["severity"],
                                    "title": f"Escalated {t['party'][:40]} → {t['escalation_level']}",
                                    "recipients": ["Department Head", "CFO"], "created_at": datetime.now(timezone.utc).isoformat(), "read": False})
    return {"task": t}

class CommentIn(BaseModel):
    body: str

@api.post("/tasks/{tid}/comments")
def add_comment(tid: str, body: CommentIn, user=Depends(current_user)):
    c = {"id": f"CMT-{len(STORE['comments'])+1:05d}", "task_id": tid, "author": user["name"],
         "author_role": user["role"], "body": body.body, "at": datetime.now(timezone.utc).isoformat()}
    STORE["comments"].append(c)
    t = next((t for t in STORE["tasks"] if t["id"] == tid), None)
    if t: t["comments_count"] = t.get("comments_count", 0) + 1
    STORE["audit_trail"].append({"id": f"AT-{len(STORE['audit_trail'])+1:05d}", "event": "Comment Added",
                                   "task_id": tid, "actor": user["email"], "at": c["at"], "details": body.body[:200]})
    return {"comment": c}

# ---------------- API: Evidence ----------------
class EvidenceIn(BaseModel):
    name: str
    doc_type: str
    note: Optional[str] = None

@api.post("/tasks/{tid}/evidence")
def upload_evidence(tid: str, body: EvidenceIn, user=Depends(current_user)):
    t = next((t for t in STORE["tasks"] if t["id"] == tid), None)
    if not t: raise HTTPException(404)
    ev = {"id": f"EVD-{len(STORE['evidence'])+1:05d}", "task_id": tid, "name": body.name,
          "doc_type": body.doc_type, "note": body.note or "", "uploaded_by": user["name"],
          "uploaded_at": datetime.now(timezone.utc).isoformat(),
          "ai_review": None, "sufficiency_score": None}
    STORE["evidence"].append(ev)
    t.setdefault("evidence_uploaded", []).append(ev["id"])
    STORE["audit_trail"].append({"id": f"AT-{len(STORE['audit_trail'])+1:05d}", "event": "Evidence Uploaded",
                                   "task_id": tid, "actor": user["email"], "at": ev["uploaded_at"], "details": f"{body.doc_type}: {body.name}"})
    return {"evidence": ev}

@api.post("/evidence/{evid}/ai-review")
async def ai_review_evidence(evid: str, user=Depends(current_user)):
    ev = next((e for e in STORE["evidence"] if e["id"] == evid), None)
    if not ev: raise HTTPException(404)
    t = next((t for t in STORE["tasks"] if t["id"] == ev["task_id"]), None)
    # Call Mistral (or deterministic fallback)
    result = await mistral_evidence_review(ev, t)
    ev["ai_review"] = result["narrative"]
    ev["sufficiency_score"] = result["score"]
    if t:
        scores = [e["sufficiency_score"] for e in STORE["evidence"] if e["task_id"] == t["id"] and e["sufficiency_score"] is not None]
        t["evidence_sufficiency_score"] = int(sum(scores)/len(scores)) if scores else 0
    STORE["audit_trail"].append({"id": f"AT-{len(STORE['audit_trail'])+1:05d}", "event": "AI Evidence Review",
                                   "task_id": ev["task_id"], "actor": "AI", "at": datetime.now(timezone.utc).isoformat(),
                                   "details": f"Score {result['score']} — {result['narrative'][:150]}"})
    return {"evidence": ev}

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
def run_sla_monitor():
    # Simulate SLA monitor: update consumed % +5 for all open tasks
    triggered = 0
    now = datetime.now(timezone.utc).isoformat()
    for t in STORE["tasks"]:
        if t["status"] == "Closed": continue
        new_pct = min(180, t["sla_consumed_pct"] + 5)
        if new_pct >= 75 and t["sla_consumed_pct"] < 75:
            STORE["notifications"].append({"id": f"NOT-{len(STORE['notifications'])+1:05d}", "type": "SLA Warning 75%",
                                            "task_id": t["id"], "severity": t["severity"],
                                            "title": f"SLA warning 75% — {t['party'][:40]}",
                                            "recipients": ["Delegate", "Team Lead"], "created_at": now, "read": False})
            triggered += 1
        if new_pct >= 100 and t["sla_consumed_pct"] < 100:
            t["escalation_level"] = "L3"
            STORE["notifications"].append({"id": f"NOT-{len(STORE['notifications'])+1:05d}", "type": "SLA Breached",
                                            "task_id": t["id"], "severity": "Critical",
                                            "title": f"SLA BREACHED — {t['party'][:40]}",
                                            "recipients": ["Delegate", "Team Lead", "Department Head", "CFO"], "created_at": now, "read": False})
            triggered += 1
        t["sla_consumed_pct"] = new_pct
        # Re-derive escalation level
        if new_pct >= 150: t["escalation_level"] = "L5"
        elif new_pct >= 120: t["escalation_level"] = "L4"
        elif new_pct >= 100: t["escalation_level"] = "L3"
        elif new_pct >= 90: t["escalation_level"] = "L2"
        elif new_pct >= 75: t["escalation_level"] = "L1"
    STORE["audit_trail"].append({"id": f"AT-{len(STORE['audit_trail'])+1:05d}", "event": "SLA Monitor Run",
                                   "actor": "system", "at": now, "details": f"{triggered} alerts triggered"})
    return {"triggered": triggered}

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
    critical = [p for p in parties if p["risk_band"] == "Critical"]
    very_high = [p for p in parties if p["risk_band"] == "Very High"]
    litigation = [p for p in parties if "litigation" in (p.get("ia_remark") or "").lower()]
    fnf = [p for p in parties if "f&f" in (p.get("ia_remark") or "").lower() or "exit" in (p.get("ia_remark") or "").lower()]
    waiver = [p for p in parties if "waiver" in (p.get("ia_remark") or "").lower()]
    promises = STORE.get("promises") or []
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

# ---------------- AI (Mistral) ----------------
MISTRAL_KEY = os.environ.get("MISTRAL_API_KEY", "")
MISTRAL_URL = "https://api.mistral.ai/v1/chat/completions"
MISTRAL_MODEL = "mistral-large-latest"

async def mistral_chat(messages: list, json_mode: bool = False) -> str:
    if not MISTRAL_KEY:
        return ""
    payload = {"model": MISTRAL_MODEL, "messages": messages, "temperature": 0.2}
    if json_mode: payload["response_format"] = {"type": "json_object"}
    try:
        async with httpx.AsyncClient(timeout=25.0) as c:
            r = await c.post(MISTRAL_URL, json=payload, headers={"Authorization": f"Bearer {MISTRAL_KEY}", "Content-Type": "application/json"})
            if r.status_code >= 400:
                logging.warning(f"Mistral {r.status_code}: {r.text[:200]}")
                return ""
            return r.json()["choices"][0]["message"]["content"]
    except Exception as e:
        logging.error(f"Mistral error: {e}")
        return ""

async def mistral_evidence_review(ev: dict, task: Optional[dict]) -> dict:
    expected_types = ", ".join(task.get("evidence_required", [])) if task else "any audit-relevant document"
    sys = ("You are an expert audit evidence reviewer. Assess whether the uploaded document is sufficient. "
           "Respond ONLY in JSON with keys: score (0-100 integer), narrative (1-2 sentences, plain).")
    usr = f"Required evidence types: {expected_types}\nUploaded document: name='{ev['name']}', type='{ev['doc_type']}', note='{ev.get('note','')}'.\nAssess sufficiency."
    content = await mistral_chat([{"role": "system", "content": sys}, {"role": "user", "content": usr}], json_mode=True)
    if content:
        try:
            parsed = json.loads(content)
            return {"score": int(parsed.get("score", 50)), "narrative": str(parsed.get("narrative", ""))[:400]}
        except Exception:
            pass
    # Deterministic fallback
    score = 60
    name = ev["name"].lower()
    dt = ev["doc_type"].lower()
    if any(k in name + dt for k in ("legal", "notice", "case", "court")): score = 85
    elif any(k in name + dt for k in ("settlement", "f&f", "approval", "waiver")): score = 80
    elif any(k in name + dt for k in ("reconciliation", "ledger", "schedule")): score = 78
    elif any(k in name + dt for k in ("email", "call")): score = 65
    return {"score": score, "narrative": f"Heuristic match against required types ({expected_types}). Document looks relevant to '{ev['doc_type']}'."}

@api.post("/ai/narrative")
async def ai_narrative(payload: Dict[str, Any]):
    context = payload.get("context", "CFO Command Center")
    metrics = payload.get("metrics") or {}
    ctx = _build_cfo_insights_context(metrics if metrics else None)

    sys = (
        "You are the CFO's receivables assurance copilot for a listed mall operator in India. "
        "Using ONLY the factual snapshot provided, produce structured executive insights. "
        "Do NOT invent numbers, entities, or parties — use exact values from the snapshot. "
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
    content = await mistral_chat(
        [{"role": "system", "content": sys}, {"role": "user", "content": usr}],
        json_mode=True,
    )

    insights = _build_cfo_insights_fallback(ctx)
    if content:
        try:
            parsed = json.loads(content)
            if isinstance(parsed, dict):
                insights = _normalize_cfo_insights(parsed, ctx)
        except Exception:
            logging.warning("CFO insights JSON parse failed; using deterministic fallback")

    narrative = insights["headline"]
    return {"narrative": narrative, "insights": insights}

@api.post("/ai/risk-summary")
async def ai_risk_summary(payload: Dict[str, Any]):
    party = payload.get("party") or {}
    sys = "You are a risk analyst. Output a 2-sentence risk assessment for the party (focus on ageing, exposure, recovery, provision)."
    usr = f"Party: {json.dumps(party)[:1500]}"
    text = await mistral_chat([{"role": "system", "content": sys}, {"role": "user", "content": usr}])
    if not text:
        text = f"{party.get('party','Party')} carries net exposure of ₹{(party.get('net_after_provision',0) or 0)/1e5:.2f}L with risk band {party.get('risk_band','High')}. Status: {party.get('ia_remark','follow-up')}. Recommend immediate department-level remediation."
    return {"summary": text}

@api.post("/ai/cfo-memo")
async def ai_cfo_memo(payload: Dict[str, Any]):
    sys = "You are a CFO drafting a formal memo for the audit committee. Output 4-5 short paragraphs covering exposure, risk concentration, control failures, remediation plan, and ask."
    usr = f"Snapshot: {json.dumps(payload)[:1500]}"
    text = await mistral_chat([{"role": "system", "content": sys}, {"role": "user", "content": usr}])
    if not text:
        text = ("MEMO — RECEIVABLES EXPOSURE & REMEDIATION\n\n"
                "The Group's receivables portfolio shows a total debtor balance of ₹179.95 Cr with concentration in malls and food-service tenants. "
                "Exposure aged beyond 360 days stands at ₹46.64 Cr, representing the principal area of audit committee focus.\n\n"
                "Managed net exposure (Excel Consider portfolio) is ₹39.35 Cr, with ₹19.04 Cr provisioned and ₹20.31 Cr residual after provision.\n\n"
                "Control testing identified material exceptions in evidence completeness (156 cases missing reasons; 21 missing IA remarks) and provision adequacy. "
                "These exceptions have been routed to Finance, Legal, Collections and Leasing under defined SLAs.\n\n"
                "Remediation plan: (1) close legal evidence gaps on litigation cases within 10 days, (2) finalize F&F workings for exited brands within 15 days, "
                "(3) review provisions for fully-aged buckets, (4) escalate breached items to Department Heads.\n\n"
                "We seek the Committee's endorsement of the ₹19.04 Cr provisioning stance and authority to write-back ₹2.3 Cr against parties where evidence supports recovery.")
    return {"memo": text}


# ---------------- Agents (tool-using workflows + HITL) ----------------
AGENT_IDS = [
    "controls_run", "dq_gate", "ingestion",
    "evidence", "reason_intelligence",
    "remediation", "prioritisation", "sla_watch", "investigate",
    "nba", "dunning", "ptp_monitor",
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
def agents_run(body: AgentRunIn, user=Depends(current_user)):
    if body.agent not in AGENT_IDS:
        raise HTTPException(400, f"Unknown agent. Choose from {AGENT_IDS}")
    run = execute_agent_run(
        STORE,
        agent=body.agent,
        params=body.params or {},
        goal=body.goal,
        actor=user,
        fmt_inr=fmt_inr,
        entity_names=ENTITY_NAMES,
    )
    return {"run": run}


@api.get("/agents/runs")
def agents_list_runs(limit: int = 50, agent: Optional[str] = None):
    return {"items": list_runs(STORE, limit=limit, agent=agent), "total": len(STORE.get("agent_runs") or [])}


@api.get("/agents/runs/{run_id}")
def agents_get_run(run_id: str):
    run = get_run(STORE, run_id)
    if not run:
        raise HTTPException(404, "Run not found")
    return {"run": run}


@api.get("/agents/approvals")
def agents_approvals():
    return {"items": pending_approvals(STORE)}


@api.post("/agents/runs/{run_id}/approve")
def agents_approve(run_id: str, body: AgentApproveIn, user=Depends(current_user)):
    try:
        return approve_actions(
            STORE, run_id, body.action_ids, user,
            fmt_inr=fmt_inr, entity_names=ENTITY_NAMES,
        )
    except ValueError as e:
        raise HTTPException(404, str(e))


@api.post("/agents/runs/{run_id}/reject")
def agents_reject(run_id: str, body: AgentRejectIn, user=Depends(current_user)):
    try:
        return reject_actions(STORE, run_id, body.action_ids, user, reason=body.reason or "")
    except ValueError as e:
        raise HTTPException(404, str(e))


# ---------------- Phase 1: DQ / Finance / Queues ----------------
class DqResolveIn(BaseModel):
    status: Literal["resolved", "waived"] = "resolved"
    note: Optional[str] = ""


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
def dq_resolve(eid: str, body: DqResolveIn, user=Depends(current_user)):
    e = resolve_exception(STORE, eid, body.status, body.note or "")
    if not e:
        raise HTTPException(404, "Exception not found")
    STORE["audit_trail"].insert(0, {
        "id": f"AT-{uuid.uuid4().hex[:8].upper()}",
        "at": datetime.now(timezone.utc).isoformat(),
        "actor": user.get("email"),
        "action": f"dq_{body.status}",
        "entity_type": "dq_exception",
        "entity_id": eid,
        "details": body.note or "",
    })
    return {"exception": e, "gate": STORE.get("dq_gate")}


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
def collections_queue_build(
    horizon: str = "daily",
    top_n: int = 15,
    user=Depends(current_user),
):
    queue = build_collection_queue(
        STORE["parties"], STORE["tasks"], top_n=top_n, horizon=horizon, store=STORE
    )
    snap = {
        "id": f"CQ-{horizon[:1].upper()}-{len(STORE.get('collection_queues') or []) + 1:04d}",
        "as_of": datetime.now(timezone.utc).isoformat(),
        "built_by": user.get("email"),
        **queue,
    }
    STORE.setdefault("collection_queues", []).insert(0, snap)
    STORE["collection_queues"] = STORE["collection_queues"][:20]
    return {"queue": snap}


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
        "status": status if status in ("proposed", "needs_review") else "needs_review",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "reviewed_at": None,
        "reviewed_by": None,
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
def reasons_accept(rid: str, body: ReasonDecisionIn, user=Depends(current_user)):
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

    if body.apply_to_party:
        p = next((x for x in STORE["parties"] if x["id"] == rec.get("party_id")), None)
        if p:
            # Persist accepted structured reason onto party register
            p["reason"] = reason_text
            p["reason_code"] = code

    STORE["audit_trail"].insert(0, {
        "id": f"AT-{uuid.uuid4().hex[:8].upper()}",
        "at": datetime.now(timezone.utc).isoformat(),
        "actor": user.get("email"),
        "action": "reason_accepted",
        "entity_type": "reason_classification",
        "entity_id": rid,
        "details": f"{rec.get('party')}: {code}",
    })
    return {"classification": rec}


@api.post("/reasons/{rid}/reject")
def reasons_reject(rid: str, body: ReasonDecisionIn, user=Depends(current_user)):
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
    STORE["audit_trail"].insert(0, {
        "id": f"AT-{uuid.uuid4().hex[:8].upper()}",
        "at": datetime.now(timezone.utc).isoformat(),
        "actor": user.get("email"),
        "action": "reason_rejected",
        "entity_type": "reason_classification",
        "entity_id": rid,
        "details": body.note or "",
    })
    return {"classification": rec}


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
    return {"flags": get_feature_flags()}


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


def _run_ptp_monitor(user: dict):
    require_feature("domain.ptp")
    require_phase2_write(user)
    _seed_p2()
    result = monitor_promises(STORE)
    STORE["audit_trail"].insert(0, {
        "id": f"AT-{uuid.uuid4().hex[:8].upper()}",
        "at": datetime.now(timezone.utc).isoformat(),
        "actor": user.get("email"),
        "action": "ptp_monitor",
        "entity_type": "promise",
        "entity_id": "batch",
        "details": f"newly_broken={result['newly_broken']}",
        "event": "PTP Monitor",
    })
    _touch_phase2()
    return result


@api.post("/promises/monitor")
def promises_monitor(user=Depends(current_user)):
    return _run_ptp_monitor(user)


@api.post("/promises/monitor/run")
def promises_monitor_run(user=Depends(current_user)):
    """Spec alias for /promises/monitor."""
    return _run_ptp_monitor(user)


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
    if channel == "email" and not feature_enabled("integrations.email_send"):
        rec["status"] = "queued_email"
        rec["email_queue_note"] = "SMTP/Graph not configured — held as queued_email (in-app copy delivered)"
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
        "files": {k: {"filename": v["filename"], "row_count": v["parsed"]["row_count"], "uploaded_at": v["uploaded_at"]} for k, v in session["files"].items()},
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
    try:
        meta = save_upload(session_id, file_type, file.filename or f"{file_type}.xlsx", content)
    except Exception as e:
        raise HTTPException(400, str(e))
    return {
        "session_id": session_id,
        "file_type": file_type,
        "filename": meta["filename"],
        "row_count": meta["parsed"]["row_count"],
        "mapping_coverage_pct": meta["parsed"]["mapping"]["coverage_pct"],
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
    try:
        raw_parties = parties_for_commit(session_id)
    except ValueError as e:
        raise HTTPException(400, str(e))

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

    rebuild_derived_state(parties)
    applied = apply_audit_to_store(STORE, source="ingestion")

    # Update local seed backup before MongoDB mutates dicts with _id
    seed_path = ROOT_DIR / "parties_seed.json"
    backup = [{k: v for k, v in p.items() if k not in ("id", "risk_score", "risk_band", "status", "_id")} for p in parties]
    seed_path.write_text(json.dumps(backup, indent=2))

    # Persist to MongoDB
    now = datetime.now(timezone.utc).isoformat()
    run_doc = {
        "session_id": session_id,
        "committed_at": now,
        "committed_by": user.get("email"),
        "party_count": len(parties),
        "source_file": session.get("party_source"),
        "files": list(session["files"].keys()),
        "validation_score": session.get("validation", {}).get("overall_score"),
        "dq_gate": applied.get("summary"),
        "force_override": bool(force),
    }
    await db.ingestion_runs.insert_one(run_doc)
    await db.parties.delete_many({})
    if parties:
        await db.parties.insert_many([dict(p) for p in parties])
    if "main" in session["files"]:
        await db.entity_summaries.delete_many({})
        main_rows = session["files"]["main"]["parsed"]["records"]
        if main_rows:
            await db.entity_summaries.insert_many([dict(r) for r in main_rows])

    session["status"] = "committed"
    session["committed_at"] = now
    STORE["audit_trail"].append({
        "id": f"AT-{len(STORE['audit_trail'])+1:05d}",
        "event": "Excel Ingestion Commit" + (" (force override)" if force else ""),
        "task_id": None,
        "actor": user.get("email"),
        "at": now,
        "details": (
            f"Ingested {len(parties)} parties from {session.get('party_source')} ({session_id}); "
            f"DQ gate {applied.get('summary', {}).get('gate_status')}"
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
        "message": f"Successfully loaded {len(parties)} parties into database and rebuilt application state.",
    }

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
def root(): return {"app": "One Touch Audit - Receivables Assurance", "status": "live", "parties": len(STORE["parties"]),
                    "exceptions": len(STORE["exceptions"]), "tasks": len(STORE["tasks"])}

app.include_router(api)
app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')

@app.on_event("startup")
async def startup():
    global _ptp_scheduler_started
    try:
        await load_phase2_from_mongo()
    except Exception:
        logging.exception("Phase2 Mongo load failed — using seed templates")
        seed_phase2(STORE)
    if not _ptp_scheduler_started:
        _ptp_scheduler_started = True
        asyncio.create_task(ptp_monitor_scheduler_loop())


@app.on_event("shutdown")
async def shutdown():
    try:
        await persist_phase2_to_mongo()
    except Exception:
        logging.exception("Phase2 Mongo persist on shutdown failed")
    client.close()

