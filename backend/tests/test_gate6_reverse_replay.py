"""Loop 26 — Ingestion reverse and replay (updated for full restore)."""
from __future__ import annotations

import asyncio
from copy import deepcopy

from ingestion_lifecycle import replay_ingestion_run, reverse_ingestion_run


class FakeCollection:
    def __init__(self, doc=None):
        self.doc = doc
        self.updates = []

    async def find_one(self, query):
        return self.doc

    async def update_one(self, q, u, upsert=False):
        self.updates.append((q, u))

    async def delete_many(self, q):
        return None


class FakeDb:
    def __init__(self, run=None, snap=None):
        self._cols = {
            "ingestion_runs": FakeCollection(run),
            "ingestion_run_snapshots": FakeCollection(snap),
            "ingestion_file_hashes": FakeCollection(),
            "parties": FakeCollection(),
        }

    def __getitem__(self, name):
        return self._cols[name]


def test_reverse_missing_run():
    result = asyncio.run(reverse_ingestion_run(
        FakeDb(),
        session_id="NONEXISTENT",
        store={"audit_trail": []},
        actor="test",
        rebuild_fn=lambda p: None,
    ))
    assert result.get("ok") is False
    assert result.get("error") == "run_not_found"


def test_replay_missing_run():
    result = asyncio.run(replay_ingestion_run(
        FakeDb(),
        session_id="NONEXISTENT",
        store={"audit_trail": []},
        actor="test",
        rebuild_fn=lambda p: None,
    ))
    assert result.get("ok") is False
    assert result.get("error") == "run_not_found"


def test_replay_no_snapshot():
    result = asyncio.run(replay_ingestion_run(
        FakeDb(run={"session_id": "TEST", "party_count": 10}),
        session_id="TEST",
        store={"audit_trail": []},
        actor="test",
        rebuild_fn=lambda p: None,
    ))
    assert result.get("ok") is False
    assert result.get("error") == "replay_not_available"


def test_replay_full_restore():
    parties = [{"id": "P1", "party": "A", "entity": "PP"}]
    store = {"parties": [], "audit_trail": []}

    def rebuild(ps):
        store["parties"] = list(ps)

    result = asyncio.run(replay_ingestion_run(
        FakeDb(
            run={"session_id": "TEST", "party_ids": ["P1"]},
            snap={"session_id": "TEST", "parties_after": deepcopy(parties)},
        ),
        session_id="TEST",
        store=store,
        actor="test",
        rebuild_fn=rebuild,
    ))
    assert result.get("ok") is True
    assert result.get("full_restore") is True
    assert store["parties"][0]["id"] == "P1"
