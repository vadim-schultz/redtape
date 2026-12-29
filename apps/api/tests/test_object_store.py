"""Contract tests for the object store port, run against both adapters."""

from __future__ import annotations

from collections.abc import Generator
from urllib.parse import parse_qs, urlparse

import boto3
import pytest
from app.shared.object_store import (
    InMemoryObjectStore,
    ObjectNotFoundError,
    ObjectStore,
    ObjectStoreUnavailableError,
    S3Config,
    S3ObjectStore,
)
from moto import mock_aws

BUCKET = "test-bucket"
REGION = "us-east-1"


def _s3_config(*, bucket: str = BUCKET, endpoint_url: str | None = None) -> S3Config:
    return S3Config(
        endpoint_url=endpoint_url,
        region=REGION,
        bucket=bucket,
        access_key_id="test-access-key",
        secret_access_key="test-secret-key",
    )


@pytest.fixture
def moto_bucket() -> Generator[None, None, None]:
    with mock_aws():
        boto3.client("s3", region_name=REGION).create_bucket(Bucket=BUCKET)
        yield


@pytest.fixture(params=["memory", "s3"])
def store(request: pytest.FixtureRequest) -> ObjectStore:
    if request.param == "memory":
        return InMemoryObjectStore()
    request.getfixturevalue("moto_bucket")
    return S3ObjectStore.from_config(_s3_config())


def _expiry_seconds(url: str) -> int:
    query = parse_qs(urlparse(url).query)
    key = "X-Amz-Expires" if "X-Amz-Expires" in query else "expires_in"
    return int(query[key][0])


def _content_type_of(store: ObjectStore, key: str) -> str:
    if isinstance(store, InMemoryObjectStore):
        return store.content_type(key)
    return boto3.client("s3", region_name=REGION).head_object(Bucket=BUCKET, Key=key)["ContentType"]


def test_put_then_get_returns_the_same_bytes_and_content_type(store: ObjectStore) -> None:
    store.put("a/b.html", b"<p>hi</p>", "text/html")

    assert store.get("a/b.html") == b"<p>hi</p>"
    assert _content_type_of(store, "a/b.html") == "text/html"


def test_exists_is_false_before_put_and_true_after_and_delete_makes_it_false(store: ObjectStore) -> None:
    assert store.exists("k") is False

    store.put("k", b"x", "text/plain")
    assert store.exists("k") is True

    store.delete("k")
    assert store.exists("k") is False


def test_get_of_a_missing_key_raises_object_not_found(store: ObjectStore) -> None:
    with pytest.raises(ObjectNotFoundError):
        store.get("missing")


def test_delete_of_a_missing_key_is_a_no_op(store: ObjectStore) -> None:
    store.delete("missing")

    assert store.exists("missing") is False


def test_presigned_url_carries_the_default_and_a_custom_expiry(store: ObjectStore) -> None:
    default_url = store.presigned_get_url("k")
    custom_url = store.presigned_get_url("k", expires_in=60)

    assert _expiry_seconds(default_url) == 300
    assert _expiry_seconds(custom_url) == 60


def test_presigned_url_is_minted_without_a_network_call() -> None:
    store = S3ObjectStore.from_config(_s3_config(endpoint_url="https://unreachable.invalid"))

    url = store.presigned_get_url("k", expires_in=120)

    assert url.startswith("https://unreachable.invalid/")
    assert _expiry_seconds(url) == 120


def test_presigned_url_with_download_name_asks_for_an_attachment(store: ObjectStore) -> None:
    url = store.presigned_get_url("k", download_name='page "1".html')

    assert "attachment" in str(parse_qs(urlparse(url).query))
    assert 'filename="page 1.html"' in str(parse_qs(urlparse(url).query))


def test_presigned_url_without_download_name_has_no_disposition_override(store: ObjectStore) -> None:
    url = store.presigned_get_url("k")

    assert "disposition" not in url.lower()


def test_memory_presigned_url_is_deterministic() -> None:
    store = InMemoryObjectStore()

    assert store.presigned_get_url("k") == store.presigned_get_url("k")
    assert store.presigned_get_url("k").startswith("memory://")


def test_s3_adapter_maps_a_missing_bucket_to_unavailable() -> None:
    with mock_aws():
        store = S3ObjectStore.from_config(_s3_config(bucket="no-such-bucket"))

        with pytest.raises(ObjectStoreUnavailableError):
            store.put("k", b"x", "text/plain")


def test_s3_adapter_maps_an_unreachable_endpoint_to_unavailable() -> None:
    store = S3ObjectStore.from_config(_s3_config(endpoint_url="http://127.0.0.1:1"))

    with pytest.raises(ObjectStoreUnavailableError):
        store.get("k")
