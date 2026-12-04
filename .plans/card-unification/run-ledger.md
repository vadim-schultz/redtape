# Card unification - run ledger

The chief of staff fills in this table as each chapter is integrated into `feat/plans-card-unification`.

## Chapter status

| Chapter | Status | Commit | Local gate | Remote CI | Pull request |
| --- | --- | --- | --- | --- | --- |
| C1 | done | chapter `86d06094`, merged `8c3fec62` | chapter `86d06094` exit 0; loop `8c3fec62` exit 0 | not run (policy) | none (integrated locally) |
| C2 | pending | none | none | not run (policy) | none (integrated locally) |
| Final gate | pending | none | none | not verified | none |

## Notes

- Implementation order: C1 (one implementer, serial batch 1).
- Integration order: C1 merged into the loop branch with `--no-ff` as `8c3fec62`. C2 is next.
- Plan deviation, C1: `NeighbourSection.test.tsx` was outside the C1 touches list, and the rollout review gate said it passes without edits. Its ingress test searched text inside the overlay link, which I2 keeps empty. The chief of staff authorized one test-only change to scope those queries to the card root (commit `86d06094`). No assertion was weakened.
- Intermediate commit `33ef6aac` leaves three `RequirementItem` name queries failing. `dd75f85c` restores them. The chain is green at `dd75f85c` and later.
- Preflight, C1: `./ci.sh unit` does not exist in this repository (`ci.sh` takes no stage argument). The chapter gate on the clean base served as the baseline, and it exited 0.
- Live check (R1): not verified. No browser tool is available in this session (O1). The checklist goes to the user.
- Conflicts and failures: C1 gate failed on `NeighbourSection.test.tsx` (above). Resolved by the authorized change.
- Remote runs on the release pull request: 0.
