"""The /snapshot request shape: existing fields untouched, plus the consent-tiering additions (chapter 1)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from discovery_ingest.browser.consent_measure import CONSENT_MEASURE_SCRIPT
from discovery_ingest.browser.payloads import GOTO_OPTIONS, VIEWPORT, snapshot_body
from selectolax.lexbor import LexborHTMLParser

URL = "https://portal.example/service/1"
USER_AGENT = "RedtapeBot/1.0 (+https://example.test/bot)"
FIXTURES = Path(__file__).parent / "fixtures" / "consent"
LISTED_CMP_SELECTORS = (
    "#onetrust-banner-sdk",
    "#onetrust-consent-sdk",
    "#CybotCookiebotDialog",
    "#qc-cmp2-container",
    "#didomi-host",
    ".osano-cm-window",
    "#usercentrics-root",
    '[id^="sp_message_container_"]',
    'iframe[id^="sp_message_iframe_"]',
)
SEVEN_LANGUAGE_LABELS = (
    "Alle akzeptieren",
    "Accept all",
    "Tümünü kabul et",
    "Принять все",
    "Прийняти всі",
    "Akceptuję",
    "Acceptă toate",
)
OTHER_BUTTONS = ("Weiter", "Next", "Devam")


def _hide_css() -> str:
    return snapshot_body(URL, USER_AGENT, ["content", "screenshot"])["addStyleTag"][0]["content"]


def _accept_script() -> str:
    return snapshot_body(URL, USER_AGENT, ["content", "screenshot"])["addScriptTag"][0]["content"]


def _label_pattern() -> str:
    """Return the label pattern of the accept script: the regex literal after ``const pattern =``."""
    match = re.search(r"const pattern = /(.+)/i;", _accept_script())
    assert match is not None, "the accept script has no label pattern"
    return match.group(1)


def _hide_selectors() -> list[str]:
    """Return every selector of the hide stylesheet, split at the commas of each rule's selector group."""
    groups = re.findall(r"([^{}]+)\{", _hide_css())
    return [selector.strip() for group in groups for selector in group.split(",") if selector.strip()]


def test_snapshot_body_includes_the_consent_hide_stylesheet() -> None:
    """snapshot_body · addStyleTag carries the OneTrust and a generic cookie-banner selector."""
    body = snapshot_body(URL, USER_AGENT, ["content", "screenshot"])

    style_tags = body["addStyleTag"]
    assert isinstance(style_tags, list) and len(style_tags) == 1
    css = style_tags[0]["content"]
    assert "#onetrust-banner-sdk" in css
    assert '[class*="cookie-banner" i]' in css


def test_snapshot_body_includes_the_accept_click_script() -> None:
    """snapshot_body · addScriptTag carries a known CMP accept-button id and a generic text-match fallback."""
    body = snapshot_body(URL, USER_AGENT, ["content", "screenshot"])

    script_tags = body["addScriptTag"]
    assert isinstance(script_tags, list) and len(script_tags) == 1
    script = script_tags[0]["content"]
    assert "onetrust-accept-btn-handler" in script
    assert "accept" in script.lower() and "agree" in script.lower()


def test_snapshot_body_keeps_the_existing_fields_unchanged() -> None:
    """snapshot_body · url, gotoOptions, userAgent, viewport, screenshotOptions and formats are untouched."""
    body = snapshot_body(URL, USER_AGENT, ["content", "screenshot"])

    assert body["url"] == URL
    assert body["gotoOptions"] == GOTO_OPTIONS
    assert body["userAgent"] == USER_AGENT
    assert body["viewport"] == VIEWPORT
    assert body["screenshotOptions"] == {"fullPage": True, "type": "jpeg", "quality": 80}
    assert body["formats"] == ["content", "screenshot"]


def test_snapshot_body_without_screenshot_format_adds_no_consent_fields() -> None:
    """snapshot_body · a content-only request is unchanged; consent tiering is for the screenshot path only."""
    body = snapshot_body(URL, USER_AGENT, ["content"])

    assert "addStyleTag" not in body and "addScriptTag" not in body
    assert body == {"url": URL, "gotoOptions": GOTO_OPTIONS, "userAgent": USER_AGENT, "formats": ["content"]}


def test_a_script_error_inside_the_page_does_not_fail_the_request() -> None:
    """addScriptTag · the injected script is wrapped in try/catch so a page-side throw cannot surface as an error."""
    body = snapshot_body(URL, USER_AGENT, ["content", "screenshot"])

    script = body["addScriptTag"][0]["content"]
    assert "try" in script and "catch" in script


