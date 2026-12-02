---
name: Chapter R1 - Early release of the kind filter and the model variable
overview: "The chief of staff opens one pull request from the loop branch into main with the C1 and C2 changes, merges it under the user's confirmation, and stops only on a failed check or a failed live-API check."
id: R1
depends_on: [C1, C2]
touches: []
execution: chief-of-staff
isProject: false
---

# R1 - Early release of the kind filter and the model variable

**Depends on:** C1, C2 · **Architecture:** 00-architecture.md · **Rollout:** 01-rollout.md

## Goal

The kind filter on `requeue-transient` and the `TRANSLATION_LLM_MODEL` fallback are on `main`, so C5 can use them.

This is an early release (P1). The release template expects the release chapter last. The translation drain needs C2 on `main` first. The operations chapters C4 to C8 change no code, so they run after this release. The suite completes only after C8. After this chapter, `main` holds C1 and C2. It does not hold the rest of the suite.

## Read first

- `/mnt/projects/redtape/.plans/queue-drain-2026-12/gaps-and-decisions.md`: authoritative. Where this chapter or plan.md disagrees with it, it wins.
- `/mnt/projects/redtape/.plans/queue-drain-2026-12/plan.md`: Decisions D8, D10, D11 and P1, Sequence, and Findings 9 (local gate) and 10 (deployment).
- `/mnt/projects/redtape/CLAUDE.md`, section Package registries: the registry probe and the fallback.
- The chief-of-staff git model, sections Local gate and Release. The local gate is defined there and only there.
- The chief-of-staff host workflow, section Release pull request.

## Coordination scope

**Add:**

- None.

**Edit:**

- None. The chief of staff records the results in `/mnt/projects/redtape/.plans/queue-drain-2026-12/run-ledger.md`.

**Do not edit:**

- Every chapter file and every chapter branch. C1 and C2 are integrated before this chapter runs.
- The operations chapters C3 to C8.

## Work items

The chief of staff runs every step. No implementer runs this chapter. Steps 1 to 7 run in the loop worktree. Step 7 also pulls the main checkout with `git -C`, because the current directory is the worktree.

1. Confirm that C1 and C2 are integrated into the loop branch, with the local gate recorded for each.

   ```bash
   git -C /mnt/projects/redtape worktree list | grep feat/queue-drain-2026-12
   ```

   The loop worktree is `/mnt/projects/redtape-queue-drain`, as the Worktrees table in 01-rollout.md gives. Check that the row above shows that path. Then run:

   ```bash
   cd /mnt/projects/redtape-queue-drain
   git checkout feat/queue-drain-2026-12
   git branch --show-current
   git status --porcelain
   git log --merges --oneline -10
   ```

   Expect the branch `feat/queue-drain-2026-12`, no output from `git status --porcelain`, and one merge commit for C1 and one for C2. In run-ledger.md, the C1 and C2 rows show `done`, each with a `local gate` line. If a row is missing, stop.

2. Run the local gate on the loop branch head.

   Probe the registries before the first install in this session. The project rule in CLAUDE.md requires it.

   ```bash
   for var in UV_INDEX_URL UV_DEFAULT_INDEX PIP_INDEX_URL NPM_CONFIG_REGISTRY; do
     url="${!var:-}"
     [ -n "$url" ] && echo "$var $(curl -sS -o /dev/null -m 10 -w '%{http_code}' "$url")"
   done
   echo "npm $(curl -sS -o /dev/null -m 10 -w '%{http_code}' "$(npm config get registry)")"
   ```

   If a corporate registry does not answer, install from the public registries for this step (CLAUDE.md, rule 3). Name each fallback in run-ledger.md. Do not edit `.env`.

   Then run the gate:

   ```bash
   git rev-parse HEAD
   ./ci.sh
   ```

   `./ci.sh` takes no stage argument. It starts Docker Compose for the database, so Docker must run. Expect exit 0. Record `local gate: ./ci.sh @ <sha>` in run-ledger.md, where `<sha>` is the output of `git rev-parse HEAD`. Stop if the gate fails.

   Then check that the gate changed no tracked file:

   ```bash
   git diff --stat
   ```

   Expect no output. If the gate changed `uv.lock` or `package-lock.json`, revert that file with `git checkout -- <file>` and run `./ci.sh` again. Record the sha of the run that passed.

3. Record the confirmation (D8). The user confirmed the pull request into `main` and its merge on 2026-12-02, so the chapter does not wait. In run-ledger.md, record the base (`main`), the head (`feat/queue-drain-2026-12`), and the local gate line from step 2.

4. Push the loop branch. This is the first push of the loop branch. Remote run 1 starts with the pull request, so it is counted at pull request creation in step 5.

   ```bash
   git push -u origin feat/queue-drain-2026-12
   ```

