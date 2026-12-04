# Card unification - run ledger

The chief of staff fills in this table as each chapter is integrated into `feat/plans-card-unification`.

## Chapter status

| Chapter | Status | Commit | Local gate | Remote CI | Pull request |
| --- | --- | --- | --- | --- | --- |
| C1 | done | chapter `86d06094`, merged `8c3fec62` | chapter `86d06094` exit 0; loop `8c3fec62` exit 0 | not run (policy) | none (integrated locally) |
| C2 | done | chapter `9dabeff1`, merged `a6838897` | chapter `9dabeff1` exit 0; loop `a6838897` exit 0 | not run (policy) | none (integrated locally) |
| Final gate | gates green, live check not verified | loop head `a6838897` | chapter gate `a6838897` exit 0; `./ci.sh` `a6838897` exit 2 at discovery-ingest (see notes); discovery-ingest stage re-run by fallback exit 0 | pending (release pull request) | pending |

## Notes

- Implementation order: C1 (one implementer, serial batch 1).
- Integration order: C1 merged into the loop branch with `--no-ff` as `8c3fec62`. C2 is next.
- Plan deviation, C1: `NeighbourSection.test.tsx` was outside the C1 touches list, and the rollout review gate said it passes without edits. Its ingress test searched text inside the overlay link, which I2 keeps empty. The chief of staff authorized one test-only change to scope those queries to the card root (commit `86d06094`). No assertion was weakened.
- Intermediate commit `33ef6aac` leaves three `RequirementItem` name queries failing. `dd75f85c` restores them. The chain is green at `dd75f85c` and later.
- Preflight, C1: `./ci.sh unit` does not exist in this repository (`ci.sh` takes no stage argument). The chapter gate on the clean base served as the baseline, and it exited 0.
- Implementation order, C2: after C1, one implementer, serial batch 2. Chapter branch `feat/card-unification-c2-document-card`, commits `5afa5edd`, `fa0ad992`, `98c94467` (extracted `DocumentCardHeader`), `9dabeff1`.
- Integration order, C2: merged into the loop branch with `--no-ff` as `a6838897`. The chapter gate passed on the loop head: 176 test files, 1041 tests.
- Lift-rule proof, C2: removing the lift rule fails the chip test and the AppCard control test. The untagged-card negative test counts links and buttons, so it does not depend on the rule. It failed when a scratch `<a>` was added inside `DocumentCard`. Both scratch edits were restored.
- Full gate, `./ci.sh` on `a6838897`: exit 2 at `discovery-ingest`. Cause: `apps/discovery-ingest/uv.lock` names `pypi.packages.rsint.net`, which does not resolve on this machine, and no corporate registry is set in the environment. The API stage passed (2290 passed, 29 skipped, 2 xfailed), and so did the web, skill and actions stages.
- Fallback, discovery-ingest: per the repo rules, the lock was exported with `uv export --frozen` to a scratch file, installed from `https://pypi.org/simple`, and the four stage commands ran from `.venv/bin`. Result: ruff format and check pass, mypy finds no issues in 359 files, pytest passes 2740 tests. Exit 0. No lock file changed.
- Local DB: `./ci.sh` ran with `COMPOSE_PROJECT_NAME=redtape` so it reaches the running Postgres container. It recreates only the `redtape_migrations` and `redtape_pytest` databases. No other test run was active.
- Live check (R1): not verified. No browser tool is available in this session (O1). The checklist goes to the user.
- Conflicts and failures: C1 gate failed on `NeighbourSection.test.tsx` (above). Resolved by the authorized change.
- Remote runs on the release pull request: 0 at this entry. The release pull request is the only remote run.
