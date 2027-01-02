---
name: Chapter L2b - Bremen has no required entries
overview: "Find out why the 1026 Bremen service descriptions hold no required entries, and record the cause and the decision before L3 starts."
id: L2b
depends_on: [L2]
touches: []
execution: chief-of-staff
isProject: false
---

# L2b - Bremen has no required entries

**Depends on:** L2 · **Blocks:** L3 · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

Explain why the Bremen scope (`04`) holds zero required entries while every other state holds some. Record the cause
and one decision in the run ledger: either the source has no requirement text for Bremen, or a code or data fix is
needed. If a fix is needed, name the follow-up chapter. L3 does not start until this chapter is recorded.

## Facts on 2027-01-02 (read-only, production)

| Scope | Services | Services with entries | Entries | Stage of the services |
| --- | ---: | ---: | ---: | --- |
| `04` Bremen | 1026 | 0 | 0 | `T1` for all |
| `05` North Rhine-Westphalia | 1078 | 648 | 4884 | `T1` 953, `T0` 125 |

- Bremen's external ids start with `S100003.LB.`. Other states start with `L100002.LB.`. The prefix difference is
  observed, and its meaning is not known.
- Every Bremen row has a raw payload key. The crawl posted 1026 rows for Bremen (`rows_posted=1026`), so no row was
  dropped at the crawl.
- Entries come from `harvest_pvog_payload` in `apps/discovery-ingest/discovery_ingest/harvest/pvog.py`. It reads
  module `08` (requirements) and module `14` (forms) of `raw.details`, through the selectors in
  `harvest/modules.py`.

## Hypotheses

| # | Hypothesis | How to tell |
| --- | --- | --- |
| H1 | Bremen's records hold the requirement text in a module or shape the selector does not read. | The fetched Bremen payloads contain module `08` text, and `harvest_pvog_payload` returns no entry for them. |
| H2 | The `S` records are a different PVOG record type with no requirement text. | The Bremen payloads have no module `08` or `14` with text. The PVOG record type or its description says so. |
| H3 | The Bremen rows were written without the entries field. | The crawl log for scope `04` shows the entries sent, or the batch code drops them. |
| H4 | A mapping error in the batch item for `04`. | The same payload, run through the same code path, gives entries under another scope. |

## Work items

1. **Read-only, already done.** Confirm the table above on the day of the run. Record the date.
2. **Public PVOG detail.** Fetch three Bremen records and three North Rhine-Westphalia records from the public PVOG
   API with the ingest's own client and a generic user agent. Use no discovery key. Store the payloads in
   `~/redtape-probes/regional-coverage/L2b/`. Stop when more than 5 in each 100 requests fail.
3. **Run the selector.** Run `harvest_pvog_payload` on the six payloads. Record the module codes present and the
   entries returned.
4. **Object store is out of scope without approval.** The raw payloads in production storage need the object-store
   credentials. Those are not approved for this chapter. Ask the owner first.
5. **Decide.** Test each hypothesis against the evidence, and record exactly one decision:
   - **Data fact (H2).** Record that Bremen has no requirement text. L3 then treats Bremen as an honest zero, and the
     owner decides whether that is acceptable.
   - **Code fix (H1, H4).** Open a follow-up chapter that starts with red tests: a happy path that yields the Bremen
     entries from a fixture payload, and a negative path that yields none from a payload with empty modules. The
     chapter then runs the refactor pass.
   - **Crawl fix (H3).** Open a follow-up chapter that re-runs scope `04` after the fix. Rows are upserted, so a re-run
     is safe.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Cause | One of H1 to H4 is confirmed by the evidence in step 3 | No hypothesis fits: stop and report what was ruled out |
| Sample | Six payloads stored, each with a module list | A fetch failure above 5 in 100: stop, nothing is decided |
| Decision | One decision recorded in the run ledger with the evidence | Two decisions: reject the record and repeat step 5 |

## Review gate

- The decision names the evidence file for each hypothesis tested.
- No production write happens in this chapter.
- No discovery key is read or printed.

## Out of scope

- Reading raw payloads from production object storage (step 4).
- Any write to production rows or to the queue.
- Changing the Bremen crawl. A follow-up chapter owns that.

## Verification

```bash
# Read-only, from the repository root, with the probe environment for the database only.
# Expect zero Bremen entries until a decision changes that.
```

## Refactor report

_no refactor needed: this chapter changes no code._

## Git workflow

- Record the result in the run ledger only. Create no chapter branch.
- Do not push a code change from this chapter.
