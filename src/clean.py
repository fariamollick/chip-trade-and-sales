"""Build the monthly CSVs and audit the raw inputs. Run with python -m src.clean."""

from calendar import month_name
from pathlib import Path

import pandas as pd

from src.download import COMTRADE_FILENAME, FRED_FILENAME, WSTS_FILENAME

ROOT = Path(__file__).resolve().parents[1]
MONTH_NUMBERS = {name: f"{number:02d}" for number, name in enumerate(month_name) if number}
REGIONS = ["Americas", "Europe", "Japan", "Asia Pacific"]
AGGREGATES = r"(?i)^(world|all countries|european union(?:\s*\([^)]*\))?|eu-?27)$"
REGIONAL_LABELS = (
    r"(?i)\bother\b|\bn\.?\s*e\.?\s*s\b|"
    r"^(?!south africa$)(?:africa|americas|asia|asia pacific|europe|latin america|"
    r"middle east|oceania|(?:east|west|north|south|central|eastern|western|northern|"
    r"southern|south-east|southeast|sub-saharan)\s+(?:africa|america|asia|europe))$"
)


def clean_exports(raw):
    """Select world export totals and return tidy exports with filtering diagnostics."""
    counts = {"Raw Comtrade rows": len(raw)}
    totals = raw
    for column, value, description in (
        ("partnerCode", 0, "World partner (partnerCode 0)"),
        ("motCode", 0, "Total transport mode (motCode 0)"),
        ("customsCode", "C00", "Total customs procedure (customsCode C00)"),
        ("partner2Code", 0, "World second partner (partner2Code 0)"),
    ):
        totals = totals.loc[totals[column].eq(value)]
        counts[description] = len(totals)

    if not totals["mosCode"].eq(0).all():
        raise ValueError("Non-total mode-of-supply codes remain after filtering.")

    # The classification level marks HS 8542 as an aggregate. Reporter codes and
    # names identify geographic aggregates without discarding ordinary HS totals.
    aggregate = totals["reporterCode"].eq(0) | totals["reporterDesc"].str.strip().str.match(
        AGGREGATES, na=False
    )
    totals = totals.loc[~aggregate]
    counts["After removing geographic aggregates"] = len(totals)
    totals = totals.drop_duplicates()
    counts["After removing exact duplicates among retained totals"] = len(totals)
    if totals.empty:
        raise ValueError("No Comtrade overall-total reporter rows remain.")

    if totals.duplicated(["reporterCode", "period"]).any():
        raise ValueError("Conflicting Comtrade reporter-month totals require review.")

    exports = totals.rename(columns={
        "reporterDesc": "country",
        "reporterCode": "country_code",
        "primaryValue": "export_value_usd",
    })[["country", "country_code", "export_value_usd"]].copy()
    exports.insert(0, "month", pd.to_datetime(totals["period"].astype(str), format="%Y%m"))
    exports["is_regional_label"] = exports["country"].str.strip().str.contains(
        REGIONAL_LABELS, regex=True, na=False
    )
    return exports.sort_values(["month", "country_code"]).reset_index(drop=True), counts


def wsts_monthly_values(raw):
    """Reshape a WSTS sheet into month-by-region billings in its original units."""
    labels = raw.iloc[:, 0].astype("string").str.strip()
    years = labels.where(labels.str.fullmatch(r"\d{4}", na=False)).ffill()
    rows = raw.assign(year=years, region=labels).loc[labels.isin([*REGIONS, "Worldwide"])]
    monthly = rows.melt(
        id_vars=["year", "region"], value_vars=list(MONTH_NUMBERS),
        var_name="month_name", value_name="billings",
    )
    monthly["month"] = pd.to_datetime(
        monthly["year"] + monthly["month_name"].map(MONTH_NUMBERS), format="%Y%m"
    )
    if monthly.duplicated(["month", "region"]).any():
        raise ValueError("Duplicate WSTS region-month rows require review.")
    return monthly.pivot(index="month", columns="region", values="billings").sort_index()


def check_wsts_smoothing(monthly_raw, moving_raw):
    """Compare the published 3MMA with a trailing mean of worldwide monthly billings."""
    worldwide = wsts_monthly_values(monthly_raw)["Worldwide"].asfreq("MS")
    published_average = wsts_monthly_values(moving_raw)["Worldwide"]
    comparison = pd.concat({
        "monthly": worldwide,
        "calculated": worldwide.rolling(3).mean(),
        "published": published_average,
    }, axis=1).dropna()
    return {
        "compared_months": len(comparison),
        "rolling_matches": int(comparison["calculated"].sub(comparison["published"]).abs().le(1e-6).sum()),
        "monthly_matches": int(comparison["monthly"].sub(comparison["published"]).abs().le(1e-6).sum()),
    }


