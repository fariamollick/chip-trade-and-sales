"""Download raw trade and FRED data and report the files available locally."""

import logging
from calendar import month_name
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from time import sleep

import pandas as pd

RAW_DIR = Path(__file__).resolve().parents[1] / "data" / "raw"
COMTRADE_FILENAME = "comtrade_8542_exports.csv"
FRED_FILENAME = "fred_ipg3344s.csv"
WSTS_FILENAME = "wsts_historical_billings.xlsx"
LOGGER = logging.getLogger(__name__)


def download_comtrade(key, start_year, end_year, out_path):
    """Save monthly HS 8542 exports to the world for an inclusive year range."""
    from comtradeapicall import getFinalData

    destination = Path(out_path)
    if destination.exists():
        raise FileExistsError(f"Raw file already exists: {destination}")
    if start_year > end_year:
        raise ValueError("start_year must be less than or equal to end_year")

    yearly_data = []
    max_retries = 3
    for year in range(start_year, end_year + 1):
        periods = ",".join(f"{year:04d}{month:02d}" for month in range(1, 13))
        for attempt in range(max_retries + 1):
            try:
                # Client diagnostics can include request details containing the key.
                with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
                    rows = getFinalData(
                        key,
                        typeCode="C",
                        freqCode="M",
                        clCode="HS",
                        period=periods,
                        reporterCode=None,
                        cmdCode="8542",
                        flowCode="X",
                        partnerCode="0",
                        partner2Code=None,
                        customsCode=None,
                        motCode=None,
                        maxRecords=250_000,
                        includeDesc=True,
                    )
            except Exception:
                rows = None

            if rows is not None:
                break
            if attempt == max_retries:
                raise RuntimeError(
                    f"UN Comtrade request failed for {year} after {max_retries} retries."
                )
            LOGGER.warning("UN Comtrade request failed for %s. Retrying.", year)
            sleep(2)

        print(f"UN Comtrade {year}: {len(rows):,} rows")
        if rows.empty:
            LOGGER.warning("UN Comtrade returned zero rows for %s.", year)
        else:
            yearly_data.append(rows)

    if yearly_data:
        combined = pd.concat(yearly_data, ignore_index=True)
    else:
        combined = pd.DataFrame(columns=["period", "reporterCode", "primaryValue"])

    # Write only after all requests finish, and keep existing raw files intact.
    combined.to_csv(destination, index=False, mode="x")


def download_fred(key, out_path):
    """Save FRED series IPG3344S with its observation dates."""
    from fredapi import Fred

    destination = Path(out_path)
    if destination.exists():
        raise FileExistsError(f"Raw file already exists: {destination}")

    try:
        # Client errors and request diagnostics can include the API key.
        with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            observations = Fred(api_key=key).get_series("IPG3344S")
    except Exception:
        raise RuntimeError("FRED request failed for IPG3344S.") from None

    observations.rename("IPG3344S").to_csv(
        destination, index_label="observation_date", mode="x"
    )


def check_files():
    """Print raw-file presence, row counts, and available observation dates."""
    expected = {COMTRADE_FILENAME, FRED_FILENAME, WSTS_FILENAME}
    present = {
        path.name
        for path in RAW_DIR.glob("*")
        if path.is_file() and not path.name.startswith(".")
    }

    for name in sorted(expected | present):
        path = RAW_DIR / name
        if name not in present:
            print(f"{name}: missing")
            continue

        dates = pd.DatetimeIndex([])
        if path.suffix.lower() == ".csv":
            rows = pd.read_csv(path)
            row_count = len(rows)
            if "period" in rows:
                periods = rows["period"].astype("string").str.replace(r"[.]0$", "", regex=True)
                dates = pd.to_datetime(periods, format="%Y%m", errors="coerce")
            elif "observation_date" in rows:
                dates = pd.to_datetime(rows["observation_date"], errors="coerce")
            elif "date" in rows:
                dates = pd.to_datetime(rows["date"], errors="coerce")
        elif name == WSTS_FILENAME:
            rows = pd.read_excel(path, sheet_name="Monthly Data", header=3)
            labels = rows.iloc[:, 0].astype("string").str.strip()
            year_labels = labels.str.fullmatch(r"\d{4}", na=False)
            row_count = int((labels.notna() & labels.ne("") & ~year_labels).sum())
            # WSTS lists years on separate rows and months across columns.
            years = labels.where(year_labels).ffill()
            worldwide = labels.eq("Worldwide").fillna(False)
            available_months = []
            for month in range(1, 13):
                values = pd.to_numeric(rows.loc[worldwide, month_name[month]], errors="coerce")
                available_years = years.loc[values.dropna().index].dropna()
                available_months.extend(available_years + f"{month:02d}")
            dates = pd.to_datetime(available_months, format="%Y%m", errors="coerce")
        else:
            print(f"{name}: present, row count and date range unavailable")
            continue

        valid_dates = dates.dropna()
        date_range = "unavailable"
        if len(valid_dates):
            date_range = f"{valid_dates.min():%Y-%m-%d} to {valid_dates.max():%Y-%m-%d}"
        print(f"{name}: {row_count:,} rows, date range {date_range}")