def test_snapshot_body_without_consent_click_keeps_the_stylesheet_and_sends_no_accept_script() -> None:
    """snapshot_body · consent_click off (the fused render): tier 1 CSS stays, the tier-2 accept script is absent."""
    body = snapshot_body(URL, USER_AGENT, ["content", "screenshot"], consent_click=False)

    assert "addStyleTag" in body and "addScriptTag" not in body


def test_payload_hides_each_listed_cmp() -> None:
    """snapshot_body · addStyleTag hides the banner selector of every listed CMP vendor, the new two included."""
    css = _hide_css()

    missing = [selector for selector in LISTED_CMP_SELECTORS if selector not in css]
    assert missing == []


def test_payload_css_leaves_content_elements_visible() -> None:
    """snapshot_body · no hide selector matches an element of a content page, so the article and footer link stay visible."""
    page = LexborHTMLParser((FIXTURES / "content_page.html").read_text(encoding="utf-8"))

    matched = [selector for selector in _hide_selectors() if page.css_first(selector) is not None]
    assert matched == []


def test_payload_accept_script_covers_seven_languages() -> None:
    """addScriptTag · the label pattern matches an accept label in each of the seven site languages."""
    pattern = _label_pattern()

    unmatched = [label for label in SEVEN_LANGUAGE_LABELS if re.search(pattern, label, re.IGNORECASE) is None]
    assert unmatched == []


def test_payload_accept_script_leaves_other_buttons_alone() -> None:
    """addScriptTag · the label pattern does not match navigation labels such as "Weiter", "Next" or "Devam"."""
    pattern = _label_pattern()

    matched = [label for label in OTHER_BUTTONS if re.search(pattern, label, re.IGNORECASE) is not None]
    assert matched == []


def test_payload_measure_script_runs_after_the_accept_script() -> None:
    """snapshot_body · extra_scripts follow the accept script in addScriptTag, in that order."""
    accept = snapshot_body(URL, USER_AGENT, ["content", "screenshot"])["addScriptTag"][0]["content"]

    body = snapshot_body(URL, USER_AGENT, ["content", "screenshot"], extra_scripts=(CONSENT_MEASURE_SCRIPT,))

    assert [tag["content"] for tag in body["addScriptTag"]] == [accept, CONSENT_MEASURE_SCRIPT]


def test_payload_measure_script_needs_the_accept_step() -> None:
    """snapshot_body · extra scripts without consent_click raise ValueError, because the measure would run before any accept step."""
    with pytest.raises(ValueError):
        snapshot_body(
            URL, USER_AGENT, ["content", "screenshot"], consent_click=False, extra_scripts=(CONSENT_MEASURE_SCRIPT,)
        )


BUNDESAGENTUR_ACCEPT_LABEL = "Alle Cookies akzeptieren"
BUNDESAGENTUR_OTHER_LABELS = ("Alle Cookies ablehnen", "Auswahl bestätigen")
BUNDESAGENTUR_HIDE_SELECTORS = ("bahf-cookie-disclaimer-dpl3", "#bahf-cookie-disclaimer-modal")


def test_payload_hides_the_bundesagentur_banner() -> None:
    """snapshot_body · addStyleTag hides the Bundesagentur host and its dialog, the banner on arbeitsagentur.de."""
    css = _hide_css()

    missing = [selector for selector in BUNDESAGENTUR_HIDE_SELECTORS if selector not in css]
    assert missing == []


def test_payload_hides_the_bzst_banner() -> None:
    """snapshot_body · addStyleTag hides the bzst.de consent banner by its section id and class; the CSS works where the script is blocked."""
    css = _hide_css()

    missing = [selector for selector in ("#cookiebanner", ".c-cookiebanner") if selector not in css]
    assert missing == []


def test_payload_accept_deadline_covers_the_shadow_root_timing() -> None:
    """addScriptTag · the poll deadline is at least 6000 ms, because the Bundesagentur shadow root appears up to 3.9 s after navigation."""
    match = re.search(r"Date\.now\(\) \+ (\d+)", _accept_script())

    assert match is not None
    assert int(match.group(1)) >= 6000


def test_payload_accept_pattern_matches_the_bundesagentur_accept_label() -> None:
    """addScriptTag · the label pattern matches "Alle Cookies akzeptieren", the accept button in the Bundesagentur shadow root."""
    assert re.search(_label_pattern(), BUNDESAGENTUR_ACCEPT_LABEL, re.IGNORECASE) is not None


def test_payload_accept_pattern_skips_the_bundesagentur_reject_and_confirm_labels() -> None:
    """addScriptTag · the label pattern does not match "Alle Cookies ablehnen" or "Auswahl bestätigen" in the same dialog."""
    matched = [label for label in BUNDESAGENTUR_OTHER_LABELS if re.search(_label_pattern(), label, re.IGNORECASE)]

    assert matched == []
