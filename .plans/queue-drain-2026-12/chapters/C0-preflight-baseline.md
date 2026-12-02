---
name: Chapter C0 - Preflight and baseline
overview: "This chapter confirms the state before any new action and creates the loop branch."
id: C0
depends_on: []
touches: []
execution: chief-of-staff
isProject: false
---

# C0 - Preflight and baseline

**Depends on:** None · **Architecture:** 00-architecture.md · **Rollout:** 01-rollout.md

## Goal

The run starts from a verified baseline. Run 46843206570 is recorded, no local drain process runs, the baseline counts are in the run ledger, and the loop branch exists.

## Read first

- `/mnt/projects/redtape/.plans/queue-drain-2026-12/plan.md`: the "Baseline" and "Findings" sections. The plan is the source of truth for every fact in this chapter.
- 00-architecture.md: the invariants section. If this chapter and the architecture disagree, the architecture wins.
- 01-rollout.md: the scheduling section.

## Coordination scope

**Add:**

- `/mnt/projects/redtape-queue-drain`: the worktree for the loop branch, created in work item 4. It is not a repository file.
- The branch `feat/queue-drain-2026-12`, created in work item 4.

**Edit:**

- `/mnt/projects/redtape/.plans/queue-drain-2026-12/run-ledger.md`: the run ledger. It is an untracked work-package file, so `touches` stays empty.

**Do not edit:**

- Repository files that C1 through C8 own, as listed in their `touches`. C0 changes none of them.
- `apps/api/uv.lock` and `apps/discovery-ingest/uv.lock`. No chapter owns them. They point at a corporate mirror and must not change unless the user asks for a re-lock.
- `.claude/` and `.vscode/`. They are untracked and stay out of commits.

## Work items

1. Check run 46843206570 and record its outcome.
   - Run `gh run view 46843206570 --json status,conclusion`.
   - If `status` is not `completed`, write the status in `run-ledger.md`. Wait, then run this step again.
   - If `conclusion` is `failure`, stop. Report the run to the user. Do not start C4.
   - Otherwise, record the `conclusion` in `run-ledger.md`. A `cancelled` conclusion is an accepted recorded outcome, not a block.
   - Record that the drain report is absent: the run was cancelled before its report printed. Record no drain report fields.
2. Confirm that no local drain or probe process runs.
   - Run `ps -eo args | grep "[d]rain_loop"`. It must print nothing.
   - Run `ps -eo args | grep "[d]iscovery_ingest translate probe"`. It must print nothing.
   - Record the result in `run-ledger.md`, whether it passes or blocks.
   - If either command prints a line, stop. Do not run work items 3 to 5.
3. Read the baseline counts from the machine API.
   - Use `DISCOVERY_API_URL` as the base URL. Send the key from `DISCOVERY_API_KEY` in the `X-API-Key` header.
   - Source `~/.config/redtape/probe.env` only inside these API calls. Never print a value from it.
   - Send a `GET` to each of these eight paths, all under `/api/v1/discovery/machine`:
     - `/tasks/summary?kinds=fetch_url`
     - `/tasks/summary?kinds=render_page`
     - `/tasks/summary?kinds=capture_screenshot`
     - `/tasks/summary?kinds=llm_extract`
     - `/translations/summary`
     - `/snapshots/summary`
     - `/embeddings/summary`
     - `/budgets`
   - Each call must return HTTP 200 and a JSON body. If one does not, stop. Record the failed path in `run-ledger.md`.
   - Keep the counts from each call for work item 5.
4. Create the loop branch and its worktree.
   - Fetch the default branch: `git -C /mnt/projects/redtape fetch origin main`.
   - Create the branch and worktree from `origin/main`: `git -C /mnt/projects/redtape worktree add --no-track -b feat/queue-drain-2026-12 /mnt/projects/redtape-queue-drain origin/main`.
   - If `/mnt/projects/redtape-queue-drain` already exists, do not create it again. Reuse it.
   - Confirm the branch: `git -C /mnt/projects/redtape-queue-drain branch --show-current`. It must print `feat/queue-drain-2026-12`.
5. Write the baseline counts and the run report into `run-ledger.md`.
   - Add a row for C0 to the Chapter status table in `run-ledger.md`.
   - In that row, record the outcome from work item 1, the counts from all eight reads in work item 3 including `claimed_stale` from the `/tasks/summary` reads, the result of work item 2, and the branch confirmed in work item 4.

