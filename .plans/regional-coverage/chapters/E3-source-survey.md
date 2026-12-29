---
name: Chapter E3 - Source survey
overview: "Record which further public sources may be read, with their terms, before any of them is crawled."
id: E3
depends_on: [R2]
touches: ["docs/discovery/"]
execution: chapter-implementer
isProject: false
---

# E3 - Source survey

**Depends on:** R2 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

**Provisional.** The scope depends on results that do not exist yet. Before this chapter starts, the chief of staff
revises it with those results and shows the user the change.

## Goal

`docs/discovery/source-survey.md` lists each candidate source with its terms, its `robots.txt` rule, its format, its
size and a verdict: accept, ask or reject.

## Read first

- [00-architecture.md](../00-architecture.md): Purpose and Invariants. If this chapter and the architecture disagree,
  the architecture wins.
- `docs/discovery/government-data-sources.md`.

## Coordination scope

**Add:**

- `docs/discovery/source-survey.md`

**Edit:**

- `docs/discovery/government-data-sources.md`, one link to the survey.

**Do not edit:**

- Code, workflows and settings.

## Work items

1. For each source (FIM, XRepository, state law portals, open-data portals, municipal statutes, sector registers), read
   `robots.txt` first and the terms second. Use a generic client name. Do not send a name, an email address or the
   project name.
2. When `robots.txt` or the terms forbid automated reading, stop for that source and mark it `reject`.
3. Make no request to `fimportal.de`. Its `robots.txt` blocks AI crawlers. Judge FIM from other published pages.
4. Record for each source: owner, licence, format, size, what it adds to a page, and the verdict. Cite each URL with
   the date it was read.
5. Propose one chapter for each accepted source. Write no such chapter here.

No code changes, so no red test.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Survey rows | Each source has a licence, a `robots.txt` rule, a cited URL and a verdict | Unknown terms: the verdict is `ask`, never `accept`. |

## Review gate

- Each `accept` cites terms that allow automated reading.

## Out of scope

- Crawling and loading a source. A later chapter owns each one.

## Verification

```bash
# Run from the repository root.
git diff --stat feat/regional-coverage -- docs/discovery
./ci.sh
```

Expected: changes under `docs/discovery/` only. `./ci.sh` exits 0.

## Refactor report

_<WHAT THE REFACTOR PASS CHANGED, OR "no refactor needed" WITH THE REASON>_

## Git workflow

- Check out the loop branch with `git checkout feat/regional-coverage`.
- Create the chapter branch with `git checkout -b feat/regional-coverage-e3`.
- Commit the red tests first, then the green change.
- Run `./ci.sh` on the chapter branch. It passes when it exits 0.
- Do not push, and do not open a pull request.
- The chief merges the chapter branch into the loop branch with `git merge --no-ff`.
