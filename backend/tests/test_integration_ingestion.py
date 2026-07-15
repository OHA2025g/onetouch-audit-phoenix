"""
Integration tests — Excel ingestion API + auth boundary.
"""
from pathlib import Path

import pytest
import requests

EXCEL_DIR = Path("/Users/aghoresgwarprasadsingh/Desktop/AGRAYIAN AI LABS PVT LTD/Phoenix Mills")
if not (EXCEL_DIR / "Partywise.xlsx").exists():
    EXCEL_DIR = Path(__file__).resolve().parents[2].parent / "Phoenix Mills"


class TestIngestionAPI:
    def test_schema(self, session, auth_headers, api_url):
        r = session.get(f"{api_url}/ingestion/schema", headers=auth_headers)
        assert r.status_code == 200
        d = r.json()
        assert "file_types" in d

    def test_session_requires_auth(self, session, api_url):
        r = session.post(f"{api_url}/ingestion/session")
        assert r.status_code in (401, 403)

    def test_ingestion_flow(self, session, auth_headers, api_url):
        r = session.post(f"{api_url}/ingestion/session", headers=auth_headers)
        assert r.status_code == 200
        sid = r.json()["session_id"]

        if not (EXCEL_DIR / "Partywise.xlsx").exists():
            pytest.skip("Partywise.xlsx not available")

        content = (EXCEL_DIR / "Partywise.xlsx").read_bytes()
        r2 = requests.post(
            f"{api_url}/ingestion/upload/{sid}",
            headers={"Authorization": auth_headers["Authorization"]},
            files={"file": ("Partywise.xlsx", content, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
            data={"file_type": "partywise"},
        )
        assert r2.status_code == 200, r2.text
        assert r2.json()["row_count"] > 100

        r3 = session.post(f"{api_url}/ingestion/validate/{sid}", headers=auth_headers)
        assert r3.status_code == 200
        assert "overall_score" in r3.json()

        r4 = session.get(f"{api_url}/ingestion/mapping/{sid}", headers=auth_headers)
        assert r4.status_code == 200
        assert "files" in r4.json()