## Tests or document checks

C0 changes no code, so no red-green loop applies. Each check below confirms a state. Each check either passes or blocks the chapter.

| Check | Happy path | Negative path |
| --- | --- | --- |
| Run 46843206570 (work item 1) | `status` is `completed`, `conclusion` is recorded as `cancelled`, and the ledger notes that the drain report is absent. | `conclusion` is `failure`: the chapter is blocked, C4 does not start, and nothing is dispatched. |
| Local processes (work item 2) | Both `ps` commands print nothing. | Either command prints a line: the chapter is blocked before work item 4, so no worktree or branch is created. |
| Baseline reads (work item 3) | Each of the eight calls returns HTTP 200 and a JSON body. | Any call returns a non-200 status or a non-JSON body: the chapter is blocked, and that count is not recorded as a baseline. |
| Loop branch (work item 4) | `git -C /mnt/projects/redtape-queue-drain branch --show-current` prints `feat/queue-drain-2026-12`. | The printed branch name differs, or the branch already exists so `git worktree add` fails: stop. Do not reset or delete any branch. |
| Run ledger (work item 5) | The C0 row holds the run report, the counts from all eight reads, and the results of work items 2 and 4. | The chapter is blocked: the C0 row says `blocked` and names the failed check. |

## Review gate

A reviewer runs these checks before the chapter is accepted.

- `run-ledger.md` has a C0 row with the run 46843206570 conclusion and the note that its drain report is absent, the counts from all eight reads including `claimed_stale`, and the results of work items 2 and 4.
- Both `ps` commands print nothing when the reviewer runs them.
- `git -C /mnt/projects/redtape-queue-drain branch --show-current` prints `feat/queue-drain-2026-12`.
- `git -C /mnt/projects/redtape-queue-drain status --porcelain` prints nothing.
- `git -C /mnt/projects/redtape-queue-drain log --oneline origin/main..HEAD` prints nothing. The branch has no commits.

## Out of scope

- Code, workflow and API changes: C1 and C2. C0 changes no code.
- Translation probes and model measurement: C3. C0 runs no probe.
- Drains and workflow dispatches: C4 and the chapters after it. C0 dispatches nothing.
- Early release to `main`: R1. C0 pushes nothing.
- Embeddings drain: C7. Final verification and ledger close-out: C8.
- Lock file updates: none in any chapter unless the user asks for a re-lock.

## Verification

```bash
# Run from the repository root.
gh run view 46843206570 --json status,conclusion
gh run view 46843206570 --log | grep stop_reason  # no output: the cancelled run printed no drain report
ps -eo args | grep "[d]rain_loop"
ps -eo args | grep "[d]iscovery_ingest translate probe"
# Each call prints the path, the HTTP status and the content type. The body is not printed.
( set -a; . ~/.config/redtape/probe.env; set +a
  for path in "/tasks/summary?kinds=fetch_url" "/tasks/summary?kinds=render_page" "/tasks/summary?kinds=capture_screenshot" "/tasks/summary?kinds=llm_extract" "/translations/summary" "/snapshots/summary" "/embeddings/summary" "/budgets"; do
    curl -sS -m 10 -o /dev/null -w "%{http_code} %{content_type} $path\n" -H "X-API-Key: $DISCOVERY_API_KEY" "$DISCOVERY_API_URL/api/v1/discovery/machine$path"
  done )
git -C /mnt/projects/redtape-queue-drain branch --show-current
```

Expected: `status` is `completed`, and `conclusion` is recorded as `cancelled`. The `stop_reason` grep prints nothing. Both `ps` commands print nothing. Each of the eight lines prints `200 application/json`. The branch command prints `feat/queue-drain-2026-12`.

## Refactor report

_no refactor needed: no code changes in this chapter_

## Git workflow

- Work in the worktree `/mnt/projects/redtape-queue-drain`, where `feat/queue-drain-2026-12` is checked out. Run no `git checkout` for the loop branch.
- The loop branch starts from `origin/main` after a fetch, not from the local `main`. The shared checkout's local `main` can be stale. The branch is created with `--no-track`, so it has no upstream. Do not pull on it.
- This chapter creates no chapter branch.
- This chapter makes no commit. No local gate runs here. The gate (`./ci.sh`, plan finding 9) runs on chapters that commit.
- Push nothing, and open no pull request. Remote CI runs once, on the release pull request.
- No chapter branch exists, so the chief merges nothing for C0.
