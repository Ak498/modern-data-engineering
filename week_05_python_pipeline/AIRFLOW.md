# Replaying daily loan snapshots

The `week_05_etl_pipeline` DAG processes one full CSV snapshot per UTC day for
1–3 January 2024. Each output contains one row per valid loan ID for that day.
A one-row correction feed would need merging with the full snapshot first.

## Run the file tests

From the repository root, activate the project environment and run

```bash
source .venv/bin/activate
python -m unittest -v week_05_python_pipeline.test_airflow_recovery
```

The four tests use temporary directories and the project Python dependencies.
They leave the raw CSVs and the Airflow output directories untouched.

| Case | Expected result |
| --- | --- |
| Replay all three dates | Baseline plus two reruns per day produce identical rows when sorted by loan ID. |
| Correct 2 January | Loan 2002 changes from 45,000 to 50,000 NGN. Replaying the correction leaves the result unchanged. Both neighboring files remain byte-for-byte identical. |
| Conflicting duplicates | Two valid amounts for loan 3004 fail in either input order. The previous processed file survives. |
| Failed publication | A simulated replacement error leaves the prior file intact and cleans up temporary output. |

## Run the DAG locally

The lab uses WSL with two Python environments. The project interpreter lives at
`.venv/bin/python` in the repository. Airflow 3.4.1 uses a separate environment
at `~/airflow-lab/.venv`. With both environments installed, start one standalone
instance from the repository root in a separate terminal.

```bash
source ~/airflow-lab/.venv/bin/activate
export AIRFLOW__CORE__DAGS_FOLDER="$PWD/dags"
airflow standalone
```

In the Airflow UI, enable `week_05_etl_pipeline`. Backfill 1 January 2024
00:00 through 3 January 2024 23:59 UTC. Select **Missing Runs** for a clean
history or **All Runs** to reprocess completed dates. Limit the backfill to
one active run. Avoid overlapping runs for the same day.

1. `discover_file` derives the filename from the start of the daily UTC interval.
2. `ingest_file` runs the project module to stage a Parquet file.
3. `transform_file` cleans the data, checks the schema and publishes the result.
4. `verify_output` checks existence and file size. Inspect the data separately.

XCom passes paths. Each task needs access to the same repository and data
directories. Local paths work for this single-host lab. The project subprocess
returns a nonzero exit code on failure, which propagates through `check=True`.

## Check the published data

Read the files in `~/airflow-lab/data/processed/` with the project interpreter.

```bash
python - <<'PY'
from pathlib import Path
import pandas as pd

for path in sorted((Path.home() / "airflow-lab/data/processed").glob("loan_2024_01_0[123].parquet")):
    rows = pd.read_parquet(path)
    print(path.name, len(rows), rows.loan_id.nunique())
    print(rows.groupby("currency", dropna=False).loan_amount.sum())
PY
```

| Date | Raw rows | Valid unique loans | Expected result |
| --- | ---: | ---: | --- |
| 1 January | 100 | 21 | Group by currency. The numeric control sum of 998,243 mixes currencies and missing currency codes. |
| 2 January | 4 | 3 | 105,000 NGN after excluding the negative amount. |
| 3 January | 5 | 4 | 175,000 NGN after collapsing the repeated row for loan 3004. |

The 2 January fixture already contains the correction. The test reconstructs
the earlier 100,000 NGN version in temporary storage. For a manual replay of
the current fixture, backfill only 2 January using **All Runs**. Confirm the
new execution succeeded and verify loan 2002 is 50,000 NGN.

## Recovery boundaries

The writer reads back a temporary file under the destination directory and
compares the saved data with the candidate DataFrame before calling
`os.replace`. This protects one file per successful replacement. A failed
transformation can leave a newer staged file alongside an older processed
file. Reprocess from ingestion after correcting a source file. Clearing only
the transform task would reuse the existing staged data.

The duplicate rule applies to cleaned, valid rows within a single snapshot.
Identical rows collapse. Differing rows for one ID fail because the lab has
no authoritative version rule. A later complete snapshot can correct an
earlier one. A delayed or partial snapshot still needs independent completeness
and version checks before production use.
