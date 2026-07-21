"""G1/G3/G6 residual close — versions, AuthZ actions, full replay, store authority."""
from __future__ import annotations

import asyncio
from copy import deepcopy

import pytest

from authz import action_allowed, capabilities_for, require_action
from authz_routes import resolve_mutation_action
from ingestion_lifecycle import replay_ingestion_run, reverse_ingestion_run
from optimistic_lock import bump_version, check_expected_version, ensure_version
from phase3_services import promote_disputes_from_keywords, seed_phase3
from store_authority import authority_is_mongo, store_authority_mode


def test_resolve_mutation_actions():
    assert resolve_mutation_action("POST", "/api/controls/run") == "can_run_controls"
    assert resolve_mutation_action("POST", "/api/ingestion/commit/x") == "can_ingest"
    assert resolve_mutation_action("POST", "/api/agents/run") == "can_run_agents"
    assert resolve_mutation_action("POST", "/api/agents/runs/1/approve") == "can_approve_agents"
    assert resolve_mutation_action("PATCH", "/api/tasks/T1") == "can_mutate_tasks"
    assert resolve_mutation_action("POST", "/api/promises") == "can_mutate_phase2"


def test_delegate_cannot_run_controls():
    user = {"role": "Delegate", "email": "d@x"}
    assert action_allowed(user, "can_mutate_tasks") is True
    assert action_allowed(user, "can_run_controls") is False
    with pytest.raises(PermissionError):
        require_action(user, "can_run_controls")


def test_cfo_capabilities_include_new_actions():
    caps = capabilities_for({"role": "CFO"})
    assert caps["can_run_agents"] is True
    assert caps["can_mutate_phase3"] is True
    assert caps["can_write_generic"] is True


def test_exception_style_versioning():
    doc = {"id": "EXC-1", "status": "Open"}
    ensure_version(doc)
    check_expected_version(doc, 1)
    bump_version(doc)
    with pytest.raises(ValueError, match="version_conflict"):
        check_expected_version(doc, 1)


class _Col:
    def __init__(self, docs_by_query=None):
        self._docs = docs_by_query or {}
        self.updates = []
        self.deletes = []
        self.inserts = []

    async def find_one(self, query):
        sid = query.get("session_id")
        return self._docs.get(sid)

    async def update_one(self, q, u, upsert=False):
        self.updates.append((q, u))

    async def delete_many(self, q):
        self.deletes.append(q)

    async def insert_many(self, docs, ordered=False):
        self.inserts.extend(docs)


class _DB:
    def __init__(self, runs=None, snaps=None):
        self.runs = _Col(runs or {})
        self.snaps = _Col(snaps or {})
        self.hashes = _Col()
        self.parties = _Col()

    def __getitem__(self, name):
        if name == "ingestion_runs":
            return self.runs
        if name == "ingestion_run_snapshots":
            return self.snaps
        if name == "ingestion_file_hashes":
            return self.hashes
        if name == "parties":
            return self.parties
        return _Col()


def test_full_replay_restores_parties():
    parties_after = [{"id": "P1", "party": "Acme", "entity": "PP", "total": 10}]
    db = _DB(
        runs={"S1": {"session_id": "S1", "party_count": 1, "party_ids": ["P1"]}},
        snaps={"S1": {"session_id": "S1", "parties_after": deepcopy(parties_after)}},
    )
    store: dict = {"parties": [], "audit_trail": []}

    def rebuild(ps):
        store["parties"] = list(ps)

    result = asyncio.run(
        replay_ingestion_run(
            db,
            session_id="S1",
            store=store,
            actor="tester",
            rebuild_fn=rebuild,
        )
    )
    assert result["ok"] is True
    assert result["full_restore"] is True
    assert store["parties"][0]["id"] == "P1"


def test_reverse_restores_parties_before():
    before = [{"id": "OLD", "party": "OldCo", "entity": "PP"}]
    db = _DB(
        runs={"S1": {"session_id": "S1", "party_count": 5}},
        snaps={"S1": {"session_id": "S1", "parties_before": deepcopy(before)}},
    )
    store: dict = {"parties": [{"id": "NEW"}], "audit_trail": []}

    def rebuild(ps):
        store["parties"] = list(ps)

    result = asyncio.run(
        reverse_ingestion_run(
            db,
            session_id="S1",
            store=store,
            actor="tester",
            rebuild_fn=rebuild,
        )
    )
    assert result["ok"] is True
    assert store["parties"][0]["id"] == "OLD"


def test_phase3_dispute_has_fks():
    store = {
        "parties": [{
            "id": "P1", "party": "X", "entity": "PP",
            "ia_remark": "commercial dispute open",
            "net_os": 1000, "net_after_provision": 800, "total": 1000,
        }],
        "tasks": [{"id": "TSK-1", "party_id": "P1", "party": "X", "evidence_uploaded": []}],
        "dispute_cases": [],
    }
    seed_phase3(store)
    created = promote_disputes_from_keywords(store, limit=5)
    assert created
    assert created[0].get("_version") == 1
    assert "TSK-1" in (created[0].get("task_ids") or [])
    assert store["tasks"][0].get("dispute_case_id") == created[0]["id"]


def test_store_authority_defaults_mongo(monkeypatch):
    monkeypatch.delenv("OTA_STORE_AUTHORITY", raising=False)
    assert authority_is_mongo() is True
    monkeypatch.setenv("OTA_STORE_AUTHORITY", "cache")
    assert authority_is_mongo() is False
    assert store_authority_mode() == "cache"
