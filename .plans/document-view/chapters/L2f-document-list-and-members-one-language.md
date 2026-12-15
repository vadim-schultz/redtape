---
name: Chapter L2f - One language in the document list and the members
overview: "Makes the document list and the document detail choose one language together. Members join the decision, and the group label and requirement notes carry their text language, so every text in a response agrees."
id: L2f
depends_on: ["L2e"]
touches: ["apps/api/app/features/documents/services/document_cards.py", "apps/api/app/features/documents/services/documents.py", "apps/api/app/features/documents/services/document_read.py", "apps/api/app/features/documents/services/document_links.py", "apps/api/app/features/documents/domain/card.py", "apps/api/app/features/documents/repository.py", "apps/api/app/schema/document/read.py", "apps/api/tests/features/documents/test_document_one_language.py", "apps/api/tests/features/documents/test_document_list_cards.py", "apps/api/tests/features/documents/test_document_detail_parity.py", "apps/api/tests/features/documents/test_document_group_filter.py", "apps/api/app/schema/document/members.py", "apps/api/tests/features/documents/test_document_detail_members.py"]
execution: chapter-implementer
isProject: false
---

# L2f - One language in the document list and the members

**Depends on:** L2e · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

The owner chose full closure on 2026-12-12. After L2f:

- The list card and the detail card agree on one language for the same document. The list no longer keeps the request-locale group label while the detail follows the decision.
- Members join the decision. An English detail never shows a German member, and a German detail never shows an English member.
- The group label and the requirement notes carry `text_locale`, so invariant I3 holds for every text in a response.

The rule is the one from L2c: English when every translated text in the response has an English value; otherwise German throughout. Reuse the documents helpers that L2e added: `text_in()` and `_response_locale()`. The documents domain has its own helpers. It must not import candidates code (I7), so do not import from `apps/api/app/features/candidates/`.

## Read first

- [L2e](L2e-document-detail-one-language.md): the detail decision, `detail_card()`, `_response_locale()`, `_own_text()`, `get_document_detail`.
- [00-architecture.md](../00-architecture.md): I3 and I7.
- The L2e residuals in the run ledger, 2026-12-12.

## Coordination scope

**Edit:** every path in the `touches` frontmatter. Member reads are batched: one query per response, never one per member.

**Do not edit:**

- The candidates feature, except that its helpers may be imported where the rule already allows it.
- The OpenAPI snapshot. The chief regenerates it after your Green change, as in the earlier chapters.
- The run ledger, the rollout, and other chapters.

## Work items

1. **Loop 1: the list agrees with the detail.**
   - Red, happy: `test_list_card_serves_german_group_label_when_one_text_lacks_english` builds a page with one document in a group whose label has no English. It asserts that the list card's group label is German, as the detail's is.
   - Red, negative: `test_list_card_serves_english_when_every_text_is_english` first asserts the group label is English on a page where every text has English, then asserts that the response's language is English. The positive assertion is the anchor, so the test cannot pass on an empty result.
   - Green: the list builds its group label from the same decision the detail uses.
   - Refactor: one decision function for list and detail. Walk the audit over `document_cards.py`.

2. **Loop 2: members join the decision.**
   - Red, happy: `test_detail_serves_german_throughout_when_a_member_lacks_english` builds a detail with two members, one without an English title. It asserts that every member title and the detail text are German.
   - Red, negative: `test_detail_serves_english_when_every_member_has_english` first asserts that a member title is English on a detail where all members have English, then asserts that every text is English.
   - Green: the member titles join the decision, through one batched read of member titles. Remove the per-candidate `pick_i18n` for members in `document_links.py`.
   - Refactor: one batched read in the repository. Name it for what it returns. Walk the audit over `document_links.py`.

3. **Loop 3: I3 for the group label and the requirement notes.**
   - Red, happy: `test_group_label_and_requirement_notes_carry_text_locale` asserts that each group label and each requirement note in a response carries a `text_locale`, equal to the response's decided locale.
   - Red, negative: `test_document_without_group_has_no_group_text_locale` asserts that a document without a group serves no group label and no group `text_locale`. It first asserts the same field on a grouped document, as the anchor.
   - Green: add `text_locale` to the group label and to each requirement note in `schema/document/read.py`, with the value set from the decision.
   - Refactor: one place sets `text_locale` for every text. Walk the audit.

**Tests that change on purpose.** Three existing tests pin the old behaviour, and they are in the touches. Change their assertions only where the new rule requires it, and keep each test's intent:

- `test_document_list_cards.py::test_resolved_card_carries_its_group_label_in_the_locale` pins the request-locale group label. It now follows the decision.
- `test_document_detail_parity.py` (around line 96) asserts exact equality on the group label and the requirement notes. Add the new `text_locale` to the expected values.
- `test_document_group_filter.py` (around line 59) asserts exact equality on the group label. The same change applies.

Record each changed assertion in the commit message, with the reason.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| List agrees | `test_list_card_serves_german_group_label_when_one_text_lacks_english` | `test_list_card_serves_english_when_every_text_is_english` |
| Members | `test_detail_serves_german_throughout_when_a_member_lacks_english` | `test_detail_serves_english_when_every_member_has_english` |
| I3 | `test_group_label_and_requirement_notes_carry_text_locale` | `test_document_without_group_has_no_group_text_locale` |

## Review gate

- Each Red test fails for the stated reason before its Green change.
- The member read is one batched query per response. Show the query count in the test.
- No response has a text without a `text_locale` in its language.
- The changed assertions are listed in the commit messages, each with its reason.
- The OpenAPI snapshot changes only by the `text_locale` fields. The chief regenerates it.

## Out of scope

- Neighbours and jurisdiction names. They keep the L2d rule.
- Candidate pages. They belong to L2c.
- The machine notes and the translation button. They belong to L5a and L5b.

## Verification

```bash
cd apps/api && uv run pytest tests/features/documents -q
flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh
```

Expected: the narrow run passes. The gate exits 0, except for the OpenAPI snapshot, which the chief regenerates. Report `local gate: ./ci.sh @ <sha>`.

## Refactor report

_To be written by the implementer after the refactor pass. State what changed, or "no refactor needed" with the reason._

## Git workflow

- The chief of staff creates the worktree `/mnt/projects/redtape-wt/document-view-l2f` on branch `feat/document-view-l2f` from the loop head.
- Commit the red tests first, then the green change, then the refactor.
- Run the narrow command, then the local gate. Report the gate result.
- Do not push and do not open a pull request. Do not change lock files.
- The chief of staff merges the branch into the loop branch with `git merge --no-ff`.
