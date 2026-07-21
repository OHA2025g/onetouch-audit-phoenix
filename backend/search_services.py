"""Global search helpers (Loop 18)."""
from __future__ import annotations

from typing import Any, Dict, List


def search_store(store: Dict[str, Any], q: str, *, limit: int = 25) -> Dict[str, Any]:
    needle = (q or "").strip().lower()
    if len(needle) < 2:
        return {"q": q, "count": 0, "items": [], "message": "Enter at least 2 characters"}

    items: List[Dict[str, Any]] = []

    for p in store.get("parties") or []:
        blob = " ".join(
            str(p.get(k) or "")
            for k in ("id", "party", "entity", "tcode", "reason", "ia_remark", "risk_band")
        ).lower()
        if needle in blob:
            items.append({
                "type": "party",
                "id": p.get("id"),
                "title": p.get("party") or p.get("id"),
                "subtitle": f"{p.get('entity') or ''} · {p.get('risk_band') or ''}".strip(" ·"),
                "href": f"/parties/{p.get('id')}",
            })
        if len(items) >= limit:
            break

    if len(items) < limit:
        for t in store.get("tasks") or []:
            blob = " ".join(
                str(t.get(k) or "")
                for k in ("id", "party", "entity", "status", "department", "priority", "control_id")
            ).lower()
            if needle in blob:
                items.append({
                    "type": "task",
                    "id": t.get("id"),
                    "title": t.get("id"),
                    "subtitle": f"{t.get('party') or ''} · {t.get('status') or ''}".strip(" ·"),
                    "href": f"/tasks/{t.get('id')}",
                })
            if len(items) >= limit:
                break

    if len(items) < limit:
        for e in store.get("exceptions") or []:
            blob = " ".join(
                str(e.get(k) or "")
                for k in ("id", "control_id", "party", "entity", "status", "title")
            ).lower()
            if needle in blob:
                items.append({
                    "type": "exception",
                    "id": e.get("id"),
                    "title": e.get("control_id") or e.get("id"),
                    "subtitle": f"{e.get('party') or ''} · {e.get('status') or ''}".strip(" ·"),
                    "href": f"/exceptions/{e.get('id')}",
                })
            if len(items) >= limit:
                break

    return {"q": q, "count": len(items), "items": items[:limit]}
