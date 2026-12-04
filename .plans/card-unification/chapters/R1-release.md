---
name: Chapter R1 - Release and live check
overview: "The release chapter checks the cards in a real browser, then opens the one pull request from the loop branch into main."
id: R1
depends_on: [C1, C2]
touches: []
execution: chief-of-staff
isProject: false
---

# R1 - Release and live check

**Depends on:** C1, C2 · **Architecture:** 00-architecture.md · **Rollout:** 01-rollout.md

## Goal

The release branch holds the whole suite after this chapter. One pull request from `feat/plans-card-unification` into `main` runs remote CI. The document cards and the dependency cards behave the same in a real browser.

## Read first

- `01-rollout.md`: the per-chapter gate and the final gate.
- `gaps-and-decisions.md`: D5, D10, O1 and O2.
- The chief-of-staff git model, sections Local gate and Release. The local gate is defined there and only there.
- The chief-of-staff host workflow, section Release pull request.
- `apps/web/vite.config.ts`: the `VITE_DEV_API_PROXY` variable that points the dev server at an API.

## Coordination scope

**Add:**

- None.

**Edit:**

- None. The chief of staff records the result in the run ledger.

**Do not edit:**

- Every chapter file and every chapter branch. Each chapter is integrated before this chapter runs.

## Work items

The chief of staff runs every step, from the repository root. No implementer runs this chapter.

1. Confirm that the C1 and C2 rows in the run ledger show `done`, and that the final gate in the rollout holds.
2. Check out the loop branch with `git checkout feat/plans-card-unification` and confirm that its working tree is clean.
3. Run the chapter gate command from the rollout on the loop branch head. Run the full `./ci.sh` after it. Record `local gate: <command> @ <sha>` for each in the run ledger. Stop when either fails.
4. Check the cards in a real browser. Start the dev server with `VITE_DEV_API_PROXY=https://redtape-api.onrender.com npm run dev` in `apps/web`. The proxy sends read-only GET requests to the public API. Do not source `probe.env`. The first request can take a minute while the free Render service wakes. Check each item on `/documents` and on a candidate page, for example `/candidates/2bea6edf-0e21-407b-87d9-8db3c2dcaa76`:
   - Hover a card. It raises 2 px and gains a shadow, on both pages.
   - Click blank space on the card. It opens the item page. On `/documents`, the item page shows a back button to the list.
   - Click a category chip on `/documents`. It opens the category list and not the item page.
   - Click the translation button on `/documents`. The pop-over opens and the page does not navigate.
   - Press Tab on `/documents`. The first stop is the card link, and a visible focus ring surrounds the card. The chips and the button follow.
   - Open a keyboard-only path to a dependency card. It opens its page with Enter.
   If no browser tool is available, or the page needs a login, hand this checklist to the user and record `not verified` (O1).
5. Push the loop branch with `git push -u origin feat/plans-card-unification`. This is the first push of the suite.
6. Open the pull request with `gh pr create --base main --head feat/plans-card-unification --title "feat(web): unify linked card behavior" --body "<body>"`. The body lists the two chapters, the live-check result and decision D3. The base is `main`.
7. Watch the remote checks with `gh pr checks --watch`. The `Web CI` workflow runs, because the pull request touches `apps/web/**`. This is the remote run.
8. Merge the pull request with `gh pr merge --merge`, without `--delete-branch`. Create no tag (D10).
9. Ask the user to run the checklist in step 4 on `https://redtape.cc/documents` after the deploy, because no workflow here deploys `apps/web` (O2).

If remote CI fails:

1. Reproduce the failure locally with the command that the failed check ran.
2. Fix it on the loop branch.
3. Rerun the local gates and record the new `local gate` lines.
4. Push the loop branch. This is the second remote run.
5. Ask the user before a third remote run. Push nothing until the user answers.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Local gates | The chapter gate command and `./ci.sh` exit 0 on the loop branch head | A gate fails: stop before the push. Nothing is pushed. |
| Live check | Every item in step 4 passes on both pages | An item fails: do not open the pull request. Report the item, and send the fix back as a new chapter. |
| Remote CI | `gh pr checks --watch` reports every check as passed before the merge | A check fails: follow the remote-failure steps in Work items. |

## Review gate

- The C1 and C2 rows in the run ledger show `done`, and the local gates are recorded on the loop branch head.
- The pull request base is `main`, and its head is `feat/plans-card-unification`.
- The diff against `main` touches only paths under `apps/web/` and `.plans/card-unification/run-ledger.md`.
- The count of remote runs is recorded. A third remote run has the user's answer.
- The live-check result is recorded as `pass`, `fail` or `not verified`.

## Out of scope

- Chapter implementation. C1 and C2 own it.
- A release tag (D10) and the deploy of `apps/web` (O2).
- Repository settings and rulesets. The repository owner sets them.

## Verification

```bash
# Run from the repository root.
(cd apps/web && npm run lint && npm run format:check && npm run typecheck && npm test -- --maxWorkers=8 && npm run build)
./ci.sh
gh pr view <NUMBER> --json state,mergedAt,baseRefName,headRefName,url
```

Expected: both gate commands exit 0. The pull request has `state` `MERGED` and `baseRefName` `main`.

## Refactor report

_Not applicable. This chapter changes no code. The chief of staff records "no refactor needed: no code change"._

## Git workflow

- Check out the loop branch with `git checkout feat/plans-card-unification`.
- Create no chapter branch. The release runs from the loop branch head.
- Commit nothing on the release branch. The pull request is the only change to it.
- Do not force-push and do not skip hooks.
