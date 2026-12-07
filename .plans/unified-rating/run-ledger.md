# Unified rating - run ledger

The chief of staff fills this ledger during the run. Every chapter starts as `pending`.

## Run settings

- Release branch: `main`. Loop branch: `feat/unified-rating`, local only, in the worktree `.worktrees/unified-rating` (C6). Base: the `main` head after the docs-only pull request, with code at `acf87b68` (C8).
- Host: GitHub through `gh`. Check `gh auth status` and `git remote get-url origin` before R1.
- Chapter gates: the API chapter gate for A1 and A2, and the web chapter gate for W1, W2 and W3. Loop gate: `flock "$(git rev-parse --git-common-dir)/ci-gate.lock" ./ci.sh`.
- Baseline OpenAPI sha256 at `acf87b68` (`apps/web/src/test/contract/openapi.schemas.json`): `2fe1eec01aec1b8b3d2f65336fdc5e5af7ca6f86d7e67d3d25b4bdb31f4a7b56`.
- Package registries: not yet probed. Record the probe result and any public fallback here.
- Decisions O1 to O5, all accepted defaults, are in [gaps-and-decisions.md](gaps-and-decisions.md).

## Chapter status

| Chapter | Status | Commit | Local gate | Remote CI | Pull request |
| --- | --- | --- | --- | --- | --- |
| A1 | pending | | API chapter gate @ `<sha>` | not run (policy) | none (integrated locally) |
| W1 | pending | | web chapter gate @ `<sha>` | not run (policy) | none (integrated locally) |
| A2 | pending | | API chapter gate @ `<sha>` | not run (policy) | none (integrated locally) |
| W2 | pending | | web chapter gate @ `<sha>` | not run (policy) | none (integrated locally) |
| W3 | pending | | web chapter gate @ `<sha>` | not run (policy) | none (integrated locally) |
| R1 | pending | | `./ci.sh` @ `<sha>` | not verified | |
| Final gate | pending | | `flock ... ./ci.sh` @ `<sha>` | not verified | `<PULL REQUEST URL>` |
