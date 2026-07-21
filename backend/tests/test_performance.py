"""
Non-functional: Performance / load sanity checks.
"""
import concurrent.futures
import time

import pytest
import requests

pytestmark = pytest.mark.slow


class TestPerformance:
    def test_cfo_dashboard_latency(self, session, auth_headers, api_url):
        start = time.perf_counter()
        r = session.get(f"{api_url}/dashboard/cfo", headers=auth_headers, timeout=30)
        elapsed = time.perf_counter() - start
        assert r.status_code == 200
        assert elapsed < 5.0, f"CFO dashboard took {elapsed:.2f}s (threshold 5s)"

    def test_parties_list_latency(self, session, auth_headers, api_url):
        start = time.perf_counter()
        r = session.get(f"{api_url}/parties?limit=500", headers=auth_headers, timeout=30)
        elapsed = time.perf_counter() - start
        assert r.status_code == 200
        assert elapsed < 3.0, f"Parties list took {elapsed:.2f}s (threshold 3s)"

    def test_concurrent_read_load(self, session, auth_headers, api_url):
        """Light stress: 20 parallel dashboard reads."""
        url = f"{api_url}/entities"
        headers = auth_headers

        def fetch():
            return requests.get(url, headers=headers, timeout=30).status_code

        with concurrent.futures.ThreadPoolExecutor(max_workers=10) as pool:
            results = list(pool.map(lambda _: fetch(), range(20)))

        assert all(c == 200 for c in results), f"Failures: {results.count(200)}/20 OK"

    def test_ai_narrative_timeout_budget(self, session, auth_headers, api_url):
        start = time.perf_counter()
        r = session.post(
            f"{api_url}/ai/narrative",
            headers=auth_headers,
            json={"context": "perf test", "metrics": {}},
            timeout=60,
        )
        elapsed = time.perf_counter() - start
        assert r.status_code == 200
        assert elapsed < 45.0, f"AI narrative took {elapsed:.2f}s (threshold 45s)"
