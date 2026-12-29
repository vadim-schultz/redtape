"""Build the configured object store from settings; ``None`` when storage is not configured."""

from __future__ import annotations

from functools import lru_cache

from app.config import Settings, settings
from app.shared.object_store.errors import ObjectStoreUnavailableError
from app.shared.object_store.port import ObjectStore
from app.shared.object_store.s3 import S3ObjectStore
from app.shared.object_store.s3_client import S3Config


@lru_cache(maxsize=4)
def _shared_s3_store(config: S3Config) -> S3ObjectStore:
    """Reuse one boto3 client per distinct configuration."""
    return S3ObjectStore.from_config(config)


def s3_config_from_settings(app_settings: Settings) -> S3Config:
    """Map the object store settings to an S3Config; empty values become empty strings and region defaults to auto."""
    return S3Config(
        endpoint_url=app_settings.object_store_endpoint_url,
        region=app_settings.object_store_region or "auto",
        bucket=app_settings.object_store_bucket or "",
        access_key_id=app_settings.object_store_access_key_id or "",
        secret_access_key=app_settings.object_store_secret_access_key or "",
        force_path_style=app_settings.object_store_force_path_style,
    )


def build_object_store(app_settings: Settings) -> ObjectStore | None:
    """Return the S3 store for ``app_settings`` or ``None`` when storage is not configured."""
    if not app_settings.object_store_enabled:
        return None
    return _shared_s3_store(s3_config_from_settings(app_settings))


def get_object_store() -> ObjectStore | None:
    """Return the application's store, or ``None`` when storage is not configured."""
    return build_object_store(settings)


def provide_object_store() -> ObjectStore | None:
    """Litestar dependency ``object_store``: the store, or ``None`` when storage is not configured.

    Takes no arguments, so it exposes no request parameters.
    """
    return get_object_store()


def require_store(store: ObjectStore | None) -> ObjectStore:
    """Return ``store`` or raise :class:`ObjectStoreUnavailableError` (HTTP 503) when it is ``None``."""
    if store is None:
        raise ObjectStoreUnavailableError("Object storage is not configured")
    return store


def require_object_store() -> ObjectStore:
    """Return the application's store or raise :class:`ObjectStoreUnavailableError` (HTTP 503)."""
    return require_store(get_object_store())
