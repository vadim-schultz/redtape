---
name: Chapter C8 - Coverage verification and final ledger
overview: "The chief of staff measures each acceptance row of the plan against live data and records the final state for the user."
id: C8
depends_on: [C4, C5, C6, C7]
touches: []
execution: chief-of-staff
isProject: false
---

# C8 - Coverage verification and final ledger

**Depends on:** C4, C5, C6, C7 · **Architecture:** 00-architecture.md · **Rollout:** 01-rollout.md

## Goal

Every acceptance row in `.plans/queue-drain-2026-12/plan.md` is measured against live data. Each row is either met, or open with a recorded failure as its reason, and the final state goes into the ledger. The aim is 100% of candidate pages translated (D4). No decision is open. D6 and D12 are the only decisions that may be cited, and only beside the failure they cover.

## Read first

- `.plans/queue-drain-2026-12/gaps-and-decisions.md`: authoritative. Where plan.md or this chapter disagrees with it, it wins.
- `.plans/queue-drain-2026-12/plan.md`: "What available means" and "Baseline". Its decisions are the same as those in gaps-and-decisions.md.
- `00-architecture.md`: the sections on the machine API and the run ledger. If this chapter and the architecture disagree, the architecture wins.
- `01-rollout.md`: the sections on the R1 merge and the drain order, and the Worktrees table, which names the loop branch `feat/queue-drain-2026-12` and its worktree.

## Coordination scope

**Add:**

- None

**Edit:**

- `.plans/queue-drain-2026-12/run-ledger.md` only

**Do not edit:**

- Repository code: owned by C1 to C7, each on its own chapter branch.
- `.plans/queue-drain-2026-12/plan.md` and `gaps-and-decisions.md`: read only. This chapter records no decision in them.
- Other files in `.plans/queue-drain-2026-12/chapters/`: each owned by its own chapter (C0 to C7).

## Work items

1. **Read the machine API summaries and budgets.** Read them as C0 does.
   - **Red:** Before any read, the check "every acceptance row has a reading with its UTC read time" fails.
   - **Green:** Read each source below. Source `~/.config/redtape/probe.env` inside each command that calls the API or runs a probe, and print no value from it. Keep each figure with its source and its UTC read time.
     - `fetch_url`, `render_page`, `capture_screenshot` and `llm_extract`: the summary for each kind.
     - `/translations/summary`: card and snapshot pending for each of en, tr, ru, uk, pl and ro.
     - `/snapshots/summary`.
     - `/embeddings/summary`.
     - `/budgets`: neurons, browser seconds and Azure characters. Azure has no acceptance row, so record it only.
     - `/artifacts/missing-screenshot`: the item count.
   - **Refactor:** none expected.

2. **Run the read-only database aggregates.**
   - **Red:** The first check reads `transaction_read_only`. It must fail on a session that is not yet set to read-only.
   - **Green:** Inside one command, source `~/.config/redtape/probe.env`. Use `/mnt/projects/redtape/apps/api/.venv/bin/python` with psycopg. Set the session to read-only. Run these named aggregates, and print one count for each name:
     1. `snapshot_rows_distinct`: distinct catalogue rows with an `html_snapshot`. Count rows, not artifacts. Baseline: 1,248 rows over 1,251 artifacts.
     2. `llm_completed_llama_key`: rows with a completed `llm_extract` under the key prefix `llm:9b658cbd`.
     3. `rows_without_completed_llm_any_key`: snapshot rows with no completed `llm_extract` under any key.
     4. `failed_rows_by_kind_class`: failed rows, grouped by kind and `failure_class`. An empty class is its own group.
     5. `failed_llm_by_last_error`: failed `llm_extract` rows under the llama key `llm:9b658cbd`, grouped by `last_error` text. Print each text as a label with its count.
   - Do not write. No `INSERT`, `UPDATE`, `DELETE` or DDL.
   - Do not print the connection string, the password, any variable value or any row ID.
   - **Refactor:** none expected.

