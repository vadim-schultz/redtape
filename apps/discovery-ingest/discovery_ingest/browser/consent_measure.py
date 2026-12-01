"""Visible consent-widget measure for the canary's extra call. Imports no consent code, so the baseline run can reuse it.

The snippet writes ``data-consent-visible`` on the html element at once, with 0, and then every 100 ms with the
count of widgets that are visible at that moment. The capture therefore reads the state at capture time, to within
100 ms, and does not depend on a fixed wait. The selector list below must cover every hide selector of the vendor
table; a test checks that. The reader returns ``None`` when the count is missing or is not an integer.

On a page whose Content-Security-Policy blocks inline scripts, such as bzst.de, the snippet does not run. No count is
written, and the canary reads that page as "unmeasured", never as zero.
"""

from __future__ import annotations

import json
import re
from string import Template

from selectolax.lexbor import LexborHTMLParser

VENDOR_HIDE_SELECTORS: tuple[str, ...] = (
    "#onetrust-banner-sdk",
    "#onetrust-consent-sdk",
    "#CybotCookiebotDialog",
    "#qc-cmp2-container",
    "#didomi-host",
    ".osano-cm-window",
    "#usercentrics-root",
    '[id^="sp_message_container_"]',
    'iframe[id^="sp_message_iframe_"]',
    "bahf-cookie-disclaimer-dpl3",
    "#bahf-cookie-disclaimer-modal",
    "#cookiebanner",
    ".c-cookiebanner",
)
GENERIC_PATTERNS: tuple[str, ...] = (
    '[class*="cookie-banner" i]',
    '[id*="cookie-consent" i]',
    '[aria-label*="cookie" i]',
)
MEASURE_SELECTORS: tuple[str, ...] = (*VENDOR_HIDE_SELECTORS, *GENERIC_PATTERNS)
VISIBLE_ATTRIBUTE = "data-consent-visible"

_MEASURE = Template("""
(() => {
  const attribute = "$attribute";
  const vendorSelectors = $vendor;
  const measureSelectors = $measure;
  const write = (value) => document.documentElement.setAttribute(attribute, value);
  const matchesAny = (el, selectors) => selectors.some((selector) => el.matches(selector));
  const everyElement = (root, out) => {
    for (const el of root.querySelectorAll("*")) {
      out.push(el);
      if (el.shadowRoot) {
        everyElement(el.shadowRoot, out);
      }
    }
    return out;
  };
  const isVisible = (el, style) => {
    const rect = el.getBoundingClientRect();
    return (
      el.getClientRects().length > 0 &&
      style.display !== "none" &&
      style.visibility !== "hidden" &&
      style.opacity !== "0" &&
      rect.width > 0 &&
      rect.height > 0
    );
  };
  const isWidget = (el) => {
    if (!matchesAny(el, measureSelectors)) {
      return false;
    }
    const style = getComputedStyle(el);
    const role = el.getAttribute("role");
    const floating = style.position === "fixed" || style.position === "sticky";
    const dialog = role === "dialog" || role === "alertdialog";
    return isVisible(el, style) && (matchesAny(el, vendorSelectors) || floating || dialog);
  };
  const hasCountedAncestor = (el, counted) => {
    for (let node = el; node; node = node.parentNode || node.host) {
      if (counted.has(node)) {
        return true;
      }
    }
    return false;
  };
  const countWidgets = () => {
    const counted = new Set();
    for (const el of everyElement(document, [])) {
      if (isWidget(el) && !hasCountedAncestor(el, counted)) {
        counted.add(el);
      }
    }
    return counted.size;
  };
  const tick = () => {
    try {
      write(String(countWidgets()));
    } catch (e) {
      write("error");
    }
  };
  try {
    write("0");
  } catch (e) {
    // No document element to write to. The interval below tries again and fails the same way.
  }
  setInterval(tick, 100);
})();
""")

CONSENT_MEASURE_SCRIPT = _MEASURE.substitute(
    vendor=json.dumps(list(VENDOR_HIDE_SELECTORS)),
    measure=json.dumps(list(MEASURE_SELECTORS)),
    attribute=VISIBLE_ATTRIBUTE,
)


def read_visible_count(html: str) -> int | None:
    """Return the count the measure wrote on the html element, or ``None`` when it is missing or not an integer."""
    root = LexborHTMLParser(html).css_first("html")
    value = None if root is None else root.attributes.get(VISIBLE_ATTRIBUTE)
    if value is None or re.fullmatch(r"[0-9]+", value) is None:
        return None
    return int(value)
