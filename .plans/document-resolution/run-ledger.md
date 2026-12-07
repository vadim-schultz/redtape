# Document resolution - run ledger

## Chapter status

| Chapter | Status | Commit | Local gate | Remote CI | Pull request |
| --- | --- | --- | --- | --- | --- |
| D0 | done (chief of staff), see D0 results | `docs(plans): record document resolution baseline` on the loop branch | not applicable (no code); baseline gate `./ci.sh` @ `0c1495c1` passed | not run (policy) | none (integrated locally) |
| D1 | pending | none | not run | not run (policy) | none (integrated locally) |
| D2 | pending | none | not run | not run (policy) | none (integrated locally) |
| D3 | pending | none | not run | not run (policy) | none (integrated locally) |
| D8 | pending | none | not run | not run (policy) | none (integrated locally) |
| D4 | pending | none | not run | not run (policy) | none (integrated locally) |
| D9 | pending | none | not run | not run (policy) | none (integrated locally) |
| D5 | pending | none | not run | not run (policy) | none (integrated locally) |
| D10 | pending | none | not run | not run (policy) | none (integrated locally) |
| D6 | pending | none | not run | not run (policy) | none (integrated locally) |
| D11 | pending | none | not run | not run (policy) | none (integrated locally) |
| D7 | pending | none | not run | not run (policy) | none (integrated locally) |
| D12 | pending | none | not run | not run (policy) | none (integrated locally) |
| D13 | pending | none | not run | not run (policy) | none (integrated locally) |
| D15 | pending | none | not run | not run (policy) | none (integrated locally) |
| D14 | pending | none | not run | not run (policy) | none (integrated locally) |
| R1 | pending | none | not run | not run | none |
| Final gate | pending | none | not run | not verified | none |

**Run settings**

- Release branch: `main`. Host: GitHub.
- Loop branch: `feat/document-resolution`, in the worktree `/mnt/projects/redtape-wt/document-resolution`. Created from `origin/main` at `0c1495c1` on 2026-12-07. Its upstream is unset, so a plain `git push` cannot target `main`. The main checkout at `/mnt/projects/redtape` is not used for this loop.
- Local gate: `./ci.sh` (it takes no stage argument). It starts Docker Compose for the database.
- Gate lock: every gate runs as `flock "$(git rev-parse --path-format=absolute --git-common-dir)/ci-gate.lock" ./ci.sh`. This resolves to `/mnt/projects/redtape/.git/ci-gate.lock`. The same lock path serializes gates of every worktree in this repository.
- Gate duration: about 22 minutes for the baseline gate (API pytest 63 s, the npm build and the other stages take the rest). Gates serialize, so each chapter costs one chapter gate, plus the loop gate under the rule below when the loop has moved.
- Loop gate after a merge: the chief runs the loop gate again when the loop branch moved. When the merged tree is byte-identical to the chapter tree that already passed the gate, the chief records the loop gate as `identical tree to gated chapter @ <sha>` and does not re-run it. The chief checks identity with `git diff --quiet <chapter-sha> HEAD` before it records this.
- Probe environment: `~/.config/redtape/probe.env`. Source it only inside the one command that reads production. Never print its values.
- Neuron cap: read the live cap before each live run. Do not reuse a value from an earlier run. The config default is 9,500 neurons per day (see D0).
- Package registries: none of `UV_INDEX_URL`, `UV_DEFAULT_INDEX`, `PIP_INDEX_URL` or `NPM_CONFIG_REGISTRY` was set on 2026-12-07. The npm registry is `https://registry.npmjs.org/`. No public fallback was needed.
- Compute: the workstation is shared with development. At most two implementers run at once.
- OpenAPI baseline: the SHA-256 of `apps/web/src/test/contract/openapi.schemas.json` at `main` (`0c1495c1`) is `a8c62354ccdaa5a01fbdaa4cb483d9f13a865c3c81fa76e7cf8c014d08876d00`. The check is I6.
- Other sessions: another session ran `./ci.sh` without the lock at 22:13 to 22:37 on 2026-12-07 (its docs-branch gate). That gate was still in its API pytest stage at 22:36, so overlapping gates are possible. The lock protects only gates that use it.

## Run log

