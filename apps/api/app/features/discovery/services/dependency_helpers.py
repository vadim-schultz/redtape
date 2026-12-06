"""Build the collaborators of the discovery providers from settings, with no HTTP or session code."""

from __future__ import annotations

from app.config import settings
from app.features.discovery.domain.artifact_upload import SnapshotStoredListener, UploadPolicy


def artifact_upload_policy(listener: SnapshotStoredListener) -> UploadPolicy:
    """Return the upload policy: the configured byte cap, the snapshot listener and the captures kept per page."""
    return UploadPolicy(
        max_bytes=settings.object_store_max_bytes,
        listener=listener,
        keep_screenshots=settings.screenshot_keep_per_page,
    )
