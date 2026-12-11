"""Verify the static dashboard build and its aggregate-only data boundary."""

import json
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.build_dashboard import load_dashboard_data, main


class DashboardTests(unittest.TestCase):
    def test_load_dashboard_data(self):
        """Report the exact missing aggregate input before building."""
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(SystemExit, "concentration_monthly.csv"):
                load_dashboard_data(Path(folder))

    def test_main(self):
        """Build one HTML file with safe JSON, forecast data and no key material."""
        secret = "fixture-secret-that-must-never-leave-the-environment"
        inputs = {
            "outputs/tables/concentration_monthly.csv": (
                "month,rolling12_hhi_fixed_panel_strict,rolling12_hhi,rolling12_hhi_china_hong_kong_combined,"
                "panel_missing_reporters,hhi,top5_missing_reporters\n"
                "2024-01-01,1600,1500,1700,,1490,\n"
            ),
            "outputs/tables/trade_panel_features.csv": (
                "available_month,rolling12_hhi,share_344,publication_lag_months,unused_key\n"
                f"2024-03-01,1620,32.5,2,{secret}\n"
            ),
            "data/processed/exports_monthly.csv": (
                "month,country_code,country,export_value_usd\n2024-01-01,344,Hong Kong SAR </script>,20\n"
            ),
            "data/processed/sales_monthly.csv": "month,sales_usd\n2024-01-01,45000000000\n",
            "outputs/tables/baseline_forecast_monthly.csv": "month,forecast_usd\n2024-01-01,43000000000\n",
            "outputs/tables/baseline_errors.csv": (
                "model,horizon,period,mae_usd,mape_pct\nsarima_log,1,2024_onward,2000000000,4.4\n"
            ),
            "outputs/tables/trade_lag_backtest.csv": (
                "panel,publication_lag_months,model,horizon,evaluated_origins,mae_usd,mape_pct\n"
                "top10,2,seasonal_regression,1,106,2700000000,4.5\n"
                "top10,2,seasonal_regression_hhi,1,106,2690000000,4.5\n"
            ),
            "outputs/tables/trade_dm_tests.csv": (
                "panel,publication_lag_months,horizon,comparison,p_value,mean_absolute_error_gain_usd\n"
                "top10,2,1,hhi_vs_baseline,0.89754,3600000\n"
                "top10,2,1,hhi_vs_placebo,0.85334,-5900000\n"
            ),
            "data/raw/comtrade_8542_exports.csv": f"raw fixture with key material\n{secret}\n",
        }
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for relative, contents in inputs.items():
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(contents, encoding="utf-8")
            with patch.dict(os.environ, {"COMTRADE_KEY": secret, "FRED_KEY": secret}):
                main(root)
            self.assertEqual([p.name for p in (root / "docs").iterdir()], ["index.html"])
            page = (root / "docs" / "index.html").read_text(encoding="utf-8")

        for forbidden in (secret, "COMTRADE_KEY", "FRED_KEY", "unused_key", "raw fixture"):
            self.assertNotIn(forbidden, page)
        self.assertIn("p = 0.898", page)
        self.assertIn("Data through January 2024", page)
        encoded = re.search(r'id="dashboard-data">(.*?)</script>', page, re.DOTALL).group(1)
        self.assertNotIn("<", encoded)
        data = json.loads(encoded)
        self.assertEqual(data["sales"]["forecast_usd"], [43_000_000_000])
        self.assertEqual(data["concentration"]["top10"], [1620])
        self.assertEqual(data["shares"]["month"], ["2024-01-01"])
        self.assertEqual(data["leaders"][0]["label"], "Hong Kong SAR </script>")
