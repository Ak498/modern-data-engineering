"""Exercise the file pipeline in isolation, without Airflow or live output paths."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import pandas as pd

from week_05_python_pipeline import airflow_steps as steps


RAW = Path(__file__).resolve().parent / "data" / "raw"


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def output(self, day):
        return self.root / "processed" / f"loan_2024_01_{day:02d}.parquet"

    def source(self, day):
        return RAW / self.output(day).with_suffix(".csv").name

    def publish(self, day, rows=None):
        source = self.source(day)
        if rows is not None:
            source = self.root / source.name
            rows.to_csv(source, index=False)
        target = self.output(day)
        staged = self.root / "staging" / target.name
        steps.stage_file(source, staged)
        steps.transform_and_validate(staged, target)
        return pd.read_parquet(target).sort_values("loan_id").reset_index(drop=True)

    def test_replay_each_day_twice(self):
        # The Jan 1 sum is a numeric control across currencies, not a monetary total.
        for day, count, total in [(1, 21, 998243), (2, 3, 105000), (3, 4, 175000)]:
            with self.subTest(day=day):
                baseline = self.publish(day)
                self.assertEqual(len(baseline), count)
                self.assertEqual(baseline.loan_id.nunique(), count)
                self.assertEqual(baseline.loan_amount.sum(), total)
                for _ in range(2):
                    pd.testing.assert_frame_equal(
                        baseline, self.publish(day), check_exact=True
                    )

    def test_single_day_correction_and_replay(self):
        # Reconstruct the earlier snapshot in memory. Leave the checked-in CSV alone.
        corrected = pd.read_csv(self.source(2))
        original = corrected.copy()
        original.loc[original.loan_id == 2002, "loan_amount"] = 45000
        for day in (1, 3):
            self.publish(day)
        neighbors = {d: self.output(d).read_bytes() for d in (1, 3)}
        before = self.publish(2, original)
        self.assertEqual(before.loan_amount.sum(), 100000)
        expected = before.copy()
        expected.loc[expected.loan_id == 2002, "loan_amount"] = 50000
        for _ in range(2):
            actual = self.publish(2, corrected)
            pd.testing.assert_frame_equal(expected, actual, check_exact=True)
            self.assertEqual(actual.loan_amount.sum(), 105000)
            for day, contents in neighbors.items():
                self.assertEqual(self.output(day).read_bytes(), contents)

    def test_conflicting_duplicates_leave_published_file_intact(self):
        self.publish(3)
        original = self.output(3).read_bytes()
        rows = pd.read_csv(self.source(3))
        repeats = rows.index[rows.loan_id == 3004]
        self.assertEqual(len(repeats), 2)
        rows.loc[repeats[-1], "loan_amount"] = 67000
        for order in (rows, rows.iloc[::-1]):
            with self.assertRaisesRegex(ValueError, "Conflicting records"):
                self.publish(3, order)
            self.assertEqual(self.output(3).read_bytes(), original)

    def test_failed_replace_keeps_last_good_file(self):
        current = self.publish(2)
        original = self.output(2).read_bytes()
        current.loc[current.loan_id == 2002, "loan_amount"] = 45000
        with patch.object(steps.os, "replace", side_effect=OSError("simulated failure")):
            with self.assertRaisesRegex(OSError, "simulated failure"):
                steps.write_parquet_atomic(current, self.output(2))
        self.assertEqual(self.output(2).read_bytes(), original)
        self.assertEqual(list(self.output(2).parent.iterdir()), [self.output(2)])


if __name__ == "__main__":
    unittest.main()
