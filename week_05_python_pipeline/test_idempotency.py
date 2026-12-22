import os
from pathlib import Path
import pandas as pd


RAW = Path(__file__).resolve().parent / "data" / "raw"

DATA_DIR = Path(
    os.environ.get(
        "LOAN_DATA_DIR",
        Path.home() / "airflow-lab/data"
    )
)

OUT = DATA_DIR / "processed"


def snapshot(path):

    df = pd.read_parquet(path)

    if df.empty or df["loan_id"].isna().any():
        raise ValueError("Empty output or missing loan IDs")

    if df["loan_id"].duplicated().any():
        raise ValueError("Duplicate loan IDs found")

    df = df.sort_values("loan_id").reset_index(drop=True)

    print(
        f"Rows: {len(df)}, "
        f"unique loans: {df['loan_id'].nunique()}, "
        f"total: {df['loan_amount'].sum():,.2f}"
    )

    return df


def main():

    files = sorted(RAW.glob("loan*_*.csv"))

    if not files:
        raise FileNotFoundError(f"No loan CSV in {RAW}")

    path = OUT / f"{files[0].stem}.parquet"

    if not path.is_file():
        raise FileNotFoundError(f"Run the DAG first. Missing {path}")

    print(f"Baseline: {path.name}")

    baseline = snapshot(path)

    names = set(OUT.glob("*.parquet"))

    previous_time = path.stat().st_mtime_ns

    for run in (2, 3):

        input(
            f"Trigger run {run}. Press Enter after it succeeds... "
        )

        if set(OUT.glob("*.parquet")) != names:
            raise AssertionError("The set of output files changed")

        current_time = path.stat().st_mtime_ns

        if current_time == previous_time:
            raise RuntimeError(
                "No new write detected. Check the DAG run."
            )

        current = snapshot(path)

        pd.testing.assert_frame_equal(
            baseline,
            current,
            check_exact=True
        )

        previous_time = current_time

        print(f"Run {run} passed")

    print("PASS: Both reruns matched the baseline exactly.")


if __name__ == "__main__":
    main()
    