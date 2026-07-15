"""Shared pytest configuration for OneTouch Audit test suite."""
import os
import pytest
import requests

BASE_URL = os.environ.get("OTA_TEST_BASE_URL", "http://localhost:5180").rstrip("/")
API = f"{BASE_URL}/api"


@pytest.fixture(scope="session")
def base_url():
    return BASE_URL


@pytest.fixture(scope="session")
def api_url():
    return API


@pytest.fixture(scope="session")
def session():
    s = requests.Session()
    s.headers.update({"Content-Type": "application/json"})
    return s


@pytest.fixture(scope="session")
def cfo_token(session, api_url):
    r = session.post(f"{api_url}/auth/login", json={"email": "cfo@onetouch.audit", "password": "demo123"})
    assert r.status_code == 200, f"Login failed: {r.status_code} {r.text}"
    data = r.json()
    assert "token" in data and "user" in data
    return data["token"]


@pytest.fixture(scope="session")
def auth_headers(cfo_token):
    return {"Authorization": f"Bearer {cfo_token}", "Content-Type": "application/json"}


@pytest.fixture(scope="session", autouse=True)
def verify_stack_reachable(session, api_url):
    """Smoke: API must be reachable before running integration tests."""
    try:
        r = session.get(f"{api_url}/", timeout=10)
        assert r.status_code == 200, f"API root unreachable: {r.status_code}"
    except requests.RequestException as e:
        pytest.skip(f"Stack not reachable at {api_url}: {e}")
