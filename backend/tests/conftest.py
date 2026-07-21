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
def demo_password():
    return os.environ.get("OTA_TEST_DEMO_PASSWORD", "demo123")


@pytest.fixture(scope="session")
def stack_available(session, api_url):
    """True when the live API responds (used by integration fixtures)."""
    try:
        r = session.get(f"{api_url}/", timeout=5)
        return r.status_code == 200
    except requests.RequestException:
        return False


@pytest.fixture(scope="session")
def require_stack(stack_available, api_url):
    if not stack_available:
        pytest.skip(f"Stack not reachable at {api_url}")


@pytest.fixture(scope="session")
def cfo_token(session, api_url, demo_password, require_stack):
    r = session.post(
        f"{api_url}/auth/login",
        json={"email": "cfo@onetouch.audit", "password": demo_password},
    )
    assert r.status_code == 200, f"Login failed: {r.status_code} {r.text}"
    data = r.json()
    assert "token" in data and "user" in data
    return data["token"]


@pytest.fixture(scope="session")
def auth_headers(cfo_token):
    return {"Authorization": f"Bearer {cfo_token}", "Content-Type": "application/json"}
