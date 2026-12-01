---
name: Chapter C4 - Cookie banner robustness
overview: "Makes banner handling on the screenshot path reliable across CMP vendors, late-loading banners, iframes and the seven site languages."
id: C4
depends_on: []
touches: ["apps/discovery-ingest/discovery_ingest/browser/", "apps/discovery-ingest/tests/fixtures/consent/", "apps/discovery-ingest/discovery_ingest/operations/probes.py"]
execution: chapter-implementer
isProject: false
---

# C4 - Cookie banner robustness

**Depends on:** none · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

After this chapter, the screenshot path hides or accepts the banners of the listed CMP vendors. It also handles banners that load late, overlay banners that carry consent text, and button labels in all seven site languages. The leftover-banner rate on the canary set falls as far as this chapter can take it. OPEN-3 sets no hard target: the chapter reports the count against the baseline of 5 of 15.

## Read first

- [00-architecture.md](../00-architecture.md): sections Invariants (INV-4) and Decided (DEC-3). If this chapter and the architecture disagree, the architecture wins.
- [01-rollout.md](../01-rollout.md): sections Per-chapter gate and Final gate.
- [gaps-and-decisions.md](../gaps-and-decisions.md): DEC-3 and OPEN-3.

## Coordination scope

**Add:**

- `apps/discovery-ingest/tests/fixtures/consent/`: HTML fixtures, one per banner case.
- `apps/discovery-ingest/tests/test_consent_detector.py`: the detector tests.
- `apps/discovery-ingest/tests/test_canary_consent_report.py`: the canary report tests.

**Edit:**

- `apps/discovery-ingest/discovery_ingest/browser/consent.py`: extend the CMP list, add the wait, add the overlay removal, and add the seven-language labels. Keep one table of vendor selectors. The CSS, the script and the detector read it.
- `apps/discovery-ingest/discovery_ingest/browser/payloads.py`: pass the new script and CSS through the existing `snapshot_body` fields. Do not change the request shape.
- `apps/discovery-ingest/tests/test_browser_payloads.py`: update the assertions for the new fields.
- `apps/discovery-ingest/discovery_ingest/browser/client.py`: change only the leftover-banner log line, if the log needs a field.
- `apps/discovery-ingest/discovery_ingest/operations/probes.py`: the canary report gets one leftover count for each URL. The live gate reads this count. Today the canary compares only the content and the fused render, so it cannot measure leftover banners.

**Do not edit:**

- `apps/discovery-ingest/discovery_ingest/extract/clean_dom.py`: the text path (DEC-3).
- `apps/discovery-ingest/discovery_ingest/browser/canary_run.py`: the canary is the live check. It is not changed.

## Work items

1. **Red, fixtures.** Add fixtures under `tests/fixtures/consent/`: `onetrust.html`, `cookiebot.html`, `usercentrics_shadow.html`, `sourcepoint_iframe.html`, `polish_banner.html`, `turkish_banner.html`, `late_banner.html` (a banner inserted 800 ms after load) and `content_page.html` (no banner, with a footer link named "Cookie-Richtlinie").
2. **Red, detector.** Add `test_detector_flags_each_banner_fixture` (happy, one case per banner fixture) and `test_detector_passes_content_page_without_banner` (negative: the content page is not flagged). Run both. Confirm that the happy path fails for the new fixtures, and that the negative path passes today. Record which cases fail today.
3. **Red, payload.** Add `test_payload_hides_each_listed_cmp` (happy: the CSS contains every selector in the vendor table) and `test_payload_accept_script_covers_seven_languages` (happy: the label pattern matches an accept label in each of the seven languages). Add `test_payload_accept_script_leaves_other_buttons_alone` (negative: the pattern does not match "Weiter", "Next" or "Devam").
4. **Red, canary report.** Add `test_canary_report_counts_leftover_consent_widgets` (happy: a canary run over a banner fixture reports one leftover for that URL) and `test_canary_report_counts_zero_for_clean_pages` (negative: a clean page reports zero). Run both. Confirm that both fail.
5. **Green.** Add the new vendor selectors, the 2-second wait for late banners, the removal of fixed-position overlays that carry consent text, and the seven-language labels. Run the three groups until they pass.
6. **Refactor.** Move the vendor selectors into one table that the CSS, the script and the detector share. Remove the duplicated selector lists. Walk the audit checklist for `consent.py`.

**Canary set and baseline (1 December 2026).**

The owner sent seven candidate pages. Their 15 distinct source pages form the canary set, mostly from arbeitsagentur.de:

