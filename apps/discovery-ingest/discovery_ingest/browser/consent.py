"""Tiered, best-effort cookie/consent banner handling for the screenshot path only (chapter 1).

Tier 1 (CSS hide) and tier 2 (accept-click script) are fields sent on the existing ``/snapshot``
request; tier 3 (detect-and-flag) reads the DOM the same call already returns. See
``.plans/candidate-view-polish/00-architecture.md`` section 3 and D1-D3 in ``gaps-and-decisions.md``.
One vendor table feeds all three tiers, so the CSS, the accept script and the detector agree.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from string import Template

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
)
GENERIC_HIDE = ('[class*="cookie-banner" i]', '[id*="cookie-consent" i]', '[aria-label*="cookie" i]')
HIDE_SELECTORS = (*(selector for vendor in CMP_VENDORS for selector in vendor.hide), *GENERIC_HIDE)
ACCEPT_SELECTORS = tuple(selector for vendor in CMP_VENDORS for selector in vendor.accept)
# Accept labels in the seven site languages: de, en, tr, ru, uk, pl and ro.
ACCEPT_LABELS = (
    "accept|agree|allow|consent|akzeptieren|zustimmen|erlauben|einverstanden"
    "|tümünü kabul et|kabul ediyorum"
    "|принять|принимаю|разрешить|прийня|приймаю|дозволи"
    "|akcept|zezwalam|przyjm"
    "|sunt de acord|permite|acceptați"
)
OVERLAY_TEXT = "cookie|consent|çerez|einwilligung|zustimmung"

# Tier 2, best effort: poll up to 2 s for a late banner, click its accept button (document or open
# shadow root), remove small fixed or sticky overlays that carry consent text, then settle 300 ms.
_ACCEPT_SCRIPT = Template("""
(async () => {
  const roots = () => {
    const found = [document];
    for (const el of document.querySelectorAll("*")) {
      if (el.shadowRoot) {
        found.push(el.shadowRoot);
      }
    }
    return found;
  };
  const clickAccept = (selectors, pattern) => {
    for (const root of roots()) {
      for (const selector of selectors) {
        const el = root.querySelector(selector);
        if (el) {
          el.click();
          return true;
        }
      }
      const candidates = Array.from(root.querySelectorAll("button, a"));
      const match = candidates.find((el) => pattern.test(el.textContent || ""));
      if (match) {
        match.click();
        return true;
      }
    }
    return false;
  };
  const removeConsentOverlays = (consent) => {
    for (const el of document.body.querySelectorAll("*")) {
      const position = getComputedStyle(el).position;
      const text = el.textContent || "";
      if ((position === "fixed" || position === "sticky") && text.length < 2000 && consent.test(text)) {
        el.remove();
      }
    }
  };
  try {
    const selectors = $selectors;
    const pattern = /$labels/i;
    const consent = /$consent/i;
    const deadline = Date.now() + 2000;
    let clicked = false;
    while (!clicked && Date.now() < deadline) {
      clicked = clickAccept(selectors, pattern);
      if (!clicked) {
        await new Promise((resolve) => setTimeout(resolve, 100));
      }
    }
    removeConsentOverlays(consent);
    await new Promise((resolve) => setTimeout(resolve, 300));
  } catch (e) {
    // Best effort only: a page-side failure here must never surface as a request error.
  }
})();
""")


def _hide_rule() -> str:
    selectors = ",\n".join(HIDE_SELECTORS)
    return f"{selectors} {{\n  display: none !important;\n}}\n"


def _accept_script() -> str:
    return _ACCEPT_SCRIPT.substitute(
        selectors=json.dumps(list(ACCEPT_SELECTORS)), labels=ACCEPT_LABELS, consent=OVERLAY_TEXT
    )


CONSENT_HIDE_CSS = _hide_rule()
CONSENT_ACCEPT_SCRIPT = _accept_script()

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
