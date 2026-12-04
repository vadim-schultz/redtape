# Card unification - rollout

The chief of staff runs three chapters in a line: C1 changes `AppCard`, C2 moves `DocumentCard` onto it, and R1 releases the loop branch through one pull request into `main`.

## Scheduling matrix

| ID | Chapter | Depends on | Batch | Touches |
| --- | --- | --- | ---: | --- |
| C1 | [AppCard stretched link](chapters/C1-app-card-stretched-link.md) | none | 1 | `apps/web/src/components/data-display/AppCard.tsx`, `apps/web/src/components/data-display/AppCard.test.tsx`, `apps/web/src/components/data-display/CardOverlayLink.tsx`, `apps/web/src/features/candidates/components/CandidateDetailView/NeighbourCard.tsx`, `apps/web/src/features/candidates/components/CandidateDetailView/NeighbourCard.test.tsx`, `apps/web/src/features/documents/components/DocumentDetailView/requirements/RequirementItem.test.tsx` |
| C2 | [DocumentCard on the linked AppCard](chapters/C2-document-card.md) | C1 | 2 | `apps/web/src/features/documents/components/DocumentsListView/DocumentCard.tsx`, `apps/web/src/features/documents/components/DocumentsListView/DocumentCard.test.tsx`, `apps/web/src/features/documents/components/DocumentsListView/DocumentCardHeader.tsx` |
| R1 | [Release and live check](chapters/R1-release.md) | C1, C2 | 3 | none (pull request) |

Execution owner: C1 and C2 run under `chapter-implementer`. R1 runs under `chief-of-staff`.

Each batch holds one chapter, so no two chapters in a batch overlap. The `Touches` sets of C1 and C2 are also disjoint: C1 owns `components/data-display/` and the candidate and requirement files, and C2 owns only `features/documents/components/DocumentsListView/`.

`CardOverlayLink.tsx` and `DocumentCardHeader.tsx` are new files. An implementer creates one only when the size audit of its refactor pass requires it.

## Parallel batches

- Batch 1: C1 alone. It defines the overlay contract and the `label` prop that C2 uses.
- Batch 2: C2 alone. It needs the C1 contract in the loop branch. The two chapters have disjoint paths, but C2 cannot start before C1 is integrated, so they do not run in parallel.
- Batch 3: R1 alone. It is the final gate and it needs both chapters integrated.

No batch holds two chapters. The work package has one dependency line, and the edit is small, so serial execution costs little here.

## Integration order

1. C1 - AppCard stretched link. The chief of staff merges the chapter branch into the loop branch with `--no-ff`, after the chapter gate passes.
2. C2 - DocumentCard on the linked AppCard. The same merge rule.
3. R1 - Release and live check. The loop branch goes to `main` through one pull request.

## Critical path

C1 -> C2 -> R1

## Per-chapter gate

Loop branch: `feat/plans-card-unification`. Release branch: `main`.

The chapter gate command runs from the repository root. It repeats the Web Checks of `ci.sh`, in the same order. It caps the test workers because the workstation is shared.

```bash
(cd apps/web && npm run lint && npm run format:check && npm run typecheck && npm test -- --maxWorkers=8 && npm run build)
```

A chapter passes the gate when all of the following are true:

1. The red tests are committed first. Both the happy and the negative test of each slice fail for the right reason, which is missing behavior. A red test compiles and typechecks before it fails.
2. The narrow verification command in the chapter passes on the chapter branch.
3. The chapter gate command exits 0 on the chapter branch, with the loop branch merged in.
4. The refactor report in the chapter is filled in. It answers each item of the refactor checklist for the containing method or class, including "no change needed".
5. The chief of staff merges the chapter branch into the loop branch with `--no-ff`, and the chapter gate command exits 0 on the loop branch.

Chapters do not push and get no remote CI. The release chapter, R1, runs remote CI once, on the pull request into `main`.

Record the gate as `local gate: <command> @ <sha>`.

## Final gate

Before the release pull request opens, all of the following must be true of the loop branch head:

- C1 and C2 are integrated, and the run ledger shows both as `done`.
- The chapter gate command exits 0 on the head.
- The full `./ci.sh` exits 0 on the head. `./ci.sh` takes no stage argument, and it needs Docker, which this machine has.
- The diff against `main` touches only paths under `apps/web/` and the run ledger of this work package.

The release chapter, R1, runs this gate once. The chief of staff executes it and no implementer does. It runs the local gates on the loop branch head, does the live check in a browser, opens one pull request from the loop branch into `main`, and watches the remote checks. This repository has no release tags and no release workflow, so R1 creates no tag (D10).
