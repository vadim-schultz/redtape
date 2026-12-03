---
name: Chapter C3 - Translation quality gate per locale
overview: "The chief of staff measures the Workers AI translation model on each pending locale and records a pass or fail against the 90% gate, before any tail routing is set."
id: C3
depends_on: [C0]
touches: []
execution: chief-of-staff
isProject: false
---

# C3 - Translation quality gate per locale

**Depends on:** C0 · **Architecture:** 00-architecture.md · **Rollout:** 01-rollout.md

## Goal

The model `@cf/mistralai/mistral-small-3.1-24b-instruct` is recorded in `run-ledger.md` under `## C3 gate results` as passing the 90% gate for each tail locale: en, tr, ru, uk, pl and ro. The Render variable `TRANSLATION_TAIL_LOCALES` is already set to `en tr ru uk pl ro` by the user (D7). This chapter checks nothing on Render. It records that the user confirmed the value.

## Read first

- `gaps-and-decisions.md` (`.plans/queue-drain-2026-12/gaps-and-decisions.md`): authoritative. Read it first. Where this chapter or plan.md disagrees with it, the gaps file wins.
- `00-architecture.md`: the sections on translation engines and tail routing. If this chapter and the architecture disagree, the architecture wins.
- `01-rollout.md`: the sections on the translation drains and the tail.
- `plan.md` (`.plans/queue-drain-2026-12/plan.md`): Findings 1 and 4, and Decisions D2, D3, D7 and D9. Finding 3 is resolved by D7.
- `docs/operations/translation-engines.md`: the section "Tail routing to Workers AI". A locale needs a `translate probe --engine llm` valid share of 90% or more, recorded in the run ledger before the locale is set.

## Coordination scope

Operations chapters write no repository code. This chapter writes only the probe files and the run ledger named below.

**Add:**

- Probe writes: `/mnt/projects/redtape/.plans/queue-drain-2026-12/probes/`. It holds one sheet (`.csv`) and one report (`.json`) for each probe, one pair per locale: `probe-tr.csv` and `probe-tr.json`, through `probe-ro.csv` and `probe-ro.json`. A `probe-en.json` is written only if a saved report of the earlier English run exists (step 2). No other model's files are written.

**Edit:**

- Ledger writes: `/mnt/projects/redtape/.plans/queue-drain-2026-12/run-ledger.md`. This chapter adds the probe rows under `## C3 gate results`, and the decision entry. It does not rewrite entries that C0 wrote.

**Do not edit:**

- Any file under `apps/` or `.github/`. C1 and C2 own the paths they change. This chapter changes no repository code.
- `docs/operations/translation-engines.md`. Read only.

## Work items

Run from `/mnt/projects/redtape` unless a step says otherwise. Each step gives its red check, its green change and its refactor note. This chapter changes no repository code, so each refactor note says so.

1. **Check the spend and create the probes folder.**
   - Red: `/mnt/projects/redtape/.plans/queue-drain-2026-12/probes/` does not exist. No gate check can pass.
   - Green: Read the Cloudflare spend for this suite, and record it in `run-ledger.md`. If the spend is more than $30, stop and report to the user (D9). Otherwise run `mkdir -p /mnt/projects/redtape/.plans/queue-drain-2026-12/probes`.
   - Refactor: none. No repository code changes.

2. **Confirm English from the baseline.**
   - Red: `en` has a baseline row under `## C3 gate results` (50 sampled, 45 valid, 0.90, recorded before this package), and no `probe-en.json`. The baseline is exactly at the threshold, and it passes because the gate is 0.90 or more.
   - Green: Keep the baseline row unchanged. Do not run `en` again (D3). If a saved report of that earlier run exists, copy it to `/mnt/projects/redtape/.plans/queue-drain-2026-12/probes/probe-en.json` and name its source in the decision entry (step 7). If none exists, leave `probe-en.json` absent. Do not rebuild a report from the ledger values.
   - Refactor: none. No repository code changes.

