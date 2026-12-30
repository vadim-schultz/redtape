---
name: Chapter N3 - Dashboard limits
overview: "Remove the allotment meters, headroom notes, spend panels, storage cap and their strings from the web app."
id: N3
depends_on: [N2]
touches: ["apps/web/", "apps/api/scripts/seed_data/translations/"]
execution: chapter-implementer
isProject: false
---

# N3 - Dashboard limits

**Depends on:** N2 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

The admin flow page renders the API response of N2. It shows no allotment, no headroom, no spend and no storage cap.
No web string names an allotment or a headroom.

## Read first

- [00-architecture.md](../00-architecture.md): Invariant I6. If this chapter and the architecture disagree, the
  architecture wins.
- [01-rollout.md](../01-rollout.md): Per-chapter gate.
- [gaps-and-decisions.md](../gaps-and-decisions.md): N-2.

## Coordination scope

The web strings are seeded from `apps/api/scripts/seed_data/translations/`. The files in `apps/web/src/i18n/fallback/`
are byte-for-byte copies, and `fallback.test.ts` checks this. So this chapter must also edit the seven seed files.
C2 does not touch them.

Paths below start at `apps/web/src/` unless they name another root. `DA` is `features/discovery-admin`.

**Add:**

- None.

**Delete:**

- `DA/components/FlowView/`: `FlowAllotmentStrip.tsx`, `FlowAllotmentStrip.test.tsx`, `FlowAllotmentMeter.tsx`,
  `FlowSpendBar.tsx`, `FlowHeadroomCallout.tsx`, `FlowHeadroomCallout.test.tsx`
- `DA/components/coverage/BudgetMeter.tsx`
- `DA/utils/nearsStorageCap.ts`

**Edit:**

- `DA/components/FlowView/`: `FlowView.tsx`, `FlowStageCard.tsx`, `FlowDetailPanel.tsx`, `FlowArtifacts.tsx`,
  `FlowBoard.tsx`, `FlowList.tsx`, `flowFixture.ts`
- `DA/components/FlowView/`: `FlowView.test.tsx`, `FlowStageCard.test.tsx`, `FlowDetailPanel.test.tsx`,
  `FlowArtifacts.test.tsx`
- `DA/types/`: `flow.ts`, `values.ts`, `coverage.ts`
- `DA/utils/`: `flowModel.ts`, `flowLabels.ts`, `flowGroups/artifactGroups.ts`
- `DA/services/discoveryAdminApi.ts` (docstring), `DA/routes.test.tsx`
- `app/routes.discoveryAdmin.test.tsx`, `app/queryKeys.ts`
- `test/contract/contract.test.ts`
- `i18n/fallback/`: `de.json`, `en.json`, `pl.json`, `ro.json`, `ru.json`, `tr.json`, `uk.json`, `fallback.test.ts`
- Amendment: `apps/api/scripts/seed_data/translations/`: the seven locale files with the same names

**Do not edit:**

- `test/contract/openapi.schemas.json`: the export script writes it. N2 owns the change.
- `apps/api/scripts/seed_data/translations/review.json`: the locale states do not change.
- `apps/discovery-ingest/`, `apps/api/app/features/discovery/`, `apps/api/tests/`, `docs/operations/`: C2 owns them.

## Work items

### 0. Check what N2 left

Run these commands from the repository root. Stop and report to the chief of staff if a result differs.

```bash
git grep -nE 'FlowAllotmentRead|FlowHeadroomRead|object_store_max_bytes' -- apps/api/app  # prints nothing
git grep -nE 'artifacts\.(budget_|stored_of_cap|stored_nearly_full)' -- docs/operations  # prints nothing
git grep -n 'budget_stopped' -- apps/web/src/test/contract/openapi.schemas.json       # prints the stage state
```

The second check matters. `apps/api/tests/test_crawlers_docs_structure.py` fails when the operator checklist names a
string key that no longer exists. N2 removes those names from the checklist.

In a fresh worktree, install the web packages. From `apps/web`, run
`../../scripts/npm.sh install --foreground-scripts --no-audit --no-fund`. Revert any change to `package-lock.json`.

