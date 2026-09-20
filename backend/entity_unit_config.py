"""Editable Entity ↔ Business Unit mapping for Unique consolidation."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

_CONFIG_PATH = Path(__file__).resolve().parent / "data" / "entity_unit_map.json"

_DEFAULT = {
    "version": 1,
    "mappings": [
        {
            "unit": "Retail",
            "entity_aliases": [
                "Classic Mall Developers Company Ltd",
                "Classic Mall Development Company Limited",
                "CMDCL",
                "PMCC",
            ],
        },
        {
            "unit": "Hospitality",
            "entity_aliases": ["PCPL Agra", "PCPL Courtyard Agra", "Courtyard"],
        },
        {
            "unit": "Residential",
            "entity_aliases": ["PCPL Bangalore", "PCPL Bangalore Residential", "Residential"],
        },
    ],
}


def _safe_str(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def load_entity_unit_config() -> Dict[str, Any]:
    if _CONFIG_PATH.is_file():
        try:
            data = json.loads(_CONFIG_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("mappings"), list):
                return data
        except (OSError, json.JSONDecodeError):
            pass
    return dict(_DEFAULT)


def save_entity_unit_config(payload: Dict[str, Any]) -> Dict[str, Any]:
    mappings_in = payload.get("mappings") if isinstance(payload, dict) else None
    if not isinstance(mappings_in, list):
        raise ValueError("mappings must be a list")
    cleaned: List[Dict[str, Any]] = []
    for row in mappings_in:
        if not isinstance(row, dict):
            continue
        unit = _safe_str(row.get("unit"))
        aliases = [
            _safe_str(a)
            for a in (row.get("entity_aliases") or [])
            if _safe_str(a)
        ]
        if unit and aliases:
            cleaned.append({"unit": unit, "entity_aliases": aliases})
    if not cleaned:
        raise ValueError("At least one unit mapping with aliases is required")
    out = {
        "version": int(payload.get("version") or 1) + (1 if _CONFIG_PATH.is_file() else 0),
        "mappings": cleaned,
    }
    _CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    _CONFIG_PATH.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    return out


def infer_unit_from_config(entity: str, unit: str = "", config: Optional[Dict[str, Any]] = None) -> str:
    if _safe_str(unit):
        return _safe_str(unit)
    cfg = config or load_entity_unit_config()
    el = _safe_str(entity).lower()
    if not el:
        return ""
    for row in cfg.get("mappings") or []:
        for alias in row.get("entity_aliases") or []:
            al = _safe_str(alias).lower()
            if al and (al in el or el in al):
                return _safe_str(row.get("unit"))
    return ""