5. Open the pull request right after the push in step 4.

   ```bash
   gh pr create --base main --head feat/queue-drain-2026-12 \
     --title "feat(discovery): kind filter for requeue-transient and a translation model variable" \
     --body "$(cat <<'EOF'
   ## Summary

   - C1: `requeue-transient` accepts a `kinds` filter. An empty list is rejected with 422.
   - C2: the translate workflow reads `TRANSLATION_LLM_MODEL`, with `DISCOVERY_LLM_MODEL` as the fallback.

   ## Test evidence

   - Record the C1 and C2 test results from their run-ledger.md rows.

   local gate: ./ci.sh @ <sha>

   🤖 Generated with [Claude Code](https://claude.com/claude-code)
   EOF
   )"
   ```

   Replace `<sha>` with the sha from step 2. Before the command runs, also replace the Test evidence line with the C1 and C2 results. Record the pull request URL and number in run-ledger.md, and count remote run 1 with them.

6. Watch the remote checks.

   ```bash
   gh pr checks --watch
   ```

   Expect every check to pass. If a check fails, follow the steps below.

   If remote CI fails:

   1. Reproduce the failure locally with the command that the failed check ran.
   2. Fix it on the loop branch, in the loop worktree.
   3. Run `./ci.sh` again and record the new `local gate` line.
   4. Push the loop branch with `git push origin feat/queue-drain-2026-12`. This is remote run 2.
   5. Ask the user before a third remote run. Push nothing until the user answers.

7. Merge the pull request and update the main checkout. The user confirmed the merge (D8), so the chapter does not wait. The merge runs only when step 6 passed.

   ```bash
   gh pr merge --merge
   gh pr view <NUMBER> --json state,mergedAt,baseRefName,headRefName,url
   git -C /mnt/projects/redtape checkout main
   git -C /mnt/projects/redtape pull
   ```

   Use `--merge` and no `--delete-branch`. Replace `<NUMBER>` with the number from step 5. Expect `state` `MERGED` and `baseRefName` `main`. Do not run the pull until the state shows `MERGED`.

8. Check the live API. This is the requeue-transient live check, a named probe. Each command sources the probe environment inside itself, and only that command. Do not print any value from it. Render deploys the API from `main` (D11), so the check after the merge confirms the deploy. The release counts as done only after calls 0, A and B pass.

   Call 0. Read-only schema check. Expect `kinds in requeue-transient body: True`. If the schema is not served, or the output is `False`, poll call 0: repeat it every 30 seconds, for at most ten minutes after the merge (20 tries). If no try prints `True` in that time, stop and report to the user. Do not run call A or call B until a try prints `True`.

   ```bash
   (
     set -a; . ~/.config/redtape/probe.env; set +a
     curl -sS -f -m 20 -H "X-API-Key: $DISCOVERY_API_KEY" "$DISCOVERY_API_URL/schema/openapi.json" \
       | python3 -c 'import json,sys; s=json.load(sys.stdin); b=s["paths"]["/api/v1/discovery/machine/tasks/requeue-transient"]["post"]["requestBody"]["content"]["application/json"]["schema"]; b=s["components"]["schemas"][b["$ref"].rsplit("/",1)[-1]] if "$ref" in b else b; print("kinds in requeue-transient body:", "kinds" in b.get("properties",{}))'
   )
   ```

   Call A. Expect HTTP 422 and no change, only after call 0 prints `True`:

   ```bash
   (
     set -a; . ~/.config/redtape/probe.env; set +a
     curl -sS -m 20 -X POST "$DISCOVERY_API_URL/api/v1/discovery/machine/tasks/requeue-transient" \
       -H "X-API-Key: $DISCOVERY_API_KEY" -H "Content-Type: application/json" \
       --data '{"limit": 1, "kinds": []}' -w '\nHTTP %{http_code}\n'
   )
   ```

   Call B. Expect HTTP 200 and the body `{"requeued":0}`. No render failure is transient, so no row changes:

   ```bash
   (
     set -a; . ~/.config/redtape/probe.env; set +a
     curl -sS -m 20 -X POST "$DISCOVERY_API_URL/api/v1/discovery/machine/tasks/requeue-transient" \
       -H "X-API-Key: $DISCOVERY_API_KEY" -H "Content-Type: application/json" \
       --data '{"limit": 1, "kinds": ["render_page"]}' -w '\nHTTP %{http_code}\n'
   )
   ```

   If the live API still ignores `kinds` after call 0 prints `True`, stop and report. Do not guess the cause. Any other status, or any `requeued` value other than 0 in call B, stops the chapter.

