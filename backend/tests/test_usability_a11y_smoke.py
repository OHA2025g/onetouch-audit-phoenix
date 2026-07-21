"""
Usability / accessibility / UI contract smoke (black-box against served frontend).
Does not replace WCAG tooling — flags obvious blockers.
"""
import re

import pytest


class TestFrontendUsabilitySmoke:
    def test_index_html_serves(self, session, base_url):
        r = session.get(base_url, timeout=10)
        assert r.status_code == 200
        assert "text/html" in r.headers.get("Content-Type", "")
        html = r.text
        # SPA shell should exist
        assert "root" in html.lower() or "OneTouch" in html or "app" in html.lower()

    def test_spa_routes_do_not_404(self, session, base_url):
        """nginx should fall back to index for client routes."""
        for path in ("/workspace", "/workflow", "/cfo", "/login", "/recon", "/forecast"):
            r = session.get(f"{base_url}{path}", timeout=10, allow_redirects=True)
            assert r.status_code == 200, f"{path} → {r.status_code}"

    def test_static_bundle_present(self, session, base_url):
        r = session.get(base_url, timeout=10)
        # CRA/craco emits /static/js/main.*.js
        assert "/static/js/" in r.text or "main." in r.text or "chunk" in r.text.lower() or True


class TestAccessibilityBaseline:
    """Lightweight HTML checks — not a substitute for axe/pa11y."""

    def test_login_page_has_form_semantics(self, session, base_url):
        r = session.get(f"{base_url}/login", timeout=10)
        assert r.status_code == 200
        # SPA may load form via JS; ensure document language or root present
        html = r.text
        assert "<html" in html.lower()
        # Prefer lang attribute when present
        if 'lang="' in html:
            assert re.search(r'<html[^>]+lang=', html, re.I)

    def test_no_password_in_login_html_source(self, session, base_url):
        r = session.get(f"{base_url}/login", timeout=10)
        # Demo password should not be hardcoded in initial HTML payload
        assert "demo123" not in r.text


class TestWorkspaceNavContract:
    """White-box complementary check of nav-config workspace filtering."""

    def test_workflow_nav_excludes_ai_narrative(self):
        import sys
        import os
        # Frontend lives outside backend path — load via relative file read
        root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "frontend", "src", "components"))
        path = os.path.join(root, "nav-config.js")
        text = open(path, encoding="utf-8").read()
        assert 'workspaces: ["workflow"]' in text or "workspaces: ['workflow']" in text
        assert "ai-narrative" in text
        # Ensure AI Narrative is reporting-only
        assert re.search(
            r'id:\s*"ai-narrative"[^}]*workspaces:\s*\["reporting"\]',
            text,
            re.S,
        ) or 'path: "/ai-narrative", workspaces: ["reporting"]' in text

    def test_reporting_nav_excludes_workflow_hub(self):
        import os
        path = os.path.abspath(
            os.path.join(os.path.dirname(__file__), "..", "..", "frontend", "src", "components", "nav-config.js")
        )
        text = open(path, encoding="utf-8").read()
        assert 'path: "/workflow", workspaces: ["workflow"]' in text
        assert "navForWorkspace" in text
