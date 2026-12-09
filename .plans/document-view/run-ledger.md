# Document view - run ledger

The loop is running. The loop bootstrap is done, and batch 1 is starting. No chapter is integrated yet.

## Chapter status

| Chapter | Status | Commit | Local gate | Remote CI | Pull request |
| --- | --- | --- | --- | --- | --- |
| V1 | pending | none | not run | not run (policy) | none (integrated locally) |
| V4 | pending | none | not run | not run (policy) | none (integrated locally) |
| L1 | pending | none | not run | not run (policy) | none (integrated locally) |
| K0 | pending | none | not applicable (read-only) | not run (policy) | none |
| K3 | pending | none | not run | not run (policy) | none (integrated locally) |
| V2 | pending | none | not run | not run (policy) | none (integrated locally) |
| S1 | pending | none | not run | not run (policy) | none (integrated locally) |
| L5a | pending | none | not run | not run (policy) | none (integrated locally) |
| K1 | pending | none | not run | not run (policy) | none (integrated locally) |
| K2 | pending | none | not run | not run (policy) | none (integrated locally) |
| K3L | pending | none | not applicable (labels) | not run (policy) | none |
| V3 | pending | none | not run | not run (policy) | none (integrated locally) |
| L2 | pending | none | not run | not run (policy) | none (integrated locally) |
| S2 | pending | none | not run | not run (policy) | none (integrated locally) |
| V5 | pending | none | not run | not run (policy) | none (integrated locally) |
| V6 | pending | none | not run | not run (policy) | none (integrated locally) |
| L3 | pending | none | not run | not run (policy) | none (integrated locally) |
| L5b | pending | none | not run | not run (policy) | none (integrated locally) |
| K4 | pending | none | not run | not run (policy) | none (integrated locally) |
| L4 | pending | none | not run | not run (policy) | none (integrated locally) |
| L6 | pending | none | not run | not run (policy) | none (integrated locally) |
| K5 | pending (conditional, see O-6) | none | not run | not run (policy) | none (integrated locally) |
| D1 | pending | none | not run | not run (policy) | none (integrated locally) |
| R1 | pending | none | not run | not run | none |
| P1 | pending | none | not run | not run | none |
| Final gate | pending | none | not run | not verified | none |

**Run settings**

- Release branch: `main`. Host: GitHub.
- Loop branch: `feat/document-view`, in the worktree `/mnt/projects/redtape-wt/document-view`. Created at `49bb1659` from `origin/main`. It has no upstream, so `git pull` is never run on it. Chapter worktrees are `/mnt/projects/redtape-wt/document-view-<id>` on `feat/document-view-<id>`, created with `git worktree add -b` from the loop branch.
- Local gate: `flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh`. The lock path resolves to the repository's common `.git` directory.
- Concurrency: two implementers at once (O-2).
- Baselines (recorded at loop bootstrap, 2026-12-09, read-only production session):
  - OpenAPI snapshot `apps/web/src/test/contract/openapi.schemas.json` at `origin/main`: SHA-256 `eda50f0ac161919f014feb933435e2eb7ddc1172025588428853f32aa5c0c755`.
  - Database size: 276,638,867 bytes. Soft limit `DB_SOFT_LIMIT_BYTES`: 475,000,000 bytes. Headroom: 198,361,133 bytes.
  - Candidates: 4,918. Documents: 3,894.
- Package registries: `UV_INDEX_URL`, `UV_DEFAULT_INDEX`, `PIP_INDEX_URL` and `NPM_CONFIG_REGISTRY` are not set in the environment or in `.env`. The lock files point at `https://pypi.org/simple`. `apps/api` was synced with `uv sync --frozen` from that index. No fallback was used, and no lock file changed.

## Decisions made during the run

None yet.

## Run log

- 2026-12-09. Package converted from the approved plan. Written on the branch `docs/document-view-work-package`, from `origin/main` at `b38c2daf`. Proposed to `main` as a docs pull request. The work package checker reported no findings.
- 2026-12-09. Chief of staff dispatch on `@.plans/document-view/`. `work-package-check` reported no findings. Preflight passed: origin is GitHub, `gh auth status` and `gh repo view` succeed, `ci.sh` is present, Docker and uv are available. Loop bootstrap ran: `feat/document-view` was created from `origin/main` at `49bb1659`, `apps/api` was synced, and the baselines above were recorded.
