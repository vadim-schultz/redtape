"""Read the PVOG source path a catalogue row stores: the complete path under ``_pvog_source_path``."""

from __future__ import annotations

from app.shared.taxonomy.pvog_path import PvogPath


def path_from_payload(raw: object) -> PvogPath | None:
    """Return the complete path stored under ``_pvog_source_path``, or ``None`` when a code is missing or blank."""
    if not isinstance(raw, dict):
        return None
    root, parent, leaf = (_code(raw.get(key)) for key in ("root_code", "parent_code", "leaf_code"))
    if root is None or parent is None or leaf is None:
        return None
    return PvogPath(parent_code=parent, leaf_code=leaf)


def _code(value: object) -> str | None:
    """Return ``value`` stripped when it is a non-blank string; any other value gives ``None``."""
    if not isinstance(value, str):
        return None
    return value.strip() or None
