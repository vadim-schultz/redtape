---
name: Chapter R2 - Release 2: documents
overview: "Merge the registry, the linking worker, the pages and their translation into main."
id: R2
depends_on: [D1, D2, D3a, D3b, D4a, D4b, D4c]
touches: []
execution: chief-of-staff
isProject: false
---

# R2 - Release 2: documents

**Depends on:** D1, D2, D3a, D3b, D4a, D4b · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

`main` holds the code that builds pages. The public site does not change, because `DOCUMENTS_SOURCE` stays
`resolved`.

## Read first

- [00-architecture.md](../00-architecture.md): Invariants and Cutover. If this chapter and the architecture disagree,
  the architecture wins.
- [01-rollout.md](../01-rollout.md): the per-chapter gate and the final gate.
- [gaps-and-decisions.md](../gaps-and-decisions.md): N-11 to N-13 and O-5.
- The chief-of-staff git model, sections Local gate and Release, and the host workflow, section Release pull request.

## Coordination scope

**Add:**

- None.

**Edit:**

- None. The chief of staff records the result in the run ledger.

**Do not edit:**

- Every chapter file and every chapter branch.

## Work items

The chief of staff runs every step, from the repository root. No implementer runs this chapter.

1. Confirm that the run ledger rows D1, D2, D3a, D3b, D4a, D4b show `done`, and that the final gate of the rollout holds.
2. Check out the loop branch with `git checkout feat/regional-coverage` and confirm that its working tree is clean.
3. Run the local gate on the loop branch head with `./ci.sh`. Record `local gate: ./ci.sh @ <sha>` in the run
   ledger. Stop when it fails.
4. Run the end-to-end check below on a local stack. Record the result. Stop when it fails.
5. Confirm that `gh run list --status in_progress` and `gh run list --status queued` show no discovery run, and
   that `systemctl --user is-active redtape-s12-backfill` does not print `active`. The merge redeploys the API.
6. Count the open harvest tasks in production, read-only, with the `ro_sql` helper of L1:
   `SELECT count(*) FROM discovery_task WHERE kind = 'harvest_payload' AND status IN ('pending', 'claimed')`.
   The new code has no handler for these tasks, and the crawl carries the entries. Merge only at 0. Drain open
   tasks with the old code first, or get the owner's go-ahead to leave them unclaimed.
7. Tell the user that the merge deploys the API, adds tables, and stops new candidates from required entries. Ask
   for a go-ahead. Stop without it.
8. Push the loop branch with `git push -u origin feat/regional-coverage`.
9. Open the pull request with `gh pr create --base main --head feat/regional-coverage --title "<subject>" --body
   "<body>"`.
10. Watch the remote checks with `gh pr checks --watch`. This is the remote run.
11. Merge with `gh pr merge --merge`, without `--delete-branch`. Then run `git checkout main && git pull`.
12. The owner confirms on the Render dashboard that the merge commit is deployed. The API runs
   `alembic upgrade head` at its start. Call `/health` and record the answer.
13. The owner searches the web app once. It must show the same kind of result as before the merge.

If remote CI fails:

1. Reproduce the failure locally with the command that the failed check ran.
2. Fix it on the loop branch.
3. Rerun the local gate and record the new `local gate` line.
4. Push the loop branch. This is the second remote run.
5. Ask the user before a third remote run. Push nothing until the user answers.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Local gate | `./ci.sh` exits 0 on the loop branch head | The gate fails: stop before the push. Nothing is pushed. |
| Remote CI | Every check passes before the merge | A check fails: follow the remote-failure steps. |
| End to end | A local page shows linked and plain entries with state labels | A missing label or line: stop. |
| Public site | Search results are unchanged after the deploy | Changed results: the owner rolls back on Render. |

## Review gate

- The rows D1, D2, D3a, D3b, D4a, D4b show `done`, and the local gate is recorded on the loop branch head.
- The pull request base is `main`, and its head is `feat/regional-coverage`.
- The count of remote runs is recorded. A third remote run has the user's answer.
- `DOCUMENTS_SOURCE` is not set on Render, or is `resolved`. L3 sets it.
- `APPROVED_LINKER_VERSION` is not set on Render. L3 sets it.
- No state crawl and no linking run happened in production.

### End-to-end check

The check runs on a local API, a fresh database `redtape_e2e` and a local S3-compatible store such as MinIO.
Never use production `OBJECT_STORE_*` or `DATABASE_URL` values.

1. Create the database. In `apps/api`, run `alembic upgrade head`, then `python -m scripts.seed_i18n`,
   `seed_jurisdictions` and `seed_taxonomy` in the same form, and `python -m scripts.import_openplz_locations
   --states 09`.
2. Issue a key with `python -m scripts.issue_api_key --name e2e`. Start the store, the API and the web app.
3. From `apps/discovery-ingest`, crawl Bavaria with a small page bound, with the command that C2 documents. The
   crawl stores the entries.
4. Run `items name` and `items describe` as D1 and D3a document them. They call Cloudflare models and need the two
   Cloudflare values. Ask the owner first, and read only those two values from the probe environment.
5. Do not run `items link`: no version has passed the gate, and the gate key is first made in L3. Set
   `APPROVED_LINKER_VERSION=e2e-manual` on the local API. Store one decision by hand with
   `PUT /api/v1/discovery/machine/items/entries/{text_sha256}/decision`.
6. Set `DOCUMENTS_SOURCE=registry` for the local API. Open the page of the item that has the linked entry.
- Loading and linking in production. L2 and L3 own them.

## Verification

```bash
# Run from the repository root.
./ci.sh
gh pr view <NUMBER> --json state,mergedAt,baseRefName,headRefName,url
gh workflow list --all
```

Expected: `./ci.sh` exits 0. The pull request has `state` `MERGED` and `baseRefName` `main`. Each workflow has the
state that the work items set.

## Refactor report

_no refactor needed: this chapter changes no code._

## Git workflow

- Check out the loop branch with `git checkout feat/regional-coverage`.
- Create no chapter branch. The release runs from the loop branch head.
- Commit nothing on `main`. The pull request is the only change to it.
- No tag is created (N-13).
- Do not force-push and do not skip hooks.
