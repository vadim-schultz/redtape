# Discovery admin flow consolidation - run ledger

C0 is integrated. Each other chapter reads `pending` until its implementer reports.

Fallback for the gate on this machine: `apps/discovery-ingest/uv.lock` points at `pypi.packages.rsint.net`, which does not resolve here. The gate runs with `UV_NO_SYNC=1` and an ingest venv installed from the lock's exported pins through `https://pypi.org/simple`, per CLAUDE.md. The export uses `--no-emit-project`, so the project itself must then be installed: `uv pip install --no-deps -e .` in `apps/discovery-ingest`. Without it, `ci.sh` skips the editable install once `.venv/bin/ruff` exists, and the ingest pytest step fails with `ModuleNotFoundError: discovery_ingest` (exit 4). The lock file is unchanged.

## Chapter status

| Chapter | Status | Commit | Local gate | Remote CI | Pull request |
| --- | --- | --- | --- | --- | --- |
| C0 | done | 61d69c06, merged 0a3893f2 | `./ci.sh all` @ 0a3893f2, exit 0 | not run (policy) | none (integrated locally) |
| C1 | done | a38bf4ae, merged dc6d57bc | `./ci.sh all` @ dc6d57bc, exit 0 | not run (policy) | none (integrated locally) |
| C2 | done | 75b7cb4b, merged 346c93d1 | `./ci.sh all` @ 346c93d1, exit 0 | not run (policy) | none (integrated locally) |
| C3 | done | be9a6185, merged e6f9fd64 | `./ci.sh all` @ e6f9fd64, exit 0 | not run (policy) | none (integrated locally) |
| C4 | pending | - | not run | not run (policy) | none (integrated locally) |
| C5 | pending | - | not run | not run (policy) | none (integrated locally) |
| C6 | pending | - | not run | not run (policy) | none (integrated locally) |
| C7 | pending | - | not run | not run (policy) | none (integrated locally) |
| Final gate | pending | - | `./ci.sh all` @ - | not verified | - |

## Notes

- C3 blocked at its local gate on a stale OpenAPI snapshot and web type mirror, outside its touch list. The chief of staff recorded D20, which gives C3 those two files, and the chapter resumed with them. Recorded in commit 65cb365b.
- C3 also changed `apps/web/src/test/contract/contract.test.ts` and `apps/web/src/features/discovery-admin/components/FlowView/flowFixture.ts`. Both changes are test data or test maps, and both sit outside the C3 touch list. C1 made the same change in 86d90fdf. C4 still owns the components in `FlowView/`.
- The C3 gate ran with the lock-file fallback above. The implementer restored `apps/web/package-lock.json` from HEAD before the gate, so no lock file changed.
