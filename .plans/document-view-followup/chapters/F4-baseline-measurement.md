---
name: Chapter F4 - Baseline measurement, before the live steps
overview: "Records the before values for the step 7 report: category coverage, the share of documents at a rating of 0.5 or higher, translation coverage per locale, the document and candidate counts, the queue counts and the database size."
id: F4
depends_on: []
touches: []
execution: chief-of-staff
isProject: false
---

# F4 - Baseline measurement, before the live steps

**Depends on:** none · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

After F4, the run ledger holds one before row for each measure in the F9 report. Every value is read before any live step of this package changes data.

## Read first

- [00-architecture.md](../00-architecture.md): Decided, FD-3 (ratings are computed at read time) and FD-9 (live steps run from the loop branch head).
- [01-rollout.md](../01-rollout.md): the per-chapter gate for live chapters.
- [../../document-view/chapters/K0-category-measurement.md](../../document-view/chapters/K0-category-measurement.md): the definition of category coverage, which is 266 of 4,918 candidates with a coded mention at K0. Copy that definition into the ledger row, and do not write a new one.
- [../../document-view/chapters/P1-post-release-live.md](../../document-view/chapters/P1-post-release-live.md): step 7, which names the five measures.
- `.plans/document-view/run-ledger.md`, entries of 2026-12-15 and 2026-12-16. They hold the K2 result, the translation coverage per locale and the database size limit (`DB_SOFT_LIMIT_BYTES`, 475,000,000 bytes).

## Coordination scope

**Add:** none.

**Edit:** the run ledger only, `.plans/document-view-followup/run-ledger.md`.

**Do not edit:** any code, any other chapter, or any other file in `.plans/`.

## Work items

Each read is one command. The probe environment is sourced inside each command only, and no value is printed. Print counts only.

1. **Category coverage.** Count candidates in the K0 sense, with the K0 query. Record the covered count, the total, and the share. Record the K2 state next to it: 1,893 mentions set by the apply, and the post-apply dry run reporting 1,893 already set.
2. **Document ratings.** Page through `GET /api/v1/documents?limit=&offset=` with `curl`, not Python `urllib`, which the public host answers with 403. Count documents with `rating` at or above 0.5. Record the count, the total and the share. The rating is computed at read time (FD-3), so this count is the measure, and no recompute runs.
3. **Translation coverage.** For each of `en`, `pl`, `ro`, `ru`, `tr` and `uk`, count the translated card rows, and record the share of the 4,922 candidates. Use the same query as the 2026-12-15 entry in the document-view ledger.
4. **Document and candidate counts.** Record the document count (3,894 at the last read), the `document_member` count (3,906 at the last read), and the candidate count.
5. **Summary state.** Count documents with `summary_origin = 'none'` and documents with any other origin. Record `summary_origin` as it stands. At the last read, all 3,894 were `none`.
6. **Queue counts.** Run `resolve summary` and `translate summary`. Record the ready and pending counts for each queue, by subject kind where the output gives one.
7. **Database size.** Read the size of the database with `pg_database_size`, and record it beside `DB_SOFT_LIMIT_BYTES`.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Each measure has a before row | Every row in the F9 list holds a value and its date | A measure that cannot be read is recorded as unavailable, with the reason. The chapter does not invent a value. |
| No probe value in the ledger | The ledger holds counts only | A value that looks like a credential is removed before the commit. The chapter stops and reports it. |

## Review gate

- Every measure in F9's list has a before row in the run ledger, with its command and its date.
- The rating count uses the public API, not the database, and the ledger says so.
- No probe value appears in the ledger, a commit or a report.
- The chapter records zero neurons. Every read is a database or public-API read, not a model call.

## Out of scope

- Any write to production data.
- Recomputing ratings (FD-3).
- The K2 apply, which is already done.

## Verification

```bash
# Run from the repository root. One command per measure. The probe environment is sourced inside each command.
set -a; . ~/.config/redtape/probe.env; set +a; <read-only count command for the measure>
# The public API origin comes from the probe environment. The first run confirms it, and the value is not printed.
set -a; . ~/.config/redtape/probe.env; set +a; curl -sS -m 20 -o /dev/null -w '%{http_code}\n' "${DISCOVERY_API_URL%%/api/*}/api/v1/documents?limit=1&offset=0"
```

Expected: each measure has a count and a date in the ledger, and the run records zero neurons.

## Refactor report

No code. No refactor pass applies.

## Git workflow

- Record the results in `.plans/document-view-followup/run-ledger.md` only.
- The chief of staff commits the ledger change as `docs(plans): record document view follow-up baseline`, on the loop branch, when the owner asks for a push.
- Create no chapter branch and open no pull request.
