"""Unit tests for Sample-5 audit observation parsing."""
from audit_observation_services import (
    parse_observations_from_text,
    verify_observations,
    parse_observation_fields,
    FIELD_LABELS,
    REQUIRED_FIELDS,
)


SAMPLE_BLOCK = """
Background:
We reviewed the receivables ageing report as on 28-Feb-26.
Observation:
Funds aggregating to Rs. 822.05 lakhs were outstanding.
Root Cause
No targeted recovery plan.
Implication
Risk of potential bad debts / write offs.
Recommendation
Define and document an action plan with target dates.
"""


def test_required_field_labels():
    assert set(REQUIRED_FIELDS) == set(FIELD_LABELS)
    assert FIELD_LABELS["implication_risk"] == "Implication/Risk"


def test_parse_observation_fields():
    fields = parse_observation_fields(SAMPLE_BLOCK)
    assert "background" in fields and "receivables" in fields["background"].lower()
    assert "observation" in fields
    assert "root_cause" in fields
    assert "implication_risk" in fields
    assert "recommendation" in fields


def test_parse_and_verify_complete():
    # TOC hit first, then real section (mirrors Sample 5 PDF)
    text = (
        "Detailed observations and recommendations\nTable of contents\n"
        "Detailed observations and recommendations\n"
        + SAMPLE_BLOCK
        + "\nAction taken report\n"
    )
    obs = parse_observations_from_text(text)
    assert len(obs) == 1
    assert obs[0]["complete"] is True
    v = verify_observations(obs)
    assert v["status"] == "verified"
    assert v["verified"] is True


def test_full_sample5_toc_present():
    from audit_observation_services import parse_report_toc_sections, default_toc, REPORT_TOC

    text = """
Table of
contents
— Background
— Risk rating methodology
— Report distribution list
— Audit scope
— Sampling summary
— Key metrics snapshot
— Summary of observations and recommendations
— Area wise summary of observations and recommendations
— Detailed observations and recommendations
— Action taken report

Objective of audit
• Test controls
Background
Risk rating methodology
• High Medium Low
Report distribution list
CFO
Audit scope
Revenue
Sampling summary
Samples
Key metrics snapshot
KPIs
Summary of observations and recommendations
High Medium
Area wise summary of observations and recommendations
Revenue summary
Detailed observations and recommendations
Background:
We reviewed ageing.
Observation:
Dues outstanding.
Root Cause
Process gap
Implication
Risk of write offs
Recommendation
Define action plan
Action taken summary for previous audit observations
Open items remain
"""
    toc = default_toc()
    assert len(toc) == 10
    assert toc[0]["title"] == "Background"
    assert toc[-1]["title"] == "Action taken report"
    sections = parse_report_toc_sections(text)
    assert len(sections) == len(REPORT_TOC)
    titles = [s["title"] for s in sections]
    assert titles == [e["title"] for e in REPORT_TOC]
    assert "Test controls" in (sections[0]["content"] or "") or "Objective" in (sections[0]["content"] or "")


def test_normalize_table_keeps_structure():
    from audit_observation_services import normalize_table_matrix, table_to_html

    matrix = [
        ["Report Type", "Name of Recipient", "Designation"],
        ["Draft and Final Report", "Nirmalkumar", "Center Director"],
        [None, "Srivathsan R", "Senior General Manager"],
    ]
    table = normalize_table_matrix(matrix)
    assert table is not None
    assert table["headers"] == ["Report Type", "Name of Recipient", "Designation"]
    assert len(table["rows"]) == 2
    html = table_to_html(table)
    assert "<table" in html and "<th>Report Type</th>" in html
    assert "<td>Nirmalkumar</td>" in html


def test_verify_failed_when_empty():
    v = verify_observations([])
    assert v["status"] == "failed"
    assert v["verified"] is False
