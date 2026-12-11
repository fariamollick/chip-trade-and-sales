"""Offline tests for the monthly cleaners and quality report."""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path

import pandas as pd

from src import clean


class CleanTests(unittest.TestCase):
    def test_wsts_monthly_values(self):
        """Keep source values and align WSTS region labels to monthly dates."""
        raw = pd.DataFrame({
            "Label": [2020, "Worldwide"],
            **{month: [None, 12] for month in clean.MONTH_NUMBERS},
        })
        worldwide = clean.wsts_monthly_values(raw)["Worldwide"]
        self.assertEqual(worldwide.loc["2020-01-01"], 12)
        self.assertEqual(len(worldwide), 12)

    def test_check_wsts_smoothing(self):
        """Distinguish the original monthly source from a trailing mean."""
        raw = pd.DataFrame({
            "Label": [2020, "Worldwide"],
            **{month: [None, None] for month in clean.MONTH_NUMBERS},
        })
        raw.loc[1, ["January", "February", "March"]] = [4, 6, 11]
        moving = raw.copy()
        moving.loc[1, "March"] = 7
        self.assertEqual(clean.check_wsts_smoothing(raw, moving), {
            "compared_months": 1, "rolling_matches": 1, "monthly_matches": 0,
        })

    def test_clean_exports(self):
        """Keep one total per reporter-month and flag a regional name without renaming."""
        total = {
            "partnerCode": 0, "motCode": 0, "customsCode": "C00", "partner2Code": 0,
            "mosCode": 0, "period": 202001, "reporterCode": 490,
            "reporterDesc": "Other Asia, nes", "primaryValue": 30,
        }
        raw = pd.DataFrame([
            total, total, {**total, "motCode": 1000},
            {**total, "customsCode": "C03"}, {**total, "partner2Code": 20},
            {**total, "partnerCode": 20},
            {**total, "reporterCode": 0, "reporterDesc": "World"},
            {**total, "reporterCode": 710, "reporterDesc": "South Africa"},
        ])
        exports, counts = clean.clean_exports(raw)
        self.assertFalse(exports.duplicated(["country_code", "month"]).any())
        self.assertEqual(exports["country"].tolist(), ["Other Asia, nes", "South Africa"])
        self.assertEqual(exports["is_regional_label"].tolist(), [True, False])
        self.assertEqual(counts["World second partner (partner2Code 0)"], 4)
        self.assertEqual(exports["export_value_usd"].tolist(), [30, 30])

    def test_clean_sales(self):
        """Calculate positive dollar sales from the four regions in complete months."""
        raw = pd.DataFrame({
            "Label": [2020, *clean.REGIONS, "Worldwide"],
            **{month: [None] * 6 for month in clean.MONTH_NUMBERS},
        })
        raw["January"] = [None, 1, 2, 3, 4, 11]
        raw["February"] = [None, 1, 2, None, 4, 10]
        sales, audit = clean.clean_sales(raw)
        self.assertTrue(sales["sales_usd"].gt(0).all())
        self.assertEqual(sales["sales_usd"].tolist(), [10_000])
        self.assertEqual(audit["partial_months"], 1)
        self.assertEqual(audit["max_difference_usd"], 1000)

    def test_clean_fred(self):
        """Normalize FRED observations to month starts without changing their values."""
        fred = clean.clean_fred(pd.DataFrame({
            "observation_date": ["2020-03-18", "2020-01-01"],
            "IPG3344S": [5.0, 4.0],
        }))
        self.assertEqual(fred["month"].dt.strftime("%Y-%m-%d").tolist(), ["2020-01-01", "2020-03-01"])
        self.assertEqual(fred["ip_index"].tolist(), [4.0, 5.0])

    def test_print_inspection(self):
        """Print the raw column names, dtypes, count, date bounds, and sample."""
        input_frame = pd.DataFrame({"period": [202001]})
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            clean.print_inspection("fixture", input_frame, pd.to_datetime(["2020-01-01"]))
        self.assertIn("fixture | 1 rows | date range 2020-01-01 to 2020-01-01", output.getvalue())
        self.assertIn("int64", output.getvalue())
        self.assertIn("202001", output.getvalue())

    def test_write_quality_report(self):
        """Report the full calendar denominator and a flagged label's export share."""
        january = pd.Timestamp("2020-01-01")
        raw = pd.DataFrame({"period": [202001, 202003], "primaryValue": [4, 6]})
        exports = pd.DataFrame({
            "month": [january, january], "country": ["Other Asia, nes", "Japan"],
            "country_code": [490, 392], "export_value_usd": [4, 6],
            "is_regional_label": [True, False],
        })
        sales = pd.DataFrame({"month": [january], "sales_usd": [10_000]})
        fred = pd.DataFrame({"month": [january], "ip_index": [2]})
        sales_audit = dict.fromkeys(
            ["region_zeros", "region_negatives", "partial_months", "worldwide_only",
             "different_months", "max_difference_usd"], 0
        )
        with tempfile.TemporaryDirectory() as folder:
            report = Path(folder) / "data_quality.md"
            clean.write_quality_report(report, (raw, sales, fred), (exports, sales, fred),
                                       {"Raw Comtrade rows": 2}, sales_audit)
            result = report.read_text(encoding="utf-8")
        self.assertIn("| Other Asia, nes | 490 | 1 | 2 | 33.3% | Yes |", result)
        self.assertIn("| Other Asia, nes | 4.00 | 40.000000% |", result)

    def test_main(self):
        """Stop before writing outputs when required raw files are missing."""
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            with self.assertRaisesRegex(SystemExit, "comtrade_8542_exports.csv"):
                clean.main(root)
            self.assertFalse((root / "data" / "processed").exists())