### 1. The flow page has no allotment, headroom or spend

- **Red, fixture:** remove `allotments` and `unused_headroom` from `flowFixture()`. Delete the two strip and callout
  test files. Delete the headroom test in `FlowView.test.tsx` and the two spend tests in `FlowDetailPanel.test.tsx`.
- **Red, happy** (`FlowView.test.tsx`, "a flow response without allotment fields renders the stages and the detail"):
  render the fixture and select "Render". The detail shows "Ready: 12" and "Stop reason: time budget". It fails now
  with a `TypeError`, because the view reads `flow.allotments` and `flow.unused_headroom`.
- **Red, negative** (same file, "allotment fields in a response draw no meter, no note and no spend"): spread a legacy
  object with `allotments` and `unused_headroom` into the fixture. Give it one `browser_seconds` allotment and one
  headroom entry. Select "Render". Assert that there is no "Allotments" group, no `note`, no `progressbar`, no
  "Spend in the last 24 h" and no "This stage draws on no free allotment.".
- **Green:**
  - Delete the strip, meter, spend bar, headroom callout and `BudgetMeter.tsx`.
  - Remove their use from `FlowView`, `FlowStageCard` and `FlowDetailPanel` (`SpendSection`).
  - Remove `STAGE_ALLOTMENT`, `allotmentOf` and `FlowCard.allotment` from `flowModel.ts`.
  - Remove `flowResourceLabel` and `flowRunStageLabel` from `flowLabels.ts`.
  - Remove `FlowAllotment`, `FlowHeadroom` and the two response fields from `types/flow.ts`. Remove `FLOW_RESOURCES`
    and `FlowResource` from `types/values.ts`.
  - In `contract.test.ts`, remove what is left of the allotment and headroom maps, imports and assertions. Remove any
    `Omit<...>` that N2 added for the two fields.
  - Remove the two fields from the stubs in both route tests.
  - Remove the unused `queryKeys.discoveryAdmin.budgets`.
  - Update the docstrings that name an allotment or spend.
- **Refactor:** `FlowCard` now wraps only a stage. Replace it with `FlowStage`, delete `flowCards`, and rename
  `orderedCards` to `orderedStages`. Update `FlowBoard`, `FlowList`, the two components and their tests. In
  `FlowDetailPanel`, consider one component for the state and queue lines and one for the last-run lines.

### 2. The artifact table has no storage cap

- **Red, happy** (`FlowArtifacts.test.tsx`, "the total row shows the stored size alone"): the text of the "Total
  stored" row is `Total stored86 KB`. It fails now, because the cell reads "6 KB of 8 GB".
- **Red, negative** (same file, "a full store with a legacy cap draws no badge and no cap"): set `total_bytes` to
  `8 * 1024 ** 3` and spread `{ bytes_cap: 8589934592 }` into the artifacts. The table contains neither "Nearly full"
  nor "of 8 GB".
- **Green:** in `artifactGroups.ts`, build the size cell with `plain(formatBytes(...))`. Delete `storageCell` and
  `nearsStorageCap.ts`. Remove `bytes_cap` from `DiscoveryArtifactCoverage`, `flowFixture()` and the test data.
  Update the docstrings of `artifactsGroup` and `FlowArtifacts`.
- **Refactor:** check `storedTotalRow` for length and one concern. Check that `formatBytes` still has a caller.

### 3. The strings

Removed keys, all under `discovery_admin.`:

- `artifacts.`: `budget_usage`, `budget_exhausted`, `budget_r2_class_a`, `budget_r2_class_b`,
  `budget_browser_seconds`, `budget_neurons`, `budget_actions_minutes`, `budget_azure_translator_chars`,
  `stored_of_cap`, `stored_nearly_full`
- `flow.`: `spend_title`, `spend_none`, `spend_row`, `headroom`, `strip_label`, `period`,
  `run_stage.worker_drain`, `run_stage.embed`, `run_stage.translate`, `run_stage.snapshot_translate`

