"""Offline tests for the raw data downloads and inventory."""

import calendar
import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pandas as pd

from src import download


class DownloadTests(unittest.TestCase):
    def test_download_comtrade(self):
        """Retry a failed year, skip an empty year, and save successful rows."""
        client = Mock(
            side_effect=[
                RuntimeError("private request details"),
                pd.DataFrame({"period": [201001], "primaryValue": [42]}),
                pd.DataFrame(),
            ]
        )
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / download.COMTRADE_FILENAME
            output = io.StringIO()
            with (
                patch.dict(sys.modules, {"comtradeapicall": SimpleNamespace(getFinalData=client)}),
                patch.object(download, "sleep") as pause,
                contextlib.redirect_stdout(output),
                self.assertLogs(download.LOGGER, "WARNING") as warnings,
            ):
                download.download_comtrade("test-key", 2010, 2011, path)
            self.assertEqual(pd.read_csv(path)["period"].tolist(), [201001])

        pause.assert_called_once()
        self.assertEqual(client.call_count, 3)
        first_request = client.call_args_list[0].kwargs
        self.assertEqual(
            first_request["period"], ",".join(f"2010{month:02d}" for month in range(1, 13))
        )
        self.assertEqual(
            {field: first_request[field] for field in (
                "typeCode", "freqCode", "clCode", "reporterCode",
                "cmdCode", "flowCode", "partnerCode", "includeDesc",
            )},
            {
                "typeCode": "C", "freqCode": "M", "clCode": "HS", "reporterCode": None,
                "cmdCode": "8542", "flowCode": "X", "partnerCode": "0", "includeDesc": True,
            },
        )
        self.assertIn("2010: 1 rows", output.getvalue())
        self.assertIn("2011: 0 rows", output.getvalue())
        self.assertIn("zero rows for 2011", warnings.output[-1])
        self.assertNotIn("private request details", " ".join(warnings.output))

    def test_download_fred(self):
        """Write a dated IPG3344S CSV and preserve it on a repeat download."""
        client = Mock()
        client.get_series.return_value = pd.Series([4.5], index=pd.to_datetime(["2020-01-01"]))
        fred = Mock(return_value=client)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / download.FRED_FILENAME
            with patch.dict(sys.modules, {"fredapi": SimpleNamespace(Fred=fred)}):
                download.download_fred("test-key", path)
                with self.assertRaises(FileExistsError):
                    download.download_fred("test-key", path)

            self.assertEqual(
                pd.read_csv(path).to_dict("records"),
                [{"observation_date": "2020-01-01", "IPG3344S": 4.5}],
            )
        client.get_series.assert_called_once_with("IPG3344S")

    def test_check_files(self):
        """Report CSV and WSTS coverage and identify a missing FRED file."""
        wsts = pd.DataFrame(
            [[2020, None], ["Worldwide", 42]],
            columns=["Region", calendar.month_name[1]],
        ).reindex(columns=["Region", *list(calendar.month_name)[1:]])
        with tempfile.TemporaryDirectory() as folder:
            raw = Path(folder)
            (raw / download.COMTRADE_FILENAME).write_text("period\n201003\n201001\n")
            wsts.to_excel(raw / download.WSTS_FILENAME, sheet_name="Monthly Data", startrow=3,
                          index=False, engine="openpyxl")
            output = io.StringIO()
            with patch.object(download, "RAW_DIR", raw), contextlib.redirect_stdout(output):
                download.check_files()

        report = output.getvalue()
        self.assertIn("comtrade_8542_exports.csv: 2 rows, date range 2010-01-01 to 2010-03-01", report)
        self.assertIn("fred_ipg3344s.csv: missing", report)
        self.assertIn("wsts_historical_billings.xlsx: 1 rows, date range 2020-01-01 to 2020-01-01", report)
