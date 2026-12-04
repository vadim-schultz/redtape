# Card unification - gaps and decisions

## Decided

| ID | Decision | Reason | Chapters affected |
| --- | --- | --- | --- |
| D1 | `AppCard` uses a stretched link for every linked card. The card root is a `div`, and an empty overlay `<a>` covers it. | The document card holds links and a button, which cannot sit inside an `<a>`. One mechanism in one component avoids a mode switch. A real anchor keeps Ctrl-click, "open in new tab" and the URL in the status bar. | C1, C2 |
| D2 | `label` is an optional prop of `AppCard`. Without it, `aria-labelledby` points at the card body. | Cards that already use `AppCard to` keep their accessible name, so no source change is needed in `SuggestionCard`, `RequirementItem` and `NewRequirementPayloadView`. | C1, C2 |
| D3 | The overlay covers the score rings and the text. The native `title` tooltip on `ScoreRing` no longer shows on document cards. | The user wants the card body to be the click target. The ring label stays in `aria-label`, and the percentage stays visible. The user may overturn this decision. | C2 |
| D4 | Text inside a linked card cannot be selected by dragging. | The candidate cards already behave this way, and the user wants that behavior everywhere. | C1, C2 |
| D5 | The chapter gate is the web stage of `ci.sh`, run from `apps/web`. The full `./ci.sh` runs once, as the final gate. | The change is web-only, so the API and ingest stages of `ci.sh` cannot be affected. The workstation is shared, so the test workers are capped. | C1, C2, R1 |
| D6 | Loop branch `feat/plans-card-unification`. Plan folder `.plans/card-unification/`. | Matches the naming of earlier work packages. | all |
| D7 | The work package reaches `main` through a docs-only pull request, opened and merged on the user's request before C1 starts. | The git model needs the plan documents on the release branch. The user asked for the pull request on 2026-12-04. | all |
| D8 | Out of scope: skeletons, labels for the other linked cards, tooltips and any API change. | They are not part of the request, and D2 makes them unnecessary. | all |
| D9 | `AppCardProps` grows from three props to four (`to`, `state`, `label`, `children`). This is accepted. | The limit in `apps/web/CLAUDE.md` is "about 3". A fourth optional prop does not justify a new `link` object. A fifth prop would. | C1 |
| D10 | R1 creates no release tag. | The repository has no tags and no release workflow. The release template's tag step does not apply. | R1 |
| D11 | The work package does not change `package-lock.json`. An implementer reverts any lock change that an install makes. | The project rule forbids committing a lock file that points at another registry. Packages come from the public registry only. | C1, C2 |

## Open

| ID | Question | Owner | Blocks | Default if unanswered |
| --- | --- | --- | --- | --- |
| O1 | Does the session have a browser tool for the live check in R1, and does `/documents` need a login in the local dev server? | Chief of staff | R1 step 2 | Hand the checklist in R1 to the user, and record the result as `not verified` in the run ledger. |
| O2 | How does `apps/web` reach `redtape.cc` after the merge? No workflow in this repository deploys it. | User | none | Assume nothing. After the merge, ask the user to run the R1 checklist on `https://redtape.cc/documents` and on a candidate page. |