3. **Compare each count with its acceptance row.**
   - **Red:** Each acceptance row needs one status. A row with no status fails this step.
   - **Green:** For each of the six rows in plan.md "What available means", set one status:
     - **met:** the reading matches the row.
     - **open:** the reading does not match, and a recorded failure gives the reason. D6 and D12 may be cited beside that failure. No decision is a reason on its own.
     - **failed:** the reading does not match, and no recorded failure explains it.

     Row rules:
     - **Snapshots:** Each failed render and fetch row in `failed_rows_by_kind_class` needs a permanent reason (robots, 401, 403, 404 or redirect loop), or is one of the "execution context destroyed" renders that D6 keeps failed. Rows in the empty-class group (390 at baseline) have no permanent reason. The 34 "execution context destroyed" renders among them are the D6 rows; the rest count as failed. The "execution context destroyed" count (34 at baseline) comes from the `render_page` summary. If the summary cannot separate it, the row is open with that failure as its reason.
     - **Screenshots:** `capture_screenshot` pending is 0, and `/artifacts/missing-screenshot` returns no items.
     - **Categorisation:** Every snapshot row has a completed `llm_extract` under any key, except rows with a permanent failure whose reason is recorded. The 153 rows queued under D5 are in this set, and so are the 552 rows that U3 re-ran. Each of them needs a completed llama-key extraction, or a permanent failure with its reason recorded. Rows completed under the Qwen key keep those results and count as met. Do not use `llm_completed_llama_key` as the acceptance check. `rows_without_completed_llm_any_key` must equal the number of llama-key permanent-failure rows that have no completed `llm_extract` under any key (the permanent groups in `failed_llm_by_last_error`). A difference that this count does not explain is failed.
     - **Translations:** Card pending is 0 for each of en, tr, ru, uk, pl and ro, or each remaining card failure is recorded with its reason. Snapshot pending is 0 for each of the six locales (baseline: en, ru, pl and ro 358 each, tr 301, uk 299), or each remaining snapshot failure is recorded with its reason. A snapshot row still pending after a run closed as stale (D12) is open, and that closed run's ledger entry is its recorded failure.
     - **Embeddings:** `/embeddings/summary` pending is 0.
     - **Spend:** `/budgets` shows neurons and browser seconds for the day. Take the Cloudflare billing total from the Cloudflare dashboard, or from the user. Each run in the ledger has its neurons and browser seconds. Billing at or below $30 is within the stop. Billing above $30 (the D9 spend stop) is failed, and the package stops and reports it to the user.
     - **R1:** R1 is recorded as merged into `main` in `run-ledger.md` (D8), with no release tag (D10) and Render deploying the API from `main` (D11). Without the merge record, the suite is not complete, whatever the rows say.
   - **Refactor:** none expected.

4. **Write the final state into run-ledger.md.**
   - **Red:** Before the write, the shape check fails. It counts the rows under the heading `## C8 final state`, and it checks that each row has a status, counts, a UTC time and a commit. The section has no rows yet, so the check fails.
   - **Green:** Under the `## C8 final state` heading in run-ledger.md, add a table with one row per acceptance item. Columns: Item, Status, Counts, Reason or failure, Read at (UTC), Loop-branch commit. Get the commit with `git rev-parse HEAD` on the loop branch `feat/queue-drain-2026-12` in its worktree, as the Worktrees table of `01-rollout.md` places it, at the time of the reads. Leave the earlier rows unchanged. Under the table, add a bullet list of the release state: R1 merged into `main` (D8), no release tag (D10), and Render deploys the API from `main` (D11). These are bullets, not table rows, so the table holds six rows. Edit this file only.
   - **Refactor:** none expected.

5. **Report the final state to the user in chat.**
   - **Red:** The reporting check fails when an open row has no recorded failure, or when the report omits an open row.
   - **Green:** List all six rows with their status. For each open row, give its recorded failure, with D6 or D12 where it applies. State whether R1 is recorded as merged, with no release tag and Render deploying from `main` (D8, D10, D11). State whether the suite is complete.
   - **Refactor:** none expected.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Row status | Each acceptance row is met, or open with a recorded failure | A row with no recorded failure is failed |
