---
name: Chapter L1 - Providers and baseline
overview: "Upgrade the two providers and record the production baseline before the caps go."
id: L1
depends_on: []
touches: []
execution: chief-of-staff
isProject: false
---

# L1 - Providers and baseline

**Depends on:** none · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

Supabase runs on the Pro plan with the spend cap off, Cloudflare runs on Workers Paid, both send billing alerts, and
the run ledger holds the production sizes and queue counts.

## Read first

- [00-architecture.md](../00-architecture.md): Invariants and Decided. If this chapter and the architecture disagree,
  the architecture wins.
- [gaps-and-decisions.md](../gaps-and-decisions.md): N-1, N-11, N-14 and O-5.

## Coordination scope

**Add:**

- None in the repository. Probe output goes to `~/redtape-probes/regional-coverage/L1/`.

**Edit:**

- None. The chief of staff records the result in the run ledger.

**Do not edit:**

- Every chapter file, `~/.config/redtape/probe.env` and `.plans/static-content-offload/`.

## Work items

The owner changes the plans. The chief of staff checks and records.

### Command helpers

L1, R2, L2 and L3 use these. Shell functions do not persist between commands, so put the definitions at the start of
each command block. They read one value at a time from the probe environment and print no value. Do not use `set -x`.

```bash
pick() { grep -E "^$1=" "$HOME/.config/redtape/probe.env" | head -1 | cut -d= -f2- | sed -e "s/^[\"']//" -e "s/[\"']\$//"; }

# One read-only query against production.
ro_sql() {
  DATABASE_URL="$(pick DATABASE_URL)" apps/api/.venv/bin/python -c '
import os, sys, psycopg
url = os.environ["DATABASE_URL"].replace("postgresql+psycopg://", "postgresql://", 1)
try:
    with psycopg.connect(url) as conn:
        conn.read_only = True
        for row in conn.execute(sys.argv[1]).fetchall():
            print(*row)
except psycopg.Error as err:
    raise SystemExit(f"query failed: {type(err).__name__} sqlstate={err.sqlstate}")
' "$1"
}
```

### Steps

1. Run `systemctl --user is-active redtape-s12-backfill`. It must not print `active`.
2. Ask the owner for a go-ahead to read production with the probe environment. Stop without it.
3. Record the baseline: database size, `SELECT source, count(*) FROM catalogue_service GROUP BY source`, the
   candidate count, `SELECT kind, status, count(*) FROM discovery_task GROUP BY 1, 2`, and `gh variable list`.
4. Tell the owner the actions and the costs:
   - Supabase Pro costs USD 25 each month and includes 8 GB of disk. More disk costs USD 0.125 for each GB each month.
     The spend cap is on by default, and it must be off for the database to grow past 8 GB
     ([Supabase database size](https://supabase.com/docs/guides/platform/database-size)).
   - Workers Paid has a monthly base price and bills use above the free allowance. The owner reads the current price on
     the Cloudflare dashboard.
   - After Release 1, nothing in the code stops the spend. Only the alerts and the dashboards show it.
5. The owner upgrades Supabase, turns the spend cap off, upgrades Cloudflare to Workers Paid, and sets a billing alert
   on each. The owner states the alert amounts.
6. Record the owner's confirmation, the date and the alert amounts. Call `/health` and record the answer.
Step 7 no longer applies: the owner retired Azure Translator on 2026-12-29 (N-29, chapter N4).

7. Release 1 also removes the Azure Translator character limits. The owner confirms that the Azure resource is on
   the F0 tier, which stops at its quota, or sets a billing alert on it. Record which one.

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Upgrade | The owner confirms both plans, the spend cap off and two alerts | Any item missing: R1 does not start. |
| Service | `/health` answers after the upgrade | No answer: stop and report. |

## Review gate

- The ledger holds the baseline and the owner's confirmation.
- The ledger and the reports hold no secret value and no database URL.

## Out of scope

- The deploy and the migration. R1 owns them.
- Loading data. L2 owns it.

## Verification

```bash
# Run from the repository root. Read-only. Define pick and ro_sql first.
ro_sql "SELECT pg_database_size(current_database())"
gh variable list
```

Expected: a size in bytes, and the schedule variables as recorded.

## Refactor report

_no refactor needed: this chapter changes no code._

## Git workflow

- Create no chapter branch. The chief of staff works from a clean checkout of `main`.
- Commit no code. Record the result in the run ledger only.
- Do not push, and do not open a pull request.