The `budget_stopped` state stays, because a provider quota still stops a drain. Only its words change. Keep
`flow.stop_reasons.*`, because stored runs hold those reasons.

New values (`flow.detail_empty`, `flow.state.budget_stopped.label` and `.description`,
`flow.state.throttled.description`):

| Locale | `detail_empty` | `label` | `description` | `throttled.description` |
| --- | --- | --- | --- | --- |
| en | Select a stage to see its last run and its failures. | Quota stopped | The stage stopped on a provider quota, and ready work waits. | Ready work is left, but the last run stopped on its clock or a rate limit. |
| de | Wählen Sie eine Stufe, um ihren letzten Lauf und ihre Fehler zu sehen. | Kontingent erschöpft | Die Stufe wurde durch ein Anbieter-Kontingent gestoppt, und bereite Arbeit wartet. | Bereite Arbeit ist vorhanden, der letzte Lauf endete aber an seiner Uhr oder einem Ratenlimit. |
| pl | Wybierz etap, aby zobaczyć jego ostatni przebieg i błędy. | Wyczerpany limit | Etap zatrzymał się na limicie dostawcy, a gotowa praca czeka. | Gotowa praca czeka, ale ostatni przebieg zakończył się przez zegar lub limit częstotliwości. |
| ro | Selectați o etapă pentru a vedea ultima rulare și erorile. | Cotă epuizată | Etapa s-a oprit la cota furnizorului, iar lucrul pregătit așteaptă. | Există lucru pregătit, dar ultima rulare s-a oprit din cauza ceasului sau a unei limite de rată. |
| ru | Выберите этап, чтобы увидеть его последний запуск и ошибки. | Квота исчерпана | Этап остановился на квоте провайдера, а готовая работа ждёт. | Есть готовая работа, но последний запуск остановился по таймеру или из-за ограничения частоты. |
| tr | Son çalışmayı ve hataları görmek için bir aşama seçin. | Kota doldu | Aşama sağlayıcı kotasında durdu ve hazır iş bekliyor. | Hazır iş var, ancak son çalışma saat veya hız sınırı nedeniyle durdu. |
| uk | Виберіть етап, щоб побачити його останній запуск і помилки. | Квоту вичерпано | Етап зупинився на квоті провайдера, а готова робота чекає. | Є готова робота, але останній запуск зупинився через годинник або обмеження частоти. |

- **Red, happy** (`fallback.test.ts`, "names a provider quota, not an allotment, in %s"): for `en` and `de`, the
  bundle holds the four new values.
- **Red, negative** (same file, "holds no removed meter key in the seed of %s"): for each locale in `SEED_LOCALES`,
  `Object.keys(readSeed(locale))` contains none of the removed keys. Do not use `not.toHaveProperty(key)` with a dotted
  key. It reads the dots as a path, so it always passes on a flat bundle.
- **Red, list:** remove the removed keys from `ARTIFACT_KEYS`.
- **Green:** edit the seven seed files. Then copy them to the web:

```bash
for l in de en pl ro ru tr uk; do cp apps/api/scripts/seed_data/translations/$l.json apps/web/src/i18n/fallback/$l.json; done
```

- **Refactor:** no production code changes. Confirm that the two new tests share `readSeed` and `SEED_LOCALES`.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Flow page | a flow response without allotment fields renders the stages and the detail | allotment fields in a response draw no meter, no note and no spend |
| Artifact table | the total row shows the stored size alone | a full store with a legacy cap draws no badge and no cap |
| Strings | names a provider quota, not an allotment, in %s | holds no removed meter key in the seed of %s |

## Review gate

- The diff holds no file outside `apps/web/` and `apps/api/scripts/seed_data/translations/`.
- `openapi.schemas.json`, `review.json` and `package-lock.json` are unchanged.
- The seven fallback files equal the seed files.
- No new test uses `not.toHaveProperty` with a dotted key.

## Out of scope

- The budget ledger, its routes, the flow response, `object_store_max_bytes`, the operator checklist and the other
  runbooks. N2 owns them.