3. **Probe tr, uk, ru, pl and ro with mistral.**
   - Red: `probe-tr.json`, `probe-uk.json`, `probe-ru.json`, `probe-pl.json` and `probe-ro.json` are missing from `probes/`.
   - Green: Run one probe at a time, in the order `tr`, `uk`, `ru`, `pl`, `ro`. The chief of staff runs each probe in the session and reads its JSON report before it records the row (step 4) and starts the next probe. Stop at the first locale whose row is fail (step 5). The command below is for `ru`. For `tr`, `uk`, `pl` and `ro`, change `ru` to that locale code in the `--locale` value and in both file names. Run it from `/mnt/projects/redtape/apps/discovery-ingest`:

     ```bash
     (set -a; . ~/.config/redtape/probe.env; set +a; .venv/bin/python -I -m discovery_ingest translate probe --engine llm --locale ru --model '@cf/mistralai/mistral-small-3.1-24b-instruct' --sheet /mnt/projects/redtape/.plans/queue-drain-2026-12/probes/probe-ru.csv > /mnt/projects/redtape/.plans/queue-drain-2026-12/probes/probe-ru.json)
     ```

   - Each probe takes about two minutes, and the workstation is shared.
   - Never print a value from `probe.env`. Do not add `env` or `set -x` to the command.
   - Refactor: none. No repository code changes.

4. **Record the mistral rows.**
   - Red: `run-ledger.md` has no row for `@cf/mistralai/mistral-small-3.1-24b-instruct` on the locale just probed under `## C3 gate results`.
   - Green: Add one row per probe, and only under `## C3 gate results`, not under any other heading. The columns, in this order, are: Model, Locale, Sample size, validated_ok, pass_rate, usage_total, stopped, and Result. Take each value from the probe's JSON report. Model is the full model ID. `usage_total` is in neurons, as in the baseline row. Result is pass when `pass_rate` is 0.90 or more and the probe did not stop with an error (`stopped` is `none`). Otherwise Result is fail. Do not add a row for `en`, because its baseline row already exists.
   - Refactor: none. No repository code changes.

5. **Stop on a failed locale, only if a row in step 4 has Result fail.**
   - Red: a fail row exists under `## C3 gate results`.
   - Green: If every row passed, skip to step 6. If a row failed, stop the chapter. Do not run the remaining probes, do not retry the failed locale, and do not try another model (D2). Record the stop under `## C3 gate results`, naming the failed locale and its row, and that no tail is set. Report the failure to the user, and wait for the user's decision.
   - Refactor: none. No repository code changes.

6. **Ask the user to spot-check the passing sheets.**
   - Red: no spot-check answer is recorded for the passing sheets.
   - Green: In the chat, post the model, the passing locales, and the absolute path of the sheet for each passing locale, for example `/mnt/projects/redtape/.plans/queue-drain-2026-12/probes/probe-ru.csv`. If `en` has no sheet in `probes/`, it is not listed. Ask the user to read about 10 rows of each sheet, and to answer yes or no for each sheet. Then wait for the answer. Do not check or set `TRANSLATION_TAIL_LOCALES` on Render.
   - Refactor: none. No repository code changes.

7. **Record the decision after the answer.**
   - Red: `run-ledger.md` has no decision entry for this chapter.
   - Green: Add one decision entry with these fields: the model; the locales that pass the gate; the tail locales that D3 proposes (`en tr ru uk pl ro`); the tail locales this chapter adopts (the passing locales, minus any the user rejects); the source of `probe-en.json`, if step 2 copied one; the user's answer for each sheet, with the date; and the user's confirmation that `TRANSLATION_TAIL_LOCALES` on Render already reads `en tr ru uk pl ro` (D7). If the user rejects any sheet, stop and report it to the user, and do not change the Render value. This chapter checks nothing on Render and sets nothing there.
   - Refactor: none. No repository code changes.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Gate check per locale | `pass_rate` of 0.90 or more, with no stop error, for any tail locale. Example: 45 of 50 valid, as in the `en` baseline. The row is marked pass, and the locale stays in the tail list. | `pass_rate` below 0.90, or a probe that stopped with an error. Example: 44 of 50 valid (0.88), or `AI model does not have config`. The row is marked fail, the chapter stops at step 5 and reports to the user, and the probe is not retried. |
