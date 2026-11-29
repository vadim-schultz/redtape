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
| C4 | done | 94c2240c, merged 2aa65943 | `./ci.sh all` @ 2aa65943, exit 0 | not run (policy) | none (integrated locally) |
| C5 | done | 811bfa74, merged beb5b61d | `./ci.sh all` @ beb5b61d, exit 0 | not run (policy) | none (integrated locally) |
| C6 | done | 126351da, merged 0acb52af | `./ci.sh all` @ 0acb52af, exit 0 | not run (policy) | none (integrated locally) |
| C7 | done | f1ed17b2, merged 5c30546c | `./ci.sh all` @ 5c30546c, exit 0 | not run (policy) | none (integrated locally) |
| Final gate | done | 6857123e | `./ci.sh all` @ 6857123e, exit 0 | pending (first push) | pending |

## Notes

- C3 blocked at its local gate on a stale OpenAPI snapshot and web type mirror, outside its touch list. The chief of staff recorded D20, which gives C3 those two files, and the chapter resumed with them. Recorded in commit 65cb365b.
- C3 also changed `apps/web/src/test/contract/contract.test.ts` and `apps/web/src/features/discovery-admin/components/FlowView/flowFixture.ts`. Both changes are test data or test maps, and both sit outside the C3 touch list. C1 made the same change in 86d90fdf. C4 still owns the components in `FlowView/`.
- The C3 gate ran with the lock-file fallback above. The implementer restored `apps/web/package-lock.json` from HEAD before the gate, so no lock file changed.
- C4 was blocked twice at its gate. The first block was a probe stub in six web test files outside its touch list (D23). The second was English fill in the non-English seed files, which the ingest validator rejects (D24). A guard test that assumed no flow request also needed a count, because the probe itself requests the flow route (D25). The gate passed on `2aa65943`.
- **Open for the user before release:** the new flow translations in `de`, `ru`, `tr`, `uk`, `pl` and `ro` were written by an agent. They are not accepted by an operator. `apps/discovery-ingest`'s committed manifest, `review.json`, still records every locale as accepted by a named reviewer on 2026-11-13. A committed manifest test pins those values, so the manifest was not changed. Someone who can review translations must accept the new text, and the manifest test then needs its pins updated.
- C4 fallbacks: the API venv was rebuilt from the `apps/api/uv.lock` pins, installed from pypi.org. `UV_NO_SYNC=1` was set on every gate run. No lock file changed.
- C5 was blocked three times at its gate. The first block was two web test files and a dead fixtures file that import types C5 deletes (D26). The second was the removal of 145 `discovery_admin` keys from the seed and fallback files (D27). The third was the German review list in `docs/operations/crawlers-operator-checklist.md`, which named 81 removed keys. Its structure test then needed a lower minimum and two prefixes dropped, because the removal emptied them (D28). A scratch check showed that the structure test still fails when a surviving listed key is missing. The gate passed on `beb5b61d`.
- C6 was blocked at its gate by two flow tests that compared the flow with removed routes. D30 replaced each comparison with literal values from the seed fixture, and D31 added the schema package to its list. Each literal test was shown to fail when the flow reported a wrong value. The removal deleted 13 admin routes and 11 modules. The gate passed on `0acb52af`.
- Release sync: `main` had five commits that the loop branch lacked, all from the local queue drain plan. They merged into the loop branch as `6857123e`, and `.plans/README.md` merged without a conflict. The gate ran on that head. The release tag is `v0.1.0`, which matches `apps/api/pyproject.toml` and `apps/web/package.json`. No workflow in `.github/workflows` listens for tags, so the tag starts no workflow.
- C7 renamed `docs/operations/admin-tables.md` to `docs/operations/list-query-contract.md` (D32). It removed the sections about removed pages. The final-gate grep matched two negative-path test lists, so D33 and D34 exclude them. C7 also fixed one broken link in `.plans/README.md`, which D13 allows. After the merge, the final-gate grep prints no matches.
- C6 made one empty commit, `126351da`, whose subject names a change that the earlier commits had already made. The history keeps it, since the commit was local and unpushed.
- C5 also deleted two mixed web test files and the test-only `adminRoutesApi.ts`. None of their cases covered the flow page or the menu. The types of removed endpoints also went, which D28 confirms.
