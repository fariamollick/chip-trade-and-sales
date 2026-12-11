"""Tests for the origin-aligned publication-lag comparison."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd

from src import trade_backtest


class TradeBacktestTests(unittest.TestCase):
    def test_direct_forecast(self):
        """Fit finite forecasts from a training history and its origin features."""
        dates = pd.date_range("2010-01-01", periods=60, freq="MS")
        t = np.arange(len(dates))
        sales = pd.Series(np.exp(4 + 0.002 * t + 0.01 * np.sin(t / 6)), index=dates)
        features = pd.DataFrame({"hhi": 1500 + 100 * np.cos(t / 8)}, index=dates)
        result = trade_backtest.direct_forecast(sales, 6, features, with_hhi=True)
        self.assertEqual(len(result), 6)
        self.assertTrue(np.isfinite(result).all())

    def test_evaluate_publication_lags(self):
        """Count missing origins per horizon for both models on identical samples."""
        dates = pd.date_range("2017-12-01", periods=8, freq="MS")
        sales = pd.Series(40.0, index=dates)
        features = pd.DataFrame({"hhi": [1500, np.nan, *([1700] * 6)]}, index=dates)
        with (
            patch.object(trade_backtest, "export_matrix", return_value=(None, None)),
            patch.object(trade_backtest, "top_feature_panel", return_value=features),
            patch.object(trade_backtest, "select_fixed_panel", return_value=features),
            patch.object(trade_backtest, "backtest_hhi_features", return_value=features) as build,
            patch.object(trade_backtest, "direct_forecast",
                         side_effect=lambda train, steps, features, with_hhi: [40] * steps),
        ):
            results, tests, _ = trade_backtest.evaluate_publication_lags(None, sales)
        self.assertEqual([call.kwargs["reporting_lag"] for call in build.call_args_list], [2, 4, 6] * 2)
        results = results.loc[results["model"].str.startswith("seasonal_regression")]
        self.assertTrue(results["skipped_origins"].eq(1).all())
        self.assertTrue(results["mae_usd"].eq(0).all())
        self.assertTrue(tests.loc[tests["comparison"].eq("hhi_vs_placebo"), "n"].eq(0).all())

    def test_reporter_blockers(self):
        """Count each unavailable reporter and identify sole blockers."""
        dates = pd.date_range("2010-01-01", "2026-01-01", freq="MS")
        values = pd.DataFrame({1: 10.0, 2: 5.0}, index=dates)
        values.loc["2020-01":"2020-04", 2] = np.nan
        origins = pd.to_datetime(["2020-06-01", "2020-08-01", "2020-10-01"])
        results = trade_backtest.reporter_blockers(values, pd.Series({1: "A", 2: "B"}), origins, "2017-12-01")
        row = results.query("panel == 'fixed_47' and country_code == 2 and publication_lag_months == 2").iloc[0]
        self.assertEqual(row.origins_blocked, 1)
        self.assertEqual(row.origins_blocked_by_this_reporter_only, 1)

    def test_diebold_mariano(self):
        """Match a hand-calculated one-step statistic and pair only common dates."""
        dates = pd.date_range("2020-01-01", periods=4, freq="MS")
        baseline = pd.Series([2.0, 4.0, 6.0, 100.0], index=dates)
        alternative = pd.Series([1.0, 2.0, 3.0], index=dates[:3])
        result = trade_backtest.diebold_mariano(baseline, alternative, 1)
        self.assertEqual(result["n"], 3)
        self.assertAlmostEqual(result["dm_stat"], 2 / np.sqrt(2 / 9))
        self.assertLess(result["p_value"], 0.05)

    def test_main(self):
        """Stop when the processed sales input is missing."""
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(SystemExit, "sales_monthly.csv"):
                trade_backtest.main(Path(folder))
