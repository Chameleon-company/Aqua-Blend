"""Offline checks for the historical Yering–Maroondah snapshot."""

import contextlib
import io
import os
import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from openpyxl import load_workbook

with patch.object(sys, "path", [str(Path(__file__).resolve().parent), *sys.path]):
    import validate_pilot as pilot
    import weather_analysis as weather


class WorkbookTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.addClassCleanup(os.chdir, Path.cwd())
        os.chdir(temp.name)
        with contextlib.redirect_stdout(io.StringIO()):
            cls.daily = pilot.validate()
            pilot.compare(cls.daily)
            _, cls.seasons = pilot.seasonal_summary(cls.daily)

    def test_missing_inputs_are_explicit(self):
        rows = pilot.read_csv("my_results/inlet_audit.csv")
        self.assertEqual([r["date"] for r in rows], pilot.DAYS)
        reasons = [r["missing_inputs"] for r in rows if r["limit_12"] == "SKIPPED"]
        self.assertEqual(reasons.count("pH"), 14)
        self.assertEqual(reasons.count("turbidity"), 26)
        self.assertEqual(len(reasons), 40)

    def test_sensitivity_preserves_original(self):
        day = "2004-04-19"
        self.assertIsNone(self.daily[day][pilot.NTU])
        self.assertEqual(pilot.status(self.daily[day][pilot.PH], 19.60, 12), "FEASIBLE")
        self.assertEqual(pilot.status(self.daily[day][pilot.PH], None, 12), "SKIPPED")

    def test_range_flags_keep_observations(self):
        flags = pilot.read_csv(pilot.DAILY_FLAGS)
        for parameter in ["pH", "Turbidity"]:
            self.assertEqual(sum(r["parameter"] == parameter for r in flags), 6)
        observed = [r for r in flags if r["date"] == "2003-11-15"]
        self.assertEqual(float(observed[0]["range"]), 226.8)
        self.assertEqual(self.daily["2003-11-17"][pilot.NTU], 237.3)

    def test_seasonal_denominators(self):
        self.assertEqual([r[1] for r in self.seasons], [113, 184, 184, 93])
        for _, days, _, _, good, bad, skip, rate in self.seasons:
            self.assertEqual(days, good + bad + skip)
            self.assertEqual(rate, round(100 * bad / (days - skip), 1))

    def test_mislabeled_unit_fails(self):
        wb = load_workbook(pilot.BOOK)
        try:
            wb["Maroondah Aqueduct Reference"]["C3"] = "ML/day"
            wb.save("bad_units.xlsx")
        finally:
            wb.close()
        with self.assertRaisesRegex(ValueError, "aqueduct values or units"):
            pilot.validate("bad_units.xlsx")


class RuleTests(unittest.TestCase):
    def test_duplicate_dates(self):
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            pilot.index([{"date": "2003-02-07"}] * 2, lambda r: r["date"])

    def test_inlet_boundary(self):
        self.assertAlmostEqual(pilot.best_inlet(25.8), 12)
        self.assertEqual(pilot.status(7, 25.8, 12), "FEASIBLE")
        self.assertEqual(pilot.status(7, 25.9, 12), "INFEASIBLE")
        self.assertEqual(pilot.status(None, 0, 12), "SKIPPED")

    def test_cleaner_yering_uses_other_endpoint(self):
        self.assertAlmostEqual(pilot.best_inlet(1), 1.54)

    def test_step_threshold_and_time_gap(self):
        t = datetime(2003, 3, 26, 11, 15)
        points = [
            (t, 6.86, "2"),
            (t + timedelta(minutes=15), 7.06, "2"),
            (t + timedelta(hours=1), 9, "2"),
        ]
        eligible, flags = pilot.step_flags("pH", points)
        self.assertEqual((eligible, len(flags)), (1, 1))

    def test_code_161_excluded(self):
        t = datetime(2003, 11, 15, 3)
        self.assertEqual(
            pilot.step_flags("Turbidity", [(t, 0, "161"), (t + timedelta(minutes=15), 210, "2")]),
            (0, []),
        )

    def test_weather_ties_and_missing(self):
        self.assertEqual(weather.rank([2, 2, 1]), [2.5, 2.5, 1])
        sample = [{"a": x, "b": y} for x, y in [(1, 3), (2, 2), (3, 1), (None, 4)]]
        self.assertEqual(weather.correlation(sample, "a", "b"), (3, -1.0))


if __name__ == "__main__":
    unittest.main()