| Ledger completeness | Each probe JSON in `/mnt/projects/redtape/.plans/queue-drain-2026-12/probes/` has one ledger row for its (model, locale) pair, with the same values. The `en` baseline row is the one exception: it has no probe JSON unless step 2 copied one. | A probe JSON with no ledger row, or a ledger row with no probe JSON, other than the `en` baseline, fails the review gate. |

## Review gate

A reviewer checks these before the chapter passes:

- Each `probe-*.json` file in `/mnt/projects/redtape/.plans/queue-drain-2026-12/probes/` (for tr, uk, ru, pl and ro, and for en if step 2 copied one) has `pass_rate` and `validated_ok`, and one matching row in `run-ledger.md`.
- The gate table in `run-ledger.md` matches the probe JSON files, value for value. The `en` baseline row matches its recorded values (45 of 50, 0.90).
- Every locale in the tail list (en, tr, ru, uk, pl and ro) has `pass_rate` of 0.90 or more, and no stop error.
- The only model in the gate table is `@cf/mistralai/mistral-small-3.1-24b-instruct` (D2).
- No probe output and no file in `/mnt/projects/redtape/.plans/queue-drain-2026-12/probes/` or `run-ledger.md` shows a value from `probe.env`.
- The user's spot-check answer for each passing sheet is recorded before the decision entry in step 7 is written.
- No repository file outside `.plans/queue-drain-2026-12/` changed.

## Out of scope

- Checking or setting `TRANSLATION_TAIL_LOCALES` on Render. The user already set it to `en tr ru uk pl ro` (D7). This chapter records the user's confirmation of that value, and checks nothing on Render.
- Setting `TRANSLATION_LLM_MODEL` on GitHub. C5 sets it after the release (R1).
- Running any drain (`translate drain`). C5 runs the drains.
- Changing `TRANSLATION_TAIL_PRIORITY_MIN`. It is 0 on Render (D3, amended 2026-12-03).
- Snapshot pages, including the tr and uk snapshot pages. Under D4, C5 and C8 translate what is still pending.
- Any model other than `@cf/mistralai/mistral-small-3.1-24b-instruct`. Only that model is measured (D2), and no other model is tried after a failure.
- Re-running `en`. Its baseline is already recorded (D3).
- Editing repository code, including anything under `apps/` and `.github/`. C1 and C2 own those changes.

## Verification

```bash
# Run from the repository root.
git status --short --untracked-files=all -- .plans/queue-drain-2026-12 apps .github
for f in /mnt/projects/redtape/.plans/queue-drain-2026-12/probes/probe-*.json; do
  python3 -I -c 'import json, sys; d = json.load(open(sys.argv[1])); print(sys.argv[1], d["pass_rate"], d["validated_ok"])' "$f"
done
grep -n '^|' .plans/queue-drain-2026-12/run-ledger.md
```

Expected: `git status` shows no change under `apps/` or `.github/`. Under `.plans/queue-drain-2026-12/`, the only changes from this chapter are in `/mnt/projects/redtape/.plans/queue-drain-2026-12/probes/` and `run-ledger.md`. The loop prints one line per probe JSON, with its `pass_rate` and `validated_ok`. The `en` baseline has no probe JSON unless step 2 copied one, so it prints no line. The `grep` shows one table row per (model, locale) pair, including the `en` baseline, and each row's `pass_rate` matches its JSON file.

## Refactor report

_no refactor needed: no repository code changes in this chapter_

## Git workflow

- No chapter branch. Work on the loop branch that the chief of staff names. If `/mnt/projects/redtape` is busy with another agent's checkout, use a worktree of the loop branch, as plan.md Risks says.
- Commit nothing. `/mnt/projects/redtape/.plans/queue-drain-2026-12/probes/` and `run-ledger.md` stay uncommitted for the chief of staff to review.
- Do not push, and do not open a pull request.
- The local gate (`./ci.sh`) does not run in this chapter, because it changes no repository code. Remote CI does not run either.
- No merge. There is no chapter branch to merge.
- Keep `.claude/` and `.vscode/` out of every change. Both are untracked.
