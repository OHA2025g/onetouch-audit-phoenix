"""
Unit tests (White-Box) — excel_ingestion module.
Tests individual functions without HTTP layer.
"""
import json
import math
from pathlib import Path

import pytest

from excel_ingestion import (
    ENTITY_NAME_TO_CODE,
    MAIN_FIELD_ALIASES,
    build_column_mapping,
    create_session,
    entity_display,
    get_schema,
    normalize_entity,
    parse_excel_file,
    parties_for_commit,
    save_upload,
    validate_session,
    _json_safe,
    _safe_float,
    _norm_header,
    PARTY_FIELD_ALIASES,
)

EXCEL_DIR = Path(__file__).resolve().parents[2].parent / "Phoenix Mills"
if not EXCEL_DIR.exists():
    EXCEL_DIR = Path("/Users/aghoresgwarprasadsingh/Desktop/AGRAYIAN AI LABS PVT LTD/Phoenix Mills")


class TestEntityNormalization:
    def test_code_passthrough(self):
        assert normalize_entity("PP") == "PP"
        assert normalize_entity("PUB") == "PUB"

    def test_full_name_to_code(self):
        assert normalize_entity("Phoenix Palladium") == "PP"
        assert normalize_entity("PMC Mumbai") == "PMM"

    def test_case_insensitive_name(self):
        assert normalize_entity("phoenix palladium") == "PP"

    def test_entity_display(self):
        assert entity_display("PP") == "Phoenix Palladium"
        assert entity_display("UNKNOWN") == "UNKNOWN"


class TestHelpers:
    def test_norm_header(self):
        assert _norm_header("  Entity   Name  ") == "entity name"
        assert _norm_header(None) == ""

    def test_safe_float(self):
        assert _safe_float("1234.5") == 1234.5
        assert _safe_float(None) == 0.0
        assert _safe_float("bad") == 0.0

    def test_json_safe_nan(self):
        out = _json_safe({"x": float("nan"), "y": [1, float("inf")]})
        assert out["x"] is None
        assert out["y"][1] is None


class TestColumnMapping:
    def test_party_field_mapping_coverage(self):
        columns = ["Entity Name", "Brand / Retailer Name / Tenant Name", "TCode", "Total", "Net O/S"]
        result = build_column_mapping(columns, PARTY_FIELD_ALIASES)
        assert result["mapping"]["entity"] == "Entity Name"
        assert result["mapping"]["party"] is not None
        assert result["coverage_pct"] > 0

    def test_main_ageing_header_aliases(self):
        columns = [
            "Unit",
            "Ageing in days (0 to 30)",
            "Ageing in days (31 - 60)",
            "Ageing in days (61 - 90)",
            "Ageing in days (91 to 180)",
            "Ageing in days (181 to 360)",
            "Ageing in days (361 to 730)",
            "Ageing in days (Above 730)",
            "Total",
            "Prepay",
            "Gross",
        ]
        result = build_column_mapping(columns, MAIN_FIELD_ALIASES)
        assert result["coverage_pct"] == 100.0
        assert result["mapping"]["b_0_30"] == "Ageing in days (0 to 30)"
        assert result["mapping"]["b_31_60"] == "Ageing in days (31 - 60)"
        assert result["mapping"]["b_61_90"] == "Ageing in days (61 - 90)"
        assert result["mapping"]["b_91_180"] == "Ageing in days (91 to 180)"
        assert result["mapping"]["b_181_360"] == "Ageing in days (181 to 360)"
        assert result["mapping"]["b_361_730"] == "Ageing in days (361 to 730)"
        assert result["mapping"]["b_above_730"] == "Ageing in days (Above 730)"
        assert result["unmapped_excel_columns"] == []

    def test_schema_structure(self):
        schema = get_schema()
        assert len(schema["file_types"]) == 3
        assert "partywise" in [f["id"] for f in schema["file_types"]]
        assert len(schema["entity_map"]) == len(ENTITY_NAME_TO_CODE)


@pytest.mark.skipif(not (EXCEL_DIR / "Partywise.xlsx").exists(), reason="Excel fixtures not found")
class TestExcelParsing:
    def test_parse_partywise(self):
        parsed = parse_excel_file(EXCEL_DIR / "Partywise.xlsx", "partywise")
        assert parsed["row_count"] > 1000
        assert parsed["mapping"]["coverage_pct"] >= 90
        assert parsed["records"][0].get("entity")

    def test_parse_main(self):
        parsed = parse_excel_file(EXCEL_DIR / "Main.xlsx", "main")
        assert parsed["row_count"] >= 10

    def test_full_ingestion_pipeline(self):
        sid = create_session()
        for ft, name in [("main", "Main.xlsx"), ("ppt", "PPT.xlsx"), ("partywise", "Partywise.xlsx")]:
            path = EXCEL_DIR / name
            if not path.exists():
                pytest.skip(f"Missing {name}")
            save_upload(sid, ft, name, path.read_bytes())
        report = validate_session(sid)
        assert report["overall_score"] >= 60
        assert report["ready_to_commit"] is True
        parties = parties_for_commit(sid)
        assert len(parties) > 300
