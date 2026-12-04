"""Error types raised by the OpenPLZ client."""

from __future__ import annotations


class OpenPLZHTTPError(RuntimeError):
    """Raised when an OpenPLZ HTTP request returns a non-2xx status."""

    def __init__(self, status: int, body: str, url: str) -> None:
        """Capture the failed request's status, truncated body and url."""
        super().__init__(f"OpenPLZ request failed: status={status} url={url} body={body[:500]}")
        self.status = status
        self.body = body
        self.url = url


class OpenPLZPayloadError(RuntimeError):
    """Raised when a paged OpenPLZ response has an unexpected shape."""

    def __init__(self, endpoint: str, page: int, detail: str) -> None:
        """Capture which endpoint and page produced the malformed payload."""
        super().__init__(f"OpenPLZ paged payload error: endpoint={endpoint} page={page} detail={detail}")
        self.endpoint = endpoint
        self.page = page
        self.detail = detail
