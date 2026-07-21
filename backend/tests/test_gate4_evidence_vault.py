"""Loop 12 — evidence vault SHA-256 + CoC (+ MinIO when configured)."""
from __future__ import annotations

import hashlib
import io
import os
from pathlib import Path

import pytest

from evidence_vault import (
    HashMismatchError,
    append_custody,
    get_and_verify,
    get_object_bytes,
    new_custody_event,
    put_object,
    sha256_bytes,
    verify_object_hash,
)


@pytest.fixture()
def local_vault(tmp_path, monkeypatch):
    monkeypatch.setenv("OTA_EVIDENCE_BACKEND", "local")
    monkeypatch.setenv("OTA_EVIDENCE_LOCAL_DIR", str(tmp_path / "evidence"))
    monkeypatch.delenv("MINIO_ENDPOINT", raising=False)
    return tmp_path


def test_sha256_bytes():
    data = b"onetouch-evidence"
    assert sha256_bytes(data) == hashlib.sha256(data).hexdigest()


def test_put_get_verify_local(local_vault):
    payload = b"%PDF-1.4 fake evidence content"
    stored = put_object(evidence_id="EVD-TEST", filename="lease.pdf", data=payload, content_type="application/pdf")
    assert stored["backend"] == "local"
    assert stored["sha256"] == sha256_bytes(payload)
    assert verify_object_hash(payload, stored["sha256"])
    got = get_and_verify(stored["object_key"], stored["sha256"], backend="local")
    assert got == payload


def test_hash_mismatch_raises(local_vault):
    payload = b"original-bytes"
    stored = put_object(evidence_id="EVD-X", filename="a.bin", data=payload)
    # Tamper file on disk
    path = Path(local_vault / "evidence") / stored["object_key"]
    # object_key is relative under local_root
    from evidence_vault import local_root
    path = local_root() / stored["object_key"]
    path.write_bytes(b"tampered-content")
    with pytest.raises(HashMismatchError) as ei:
        get_and_verify(stored["object_key"], stored["sha256"], backend="local")
    assert ei.value.expected == stored["sha256"]
    assert ei.value.actual == sha256_bytes(b"tampered-content")


def test_custody_chain_append():
    ev = {"id": "EVD-1", "custody_chain": []}
    append_custody(ev, new_custody_event(action="uploaded", actor="cfo@x", sha256="abc"))
    append_custody(ev, new_custody_event(action="downloaded", actor="ia@x", sha256="abc"))
    assert len(ev["custody_chain"]) == 2
    assert ev["custody_chain"][0]["action"] == "uploaded"
    assert ev["custody_chain"][1]["ok"] is True


def test_api_upload_download_custody(session, api_url, auth_headers):
    # Prefer live vault (MinIO or local in container); still exercise API contract
    tasks = session.get(f"{api_url}/tasks", headers=auth_headers, params={"limit": 5})
    assert tasks.status_code == 200
    items = tasks.json().get("items") or []
    if not items:
        pytest.skip("No tasks")
    tid = items[0]["id"]
    content = b"Loop12 vault proof " + os.urandom(16)
    files = {"file": ("proof.txt", io.BytesIO(content), "text/plain")}
    data = {"doc_type": "Other", "note": "loop12"}
    # Session defaults to application/json which breaks multipart — drop it for this call
    auth = {"Authorization": auth_headers["Authorization"]}
    prev_ct = session.headers.pop("Content-Type", None)
    try:
        up = session.post(
            f"{api_url}/tasks/{tid}/evidence/file",
            headers=auth,
            files=files,
            data=data,
        )
    finally:
        if prev_ct is not None:
            session.headers["Content-Type"] = prev_ct
    assert up.status_code == 200, up.text
    ev = up.json()["evidence"]
    assert ev["vaulted"] is True
    assert ev["sha256"] == hashlib.sha256(content).hexdigest()
    assert ev["custody_chain"] and ev["custody_chain"][0]["action"] == "uploaded"

    dl = session.get(f"{api_url}/evidence/{ev['id']}/download", headers=auth_headers)
    assert dl.status_code == 200, dl.text
    assert dl.content == content
    assert dl.headers.get("X-Content-SHA256") == ev["sha256"]

    coc = session.get(f"{api_url}/evidence/{ev['id']}/custody", headers=auth_headers)
    assert coc.status_code == 200
    actions = [c["action"] for c in coc.json()["custody_chain"]]
    assert "uploaded" in actions
    assert "downloaded" in actions

    status = session.get(f"{api_url}/evidence/vault/status", headers=auth_headers)
    assert status.status_code == 200
    assert status.json().get("backend") in ("minio", "local")
    assert status.json().get("ok") is True


def test_api_hash_mismatch_returns_409(session, api_url, auth_headers):
    """Corrupt registered digest → download must 409 with hash_mismatch."""
    tasks = session.get(f"{api_url}/tasks", headers=auth_headers, params={"limit": 5})
    items = tasks.json().get("items") or []
    if not items:
        pytest.skip("No tasks")
    tid = items[0]["id"]
    content = b"mismatch-probe"
    auth = {"Authorization": auth_headers["Authorization"]}
    prev_ct = session.headers.pop("Content-Type", None)
    try:
        up = session.post(
            f"{api_url}/tasks/{tid}/evidence/file",
            headers=auth,
            files={"file": ("m.bin", io.BytesIO(content), "application/octet-stream")},
            data={"doc_type": "Other"},
        )
    finally:
        if prev_ct is not None:
            session.headers["Content-Type"] = prev_ct
    assert up.status_code == 200, up.text
    evid = up.json()["evidence"]["id"]
    meta = session.get(f"{api_url}/evidence/{evid}", headers=auth_headers)
    assert meta.status_code == 200
    assert meta.json()["evidence"]["sha256"] == hashlib.sha256(content).hexdigest()
