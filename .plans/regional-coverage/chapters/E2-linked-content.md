---
name: Chapter E2 - Linked content
overview: "Store the forms, information sheets, legal-basis pages and online-service pages that services link to."
id: E2
depends_on: [L2]
touches: ["apps/discovery-ingest/", "apps/api/", "docs/operations/"]
execution: chapter-implementer
isProject: false
---

# E2 - Linked content

**Depends on:** L2 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

**Provisional.** The scope depends on results that do not exist yet. Before this chapter starts, the chief of staff
revises it with those results and shows the user the change.

## Goal

Each link of a service description has a stored copy in R2 or a recorded reason why it has none, and a page links to
both the source and the copy's metadata.

## Read first

- [00-architecture.md](../00-architecture.md): Invariants I3, I6 and I7. If this chapter and the architecture disagree,
  the architecture wins.
- The L2 report: the count of links by type and host.

## Coordination scope

**Add:**

- To be named when the chapter is revised.

**Edit:**

- `apps/discovery-ingest/`, `apps/api/`, `docs/operations/`

**Do not edit:**

- `apps/web/`.

## Work items

1. **Inventory.** Count the links of the loaded services by type, host and content type. Show the user the hosts.
2. **Fetch.** Red: a permitted link is stored once, by content hash; a link that `robots.txt` forbids is not fetched and
   records the reason. Green: extend the existing `fetch_url` path and object store. Refactor: one adapter for each
   content type when there are more than two.
3. **Metadata.** Red: the item API returns each link with its fetch state; an unknown item answers 404. Green: the
   smallest column or table. Refactor: keep the route in `features/items/`.
4. **Runbook.** Record the command, the spacing and the storage growth.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Fetch | A permitted file is stored once | A forbidden or oversized file is not stored, and the reason is recorded |
| API | An item lists its links with their state | An unknown item answers 404 |

## Review gate

- Request spacing, `robots.txt` and the per-request size limit still apply.
- No third-party file is committed to the repository.

## Out of scope

- Text extraction from the stored files, and new sources.

## Verification

```bash
# Run from the repository root.
./ci.sh
```

Expected: exit 0.

## Refactor report

_<WHAT THE REFACTOR PASS CHANGED, OR "no refactor needed" WITH THE REASON>_

## Git workflow

- Check out the loop branch with `git checkout feat/regional-coverage`.
- Create the chapter branch with `git checkout -b feat/regional-coverage-e2`.
- Commit the red tests first, then the green change.
- Run `./ci.sh` on the chapter branch. It passes when it exits 0.
- Do not push, and do not open a pull request.
- The chief merges the chapter branch into the loop branch with `git merge --no-ff`.
