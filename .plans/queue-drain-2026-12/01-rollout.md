# Queue drain to full coverage - rollout

The chief of staff runs batches 0 to 5 in order. Code chapters run in parallel in their own worktrees. Operations chapters run in the session, one dispatch at a time. Operations chapters that come after the release run only after R1 is merged.

## Scheduling matrix

| ID | Chapter | Depends on | Batch | Touches |
| --- | --- | --- | ---: | --- |
| C0 | Preflight and baseline | none | 0 | none (run ledger and external reads) |
| C1 | Kind filter for the transient requeue | none | 1 | `apps/api/app/schema/discovery/machine.py`, `apps/api/app/features/discovery/machine_controller.py`, `apps/api/app/features/discovery/service.py`, `apps/api/app/features/discovery/task_queue.py`, `apps/api/app/features/discovery/repository/tasks.py`, `apps/api/app/features/discovery/repository/task_clauses.py`, `apps/api/tests/test_discovery_task_requeue.py`, `docs/operations/discovery-online.md` |
| C2 | Separate model variable for translation | none | 1 | `.github/workflows/discovery-translate.yml`, `apps/api/tests/test_discovery_operations_runbook.py`, `docs/operations/translation-engines.md` |
| C3 | Translation quality gate per locale | C0 | 1 | none (run ledger and probe folder) |
| C4 | Categorisation drain under the llama model | C0 | 1 | none (run ledger and external drain) |
| R1 | Early release of C1 and C2 | C1, C2 | 2 | none (pull request) |
| C5 | Translation drain through the llm tail | C3, R1 | 3 | none (run ledger, GitHub variable, Render setting by the user) |
| C6 | Screenshot drain for new mentions | C4, R1 | 3 | none (run ledger and external drain) |
| C7 | Embedding drain | C5 | 4 | none (run ledger and external drain) |
| C8 | Coverage verification and final ledger | C4, C5, C6, C7 | 5 | none (run ledger and read-only database aggregates) |

## Parallel batches

- **Batch 0:** C0 alone. It reads the baseline and creates the loop branch, so every later chapter starts from a verified state.
- **Batch 1:** C1, C2, C3 and C4.
  - C1 and C2 are safe in parallel. C1 touches only `apps/api` and `docs/operations/discovery-online.md`. C2 touches the `.github` workflow, `docs/operations/translation-engines.md` and `apps/api/tests/test_discovery_operations_runbook.py`. The two sets do not overlap.
  - C3 and C4 touch no repository code. They both write `run-ledger.md`, so the chief of staff serialises those writes. They run one after the other, not together.
- **Batch 2:** R1 alone. It needs C1 and C2 integrated into the loop branch. It opens a pull request into `main`, and the user confirms the merge (D8).
- **Batch 3:** C5 and C6. Both are drains that need the neuron or browser ledger. The chief of staff runs C5 first, because it gates the translation work. C6 runs after C5 has reached a steady state, or after C5 stops.
- **Batch 4:** C7 alone. It needs the translations from C5.
- **Batch 5:** C8 alone. It is the final measurement.

## Integration order

1. C1 - Kind filter for the transient requeue. The chief of staff merges the worktree branch into the loop branch with `--no-ff`, after the local gate passes.
2. C2 - Separate model variable for translation. The same merge rule.
3. R1 - Early release. The loop branch goes to `main` through one pull request, after the user confirms it.
4. C0, C3, C4, C5, C6, C7 and C8 change no repository code. They run after C0 and after R1, as their batches show.

## Critical path

C1 -> R1 -> C5 -> C7 -> C8

The longest path has one manual gate, D7 (the Render tail variable), and one user confirmation, D8 (the release merge). Both are recorded in `gaps-and-decisions.md`.

## Worktrees

| Path | Branch | Use |
| --- | --- | --- |
| `/mnt/projects/redtape-queue-drain` | `feat/queue-drain-2026-12` | Loop branch. Merges and the release. |
| `/mnt/projects/redtape-wt-C1` | `feat/requeue-kind-filter` | C1 implementation. Removed after its merge. |
| `/mnt/projects/redtape-wt-C2` | `feat/translate-model-variable` | C2 implementation. Removed after its merge. |

The main checkout at `/mnt/projects/redtape` stays on `main`, untouched, because another agent has used it before.

## Per-chapter gate

**For code chapters (C1, C2):** a chapter passes when all of these are true:

1. The red tests are committed, and they fail for the right reason. The failure text is in the chapter.
2. The verification commands in the chapter pass on the chapter branch.
3. The local gate `./ci.sh` passes on the chapter branch, with the loop branch merged in.
4. The refactor report is filled in, with the audit result for each check.
5. The chief of staff merges the chapter branch into the loop branch with `--no-ff`, and the local gate passes on the loop branch.

**For operations chapters (C0, C3 to C8):** a chapter passes when its acceptance check in its own file is met, and when every dispatch, probe and variable change is recorded in `run-ledger.md`, with its run id, stop reason and cost.

## Final gate

The suite is complete when all of these hold:

1. R1 is merged into `main`, and the live endpoint accepts `kinds` (R1 step 8).
2. C8 has recorded every acceptance row of the plan as met. The only standing open reason is D6, the 34 unclassified render failures.
3. The run ledger records the final state, the spend, and every run.

The release chapter R1 runs once, before the operations chapters. That is the one deviation from the template, which expects the release chapter last. The reason is that C5 needs the workflow change on `main` before it can dispatch.
