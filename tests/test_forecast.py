"""Offline tests for seasonal sales forecasts and expanding-window evaluation."""

import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import numpy as np
import pandas as pd

from src import forecast


class ForecastTests(unittest.TestCase):
    def test_load_sales(self):
        """Load sales in calendar order with explicit monthly frequency."""
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "sales.csv"
            path.write_text("month,sales_usd\n2020-02-01,20\n2020-01-01,10\n", encoding="utf-8")
            sales = forecast.load_sales(path)
        self.assertEqual(sales.tolist(), [10, 20])
        self.assertEqual(sales.index.freqstr, "MS")

    def test_seasonal_naive(self):
        """Repeat matching calendar months from the latest full year."""
        prediction = forecast.seasonal_naive(pd.Series(range(1, 25)), 13)
        np.testing.assert_equal(prediction, [*range(13, 25), 13])

    def test_fit_sarimax(self):
        """Use log sales and retry a nonconverged fit with the alternate optimizer."""
        model = Mock()
        converged = SimpleNamespace(mle_retvals={"converged": True}, aic=5.0)
        model.fit.side_effect = [SimpleNamespace(mle_retvals={"converged": False}), converged]
        sarimax = Mock(return_value=model)
        modules = {
            "statsmodels.tools.sm_exceptions": SimpleNamespace(ConvergenceWarning=UserWarning),
            "statsmodels.tsa.statespace.sarimax": SimpleNamespace(SARIMAX=sarimax),
        }
        with patch.dict(sys.modules, modules):
            result = forecast.fit_sarimax(pd.Series([10.0, 20.0]), (0, 1, 0), (0, 1, 0, 12))
        self.assertIs(result, converged)
        np.testing.assert_allclose(sarimax.call_args.args[0], np.log([10, 20]))
        self.assertEqual([call.kwargs["method"] for call in model.fit.call_args_list], ["lbfgs", "powell"])

    def test_select_order(self):
        """Select the lowest AIC from nine candidates using the supplied window only."""
        train = pd.Series([10, 20])
        scores = [3, 4, 1, 5, 9, 2, 6, 7, 8]
        with patch.object(forecast, "fit_sarimax", side_effect=[SimpleNamespace(aic=a) for a in scores]) as fit:
            order, seasonal, grid = forecast.select_order(train)
        self.assertEqual((order, seasonal), (forecast.ORDERS[0], forecast.SEASONAL_ORDERS[2]))
        self.assertEqual(grid["aic"].tolist(), scores)
        self.assertTrue(all(call.args[0] is train for call in fit.call_args_list))

    def test_sarima_forecast(self):
        """Exponentiate predicted log sales before evaluating in dollars."""
        fitted = Mock()
        fitted.forecast.return_value = np.log([100, 150])
        with patch.object(forecast, "fit_sarimax", return_value=fitted):
            results = forecast.sarima_forecast(
                pd.Series([10, 20]), 2, order=(0, 1, 0), seasonal_order=(0, 1, 0, 12)
            )
        np.testing.assert_allclose(results, [100, 150])
        fitted.forecast.assert_called_once_with(2)

    def test_rolling_backtest(self):
        """Train through each origin and score the exact target at each horizon."""
        dates = pd.date_range("2023-10-01", periods=5, freq="MS")
        series = pd.Series([10, 20, 30, 40, 50], index=dates)
        model = Mock(side_effect=[[20, 20, 20], [30], [40]])
        errors = forecast.rolling_backtest(model, series, "2023-12-01", horizons=(1, 3))
        self.assertEqual(errors["horizon"].tolist(), [1, 3, 1, 1])
        self.assertEqual(errors["absolute_error"].tolist(), [10, 30, 10, 10])
        self.assertAlmostEqual(errors.loc[1, "absolute_percentage_error"], 60)
        self.assertEqual(errors.loc[1, "origin"], dates[1])
        self.assertEqual(errors.loc[1, "target"], dates[4])
        self.assertEqual([call.args[0].tolist() for call in model.call_args_list], [
            [10, 20], [10, 20, 30], [10, 20, 30, 40],
        ])
        only_three = forecast.rolling_backtest(Mock(return_value=[20, 20, 20]), series,
                                               "2023-12-01", horizons=(3,))
        self.assertEqual(only_three["target"].tolist(), [dates[4]])

        features = pd.DataFrame({"hhi": [4, np.nan, 100, 200, 300]}, index=dates)
        featured_model = Mock(return_value=[20, 20, 20])
        forecast.rolling_backtest(featured_model, series, "2023-12-01", horizons=(3,), features=features)
        _, _, train_features = featured_model.call_args.args
        np.testing.assert_allclose(train_features["hhi"], [4, 4])

        dates = pd.date_range("2024-01-01", periods=10, freq="MS")
        features = pd.DataFrame({"hhi": [4, *([np.nan] * 7), 9, 10]}, index=dates)
        stale = forecast.rolling_backtest(Mock(return_value=[20]), pd.Series(30, index=dates),
                                          dates[1], horizons=(1,), features=features)
        self.assertEqual(stale["origin"].tolist(), dates[:9].delete(7).tolist())

    def test_summarize_errors(self):
        """Assign a forecast crossing January 2024 to its target month."""
        errors = pd.DataFrame({
            "origin": pd.to_datetime(["2023-09-01", "2023-10-01"]),
            "target": pd.to_datetime(["2023-12-01", "2024-01-01"]),
            "horizon": [3, 3],
            "absolute_error": [10, 30],
            "absolute_percentage_error": [1, 3],
        })
        report = forecast.summarize_errors({"model": errors}).set_index("period")
        self.assertEqual(report.loc["overall", "mae_usd"], 20)
        self.assertEqual(report.loc["before_2024", "mape_pct"], 1)
        self.assertEqual(report.loc["2024_onward", "mape_pct"], 3)

    def test_plot_sales(self):
        """Produce separate PNGs for levels and log sales."""
        values = pd.Series([10, 12], index=pd.date_range("2023-12-01", periods=2, freq="MS"))
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder)
            forecast.plot_sales(values, directory)
            for name in ("sales_monthly.png", "log_sales_monthly.png"):
                self.assertTrue((directory / name).read_bytes().startswith(b"\x89PNG"))

    def test_main(self):
        """Stop when the required processed input is missing."""
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(SystemExit, "sales_monthly.csv"):
                forecast.main(Path(folder))
