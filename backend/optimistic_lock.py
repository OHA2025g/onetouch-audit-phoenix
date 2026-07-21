"""
Optimistic locking helpers for concurrent-safe updates (Loop 22 / Gate 1).

Provides version management for documents with conflict detection:
- ensure_version: Initialize version field on documents
- bump_version: Increment version after successful update
- check_expected_version: Validate version before update, raise on mismatch
"""
from __future__ import annotations

from typing import Any, Dict, Optional


def ensure_version(doc: Dict[str, Any]) -> int:
    """
    Ensure document has a _version field, setting to 1 if missing.
    Returns the current version.
    """
    if "_version" not in doc or doc["_version"] is None:
        doc["_version"] = 1
    return int(doc["_version"])


def bump_version(doc: Dict[str, Any]) -> int:
    """
    Increment document version by 1.
    Returns the new version number.
    """
    current = ensure_version(doc)
    new_version = current + 1
    doc["_version"] = new_version
    return new_version


def check_expected_version(
    doc: Dict[str, Any], expected: Optional[int]
) -> None:
    """
    Verify document version matches expected value.
    
    Args:
        doc: Document to check
        expected: Expected version number, or None to skip check
        
    Raises:
        ValueError: If expected is not None and doesn't match current version
    """
    if expected is None:
        return
    current = ensure_version(doc)
    if current != expected:
        raise ValueError(
            f"version_conflict: expected={expected} current={current}"
        )
