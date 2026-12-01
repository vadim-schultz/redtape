"""Request bodies for the quick actions, shared by the client and the probe so the probe tests what the worker sends."""

from __future__ import annotations

from pydantic import JsonValue

from discovery_ingest.browser.consent import CONSENT_HIDE_CSS
from discovery_ingest.browser.consent_scripts import CONSENT_ACCEPT_SCRIPT

Body = dict[str, JsonValue]
GOTO_OPTIONS: dict[str, JsonValue] = {"waitUntil": "networkidle2", "timeout": 30000}
LEAN_RESOURCE_TYPES: list[JsonValue] = ["image", "font", "media"]
VIEWPORT: dict[str, JsonValue] = {"width": 1280, "height": 800}
JPEG_QUALITY = 80


def content_body(url: str, user_agent: str, *, lean: bool = False) -> Body:
    """Return the ``/content`` body; ``lean`` also rejects images, fonts and media."""
    body: Body = {"url": url, "gotoOptions": GOTO_OPTIONS, "userAgent": user_agent}
    if lean:
        body["rejectResourceTypes"] = LEAN_RESOURCE_TYPES
    return body


def snapshot_body(
    url: str,
    user_agent: str,
    formats: list[JsonValue],
    *,
    consent_click: bool = True,
    extra_scripts: tuple[str, ...] = (),
) -> Body:
    """Return the ``/snapshot`` body for ``formats``; a screenshot is a full-page JPEG.

    A screenshot also gets the consent-tiering fields (chapter 1): ``addStyleTag`` (tier 1,
    always on) and, when ``consent_click`` is set, ``addScriptTag`` (tier 2, best effort) on this same request,
    never a second call. The fused render turns tier 2 off, because the accept click can navigate away from the page.
    ``extra_scripts`` run after the accept script on the same call and need ``consent_click``; the canary's
    extra call uses them for the visible-widget measure.
    """
    if extra_scripts and not consent_click:
        raise ValueError("extra scripts run after the accept step, so they need consent_click")
    body: Body = {"url": url, "gotoOptions": GOTO_OPTIONS, "userAgent": user_agent, "formats": formats}
    if "screenshot" in formats:
        body.update(
            viewport=VIEWPORT,
            screenshotOptions=_screenshot_options("jpeg"),
            addStyleTag=[{"content": CONSENT_HIDE_CSS}],
        )
        if consent_click:
            extra_tags: list[JsonValue] = [{"content": script} for script in extra_scripts]
            body["addScriptTag"] = [{"content": CONSENT_ACCEPT_SCRIPT}, *extra_tags]
    return body


def screenshot_body(url: str, user_agent: str, image_type: str) -> Body:
    """Return the ``/screenshot`` body: full page at the worker viewport, JPEG at quality 80 or PNG."""
    return {
        "url": url,
        "gotoOptions": GOTO_OPTIONS,
        "userAgent": user_agent,
        "viewport": VIEWPORT,
        "screenshotOptions": _screenshot_options(image_type),
    }


def _screenshot_options(image_type: str) -> dict[str, JsonValue]:
    options: dict[str, JsonValue] = {"fullPage": True, "type": image_type}
    if image_type == "jpeg":
        options["quality"] = JPEG_QUALITY
    return options