def clean_sales(raw):
    """Sum four WSTS regions by month and compare the sum with published Worldwide."""
    wide = wsts_monthly_values(raw)
    components = wide[REGIONS]
    # WSTS Monthly Data cell A3 states "All numbers are in 1000 US$."
    # Require every region before converting the monthly sum to US dollars.
    sales_usd = components.sum(axis=1, min_count=len(REGIONS)).mul(1_000)
    differences = sales_usd.sub(wide["Worldwide"].mul(1_000)).dropna()
    audit = {
        "partial_months": int(components.notna().sum(axis=1).between(1, 3).sum()),
        "worldwide_only": int((sales_usd.isna() & wide["Worldwide"].notna()).sum()),
        "different_months": int(differences.ne(0).sum()),
        "max_difference_usd": differences.abs().max(),
        "region_zeros": int(components.eq(0).sum().sum()),
        "region_negatives": int(components.lt(0).sum().sum()),
    }
    sales = sales_usd.dropna().rename("sales_usd").reset_index()
    if sales.empty or not sales["sales_usd"].gt(0).all():
        raise ValueError("WSTS sales must include observations and be positive.")
    return sales, audit


def clean_fred(raw):
    """Return the FRED observations with dates normalized to month starts."""
    dates = pd.to_datetime(raw["observation_date"], format="%Y-%m-%d")
    fred = pd.DataFrame({
        "month": dates.dt.to_period("M").dt.to_timestamp(),
        "ip_index": raw["IPG3344S"],
    })
    if fred["month"].isna().any() or fred["month"].duplicated().any():
        raise ValueError("Missing dates or duplicate FRED months require review.")
    return fred.sort_values("month").reset_index(drop=True)


def print_inspection(name, frame, dates):
    """Print raw schema, row count, dated coverage, and the first five raw rows."""
    print(f"\n{name} | {len(frame):,} rows | date range "
          f"{dates.min():%Y-%m-%d} to {dates.max():%Y-%m-%d}")
    print(frame.dtypes.to_string())
    print(frame.head(5).to_string(index=False))


