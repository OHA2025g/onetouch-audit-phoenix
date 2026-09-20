"""Data requirement template + response merge helpers."""
from ia_scope_services import (
    load_data_requirement_template,
    _normalize_response_row,
    is_pending_dr_row,
    resolve_dr_reminder_recipients,
)


def test_sample3_template_has_expected_rows():
    rows = load_data_requirement_template()
    assert len(rows) >= 50
    assert rows[0]["sr_no"] == 1
    assert "particulars" in rows[0] and rows[0]["particulars"]
    assert rows[0]["area"]


def test_normalize_response_row():
    out = _normalize_response_row({
        "sr_no": 3,
        "date_of_request": "2026-03-01",
        "date_of_receipt": None,
        "status": "Pending",
        "remarks": "  waiting  ",
        "team_member_id": "u-ia-tm1",
        "team_member_name": "Divya Menon",
        "attachments": [
            {"id": "DRF-1", "name": "a.pdf", "sha256": "abc", "size": 10},
            {"id": "", "name": "skip"},
        ],
    })
    assert out["sr_no"] == 3
    assert out["date_of_request"] == "2026-03-01"
    assert out["date_of_receipt"] == ""
    assert out["status"] == "Pending"
    assert out["remarks"] == "waiting"
    assert out["team_member_id"] == "u-ia-tm1"
    assert out["team_member_name"] == "Divya Menon"
    assert len(out["attachments"]) == 1
    assert out["attachments"][0]["id"] == "DRF-1"


def test_is_pending_dr_row():
    assert is_pending_dr_row({"status": ""})
    assert is_pending_dr_row({"status": "Pending"})
    assert is_pending_dr_row({"status": "Partially Received"})
    assert not is_pending_dr_row({"status": "Received"})
    assert not is_pending_dr_row({"status": "Not Applicable"})


def test_annexure_label_from_attachments():
    from ia_scope_services import _annexure_label, _display_dr_status, _classify_dr_status

    assert _annexure_label({"annexure": "1"}) == "1"
    assert _annexure_label({}, {"annexure": "LLA list"}) == "LLA list"
    assert _annexure_label({
        "attachments": [{"id": "a1", "name": "tracker.xlsx"}],
    }) == "tracker.xlsx"
    assert _display_dr_status("") == "Pending"
    assert _display_dr_status("partially received") == "Partially Received"
    assert _classify_dr_status("Partially Received") == "partially_received"