- `https://www.arbeitsagentur.de/menschen-mit-behinderungen/berufliche-rehabilitation`
- `https://www.arbeitsagentur.de/link/ozg3-003`, `ozg3-013`, `ozg3-016`, `ozg3-033`, `ozg3-037`, `ozg3-040`, `ozg3-042`, `ozg3-075`
- `https://www.pharmnet-bund.de/PharmNet/DE/Unternehmen/Chargenfreigabe/_node.html`
- `https://portal.svlfg.de/svlfg-apps/antrag/lak/beitragszuschuss`
- `https://www.bzst.de/DE/Unternehmen/Umsatzsteuer/One-Stop-Shop_EU/ElektronischeAbgabe/elektronischeabgabe_oss.html` (and two variants: the same page with `#js-toc-entry1`, and the `One-Stop-Shop_NichtEU` datenuebermittlung page)
- `https://verwaltung.bund.de/leistungsbeantragung/DE/leistung/99099002067001/herausgeber/LeiKa-102758197/region/000000000000`

Baseline on the production screenshot path, using the existing detector, is 5 of 15 with a leftover banner: svlfg.de, pharmnet-bund.de and the three bzst.de pages. The detector is heuristic. Check a few screenshots by eye before the live gate relies on it.

**Finding, 1 December 2026: the baseline undercounts arbeitsagentur.de.** Its banner is the Bundesagentur web component `bahf-cookie-disclaimer-dpl3`. The dialog `#bahf-cookie-disclaimer-modal` sits in the component's open shadow root, and its accept button reads "Alle Cookies akzeptieren". The presence detector did not flag it, and the old accept script never searched shadow roots. The shadow root appears 2.7 to 3.9 s after navigation, so the accept poll must run for at least 6 s. The owner reports that most failing pages are on arbeitsagentur.de, which fits the nine arbeitsagentur pages in the canary set. The baseline therefore needs a re-measure with the visible-widget count.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Detector | `test_detector_flags_each_banner_fixture` | `test_detector_passes_content_page_without_banner` |
| Payload CSS | `test_payload_hides_each_listed_cmp` | (not applicable: the CSS hides only the listed selectors) |
| Payload script | `test_payload_accept_script_covers_seven_languages` | `test_payload_accept_script_leaves_other_buttons_alone` |
| Canary report | `test_canary_report_counts_leftover_consent_widgets` | `test_canary_report_counts_zero_for_clean_pages` |
| Live canary | The leftover count on the owner-approved URL set is lower than the baseline of 5 of 15, and the count is recorded for each URL | A count at or above the baseline stops the chapter at the live gate |

The in-browser behavior of the script and the overlay removal cannot run under pytest. The live canary run covers it, on a fixed URL list the owner approves.

## Review gate

- Every red group was committed before the green change, and each failed for the stated reason.
- The vendor table is the only source of selectors for hiding and accepting. `rg -n "onetrust-consent-sdk" apps/discovery-ingest/discovery_ingest` finds two matches: the table in `browser/consent.py` and a standalone copy in `browser/consent_measure.py`. A test keeps the copy equal to the table, and the standalone copy keeps the measure free of imports from the new code, so the same measure can run on the baseline payload.
- The live canary run has a recorded leftover-banner rate, with the run ID and the URL list.
- The local gate passes on the chapter branch.

## Out of scope

- The text path and `clean_dom`: DEC-3 keeps them out.
- Rejection-first banner handling: OPEN-3 decides whether to use it. The default is the recommended set.
- A vendor catalogue that the crawler downloads at run time. It is a future chapter, if the owner asks for it.

## Verification

```bash
# Each command runs from the app folder that it names.
(cd apps/discovery-ingest && .venv/bin/python -m pytest -q tests/test_consent_detector.py tests/test_browser_payloads.py tests/test_canary_consent_report.py)
(cd apps/discovery-ingest && .venv/bin/python -m discovery_ingest browser probe --canary <N> --url <URL-1> ... --url <URL-N>)
```

Expected: pytest exits 0. The probe prints one leftover count for each URL. The total goes in the run ledger, with the owner's URL list. `<N>` is the number of URLs in the list.

## Refactor report

Done on the chapter branch, 1 December 2026. The containing entities were `consent.py` (a vendor table with comments), `consent_scripts.py` (the accept script), `consent_measure.py` (the visible-count snippet, a standalone copy of the selector list) and `probes.py` with `canary_recorder.py` and `canary_measure.py`. Each was split by concern. Each function is short and has no decision branches of three or more arms. The duplicated selector list in `consent_measure.py` is kept equal to the vendor table by a test. The accepted duplications and the reasons are recorded in the chapter's review gate.

## Git workflow

- Check out the loop branch with `git checkout feat/plans-discovery-stabilisation`.
- Create the chapter branch with `git checkout -b fix/discovery-consent-banners`.
- Commit the red fixtures and tests first, then the green change.
- Run the local gate on the chapter branch.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- The chief of staff merges the chapter branch into the loop branch with `git merge --no-ff`.
