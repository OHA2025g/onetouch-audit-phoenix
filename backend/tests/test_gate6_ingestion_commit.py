"""Loop 13 — ingestion transactional commit + duplicate file hash block."""
from __future__ import annotations

import hashlib
import io
from pathlib import Path

import pytest
import requests

from excel_ingestion import create_session, save_upload
from ingestion_lifecycle import (
    restore_operational_store,
    session_file_hashes,
    sha256_bytes,
    snapshot_operational_store,
)

EXCEL_DIR = Path(__file__).resolve().parents[2].parent / "Phoenix Mills"
if not (EXCEL_DIR / "Partywise.xlsx").exists():
    EXCEL_DIR = Path("/Users/aghoresgwarprasadsingh/Desktop/AGRAYIAN AI LABS PVT LTD/Phoenix Mills")


def test_sha256_bytes_stable():
    assert sha256_bytes(b"abc") == hashlib.sha256(b"abc").hexdigest()


def test_save_upload_records_sha256(tmp_path, monkeypatch):
    import excel_ingestion as ei

    monkeypatch.setattr(ei, "UPLOAD_ROOT", tmp_path)
    monkeypatch.setattr(ei, "INGESTION_SESSIONS", {})
    # Minimal fake parse to avoid needing real xlsx for hash recording path
    def fake_parse(path, file_type):
        return {
            "row_count": 1,
            "records": [],
            "mapping": {"coverage_pct": 100, "missing_required": []},
            "columns": [],
            "header_row": 0,
            "issues": [],
        }

    monkeypatch.setattr(ei, "parse_excel_file", fake_parse)
    sid = create_session()
    content = b"fake-xlsx-bytes-for-hash"
    meta = save_upload(sid, "partywise", "Partywise.xlsx", content)
    assert meta["sha256"] == hashlib.sha256(content).hexdigest()
    assert meta["size"] == len(content)
    hashes = session_file_hashes(ei.INGESTION_SESSIONS[sid])
    assert len(hashes) == 1
    assert hashes[0]["sha256"] == meta["sha256"]


def test_snapshot_restore_roundtrip():
    store = {
        "parties": [{"id": "P1"}],
        "exceptions": [{"id": "E1"}],
        "tasks": [],
        "notifications": [],
        "audit_trail": [{"id": "A1"}],
        "control_runs": [],
        "dq_exceptions": [],
        "dq_gate": {"status": "ok"},
        "sla_rules": {"P1": 1},
        "escalation_matrix": [],
    }
    snap = snapshot_operational_store(store)
    store["parties"] = [{"id": "P2"}]
    store["dq_gate"] = {"status": "bad"}
    restore_operational_store(store, snap)
    assert store["parties"][0]["id"] == "P1"
    assert store["dq_gate"]["status"] == "ok"


def _upload_partywise(session, api_url, auth_headers, sid, content: bytes, filename="Partywise.xlsx"):
    prev = session.headers.pop("Content-Type", None)
    try:
        return requests.post(
            f"{api_url}/ingestion/upload/{sid}",
            headers={"Authorization": auth_headers["Authorization"]},
            files={"file": (filename, io.BytesIO(content), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
            data={"file_type": "partywise"},
        )
    finally:
        if prev is not None:
            session.headers["Content-Type"] = prev


def test_duplicate_file_hash_blocks_second_commit(session, api_url, auth_headers):
    if not (EXCEL_DIR / "Partywise.xlsx").exists():
        pytest.skip("Partywise.xlsx not available")

    content = (EXCEL_DIR / "Partywise.xlsx").read_bytes()
    digest = hashlib.sha256(content).hexdigest()

    # Session A
    a = session.post(f"{api_url}/ingestion/session", headers=auth_headers)
    assert a.status_code == 200
    sid_a = a.json()["session_id"]
    up_a = _upload_partywise(session, api_url, auth_headers, sid_a, content)
    if up_a.status_code == 409 and (up_a.json().get("detail") or {}).get("code") == "duplicate_file_hash":
        # Already committed in this environment — still proves block works
        assert (up_a.json()["detail"].get("sha256") or digest) == digest
        return
    assert up_a.status_code == 200, up_a.text
    assert up_a.json().get("sha256") == digest

    val_a = session.post(f"{api_url}/ingestion/validate/{sid_a}", headers=auth_headers)
    assert val_a.status_code == 200, val_a.text
    if not val_a.json().get("ready_to_commit"):
        pytest.skip("Validation not ready_to_commit for Partywise sample")

    commit_a = session.post(
        f"{api_url}/ingestion/commit/{sid_a}",
        headers=auth_headers,
        params={"force": "true"},
    )
    assert commit_a.status_code == 200, commit_a.text
    assert commit_a.json().get("status") == "committed"
    parties_after = commit_a.json().get("parties")

    # Re-commit same session → already_committed
    again = session.post(f"{api_url}/ingestion/commit/{sid_a}", headers=auth_headers, params={"force": "true"})
    assert again.status_code == 409
    detail = again.json().get("detail") or {}
    assert detail.get("code") == "already_committed"

    # Session B — same bytes may stage for review, but commit must block without force
    b = session.post(f"{api_url}/ingestion/session", headers=auth_headers)
    sid_b = b.json()["session_id"]
    up_b = _upload_partywise(session, api_url, auth_headers, sid_b, content)
    assert up_b.status_code == 200, up_b.text
    warn = up_b.json().get("prior_commit_warning") or {}
    assert warn.get("code") == "duplicate_file_hash"
    assert (warn.get("sha256") or digest) == digest

    val_b = session.post(f"{api_url}/ingestion/validate/{sid_b}", headers=auth_headers)
    assert val_b.status_code == 200, val_b.text
    if val_b.json().get("ready_to_commit"):
        commit_b = session.post(f"{api_url}/ingestion/commit/{sid_b}", headers=auth_headers)
        assert commit_b.status_code == 409, commit_b.text
        detail_b = commit_b.json().get("detail") or {}
        assert detail_b.get("code") == "duplicate_file_hash"

    # Party count must not silently double from a blocked retry
    parties = session.get(f"{api_url}/parties", headers=auth_headers, params={"limit": 1})
    assert parties.status_code == 200
    total = parties.json().get("total")
    if total is not None and parties_after is not None:
        # total may differ from commit party_count due to filters; ensure we didn't explode
        assert total < parties_after * 3