- 2026-12-07 22:33. Loop bootstrap. `origin/main` fetched. The loop branch was created in its worktree. The API virtualenv was created with `uv venv`.
- 2026-12-07 22:41 to 23:02. Baseline local gate `./ci.sh` @ `0c1495c1`, under the gate lock. Result: exit 0. The API suite passed 2,740 tests in 62.8 s. The web and discovery-ingest checks passed.
- 2026-12-07 23:03. The gate's `npm install` in the fresh worktree rewrote `apps/web/package-lock.json` by dropping the `libc` fields (an npm version difference). Every resolved URL stays on `https://registry.npmjs.org`. The change was reverted with `git checkout --` and is not committed. Every chapter gate in a fresh worktree can repeat this, so implementers revert the file before they commit (I10).
- 2026-12-07 22:50. D0 probes ran against production in read-only sessions (`default_transaction_read_only=on`). Each probe source was `probe.env`, sourced only inside its own command.

## D0 results (2026-12-07, unverified where marked)

### Pool metrics

Source: `probes/baseline_probe.py` writes `probes/out/baseline-2026-12-07.json`. Every metric in that file names its SQL under `queries`.

- Candidates: 4,918. All are `staged`. Jurisdictions: 1. Titles with a `de` value: 4,902. Titles with an `en` value: 18.
- Distinct normalised German titles: 4,902. Every title is unique after lowercasing and whitespace normalisation. Top-10 coverage is 0.2 percent. Top-100 coverage is 2.0 percent. Top-500 coverage is 10.2 percent.
- Fragment-like titles (heuristic, not verified by hand): 2,479 of 4,902 (50.6 percent). The heuristic flags a lowercase first letter (1,343), a length over 80 characters (1,601), or a finite verb or pronoun.
- Category codes: 266 of 4,918 candidates (5.4 percent) have any category code on a mention. The category evidence in D-8 is absent for 95 percent of the pool.
- Mentions per candidate: median 1, p90 2, max 42. About 84 percent of candidates have exactly one mention.
- Edge degree per candidate: median 0, mean 0.065, max 24. Most candidates have no edge.
- Embedding coverage (model `@cf/qwen/qwen3-embedding-0.6b`): locale `de` covers 4,918 of 4,918. Other locales cover 1,552 to 4,842 candidates.
- Database size: 264,686,739 bytes. Soft limit (`db_soft_limit_bytes`): 475,000,000 bytes. Headroom: 210,313,261 bytes.
- Neurons: at probe time, 5,952.51 neurons were used on 2026-12-07. The config default cap is 9,500 per day. The live cap cannot be read with the probe environment, so this is recorded as `unreached`. Earlier days used more than 9,500 (for example 114,798 on 2026-12-02), so the cap in force is not confirmed. Owner question Q-3.

### Ambiguous band

- The top-10 neighbour pairs under the German vectors (48,857 ordered pairs, from `knn10_de` in the baseline JSON) fall mostly between cosine 0.55 and 0.80. Those bands hold about 64 percent of the pairs. The plan asks for all pairs. This measure covers only each candidate's top-10 neighbours, which is what retrieval uses.

### Gold set (400 titles, labels unverified)

- File: `probes/gold_sample_v1.tsv`. It lists each title with its jurisdiction, categories and label status. Strata: 25 head-noun groups with up to 12 titles each (113 titles), 40 "Antrag auf" titles, and 60 random titles. The sample is not random, and the recall numbers apply to this set.
- Labelling rule: a slug names one document type, with a form number when the title gives one. `multi` names several document types. `none` names none. `unclear` is ambiguous and is excluded from pair metrics. One reviewer (the chief of staff) labelled the set offline, so every label is `unverified` (O-1).
- Labelled counts: 113 slug labels, 71 `multi`, 38 `none`, 178 `unclear`. Twenty slugs have two or more members, which gives 238 unordered same-document pairs (476 ordered).

### Recall and separation (O-2)

Source: `probes/recall_probe.py` writes `probes/out/recall-2026-12-07.json`.

- Recall at k=10 on the 476 ordered same-document pairs: **0.235**. Recall at k=30: 0.479.
- The O-2 threshold is 0.90. **Recall is below the threshold, so the O-2 default applies: title-only vectors are needed, through a follow-up chapter that adds a small exact-scan table.** That chapter is not started. It adds a table and live Workers AI spend, so it needs the owner's decision (Q-1).
- Cosine of same-document pairs: median 0.625 (238 unordered pairs). Cosine of different-document slug pairs: median 0.389 (6,090 pairs). Hard negatives among each gold title's top-10 neighbours: 88 pairs, median cosine 0.76.
