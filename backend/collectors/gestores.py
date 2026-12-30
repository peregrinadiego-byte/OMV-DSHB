"""Gestores (process/manager tracker) collector."""

from __future__ import annotations

from typing import Any, Dict, List

from backend.db import HubDB


def collect_gestores(db: HubDB) -> List[Dict[str, Any]]:
    """Return tracked gestores from SQLite (full CRUD supported)."""
    return db.list_gestores()
