"""Slug derivation, kept importable from its old path. The logic lives in ``app.shared.slugs``."""

from __future__ import annotations

from app.shared.slugs import MAX_SLUG_LENGTH, pick_title, slugify

__all__ = ["MAX_SLUG_LENGTH", "pick_title", "slugify"]
