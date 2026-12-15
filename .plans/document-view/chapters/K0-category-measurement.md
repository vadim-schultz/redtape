---
name: Chapter K0 - Category coverage measurement
overview: "A read-only measurement of how many categories the extraction loses, and what the crosswalk and the stored payloads can recover. It sizes K1 and K2."
id: K0
depends_on: []
touches: []
execution: chief-of-staff
isProject: false
---

# K0 - Category coverage measurement

**Depends on:** none · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

The chief of staff records these facts in the run ledger, from read-only queries. The facts size K1 and K2.

- PVOG leaf codes that can be recovered from the stored payloads.
- The share of PVOG leaves that the crosswalk maps (`mapped`) and the share that need review (`review`).
- PVOG mentions whose procedure has a captured and extracted page.
- Pages with an extraction and no document.
- Whether the raw extraction output is stored.

The baseline is 266 of 4,918 candidates with a coded mention (5.4%). 5,992 PVOG mentions carry no code, and 35 carry a leaf code. The database is the source of truth (owner decision, 2026-12-10): the earlier figure of 5,819 was not reproduced.

## Read first

- [01-rollout.md](../01-rollout.md): the probe rules in the loop settings (D-12).
- The `ground.py` drop in `apps/discovery-ingest/discovery_ingest/extract/llm/ground.py`, as the source of the losses.

## Coordination scope

**Edit:** none. The results go to [run-ledger.md](../run-ledger.md) only.

**Do not edit:** any file in the repository. Every query is read-only.

## Work items

1. Run each query in its own command. Each command opens a read-only transaction (`default_transaction_read_only=on`). Source `~/.config/redtape/probe.env` inside that one command only. Never print its values.
2. Record the count, the query's name and the timestamp in the ledger. Record counts only, never row content.
3. If a probe cannot connect, record "not measured" with the error class. Never estimate a missing count.
4. State K1's and K2's sizes in the ledger, from the counts.

No TDD loop applies. This is a read-only measurement (C-13).

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Counts | Every fact above has a count and a timestamp in the ledger. | A probe that fails is recorded as "not measured", and no estimate is written in its place. |

## Review gate

- Every counted fact has its query name and timestamp in the ledger.
- No value from `probe.env` appears in the ledger or in the log.
- K1 and K2 each have a size stated.

## Out of scope

- Any change to extraction (K1), the crosswalk (K2) or the gold set (K3).

## Verification

```bash
# Run from the repository root. One command per query, probe environment inside it only.
set -a; . ~/.config/redtape/probe.env; set +a; <read-only count query>
```

Expected: each count returns, and the ledger has one line per fact.

## Refactor report

No code. No refactor pass applies.

## Git workflow

- The chief of staff records results in `run-ledger.md` on the docs branch, or on the loop branch when it exists.
- No chapter branch is created. The chief does not commit probe output.
- The ledger update follows the Conventional Commits rule: `docs(plans): record document view category measurement`.