def write_quality_report(path, inputs, outputs, counts, sales_audit):
    """Write observed filter counts, coverage, values, duplicates, and open questions."""
    trade_raw, wsts_raw, fred_raw = inputs
    exports, sales, fred = outputs
    raw_months = pd.to_datetime(trade_raw["period"].astype(str), format="%Y%m")
    months = pd.date_range(raw_months.min(), raw_months.max(), freq="MS")
    lines = [
        "# Data quality", "", "## Comtrade filtering", "",
        "| Step (cumulative) | Rows |", "| --- | ---: |",
    ]
    for step, rows in counts.items():
        lines.append(f"| {step} | {rows:,} |")
    lines.extend([
        "",
        "All retained rows have mode-of-supply code 0. Export value uses Comtrade's "
        "primaryValue field. Country codes use numeric reporterCode.",
        "",
        "## Dates and values", "",
        "| Series | Rows | First month | Last month | Zero | Negative | Missing value |",
        "| --- | ---: | --- | --- | ---: | ---: | ---: |",
    ])
    for name, frame, column in (
        ("Raw Comtrade", trade_raw.assign(month=raw_months), "primaryValue"),
        ("Exports", exports, "export_value_usd"),
        ("WSTS sales", sales, "sales_usd"),
        ("FRED", fred, "ip_index"),
    ):
        values = frame[column]
        lines.append(
            f"| {name} | {len(frame):,} | {frame['month'].min():%Y-%m-%d} | "
            f"{frame['month'].max():%Y-%m-%d} | {values.eq(0).sum():,} | "
            f"{values.lt(0).sum():,} | {values.isna().sum():,} |"
        )
    lines.extend([
        "",
        f"- WSTS monthly regional cells contain {sales_audit['region_zeros']:,} zeros "
        f"and {sales_audit['region_negatives']:,} negatives.",
        f"- WSTS has {sales_audit['partial_months']:,} partially reported months and "
        f"{sales_audit['worldwide_only']:,} months with a published Worldwide total "
        "but an incomplete four-region sum. Sales use complete months.",
        f"- The four-region sum differs from published Worldwide in "
        f"{sales_audit['different_months']:,} comparable months. Maximum absolute "
        f"difference is ${sales_audit['max_difference_usd']:,.0f}.",
        "",
        "## Duplicate rows and output keys", "",
        "| Source | Extra exact input rows | Extra output key rows |",
        "| --- | ---: | ---: |",
        f"| Comtrade | {trade_raw.duplicated().sum():,} | "
        f"{exports.duplicated(['country_code', 'month']).sum():,} |",
        f"| WSTS Monthly Data | {wsts_raw.duplicated().sum():,} | "
        f"{sales.duplicated('month').sum():,} |",
        f"| FRED | {fred_raw.duplicated().sum():,} | {fred.duplicated('month').sum():,} |",
        "",
        "## Export coverage per reporter", "",
        f"Coverage uses all {len(months)} calendar months from {months[0]:%Y-%m} "
        f"through {months[-1]:%Y-%m}, including the latest available year. "
        "A missing month has no retained row. Missing months are left absent.",
        "",
        "| Country | Code | Observed months | Missing months | Coverage | Below 80% |",
        "| --- | ---: | ---: | ---: | ---: | --- |",
    ])
    coverage = exports.groupby("country_code").agg(
        country=("country", "last"), observed=("month", "nunique")
    )
    coverage["share"] = coverage["observed"] / len(months)
    for code, row in coverage.sort_values(["share", "country"]).iterrows():
        country = row["country"]
        observed = row["observed"]
        share = row["share"]
        below = "Yes" if share < 0.8 else ""
        lines.append(f"| {country} | {code} | {observed} | {len(months) - observed} | {share:.1%} | {below} |")

    low_coverage = int(coverage["share"].lt(0.8).sum())
    lines.extend([
        "", f"Reporters below 80% coverage: {low_coverage} of {len(coverage)}. "
        "The table marks each of them.",
        "",
        "## Flagged regional labels", "",
        "Shares use the sum of export values across all retained reporter-month records.",
        "",
    ])
    flagged = exports.loc[exports["is_regional_label"]].groupby("country")["export_value_usd"].sum()
    total = exports["export_value_usd"].sum()
    if flagged.empty:
        lines.append("No retained reporter names matched the regional-label rules.")
    else:
        lines.extend(["| Label | Exports (USD) | Share |", "| --- | ---: | ---: |"])
        for label, value in flagged.sort_values(ascending=False).items():
            share = f"{value / total:.6%}" if total else "Unavailable"
            lines.append(f"| {label} | {value:,.2f} | {share} |")

    lines.extend(["", "## WSTS moving-average check", ""])
    if "compared_months" in sales_audit:
        compared = sales_audit["compared_months"]
        rolling = sales_audit["rolling_matches"]
        direct = sales_audit["monthly_matches"]
        lines.append(
            f"The workbook's separate `3MMA` Worldwide figures match a trailing three-month "
            f"mean of `Monthly Data` in {rolling:,} of {compared:,} comparable months. "
            f"The original monthly figures match the published `3MMA` values in "
            f"{direct:,} of those months. The sales CSV sums the four regions on `Monthly Data`."
        )
        if compared and rolling == compared and direct < compared:
            lines.append("The monthly sales source is unsmoothed.")
    else:
        lines.append("The workbook has no `3MMA` sheet for comparison.")

    lines.extend([
        "", "## Open questions", "",
        "- Which missing reporter-months reflect no exports, and which reflect absent "
        "or delayed reporting?",
        "- Is coverage for the latest available months complete enough for "
        "forecast evaluation?",
        "- Should ambiguous reporter labels be mapped or excluded if they appear in a later extract?",
        "- What explains the small differences between the sum of the four WSTS regions "
        "and the published Worldwide totals?",
        "- Does the HS 8542 scope remain comparable across the classification revisions "
        "represented in the Comtrade data?",
    ])
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(root=ROOT):
    """Read the three local inputs and write the processed tables and quality report."""
    raw = root / "data" / "raw"
    paths = [raw / name for name in (COMTRADE_FILENAME, WSTS_FILENAME, FRED_FILENAME)]
    missing = [path.name for path in paths if not path.is_file()]
    if missing:
        raise SystemExit(f"Missing required files in data/raw: {', '.join(missing)}")

    trade_raw = pd.read_csv(paths[0], low_memory=False)
    with pd.ExcelFile(paths[1], engine="openpyxl") as workbook:
        units = workbook.parse("Monthly Data", header=None, nrows=3).iat[2, 0]
        if "1000 US$" not in str(units):
            raise ValueError(f"Unexpected WSTS units in Monthly Data cell A3: {units!r}")
        wsts_raw = workbook.parse("Monthly Data", header=3)
        moving_raw = workbook.parse("3MMA", header=3) if "3MMA" in workbook.sheet_names else None
    fred_raw = pd.read_csv(paths[2])

    sales, sales_audit = clean_sales(wsts_raw)
    if moving_raw is not None:
        sales_audit.update(check_wsts_smoothing(wsts_raw, moving_raw))
    print_inspection(COMTRADE_FILENAME, trade_raw, pd.to_datetime(trade_raw["period"].astype(str), format="%Y%m"))
    print_inspection(f"{WSTS_FILENAME} (Monthly Data)", wsts_raw, sales["month"])
    print_inspection(FRED_FILENAME, fred_raw, pd.to_datetime(fred_raw["observation_date"], format="%Y-%m-%d"))

    exports, counts = clean_exports(trade_raw)
    fred = clean_fred(fred_raw)
    print("\nComtrade filter counts")
    for step, count in counts.items():
        print(f"{step}: {count:,}")

    processed = root / "data" / "processed"
    reports = root / "outputs" / "tables"
    processed.mkdir(parents=True, exist_ok=True)
    reports.mkdir(parents=True, exist_ok=True)
    for name, frame in (
        ("exports_monthly.csv", exports), ("sales_monthly.csv", sales), ("fred_monthly.csv", fred)
    ):
        frame.to_csv(processed / name, index=False, date_format="%Y-%m-%d")
    write_quality_report(
        reports / "data_quality.md", (trade_raw, wsts_raw, fred_raw),
        (exports, sales, fred), counts, sales_audit,
    )


if __name__ == "__main__":
    main()
