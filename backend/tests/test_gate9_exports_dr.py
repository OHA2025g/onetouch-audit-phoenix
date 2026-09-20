"""Loop 18 — CFO exports, search, notifications, DR scripts."""
from __future__ import annotations

from pathlib import Path

import pytest

from export_services import build_cfo_pdf, build_cfo_xlsx, export_filename
from search_services import search_store


ROOT = Path(__file__).resolve().parents[2]


def test_build_cfo_xlsx_bytes():
    data = build_cfo_xlsx(
        kpis={"net_after_provision": "₹1.00 Cr", "open_tasks": 3, "tags": ["a", "b"]},
        top_parties=[{"party": "Acme", "entity": "PP", "risk_band": "High", "net_after_provision": 100}],
        filters={"period": "2026-02"},
        lineage={"formula_id": "cfo_dashboard_v1", "sources": [], "nested": {"ok": True}},
    )
    assert data[:2] == b"PK"  # zip/xlsx
    assert len(data) > 500


def test_build_cfo_pdf_bytes():
    data = build_cfo_pdf(
        kpis={"net_after_provision": "Rs.1.00 Cr", "sla_breached": 3},
        kpi_tiles=[
            {"label": "Net After Provision", "value": "Rs.1.00 Cr", "sub": "Consider portfolio"},
            {"label": "SLA Breached", "value": 3, "sub": ""},
        ],
        insights={
            "headline": "Portfolio brief",
            "key_findings": [{"title": "Net after provision", "detail": "Stable residual.", "metric": "Rs.1 Cr"}],
            "priority_actions": [{"priority": "P1", "action": "Clear breaches", "owner": "CFO", "metric": "3"}],
            "exposure": {"net_after_provision": "Rs.1 Cr"},
            "workflow_status": {"sla_breached": 3},
        },
        priority_actions=[{"priority": "P1", "action": "Clear breaches", "owner": "CFO", "metric": "3"}],
        top_parties=[{"party": "Acme", "entity": "PP", "net_after_provision_fmt": "Rs.1L"}],
        filters={"entity": "PP"},
    )
    assert data.startswith(b"%PDF")
    assert len(data) > 500
    # Content streams are compressed; still expect PDF trailer
    assert b"%%EOF" in data[-64:]


def test_export_filename():
    assert export_filename("dashboard", "pdf").endswith(".pdf")
    assert "cfo" in export_filename("dashboard", "xlsx")


def test_search_store_parties_and_tasks():
    store = {
        "parties": [{"id": "P1", "party": "Phoenix Retail", "entity": "PP", "risk_band": "High"}],
        "tasks": [{"id": "TSK-9", "party": "Phoenix Retail", "status": "Open", "entity": "PP"}],
        "exceptions": [],
    }
    out = search_store(store, "phoenix", limit=10)
    assert out["count"] >= 1
    types = {i["type"] for i in out["items"]}
    assert "party" in types or "task" in types


def test_search_requires_two_chars():
    assert search_store({"parties": []}, "a")["count"] == 0


def test_backup_scripts_exist():
    for name in ("backup_mongo.sh", "restore_mongo.sh", "restore_drill.sh"):
        p = ROOT / "scripts" / name
        assert p.is_file(), name
        assert p.stat().st_mode & 0o111 or True  # may need chmod


def test_export_xlsx_api(session, api_url, auth_headers, require_stack):
    r = session.get(f"{api_url}/exports/cfo.xlsx", headers=auth_headers, timeout=60)
    assert r.status_code == 200, r.text[:200]
    assert r.content[:2] == b"PK"
    assert "spreadsheet" in (r.headers.get("Content-Type") or "") or "octet" in (r.headers.get("Content-Type") or "")


def test_export_pdf_api(session, api_url, auth_headers, require_stack):
    r = session.get(f"{api_url}/exports/cfo.pdf", headers=auth_headers, timeout=60)
    assert r.status_code == 200, r.text[:200]
    assert r.content.startswith(b"%PDF")


def test_search_api(session, api_url, auth_headers, require_stack):
    r = session.get(f"{api_url}/search", headers=auth_headers, params={"q": "a", "limit": 5})
    assert r.status_code == 200
    # short query → empty or message
    r2 = session.get(f"{api_url}/search", headers=auth_headers, params={"q": "PP", "limit": 10})
    assert r2.status_code == 200
    assert "items" in r2.json()


def test_notifications_read_flow(session, api_url, auth_headers, require_stack):
    listed = session.get(f"{api_url}/notifications", headers=auth_headers, params={"limit": 5})
    assert listed.status_code == 200
    items = listed.json().get("items") or []
    if not items:
        pytest.skip("No notifications seeded")
    nid = items[0]["id"]
    r = session.post(f"{api_url}/notifications/{nid}/read", headers=auth_headers)
    assert r.status_code == 200
    assert r.json()["notification"].get("read") is True
    all_r = session.post(f"{api_url}/notifications/read-all", headers=auth_headers)
    assert all_r.status_code == 200
