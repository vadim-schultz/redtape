# Features layering - run ledger

The chief of staff fills this ledger during the run.

## Run settings

- Release branch: `main`. Loop branch: `refactor/features-layering`, local only, based on `origin/main` at `a06368f1`.
- Loop worktree: `.worktrees/features-layering` (D8). `.worktrees/` is listed in the local `.git/info/exclude`, not in a tracked file.
- Host: GitHub through `gh`. `gh auth status` and `git remote get-url origin` pass (D9).
- Local gate: `./ci.sh`. The script takes no arguments, so `./ci.sh unit` runs the full gate.

## Git policy deviation

The rollout's "Git and host" section and C0 step 4 push the loop branch and open one pull request per chapter. The chief-of-staff git model and the global git workflow say that chapter branches stay local, chapters get no pull request, and the loop branch is pushed only with the release pull request. The run follows the local-first model:

- The loop branch is not pushed in C0. Nothing is pushed before R1.
- Each chapter merges into the loop branch with `git merge --no-ff`. No chapter pull request is opened.
- The chapter-implementer is told not to push and not to open a pull request.

## Baseline (C0, `origin/main` a06368f1)

| Item | Value | Runs |
| --- | --- | --- |
| Test count, `pytest --collect-only -q`, `REQUIRE_DB=1`, `redtape_pytest` | 2321 | 2 (2321, 2321) |
| `apps/web/src/test/contract/openapi.schemas.json` sha256 | `2fe1eec01aec1b8b3d2f65336fdc5e5af7ca6f86d7e67d3d25b4bdb31f4a7b56` | 2 (identical, tree clean) |
| `apps/api/tests/fixtures/discovery_machine_contract.json` sha256 | `c3e3359b42f2fd25c25810eea64527bce2f5674495feda88362f475ed630321e` | 2 (identical, tree clean) |
| `apps/api/tests/fixtures/machine_vocabulary.json` sha256 | `eb6134acc97dbf05ee4ce653b26acada64ed9f0b2e72d5452c0a97846dead439` | 2 (identical, tree clean) |

Commands, run from `apps/api` with `PYTHONPATH=.`:

- Count: `DATABASE_URL=postgresql+psycopg://postgres:postgres@127.0.0.1:5432/redtape_pytest REQUIRE_DB=1 uv run pytest --collect-only -q`
- OpenAPI: `uv run python scripts/export_openapi.py`, then `sha256sum` of the written file. The script writes to a file and does not print the JSON.
- Contract: `uv run python -m scripts.export_machine_contract`, then `sha256sum` of both written fixtures.

## Resolved open items

- O8: Postgres is the compose service `redtape-db-1` (`pgvector/pgvector:pg16`) on `127.0.0.1:5432`. Database `redtape_pytest` exists.
- O9: `GET /health` returns 200 and `GET /schema` returns 200. `/schema` is the OpenAPI path.

## Fallbacks and environment

- Registries: no `UV_INDEX_URL`, `UV_DEFAULT_INDEX`, `PIP_INDEX_URL` or `NPM_CONFIG_REGISTRY` is set. The public index answers. No public-index fallback was used.
- `apps/api/uv.lock` references `pypi.org` and `files.pythonhosted.org` only. `CLAUDE.md` says it references `pypi.packages.rsint.net`. The lock file was not changed.
- Dependencies: `uv sync --frozen` installs only the default set. Pytest, ruff and mypy come from the `dev` extra, so the run used `uv sync --frozen --extra dev`. Exit 0. The lock file is unchanged.

## Local gate result (C0, `a06368f1`)

- `./ci.sh` exits 2. C0 stops here. C1 does not start on a red baseline.
- Passed: API format, lint and mypy; migration round trip; pytest 2290 passed, 29 skipped, 2 xfailed (2321 collected, equal to the baseline); web lint (0 errors, 3 warnings), format, typecheck, test and build; discovery skill checks; actions scripts.
- Failed: discovery-ingest `uv run ruff format --check .`. `uv run` tries to download `anyio==4.15.1` from `pypi.packages.rsint.net`. The host does not resolve from this machine. `apps/discovery-ingest/uv.lock` names that host in 550 places.
- Diagnostic, with the CLAUDE.md fallback (rule 3): `uv export --frozen --no-hashes --no-emit-project` into the scratchpad, then `uv pip install --python .venv/bin/python --index-url https://pypi.org/simple`. Exit 0. The 59 pins came from the public index. Every pin matches the lock, except that `typing-inspection` moved from 0.4.5 to the locked 0.4.4. With that venv: `ruff format --check` passes (584 files), `ruff check` passes, `mypy discovery_ingest` passes (359 files), and `pytest` reports 2740 passed. The only failure is the `uv run` lookup.
- Side effect: the `npm install` in `ci.sh` removed 42 `libc` lines from `apps/web/package-lock.json`. Reverted with `git checkout`. The change was not committed.
- The lock files are unchanged. `ci.sh` drops and recreates `redtape_migrations` and `redtape_pytest` on every run.

Decision (user): use the public index. The plan assumed a corporate index that this machine cannot reach. This is an error in the plan.

- Re-locked `apps/discovery-ingest/uv.lock` with `UV_DEFAULT_INDEX=https://pypi.org/simple uv lock`. This is the fallback that CLAUDE.md rule 4 requires the user to request.
- Checked against the old lock: package names, versions and all 517 artifact hashes are identical. Only the source URLs changed, from `pypi.packages.rsint.net` to `pypi.org` and `files.pythonhosted.org`.
- `apps/api/uv.lock` already pointed at the public index before this change, so both API locks now point at public registries.
- Re-run of `./ci.sh` with the new lock: exit 0. Pytest 2290 passed, 29 skipped, 2 xfailed (2321, equal to the baseline). Web test files 176 passed, tests 1041 passed. Actions scripts 60 passed. Discovery-ingest pytest 2740 passed. The web `package-lock.json` was not changed by this run.

## Chapter status

| Chapter | Status | Commit | Pull request |
| --- | --- | --- | --- |
| C0 | done: baseline recorded, `./ci.sh` exit 0 after the public-index re-lock | see `git log refactor/features-layering` | none (local-first) |
| C1 | pending | none | none (local-first) |
| F01 | pending | none | none |
| F02 | pending | none | none |
| F03 | pending | none | none |
| F04 | pending | none | none |
| F05 | pending | none | none |
| F06 | pending | none | none |
| F07 | pending | none | none |
| F08 | pending | none | none |
| F09 | pending | none | none |
| F10 | pending | none | none |
| F11 | pending | none | none |
| F12 | pending | none | none |
| F13 | pending | none | none |
| F14 | pending | none | none |
| Z1 | pending | none | none |
| R1 | pending | none | none |
| Final gate | pending | none | none |
