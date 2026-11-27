# Discovery admin flow consolidation - run ledger

C0 is integrated. Each other chapter reads `pending` until its implementer reports.

Fallback for the gate on this machine: `apps/discovery-ingest/uv.lock` points at `pypi.packages.rsint.net`, which does not resolve here. The gate runs with `UV_NO_SYNC=1` and an ingest venv installed from the lock's exported pins through `https://pypi.org/simple`, per CLAUDE.md. The export uses `--no-emit-project`, so the project itself must then be installed: `uv pip install --no-deps -e .` in `apps/discovery-ingest`. Without it, `ci.sh` skips the editable install once `.venv/bin/ruff` exists, and the ingest pytest step fails with `ModuleNotFoundError: discovery_ingest` (exit 4). The lock file is unchanged.

## Chapter status

| Chapter | Status | Commit | Local gate | Remote CI | Pull request |
| --- | --- | --- | --- | --- | --- |
| C0 | done | 61d69c06, merged 0a3893f2 | `./ci.sh all` @ 0a3893f2, exit 0 | not run (policy) | none (integrated locally) |
| C1 | done | a38bf4ae, merged dc6d57bc | `./ci.sh all` @ dc6d57bc, exit 0 | not run (policy) | none (integrated locally) |
| C2 | done | 75b7cb4b, merged 346c93d1 | `./ci.sh all` @ 346c93d1, exit 0 | not run (policy) | none (integrated locally) |
| C3 | pending | - | not run | not run (policy) | none (integrated locally) |
| C4 | pending | - | not run | not run (policy) | none (integrated locally) |
| C5 | pending | - | not run | not run (policy) | none (integrated locally) |
| C6 | pending | - | not run | not run (policy) | none (integrated locally) |
| C7 | pending | - | not run | not run (policy) | none (integrated locally) |
| Final gate | pending | - | `./ci.sh all` @ - | not verified | - |
