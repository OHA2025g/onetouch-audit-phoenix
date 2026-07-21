"""Gate 2 — Decimal money helpers and financial identity basics."""
from decimal import Decimal

import pytest

from money import money, q2, to_decimal
from financial_services import calc_party_exposure


def test_to_decimal_rejects_invalid_without_default():
    with pytest.raises(ValueError):
        to_decimal(None)
    with pytest.raises(ValueError):
        to_decimal("not-a-number")


def test_money_lenient_default():
    assert money(None) == Decimal("0")
    assert money("1.235") == Decimal("1.235")
    assert q2("1.235") == Decimal("1.24")


def test_calc_party_exposure_identity():
    party = {
        "id": "P1",
        "party": "Test",
        "entity": "PP",
        "total": "1000.10",
        "prepayment": "100.00",
        "security_deposit": "50.00",
        "net_os": "850.10",
        "provision": "50.05",
        "net_after_provision": "800.05",
        "b_0_30": 100,
        "b_31_60": 0,
        "b_61_90": 0,
        "b_91_180": 0,
        "b_181_360": 0,
        "b_361_730": 200,
        "b_above_730": 50,
    }
    exp = calc_party_exposure(party)
    assert exp["calc_net_os"] == pytest.approx(850.10, abs=0.01)
    assert exp["calc_net_after_provision"] == pytest.approx(800.05, abs=0.01)
    assert exp["exposure_360"] == pytest.approx(250.0, abs=0.01)


def test_cfo_memo_fallback_has_no_hardcoded_cr_figures(session, api_url, auth_headers, monkeypatch):
    """When Mistral is absent, memo must not embed the old hard-coded Cr literals."""
    r = session.post(f"{api_url}/ai/cfo-memo", headers=auth_headers, json={"kpis": {}})
    assert r.status_code == 200, r.text
    memo = r.json().get("memo") or ""
    assert "₹179.95 Cr" not in memo
    assert "₹46.64 Cr" not in memo
    assert "₹2.3 Cr" not in memo
