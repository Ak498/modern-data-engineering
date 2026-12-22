from airflow.sdk import (
    dag,
    task,
    get_current_context,
    CronDataIntervalTimetable
)
import os
from datetime import datetime, timezone, timedelta
from pathlib import Path
import subprocess

PROJECT_ROOT = Path(__file__).resolve().parent.parent

PROJECT_PYTHON = PROJECT_ROOT / ".venv/bin/python"

RAW_DIR = PROJECT_ROOT / "week_05_python_pipeline/data/raw"

DATA_DIR = Path(
    os.environ.get(
        "LOAN_DATA_DIR",
        Path.home() / "airflow-lab/data"
    )
)

STAGING_DIR = DATA_DIR / "staging"

PROCESSED_DIR = DATA_DIR / "processed"


def run_pipeline_step(step, input_path, output_path):

    subprocess.run(
        [
            str(PROJECT_PYTHON),
            "-m",
            "week_05_python_pipeline.airflow_steps",
            step,
            str(input_path),
            str(output_path)
        ],
        cwd=PROJECT_ROOT,
        check=True
    )

@dag(
    dag_id="week_05_etl_pipeline",
    start_date=datetime(2024, 1, 1, tzinfo=timezone.utc),
    end_date=datetime(2024, 1, 3, 23, 59, tzinfo=timezone.utc),
    schedule=CronDataIntervalTimetable(
        "0 0 * * *",
        timezone="UTC"
    ),
    catchup=False,
    max_active_runs=1,
    tags=["loans", "etl", "portfolio"]
)
def week_05_etl_pipeline():

    @task
    def discover_file():

        context = get_current_context()

        business_date = context["data_interval_start"]

        date_string = business_date.strftime("%Y_%m_%d")

        file_name = f"loan_{date_string}.csv"

        file_path = RAW_DIR / file_name

        print(f"Business date: {business_date}")
        print(f"Expected file: {file_name}")

        if not file_path.is_file():
            raise FileNotFoundError(
                f"Expected file missing: {file_path}"
            )

        return str(file_path)

    @task(
        retries=2,
        retry_delay=timedelta(minutes=1),
        retry_exponential_backoff=True
    )
    def ingest_file(file_path):

        output_path = (
            STAGING_DIR / f"{Path(file_path).stem}.parquet"
        )

        run_pipeline_step(
            "stage",
            file_path,
            output_path
        )

        return str(output_path)


    @task(
        retries=2,
        retry_delay=timedelta(minutes=1),
        retry_exponential_backoff=True
    )
    def transform_file(staged_path):

        output_path = PROCESSED_DIR / Path(staged_path).name

        run_pipeline_step(
            "transform",
            staged_path,
            output_path
        )

        return str(output_path)


    @task
    def verify_output(processed_path):

        file = Path(processed_path)

        if not file.exists():
            raise FileNotFoundError("Output file missing")

        if file.stat().st_size == 0:
            raise ValueError("Output file is empty")

        print(f"Successfully created: {file}")
        print(f"File size: {file.stat().st_size} bytes")


    file_path = discover_file()
    staged_path = ingest_file(file_path)
    processed_path = transform_file(staged_path)
    verify_output(processed_path)


week_05_etl_pipeline()
