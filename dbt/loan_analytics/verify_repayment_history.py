"""Replay synthetic repayment deliveries in a temporary copy of the dbt project."""

import csv
import os
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb


PROJECT = Path(__file__).resolve().parent
SEED = Path("seeds/raw_repayment_events.csv")
FIRST = datetime(2025, 1, 4, 10)
CORRECTION = datetime(2025, 1, 12, 10)


def read_state(database):
    with duckdb.connect(str(database), read_only=True) as db:
        totals = db.sql("""
            select count(*), count(distinct repayment_id), sum(repayment_amount)
            from fct_repayments_incremental
        """).fetchone()
        history = db.sql("""
            select repayment_amount, dbt_valid_from, dbt_valid_to
            from snap_repayments
            where repayment_id = 'R002'
            order by dbt_valid_from
        """).fetchall()
        return totals, history


def main():
    with TemporaryDirectory(prefix="repayment-history-") as tmp:
        root = Path(tmp)
        for name in ("dbt_project.yml", "profiles.yml"):
            shutil.copyfile(PROJECT / name, root / name)
        for name in ("models", "seeds", "snapshots", "tests", "macros"):
            if (PROJECT / name).is_dir():
                shutil.copytree(PROJECT / name, root / name)

        database = root / "history_lab.duckdb"
        env = {**os.environ, "DBT_DUCKDB_PATH": str(database)}
        with (root / SEED).open(newline="", encoding="utf-8-sig") as source:
            reader = csv.DictReader(source)
            rows = list(reader)
            columns = reader.fieldnames
        if len(rows) != 9:
            raise ValueError("This replay expects the nine-row repayment lab fixture.")

        # Introduce a later payment before replaying the obsolete R002 amount.
        # This pushes the earlier correction outside the two-day lookback.
        for day, label in [(10, "Baseline"), (11, "Stale delivery"),
                           (12, "Correction"), (12, "Unchanged replay")]:
            cutoff = datetime(2025, 1, day, 11)
            with (root / SEED).open("w", newline="", encoding="utf-8") as output:
                writer = csv.DictWriter(output, fieldnames=columns)
                writer.writeheader()
                writer.writerows(row for row in rows
                                 if datetime.fromisoformat(row["ingested_at"]) <= cutoff)
            subprocess.run(
                ["dbt", "build", "--profiles-dir", ".", "--project-dir", ".",
                 "--select", "+snap_repayments", "+stg_loans",
                 "--indirect-selection", "cautious"],
                cwd=root, env=env, check=True,
            )
            totals, history = read_state(database)
            expected_total = 1675 if day == 12 else 1650
            expected_history = (
                [(250, FIRST, CORRECTION), (275, CORRECTION, None)]
                if day == 12 else [(250, FIRST, None)]
            )
            if totals != (6, 6, expected_total) or history != expected_history:
                raise AssertionError(f"{label}: unexpected totals {totals} or R002 history {history}")
            print(f"PASS | {label} | total {totals[2]} | R002 versions {len(history)}", flush=True)


if __name__ == "__main__":
    main()