| Snapshots row | Each failed render and fetch row has a permanent reason, or is one of the D6 "execution context destroyed" renders | A failed row with neither is failed |
| Screenshots row | `capture_screenshot` pending is 0, and the missing-screenshot list is empty | A pending count above 0, or any missing-screenshot item, is open with a recorded failure, or failed |
| Categorisation row | Rows without a completed `llm_extract` under any key equal the llama-key permanent-failure rows with no completed key; the 153 D5 rows are in the checked set | A difference that no permanent failure explains is failed |
| Translations row | Card pending is 0 for all six locales (en, tr, ru, uk, pl, ro), or each failure is recorded; snapshot pending is 0 for all six, or each failure is recorded | A pending count above 0 with no recorded failure is failed |
| Embeddings row | Embedding pending is 0 | A pending count above 0 is open with a recorded failure, or failed |
| Spend row | Billing is at or below $30, and each run has its neurons and browser seconds in the ledger | A run with no ledger figures is failed; billing above $30 is failed |
| Final ledger | One final row per acceptance item, each with counts, a UTC time and a commit; release state recorded as bullets | A row missing its count, time or commit is failed |
| Chat report | Every open row is listed with its recorded failure | An open row missing from the report is failed |

## Review gate

This chapter has no chapter branch, so it has no merge. The chief of staff checks these items before the suite is called complete:

1. Every acceptance row is met, or open with a recorded failure. An open row without a recorded failure is failed, and it blocks completion. A failed row blocks completion.
2. R1 is recorded as merged into `main` in `run-ledger.md`, with no release tag and Render deploying from `main` (D8, D10, D11).
3. `run-ledger.md` has one final row per acceptance item.
4. This chapter changed no file except `run-ledger.md`.

## Out of scope

- Any drain or dispatch: the drain chapters own them, as the Sequence table in plan.md shows.
- Any database write, and any API write such as a requeue: the drain chapters own them.
- Render: `TRANSLATION_TAIL_LOCALES` is already set to `en tr ru uk pl ro` on the Render service `redtape-api` (D7). This chapter checks nothing on Render.
- The R1 release (D8, D10, D11): the user has merged it with no tag, and Render deploys from `main`. This chapter records that state and does not redo it.
- Setting or changing decisions: the user decides. gaps-and-decisions.md holds D1 to D12 with no open question. This chapter records them and changes none.
- Concept and entity resolution: outside this plan, as plan.md states.

## Verification

```bash
# Run from the repository root.
git diff --name-only
git status --short
sed -n '/^## C8 final state/,$p' .plans/queue-drain-2026-12/run-ledger.md | grep -c '^| '
```

Expected: `git diff --name-only` prints nothing, or only `.plans/queue-drain-2026-12/run-ledger.md` once the plan folder is tracked. `git status --short` shows that change, if any, plus only the untracked paths from session start: `.claude/`, `.vscode/` and `.plans/queue-drain-2026-12/`. The `grep -c` count is 8: the header row, the separator row and six acceptance rows. The chat report lists every open row, and the chief of staff checks this by reading its own report.

## Refactor report

_no refactor needed: no repository code changes in this chapter_

## Git workflow

- Do not create a chapter branch. Work from the loop branch `feat/queue-drain-2026-12`, which the Worktrees table of `01-rollout.md` places at `/mnt/projects/redtape-queue-drain`. The main checkout at `/mnt/projects/redtape` stays on `main`, so do not check the loop branch out there. Pull the loop branch only when it tracks an upstream.
- Commit nothing in this chapter. The chief of staff commits `run-ledger.md`, if it chooses to.
- Run the local gate only when the chief of staff asks for it: `./ci.sh` from the repository root. It starts Docker Compose, so Docker must be running. No gate runs by default, because this chapter changes no code.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- There is no chapter merge. The chief of staff records the loop-branch commit in the ledger.
