---
name: Chapter C0 - Preflight and baseline
overview: "Checks the host, the test database and the build, then records the baseline that every later chapter must match."
id: C0
depends_on: []
touches: []
execution: chief-of-staff
isProject: false
---

# C0 - Preflight and baseline

**Depends on:** none · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

The loop branch `refactor/features-layering` exists on `origin`. It starts from the `origin/main` commit that this run uses. The run ledger records the baseline values and the exact commands that produce them.

## Read first

- 00-architecture.md: Invariant I5. The baseline values come from I5.
- 01-rollout.md: Per-chapter gate and Final gate.
- gaps-and-decisions.md: D8, D9, O8, O9.

## Coordination scope

**Add:** none.

**Edit:** `.plans/features-layering/run-ledger.md`. Only the chief of staff edits it.

**Do not edit:** any file under `apps/api/`. C0 changes no code.

## Work items

Run each step in the chief of staff's own worktree, never in the main checkout.

1. Confirm the host. Run `gh auth status` and `git remote get-url origin`. Both must succeed. The host is GitHub (D9).
2. Confirm the package. Run `git fetch origin`. Confirm that `.plans/features-layering/` exists on `origin/main`. If it does not, stop. The package has not reached `main` yet (D12).
3. Confirm the loop branch. Run `git ls-remote --heads origin refactor/features-layering`.
   - If the branch exists on `origin` and has commits that `origin/main` does not have, stop and ask the user. Do not reuse it.
   - If the branch does not exist, go on to step 4.
4. Create the loop branch from `origin/main`. Run `git worktree add -b refactor/features-layering .worktrees/features-layering origin/main`. Then run `git -C .worktrees/features-layering push -u origin refactor/features-layering`.
5. Start the test database (O8). With Docker, start the compose `db` service. Create the database `redtape_pytest` if it does not exist. If neither Docker nor a server on `127.0.0.1:5432` answers, stop and ask. Do not fall back to SQLite for the pytest run.
6. Install dependencies. Probe the registries as [CLAUDE.md](../../../CLAUDE.md) says. Run `cd apps/api && uv sync --frozen`. Name each fallback in the ledger. Revert any `uv.lock` change before you commit.
7. Confirm the schema route (O9). Start the app with `uvicorn app.main:app`. Request `/schema`. Record the path that answers with 200.
8. Record the baseline. Run each command below from `apps/api`. Run each command twice and compare the two values. Record the value and the command in the ledger.
   - Test count: `PYTHONPATH=. DATABASE_URL=postgresql+psycopg://postgres:postgres@127.0.0.1:5432/redtape_pytest REQUIRE_DB=1 uv run pytest --collect-only -q`. Record the total that the last line reports.
   - OpenAPI JSON hash: run `scripts/export_openapi.py` and hash its output with `sha256sum`. Read the script header for the arguments.
   - Machine contract hash: run `scripts/export_machine_contract.py` and hash its output with `sha256sum`. Read the script header for the arguments.
   If two runs of one command differ, record the baseline as unstable. Stop and report to the user.
9. Run the local CI on the loop branch. Run `./ci.sh` from the worktree root. If it fails before any code changes, record the failure and stop. Do not start C1 on a red baseline.
10. Record the `origin/main` commit SHA that the baseline used.

If `origin/main` moves before C1 starts, repeat steps 8 to 10 (the chief-of-staff skill requires a new baseline).

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Host | `gh auth status` and `git fetch origin` both succeed | `gh` is not authenticated: stop. No branch is created. |
| Loop branch | `refactor/features-layering` exists on `origin`, at the `origin/main` commit | The branch exists with foreign commits: stop. Push nothing. |
| Baseline stability | Two runs of each baseline command give the same value | Two runs differ: record the baseline as unstable. C1 does not start. |
| Test database | The pytest run connects to Postgres with `REQUIRE_DB=1` | No Postgres answers: stop. Do not switch to SQLite. |

## Review gate

- The ledger holds the baseline values, the commands, the `origin/main` SHA, and the name of each registry fallback.
- Each command in the ledger gives the same value when run again.
- The loop branch on `origin` points to the `origin/main` commit that the baseline used.

## Out of scope

- Any change under `apps/api/` (C1 and later chapters).
- Module moves (F01 to F14).
- The release (R1).

## Verification

```bash
# Run from the chief of staff's worktree root.
gh auth status
git ls-remote --heads origin refactor/features-layering
cd apps/api && uv sync --frozen && git status --short uv.lock
```

Expected: `gh` reports an authenticated account. The `ls-remote` line for the loop branch appears once the branch exists. `uv sync --frozen` exits 0. `git status --short uv.lock` prints nothing.

## Refactor report

_Not applicable. C0 changes no code._

## Git workflow

- The chief of staff creates the loop branch in `.worktrees/features-layering`. The branch starts from `origin/main`.
- Push the loop branch with `git push -u origin refactor/features-layering`.
- Do not commit to `main`.
- Do not commit `uv.lock`. Revert any change that a registry fallback made to it.
- The only commit in C0 is the run ledger. Commit it on the loop branch as `docs(plans): record features-layering baseline`.