- Ingest budgets and stop paths. N1 owns them.
- Old rows of the removed keys in `ui_translation`. The seed only upserts. Nothing reads these rows.

## Verification

Run one local gate at a time, because `./ci.sh` recreates the test databases. A fresh worktree needs `uv venv` in
`apps/api` and in `apps/discovery-ingest`.

```bash
# Run from the repository root.
npm --prefix apps/web run typecheck
npm --prefix apps/web test
git grep -niE 'allotment|headroom|nearsStorageCap|BudgetMeter|FlowSpendBar|flowResourceLabel|bytes_cap|budget_usage' \
  -- apps/web/src ':!*.test.ts' ':!*.test.tsx' ':!apps/web/src/test/contract/openapi.schemas.json'
for l in de en pl ro ru tr uk; do cmp apps/api/scripts/seed_data/translations/$l.json apps/web/src/i18n/fallback/$l.json; done
./ci.sh
```

Expected: the type check and the tests pass. `git grep` prints nothing and exits 1. `cmp` prints nothing. `./ci.sh`
exits 0.

## Refactor report

Each loop has its own red, green and refactor commits. The data-design gate does not apply: the chapter changes no
collection, schema, flow, cache, event, retry path or migration.

### Flow page (red `455ae7e3`, green `5d7a174c`, refactor `a4526c6e`)

- Smells found in `FlowView/` and `utils/flowModel.ts`, before the edit:
  - `FlowCard` wrapped one stage and held no other field. Evidence: after the green change its only field is `stage`.
    Refactoring: replace `FlowCard` with `FlowStage`, and rename the props `card` to `stage` in `FlowBoard`, `FlowList`,
    `FlowStageCard` and `FlowDetailPanel`.
  - `flowCards` only mapped `flow.stages` to that wrapper. Refactoring: delete it.
  - `orderedCards` returned stages, not cards. Refactoring: rename it to `orderedStages`.
  - `FlowDetailPanel` mixed the state and queue lines with the last-run lines in one body of 12 children. Refactoring:
    extract `StateAndQueueLines` and `LastRunLines`.
- The narrow suite ran after each of the three steps and stayed green: discovery-admin 124 tests after the wrapper
  step, FlowView and utils 68 tests after the rename, discovery-admin 124 tests after the extraction.
- Not changed: `FlowView` (its layout memo and its empty and error branches), `FlowStageCard` (`TaskCount` and the
  button), `FlowRunLines`, and `FlowBoard.cardNode`. Each has one concern and no branch to replace.

### Artifact table (red `220772ec`, green `bc406eb5`, refactor `b1f92bc3`)

- The green change removed the storage cap branch of `storageCell` and the helper `nearsStorageCap`. That is a removal,
  not a refactoring.
- Smell: `storedTotalRow` summed the file counts and built the row. Refactoring: extract `storedFileCount`.
- `formatBytes` keeps two callers: `kindRows` and `storedTotalRow`.
- Not changed: `kindRows` and `lastRunGroup`. Neither had a second concern.

### Strings (red `ed140148`, green `4f58603a`)

- No production code changed, as the chapter requires. The new tests in `fallback.test.ts` use the existing helpers:
  the negative path uses `readSeed` and `SEED_LOCALES`, and the happy path uses `fallbackBundle`. No helper is repeated.
- Not changed: the repeated `it` blocks of `fallback.test.ts` that predate this chapter. They are outside the change.

### Outside the chapter's list

- `features/discovery-admin/containers/DiscoveryFlowPage.test.tsx` held the two removed response fields in its stub.
  It is inside `touches`, so the fields came out in the same green commit as the others.

## Git workflow

- Check out the loop branch with `git checkout feat/regional-coverage`. Pull it only when it tracks an upstream.
- Create the chapter branch with `git checkout -b feat/regional-coverage-n3`.
- Commit the red tests first, then the green change.
- Run `./ci.sh` on the chapter branch. It passes when it exits 0.
- Do not push, and do not open a pull request. Remote CI runs once, on the release pull request.
- The chief merges the chapter branch into the loop branch locally, with `git merge --no-ff`.
