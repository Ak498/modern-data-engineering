# Incremental repayments and payment history

The repayment lab keeps one current row per repayment ID and records the versions
observed by a dbt snapshot. A delayed delivery of R002 with amount 200 must
preserve the accepted correction to 250. A subsequent correction to 275 must
close the 250 version and leave exactly one current version.

## Run the project

From the repository root in WSL, use the project environment with Python 3.14.

```bash
export DBT_DUCKDB_PATH="$PWD/dbt/loan_analytics/repayment_lab.duckdb"
uv run --locked dbt build --project-dir dbt/loan_analytics --profiles-dir dbt/loan_analytics
```

The nine-row seed contains multiple versions of R002. A clean build with all
nine rows gives six current repayments totaling 1,675. A snapshot taken for
the first time sees R002 at 275 only. To observe both versions, run the replay.

## Reproduce the correction

```bash
uv run --locked python dbt/loan_analytics/verify_repayment_history.py
```

The replay uses a temporary copy of the project and a new DuckDB database.
It selects rows by ingestion time and runs dbt once at each step. Both the
temporary seed and database are removed when it finishes. The repository seed
and the database configured in your shell stay unchanged.

| Input through 11:00 | R002 now | Current total | R002 snapshot rows |
| --- | ---: | ---: | ---: |
| 10 Jan 2025, including R006 | 250 | 1,650 | 1 |
| 11 Jan, stale 200 delivered | 250 | 1,650 | 1 |
| 12 Jan, correction to 275 | 275 | 1,675 | 2 |
| Same 12 Jan input again | 275 | 1,675 | 2 |

## How the model works

1. The staging view casts timestamps and amounts for the synthetic repayment events.
2. The incremental model reads a two-day overlap based on the largest stored
   ingestion time. It ranks each ID by source update time and then ingestion time.
3. DuckDB merges on repayment ID. An existing row changes only when the incoming
   source update time is newer. The 11 January delivery tests this rule because
   the 4 January correction is already outside the lookback.
4. The timestamp snapshot closes the 250 version at 10:00 on 12 January and
   opens the 275 version at that instant. Use a start-inclusive, end-exclusive
   interval for historical queries. Filter to `dbt_valid_to is null` for current totals.

## Checks and limits

The model tests require unique, non-null repayment IDs, non-null loan IDs and
a match in `stg_loans`. Separate SQL tests compare current repayments against
the latest source versions, check for one current snapshot row per ID and
reject overlapping or invalid validity periods.

This fixture assumes reliable source timestamps. Conflicting amounts with
identical source timestamps need a source version number or a rejection rule.
The maximum ingestion time in the target can lag behind processed deliveries
when all incoming records are stale. For larger workloads, track completed
batches separately and reconcile affected IDs between periodic full checks.
Snapshots preserve changes visible when they run. Intermediate changes between
runs require a separate event history.
