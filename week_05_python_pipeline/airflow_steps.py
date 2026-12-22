import os
from pathlib import Path
from tempfile import TemporaryDirectory
import sys

import pandas as pd

from week_05_python_pipeline.src.ingestion import ingest
from week_05_python_pipeline.src.transform import transform_data
from week_05_python_pipeline.src.validation import validate_schema

def write_parquet_atomic(df, output_path):

    output_path = Path(output_path)

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with TemporaryDirectory(dir=output_path.parent) as tmp:

        candidate = Path(tmp) / output_path.name

        # Write to temporary storage
        df.to_parquet(candidate, index=False)

        # Read back the temporary file
        saved = pd.read_parquet(candidate)

        # Validate the written data
        pd.testing.assert_frame_equal(
            df.reset_index(drop=True),
            saved,
            check_exact=True
        )

        # Publish the validated file
        os.replace(candidate, output_path)

        print(f"Successfully published {output_path.name}")

def stage_file(input_path, output_path):

    df = ingest(input_path)

    write_parquet_atomic(df, output_path)

    print(f"Staged {len(df)} records")


def transform_and_validate(input_path, output_path):

    df = pd.read_parquet(input_path)

    print(f"Records before transformation: {len(df)}")

    df_clean = transform_data(df)

    validate_schema(df_clean)

    print(f"Records after transformation: {len(df_clean)}")

    write_parquet_atomic(df_clean, output_path)

    print("Validation successful")


if __name__ == "__main__":

    step = sys.argv[1]
    input_path = Path(sys.argv[2])
    output_path = Path(sys.argv[3])

    if step == "stage":
        stage_file(input_path, output_path)

    elif step == "transform":
        transform_and_validate(input_path, output_path)

    else:
        raise ValueError(f"Unknown step: {step}")
    