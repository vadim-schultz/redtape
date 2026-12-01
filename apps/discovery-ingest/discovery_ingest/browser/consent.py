"""Tiered, best-effort cookie/consent banner handling for the screenshot path only (chapter 1).

Tier 1 (CSS hide) and tier 2 (accept-click script, in ``consent_scripts``) are fields sent on the existing
``/snapshot`` request; tier 3 (detect-and-flag) reads the DOM the same call already returns. See
``.plans/candidate-view-polish/00-architecture.md`` section 3 and D1-D3 in ``gaps-and-decisions.md``.
This module holds the vendor table that feeds all three tiers, the hide CSS and the detector.
"""

from __future__ import annotations

from dataclasses import dataclass

from selectolax.lexbor import LexborHTMLParser, LexborNode

from discovery_ingest.extract.clean_dom import WIDGET_NAME


@dataclass(frozen=True, slots=True)
class CmpVendor:
    """One consent platform: the selectors that identify and hide its banner, and the selectors of its accept button."""

    name: str
    hide: tuple[str, ...]
    accept: tuple[str, ...] = ()


CMP_VENDORS: tuple[CmpVendor, ...] = (
    CmpVendor("onetrust", ("#onetrust-banner-sdk", "#onetrust-consent-sdk"), ("#onetrust-accept-btn-handler",)),
    CmpVendor("cookiebot", ("#CybotCookiebotDialog",), ("#CybotCookiebotDialogBodyLevelButtonLevelOptinAllowAll",)),
    CmpVendor("quantcast", ("#qc-cmp2-container",)),
    CmpVendor("didomi", ("#didomi-host",), ("#didomi-notice-agree-button",)),
    CmpVendor("osano", (".osano-cm-window",)),
    CmpVendor("usercentrics", ("#usercentrics-root",), ('[data-testid="uc-accept-all-button"]',)),
    # No accept selector: the Sourcepoint buttons sit in a cross-origin iframe that page script cannot reach.
    CmpVendor("sourcepoint", ('[id^="sp_message_container_"]', 'iframe[id^="sp_message_iframe_"]')),
    # The dialog and its buttons sit in the host's open shadow root. Hiding the host hides that tree, and the
    # accept click reaches the buttons through the shadow-root loop in consent_scripts (text pattern, no selector).
    CmpVendor("bundesagentur-bahf", ("bahf-cookie-disclaimer-dpl3", "#bahf-cookie-disclaimer-modal")),
    # bzst.de: its Content-Security-Policy blocks inline scripts, so the accept script and the measure never run
    # there. The CSS hide still works, because inline styles are allowed. The count on this site is "unmeasured",
    # never zero.
    CmpVendor("bzst-cookiebanner", ("#cookiebanner", ".c-cookiebanner")),
    # verwaltung.bund.de: the Bundesportal feedback banner ("Helfen Sie uns, das Bundesportal zu verbessern!") is not
    # a consent vendor. Its Content-Security-Policy blocks inline scripts and inline styles, so neither the CSS hide
    # nor the measure can run there. No selector is added for it. Its count is "unmeasured", never zero.
)
GENERIC_HIDE = ('[class*="cookie-banner" i]', '[id*="cookie-consent" i]', '[aria-label*="cookie" i]')
HIDE_SELECTORS = (*(selector for vendor in CMP_VENDORS for selector in vendor.hide), *GENERIC_HIDE)
ACCEPT_SELECTORS = tuple(selector for vendor in CMP_VENDORS for selector in vendor.accept)


def _hide_rule() -> str:
    selectors = ",\n".join(HIDE_SELECTORS)
    return f"{selectors} {{\n  display: none !important;\n}}\n"


CONSENT_HIDE_CSS = _hide_rule()

_ATTRIBUTE_SELECTOR = "[id], [class]"
_CONSENT_TERMS = ("cookie", "consent")


def has_leftover_consent_widget(html: str) -> bool:
    """Return whether ``html`` still shows a cookie/consent widget after tiers 1-2 (tier 3, D3: log only).

    A vendor or generic hide selector flags the page. Otherwise the narrowed ``clean_dom.WIDGET_NAME``
    match on a cookie/consent term does, so an unrelated search or breadcrumb node never trips this flag.
    """
    tree = LexborHTMLParser(html)
    if any(tree.css_first(selector) is not None for selector in HIDE_SELECTORS):
        return True
    return any(_is_consent_widget(node) for node in tree.css(_ATTRIBUTE_SELECTOR))


def _is_consent_widget(node: LexborNode) -> bool:
    name = f"{node.attributes.get('id') or ''} {node.attributes.get('class') or ''}".lower()
    return WIDGET_NAME.search(name) is not None and any(term in name for term in _CONSENT_TERMS)
