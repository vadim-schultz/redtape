"""The translation payload module keeps the payload types and no key helper; the key lives in the pointer (S14, D-38)."""

from __future__ import annotations

import app.features.translation.domain.translation_payload as translation_payload


def test_payload_module_keeps_the_payload_types_the_stack_uses() -> None:
    """Happy path: the payload and stored-object types that the translation stack imports remain."""
    assert translation_payload.TranslationPayload is not None
    assert translation_payload.StoredObject is not None


def test_no_object_key_helper_or_prefix_remains() -> None:
    """Negative path (D-38): the unused ``object_key`` helper and its ``KEY_PREFIX`` are gone."""
    assert not hasattr(translation_payload, "object_key")
    assert not hasattr(translation_payload, "KEY_PREFIX")
