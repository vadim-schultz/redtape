"""Tier-2 page script: the accept click, with its label patterns and overlay terms. Built from the vendor table in consent.py."""

from __future__ import annotations

import json
from string import Template

from discovery_ingest.browser.consent import ACCEPT_SELECTORS

# Accept labels in the seven site languages: de, en, tr, ru, uk, pl and ro.
ACCEPT_LABELS = (
    "accept|agree|allow|consent|akzeptieren|zustimmen|erlauben|einverstanden"
    "|tümünü kabul et|kabul ediyorum"
    "|принять|принимаю|разрешить|прийня|приймаю|дозволи"
    "|akcept|zezwalam|przyjm"
    "|sunt de acord|permite|acceptați"
)
OVERLAY_TEXT = "cookie|consent|çerez|einwilligung|zustimmung"
# The Bundesagentur shadow root appears up to 3.9 s after navigation, so the poll runs for 6 s.
ACCEPT_DEADLINE_MS = 6000

# Tier 2, best effort: poll up to ACCEPT_DEADLINE_MS for a late banner, click its accept button (document or open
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
    const deadline = Date.now() + $deadline;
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


def _accept_script() -> str:
    return _ACCEPT_SCRIPT.substitute(
        selectors=json.dumps(list(ACCEPT_SELECTORS)),
        labels=ACCEPT_LABELS,
        consent=OVERLAY_TEXT,
        deadline=ACCEPT_DEADLINE_MS,
    )


CONSENT_ACCEPT_SCRIPT = _accept_script()
