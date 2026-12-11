"""Offline tests for HHI arithmetic, coverage, and panel selection."""

import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from src import hhi


class HhiTests(unittest.TestCase):
    def test_hhi(self):
        """Match hand-calculated indices for uneven, monopoly, and even shares."""
        self.assertEqual(hhi.hhi([40, 30, 20, 10]), 3000)
        self.assertEqual(hhi.hhi([100]), 10_000)
        self.assertEqual(hhi.hhi([10] * 10), 1000)

    def test_export_matrix(self):
        """Group by stable reporter code and preserve a missing calendar month."""
        exports = pd.DataFrame({
            "month": ["2020-01-01", "2020-03-01"], "country_code": [1, 1],
            "country": ["A", "New A"], "export_value_usd": [4, 6],
        })
        values, labels = hhi.export_matrix(exports)
        self.assertTrue(pd.isna(values.loc["2020-02-01", 1]))
        self.assertEqual(labels.loc[1], "New A")

    def test_concentration_measures(self):
        """Use a strictly greater than 1% threshold and identify the leader."""
        month = pd.date_range("2020-01-01", periods=1, freq="MS", name="month")
        values = pd.DataFrame({"A": [60], "B": [20], "C": [19], "D": [1]}, index=month)
        result = hhi.concentration_measures(values, pd.Series({name: name for name in values}))
        self.assertEqual(result.loc[0, "countries_above_1pct"], 3)
        self.assertEqual(result.loc[0, "top1_country"], "A")
        self.assertAlmostEqual(result.loc[0, "top3_share"], 99)

    def test_monthly_concentration(self):
        """Summarize the whole monthly input using exports as the denominator."""
        exports = pd.DataFrame({
            "month": ["2020-01-01"] * 4, "country": ["A", "B", "C", "D"],
            "export_value_usd": [40, 30, 20, 10],
        })
        result = hhi.monthly_concentration(exports)
        self.assertEqual(result.loc[0, "total_export_value"], 100)
        self.assertAlmostEqual(result.loc[0, "hhi"], 3000)
        self.assertEqual(result.loc[0, "top1_share"], 40)

    def test_rolling_concentration(self):
        """Use twelve calendar months of summed exports and block windows with gaps."""
        months = pd.date_range("2020-01-01", periods=14, freq="MS").delete(12)
        exports = pd.DataFrame({
            "month": months, "country": "A", "export_value_usd": [1] * 11 + [9, 1],
        })
        result = hhi.rolling_concentration(exports).set_index("month")
        self.assertEqual(result.loc["2020-12-01", "total_export_value"], 20)
        self.assertEqual(result.loc["2020-12-01", "hhi"], 10_000)
        self.assertTrue(pd.isna(result.loc["2021-02-01", "hhi"]))

    def test_save_concentration_figures(self):
        """Generate both requested PNGs with a minimal time series."""
        dates = pd.date_range("2020-01-01", periods=2, freq="MS")
        summary = pd.DataFrame({
            "month": dates, "rolling12_hhi_fixed_panel": [3000, 3100],
            "rolling12_hhi_fixed_panel_strict": [3000, 3100], "panel_reporters_imputed": [0, 1],
        })
        values = pd.DataFrame({"A": [40, 50], "B": [30, 20]}, index=dates)
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder)
            hhi.save_concentration_figures(
                directory, summary, values, pd.Series({"A": "A", "B": "B"}),
                values.columns,
            )
            for name in ("rolling_hhi.png", "top5_exporter_shares.png"):
                self.assertTrue((directory / name).read_bytes().startswith(b"\x89PNG\r\n\x1a\n"))

    def test_screen_coverage(self):
        """Exclude the current month from the baseline and keep exactly 80%."""
        months = pd.date_range("2020-01-01", periods=14, freq="MS", name="month")
        values = pd.DataFrame(1.0, index=months, columns=range(5))
        values.iloc[-2, -1] = None
        values.iloc[-1, -2:] = None
        result = hhi.screen_coverage(values)
        self.assertEqual(result["dropped"].tail(2).tolist(), [False, True])
        self.assertEqual(result["trailing_12_month_average"].iloc[-2], 5)

    def test_calculate_hhi(self):
        """Use squared shares on the 10,000 scale and leave zero totals undefined."""
        result = hhi.calculate_hhi(pd.DataFrame([[1, 3], [0, 0], [None, 1]]))
        self.assertEqual(result.iloc[0], 6250)
        self.assertTrue(pd.isna(result.iloc[1]))
        self.assertEqual(result.iloc[2], 10_000)

    def test_combine_china_hong_kong(self):
        """Pool their shares without changing totals or substituting a missing value."""
        values = pd.DataFrame({156: [20, 20], 344: [30, None], 458: [50, 50]})
        combined = hhi.combine_china_hong_kong(values)
        self.assertEqual(combined.iloc[0].sum(), 100)
        self.assertEqual(hhi.calculate_hhi(combined).iloc[0], 5000)
        self.assertTrue(combined.iloc[1].isna().all())

    def test_top_five_coverage(self):
        """Audit missing leaders even in a month excluded by the coverage screen."""
        months = pd.date_range("2020-01-01", periods=2, freq="MS")
        values = pd.DataFrame({1: [50, None], 2: [40, 5], 3: [30, None]}, index=months)
        labels = pd.Series({1: "A", 2: "B", 3: "C"})
        coverage = pd.DataFrame({"dropped": [False, True]}, index=months)
        top, gaps = hhi.top_five_coverage(values, labels, coverage)
        self.assertEqual(top.tolist(), [1, 2, 3])
        self.assertEqual(gaps.tolist(), ["", "A; C"])

    def test_select_fixed_panel(self):
        """Use 180 historical months and require a report in both recent years."""
        dates = pd.date_range("2010-01-01", "2026-01-01", freq="MS")
        values = pd.DataFrame(1.0, index=dates, columns=["boundary", "short", "no2025", "no2026"])
        values.iloc[:9, 0] = None
        values.iloc[:10, 1] = None
        values.loc["2025", "no2025"] = None
        values.loc["2026", "no2026"] = None
        self.assertEqual(hhi.select_fixed_panel(values).index.tolist(), ["boundary"])

    def test_top_feature_panel(self):
        """Rank observed 2018–2024 exports only after enforcing coverage and recent reports."""
        dates = pd.date_range("2010-01-01", "2026-01-01", freq="MS")
        values = pd.DataFrame({code: float(code) for code in range(1, 14)}, index=dates)
        values.iloc[:4, values.columns.get_loc(13)] = None
        values.loc["2026", 12] = None
        result = hhi.top_feature_panel(values)
        self.assertEqual(result.index.tolist(), list(range(11, 1, -1)))

    def test_origin_panel(self):
        """Exclude reporters that only become complete after the first origin."""
        dates = pd.date_range("2010-01-01", periods=4, freq="MS")
        values = pd.DataFrame({1: [1, 1, 1, 1], 2: [None, None, 100, 100]}, index=dates)
        self.assertEqual(hhi.origin_panel(values, dates[-1], 2).tolist(), [1])

    def test_available_panel_values(self):
        """Keep a carry for six missing months then stop, with an availability offset."""
        dates = pd.date_range("2020-01-01", periods=8, freq="MS")
        values = pd.DataFrame({1: [5, *([None] * 7)]}, index=dates)
        available = hhi.available_panel_values(values, 2, 6)
        self.assertAlmostEqual(available.loc["2020-09-01", 1], 5)
        self.assertTrue(pd.isna(available.loc["2020-10-01", 1]))

    def test_interpolate_panel_gaps(self):
        """Fill an entire two-month gap geometrically and skip long or open gaps."""
        values = pd.DataFrame({"A": [None, 1, None, None, 8, None, None, None, 2, None, 0, None]})
        filled, flags = hhi.interpolate_panel_gaps(values)
        self.assertAlmostEqual(filled.loc[2, "A"], 2)
        self.assertAlmostEqual(filled.loc[3, "A"], 4)
        self.assertEqual(flags.index[flags["A"]].tolist(), [2, 3])
        self.assertEqual(filled.loc[10, "A"], 0)

    def test_causal_log_fill(self):
        """Carry only positive past donors and leave leading or too-long gaps open."""
        values = pd.Series([None, 4, None, None, None, 16, 0, None, 25])
        filled = hhi.causal_log_fill(values, limit=2)
        np.testing.assert_allclose(filled, [np.nan, 4, 4, 4, np.nan, 16, 0, np.nan, 25])
        pd.testing.assert_series_equal(filled.iloc[:5], hhi.causal_log_fill(values.iloc[:5], limit=2))

    def test_backtest_hhi_features(self):
        """Freeze panel eligibility using the first origin and delay feature availability."""
        dates = pd.date_range("2010-01-01", "2011-05-01", freq="MS")
        exports = pd.DataFrame([
            (month, code, code, value)
            for month in dates
            for code, value in ((1, 4), (2, 100))
            if (code == 1 and (month.year == 2010 or month == dates[-1])) or (code == 2 and month >= dates[2])
        ], columns=["month", "country_code", "country", "export_value_usd"])
        features = hhi.backtest_hhi_features(exports, "2011-01-01", carry_limit=3)
        self.assertNotIn(dates[0], features.index)
        self.assertEqual(features.loc["2011-05-01", "hhi"], 10_000)
        self.assertEqual(features.loc["2011-05-01", "share_1"], 100)
        self.assertTrue(pd.isna(features.loc["2011-06-01", "hhi"]))
        self.assertEqual(features.loc["2011-07-01", "hhi"], 10_000)
        self.assertEqual(features.loc["2011-02-01", "rolling12_hhi"], 10_000)

    def test_annual_panel_share(self):
        """Weight monthly observations by reported export value when totaling years."""
        dates = pd.to_datetime(["2018-01-01", "2018-02-01", "2024-01-01"])
        values = pd.DataFrame({1: [10, 10, 4], 2: [0, 30, 6]}, index=dates)
        self.assertEqual(hhi.annual_panel_share(values, [1])["share"].tolist(), [0.4, 0.4])

    def test_china_panel_sensitivity(self):
        """Add China's observed values only within the historical sensitivity period."""
        dates = pd.to_datetime(["2024-11-01", "2024-12-01", "2025-01-01"])
        values = pd.DataFrame({156: [10, None, 90], 344: [10, 10, 10]}, index=dates)
        result = hhi.china_panel_sensitivity(values, values[[344]])
        self.assertEqual(result.loc["2024-11-01", "hhi_fixed_panel_with_china"], 5_000)
        self.assertTrue(pd.isna(result.loc["2024-12-01", "hhi_fixed_panel_with_china"]))
        self.assertNotIn(dates[-1], result.index)

    def test_reporter_names(self):
        """List every reporter flagged in a month and leave complete months blank."""
        mask = pd.DataFrame({1: [True, False], 2: [True, False]})
        self.assertEqual(hhi.reporter_names(mask, pd.Series({1: "A", 2: "B"})).tolist(), ["A; B", ""])

    def test_build_fixed_panel(self):
        """Use one membership while withholding strict HHI across an imputed gap."""
        dates = pd.date_range("2010-01-01", "2026-01-01", freq="MS")
        values = pd.DataFrame(10.0, index=dates, columns=[1, 2])
        values.loc["2025-12-01", 2] = None
        result, adjusted, _ = hhi.build_fixed_panel(values, pd.Series({1: "A", 2: "B"}))
        self.assertAlmostEqual(adjusted.loc["2025-12-01", 2], 10)
        self.assertEqual(result.loc["2025-12-01", "panel_imputed_reporters"], "B")
        self.assertAlmostEqual(result.loc["2025-12-01", "hhi_fixed_panel"], 5_000)
        self.assertTrue(pd.isna(result.loc["2025-12-01", "hhi_fixed_panel_strict"]))
        self.assertEqual(result.loc["2026-01-01", "rolling12_panel_imputed_months"], 1)
        self.assertTrue(pd.isna(result.loc["2026-01-01", "rolling12_hhi_fixed_panel_strict"]))

    def test_write_panel_audit(self):
        """Report missing months by year and count usable observations."""
        dates = pd.date_range("2010-01-01", "2026-01-01", freq="MS")
        values = pd.DataFrame({1: 1.0}, index=dates)
        labels = pd.Series({1: "A"})
        fixed, _, membership = hhi.build_fixed_panel(values, labels)
        old_gaps = pd.Series("", index=dates)
        old_gaps.loc["2025-10-01"] = "B"
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "audit.md"
            shares = hhi.annual_panel_share(values, membership.index)
            hhi.write_panel_audit(path, fixed, membership, labels, old_gaps, shares, pd.DataFrame())
            audit = path.read_text(encoding="utf-8")
        self.assertIn("| 2025 | B | Oct |", audit)
        self.assertIn("| Strict | 193 | 2026-01 | 182 | 2026-01 |", audit)

    def test_build_hhi(self):
        """Hold panel membership fixed through a gap and exclude a sparse top exporter."""
        months = pd.date_range("2020-01-01", periods=22, freq="MS")
        raw = pd.DataFrame([
            (month, code, country, value)
            for index, month in enumerate(months)
            for code, country, value in ((1, "A", 1), (2, "B", 3), (3, "C", 100))
            if (code != 2 or index != 0) and (code != 3 or index not in (1, 2, 20, 21))
        ], columns=["month", "country_code", "country", "export_value_usd"])
        monthly, panel, audit = hhi.build_hhi(raw)
        self.assertEqual(panel["country_code"].tolist(), [2, 1])
        self.assertTrue(pd.isna(monthly.loc[0, "hhi_fixed_panel"]))
        self.assertEqual(monthly.loc[3, "hhi_fixed_panel"], 6250)
        self.assertGreater(monthly.loc[3, "hhi_all_reporters"], 9000)
        self.assertTrue(audit["dropped"].tail(2).all())

    def test_write_hhi_report(self):
        """Write decisions and the comparable sensitivity results."""
        months = pd.date_range("2020-01-01", periods=2, freq="MS", name="month")
        coverage = pd.DataFrame({
            "dropped": [False, True], "reporter_count": [10, 7],
            "coverage_ratio": [1, 0.7], "trailing_12_month_average": [10, 10],
        }, index=months)
        panel = pd.DataFrame({
            "country": ["A"], "country_code": [1], "observed_months": [1],
            "coverage": [1.0], "export_value_usd": [50],
        })
        monthly = pd.DataFrame({"hhi_fixed_panel": [10_000], "hhi_all_reporters": [1500]})
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "report.md"
            hhi.write_hhi_report(path, monthly, panel, coverage, pd.Series(["", "A"], index=months))
            report = path.read_text(encoding="utf-8")
        self.assertIn("| 2020-02 | 7 | 10.00 | 70.00% | Drop |", report)
        self.assertIn("All reporters mean HHI over comparable months: 1,500.00", report)
        self.assertIn("| 2020-02 | A | Dropped |", report)

    def test_main(self):
        """Stop when the cleaned exports input is missing."""
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(SystemExit, "exports_monthly.csv"):
                hhi.main(Path(folder))