9. Verify the translate workflow on main. The command fetches `main` and counts the `TRANSLATION_LLM_MODEL` lines in the workflow file there.

   ```bash
   git -C /mnt/projects/redtape fetch origin main && git -C /mnt/projects/redtape show origin/main:.github/workflows/discovery-translate.yml | grep -c TRANSLATION_LLM_MODEL
   ```

   Expect a count of at least 2. A lower count means C2 is not on `main`. Stop and report.

10. Record `tag skipped: no tag, by user decision` in run-ledger.md (D10). Do nothing else in this step.

11. Set the translation model variable. This is the last work item. The scheduled translate run at 17:10 UTC reads it, so it must be set before then. Run it after the merge:

    ```bash
    (cd /mnt/projects/redtape && gh variable set TRANSLATION_LLM_MODEL --body '@cf/mistralai/mistral-small-3.1-24b-instruct')
    (cd /mnt/projects/redtape && gh variable get TRANSLATION_LLM_MODEL)
    ```

    Expect the second command to print `@cf/mistralai/mistral-small-3.1-24b-instruct`. Record `TRANSLATION_LLM_MODEL` with that value in run-ledger.md. If the set fails or the value differs, stop and report to the user before the 17:10 UTC run.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Local gate (step 2) | `./ci.sh` exits 0 on the loop branch head. The ledger records `local gate: ./ci.sh @ <sha>`. | The gate fails: stop before the push. Nothing is pushed, no pull request is opened, and nothing is merged or tagged. |
| Remote checks (step 6) | `gh pr checks --watch` reports every check as passed before the merge. | A check fails: follow the remote-failure steps in step 6. |
| Live schema check (step 8, call 0) | The schema is served and the output is `kinds in requeue-transient body: True`, within ten minutes after the merge. | No try in the ten minutes after the merge prints `True`: stop and report to the user. Do not POST. |
| Live endpoint check (step 8) | Call A returns HTTP 422 with no change. Call B returns HTTP 200 with `{"requeued":0}`. | Any other status, or a `requeued` value other than 0 in call B: stop the chapter and report. |
| Workflow on main (step 9) | The count from the command is 2 or more. | The count is below 2: stop the chapter and report. |
| Translation model variable (step 11) | `gh variable get TRANSLATION_LLM_MODEL` prints `@cf/mistralai/mistral-small-3.1-24b-instruct`. | `gh variable set` fails or the value differs: stop and report before the 17:10 UTC run. |

## Review gate

- The C1 and C2 rows in run-ledger.md show `done`, and the local gate is recorded on the loop branch head.
- The pull request base is `main`, and its head is `feat/queue-drain-2026-12`.
- The user confirmed the pull request and its merge (D8), recorded in step 3.
- The count of remote runs is recorded in run-ledger.md. A third remote run has the user's answer.
- Step 8 passes after the merge: call 0 prints `True`, and calls A and B pass. The deploy from `main` is confirmed.
- Step 11 records `TRANSLATION_LLM_MODEL` in run-ledger.md.

## Out of scope

- Chapter implementation. C1 and C2 own it.
- The operations chapters C3 to C8. They run after this release.
- Render settings. The user sets them, including `TRANSLATION_TAIL_LOCALES`. GitHub variables belong to C5, except `TRANSLATION_LLM_MODEL`, which step 11 sets.
- Repository settings and rulesets. The repository owner sets them.

## Verification

```bash
# Run from the loop worktree, after step 2.
./ci.sh

# Run from the loop worktree, after step 5.
gh pr view <NUMBER> --json state,mergedAt,baseRefName,headRefName,url

# Run from the main checkout, after step 11.
gh variable get TRANSLATION_LLM_MODEL
```

Expected: `./ci.sh` exits 0. The pull request has `state` `MERGED`, `baseRefName` `main`, and `headRefName` `feat/queue-drain-2026-12`. The variable prints `@cf/mistralai/mistral-small-3.1-24b-instruct`. No tag is created (D10).

## Refactor report

no refactor needed: release chapter, no code changes

## Git workflow

- Use the loop worktree for steps 1 to 7. Check out the loop branch there with `git checkout feat/queue-drain-2026-12`. Git allows a branch to be checked out in one worktree only, so do not check it out in the main checkout.
- Create no chapter branch.
- Commit nothing on `main`. The pull request is the only change this chapter makes to `main`.
- The plan folder `.plans/queue-drain-2026-12/` is not part of the pull request. It reaches `main` separately, through a worktree (P3). Do not stage it here.
- Do not commit a change to `uv.lock` or `package-lock.json`. Revert it first (step 2).
- Do not force-push and do not skip hooks.
- Do not use `--delete-branch`. The loop branch stays after the merge.
