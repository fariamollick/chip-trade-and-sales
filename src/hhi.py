"""Build monthly and rolling export concentration. Run with python -m src.hhi."""

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PANEL_SIZE = 10
MIN_PANEL_COVERAGE = 0.95
RECENT_MONTHS = 12
TRAILING_MONTHS = 12
MIN_RECENT_COVERAGE = 0.80
ROLLING_MONTHS = 12
CHINA_CODE = 156
HONG_KONG_CODE = 344
PANEL_HISTORY = pd.date_range("2010-01-01", "2024-12-01", freq="MS")
PANEL_RECENT_YEARS = (2025, 2026)
MAX_INTERPOLATION_GAP = 2
MAX_FEATURE_CARRY = 6


def hhi(shares):
    """Return the sum of squared percentage shares on the 0–10,000 scale."""
    percentages = np.asarray(list(shares), dtype=float)
    if (not np.isfinite(percentages).all() or (percentages < 0).any()
            or percentages.sum() > 100 + 1e-8):
        raise ValueError("HHI requires nonnegative percentage shares totaling at most 100.")
    return min(float(np.square(percentages).sum()), 10_000.0)


def export_matrix(df):
    """Return calendar-aligned exports by reporter and a mapping to display names."""
    key = "country_code" if "country_code" in df else "country"
    months = pd.to_datetime(df["month"]).dt.to_period("M").dt.to_timestamp()
    rows = df.assign(month=months).sort_values("month")
    values = rows.groupby(["month", key])["export_value_usd"].sum(min_count=1).unstack(key)
    labels = rows.groupby(key)["country"].last()
    return values.sort_index().asfreq("MS"), labels


def concentration_measures(values, labels):
    """Summarize export totals, HHI, leaders, and the number above 1% by month."""
    totals = values.sum(axis=1, min_count=1)
    positive_totals = totals.where(totals.gt(0))
    shares = values.div(positive_totals, axis=0).mul(100)
    ordered = np.sort(shares.fillna(0).to_numpy(), axis=1)
    leaders = shares.fillna(-1).idxmax(axis=1).map(labels).where(positive_totals.notna())
    return pd.DataFrame({
        "total_export_value": totals,
        "hhi": calculate_hhi(values),
        "top1_share": shares.max(axis=1),
        "top3_share": pd.Series(ordered[:, -3:].sum(axis=1), index=values.index).where(positive_totals.notna()),
        "top1_country": leaders,
        "countries_above_1pct": shares.gt(1).sum(axis=1).where(positive_totals.notna()).astype("Int64"),
    }).reset_index()


def monthly_concentration(df):
    """Return monthly concentration using observed exports and percentage shares."""
    values, labels = export_matrix(df)
    return concentration_measures(values, labels)


def rolling_concentration(df):
    """Return the same measures on trailing 12-calendar-month observed export sums."""
    values, labels = export_matrix(df)
    # An absent reporter has no observed contribution. An entirely absent month
    # breaks the window so a screened month cannot silently enter as zero exports.
    sums = values.fillna(0).where(values.notna().any(axis=1), axis=0).rolling(ROLLING_MONTHS).sum()
    return concentration_measures(sums, labels)


def screen_coverage(values):
    """Flag recent months below the preceding 12-month mean reporter count threshold."""
    reporter_count = values.count(axis=1)
    prior_average = reporter_count.shift().rolling(TRAILING_MONTHS).mean()
    ratio = reporter_count.div(prior_average.where(prior_average.gt(0)))
    recent = values.index.isin(values.index[-RECENT_MONTHS:])
    return pd.DataFrame({
        "reporter_count": reporter_count,
        "trailing_12_month_average": prior_average,
        "coverage_ratio": ratio,
        "dropped": recent & ratio.lt(MIN_RECENT_COVERAGE),
    })


def calculate_hhi(values):
    """Calculate HHI on the 0–10,000 scale for each row's observed export values."""
    totals = values.sum(axis=1)
    shares = values.div(totals.where(totals.gt(0)), axis=0)
    return shares.pow(2).sum(axis=1, min_count=1).mul(10_000)


def combine_china_hong_kong(values):
    """Combine the two reporters as one HHI component, preserving their pooled value."""
    members = [CHINA_CODE, HONG_KONG_CODE]
    pooled = values.reindex(columns=members).sum(axis=1, min_count=2)
    separate = values.drop(columns=members, errors="ignore")
    return separate.assign(china_hong_kong=pooled).where(pooled.notna(), axis=0)


def top_five_coverage(values, labels, coverage):
    """Rank reporters over screened months and name missing leaders across the calendar."""
    top_five = values.loc[~coverage["dropped"]].sum(min_count=1).dropna().nlargest(5).index
    absent = values.loc[:, top_five].isna()
    return top_five, reporter_names(absent, labels).rename("top5_missing_reporters")


def select_fixed_panel(values):
    """Select reporters covering 95% of 2010–2024 and reporting in each recent year."""
    membership = pd.DataFrame({
        "historical_months": values.reindex(PANEL_HISTORY).count(),
    })
    membership["coverage"] = membership["historical_months"] / len(PANEL_HISTORY)
    eligible = membership["coverage"].ge(MIN_PANEL_COVERAGE)
    for year in PANEL_RECENT_YEARS:
        column = f"observed_{year}"
        membership[column] = values.loc[values.index.year == year].count()
        eligible &= membership[column].gt(0)
    if not eligible.any():
        raise ValueError("No reporters qualify for the 2010–2024 fixed panel.")
    return membership.loc[eligible]


def interpolate_panel_gaps(values):
    """Fill short interior gaps for descriptive analysis using both endpoints."""
    interpolated = values.astype(float).copy()
    for reporter, series in interpolated.items():
        missing = series.isna()
        runs = missing.ne(missing.shift(fill_value=False)).cumsum()
        run_length = missing.groupby(runs).transform("size")
        eligible = missing & run_length.le(MAX_INTERPOLATION_GAP)
        eligible &= series.ffill().gt(0) & series.bfill().gt(0)
        # A missing export entry can be estimated between positive observations.
        # A reported zero cannot serve as an endpoint on the log scale.
        logged = np.log(series.where(series.gt(0)))
        filled = np.exp(logged.interpolate(limit_area="inside"))
        interpolated[reporter] = series.mask(eligible, filled)
    return interpolated, values.isna() & interpolated.notna()


def causal_log_fill(values, limit=MAX_FEATURE_CARRY):
    """Carry the last positive observation forward on the log scale in time order."""
    if not values.index.is_monotonic_increasing:
        raise ValueError("Sort features by time before forward-filling.")
    values = values.astype(float)
    last_observed = values.ffill(limit=limit)
    eligible = values.isna() & last_observed.gt(0)
    carried = np.exp(np.log(values.where(values.gt(0))).ffill(limit=limit))
    return values.mask(eligible, carried)


def origin_panel(values, first_origin, reporting_lag):
    """Return the historical panel eligible using only the first origin's data."""
    cutoff = pd.Timestamp(first_origin) - pd.offsets.MonthBegin(reporting_lag)
    initial = values.loc[:cutoff]
    membership = initial.columns[initial.notna().mean().ge(MIN_PANEL_COVERAGE)]
    if membership.empty:
        raise ValueError("No exporters qualify using observations available at the first origin.")
    return membership


def top_feature_panel(values):
    """Rank ten eligible reporters by total reported 2018–2024 exports."""
    eligible = select_fixed_panel(values)
    eligible = eligible.loc[eligible["coverage"].ge(0.98)].copy()
    if len(eligible) < 10:
        raise ValueError("Fewer than ten reporters meet the feature-panel coverage rules.")
    eligible["exports_2018_2024_usd"] = values.loc["2018":"2024", eligible.index].sum()
    return eligible.sort_values("exports_2018_2024_usd", ascending=False, kind="stable").head(10)


def available_panel_values(values, reporting_lag, carry_limit):
    """Apply the carry cap before shifting reports to assumed availability months."""
    filled = causal_log_fill(values, limit=carry_limit) if carry_limit else values
    return filled.shift(reporting_lag, freq="MS")


def backtest_hhi_features(exports, first_origin, reporting_lag=2, *, panel_codes=None, carry_limit=MAX_FEATURE_CARRY):
    """Build HHI and percentage shares from values available in each month."""
    if reporting_lag < 1:
        raise ValueError("Allow at least one month between exports and feature availability.")
    values, _ = export_matrix(exports)
    membership = origin_panel(values, first_origin, reporting_lag) if panel_codes is None else panel_codes

    filled = available_panel_values(values.loc[:, membership], reporting_lag, carry_limit)
    sums = filled.rolling(ROLLING_MONTHS).sum()
    complete = filled.notna().all(axis=1)
    features = pd.DataFrame({
        "hhi": calculate_hhi(filled).where(complete),
        "rolling12_hhi": calculate_hhi(sums).where(sums.notna().all(axis=1)),
    })
    totals = filled.sum(axis=1).where(complete)
    shares = filled.div(totals.where(totals.gt(0)), axis=0).mul(100)
    shares.columns = [f"share_{code}" for code in shares.columns]
    return features.join(shares)


def annual_panel_share(values, panel_codes, years=(2018, 2024)):
    """Compare observed panel export dollars with all observed reporters by year."""
    result = pd.DataFrame({
        "panel_usd": values.loc[:, panel_codes].sum(axis=1, min_count=1),
        "reported_usd": values.sum(axis=1, min_count=1),
    })
    annual = result.groupby(values.index.year).sum(min_count=1).reindex(years)
    annual["share"] = annual["panel_usd"].div(annual["reported_usd"])
    return annual


def china_panel_sensitivity(values, adjusted):
    """Add mainland China to the descriptive panel over 2010–2024 only."""
    china = values.reindex(PANEL_HISTORY).loc[:, [CHINA_CODE]]
    filled_china, _ = interpolate_panel_gaps(china)
    extended = adjusted.reindex(PANEL_HISTORY).join(filled_china)
    sums = extended.rolling(ROLLING_MONTHS).sum()
    return pd.DataFrame({
        "hhi_fixed_panel_with_china": calculate_hhi(extended).where(extended.notna().all(axis=1)),
        "rolling12_hhi_fixed_panel_with_china": calculate_hhi(sums).where(sums.notna().all(axis=1)),
    })


def reporter_names(mask, labels):
    """List the names of reporters marked in each month of a Boolean panel."""
    names = pd.Series("", index=mask.index)
    for month, row in mask.loc[mask.any(axis=1)].iterrows():
        names.loc[month] = "; ".join(labels.loc[row.index[row]])
    return names


def build_fixed_panel(values, labels):
    """Calculate monthly and rolling HHI on one fixed membership with and without filling."""
    membership = select_fixed_panel(values)
    panel = values.loc[:, membership.index]
    adjusted, imputed = interpolate_panel_gaps(panel)
    result = pd.DataFrame(index=panel.index)
    for suffix, reporter_values in (("", adjusted), ("_strict", panel)):
        result[f"hhi_fixed_panel{suffix}"] = calculate_hhi(reporter_values).where(
            reporter_values.notna().all(axis=1)
        )
        sums = reporter_values.rolling(ROLLING_MONTHS).sum()
        result[f"rolling12_hhi_fixed_panel{suffix}"] = calculate_hhi(sums).where(
            sums.notna().all(axis=1)
        )
    result["panel_reporters_observed"] = panel.count(axis=1)
    result["panel_reporters_imputed"] = imputed.sum(axis=1)
    result["panel_imputed_reporters"] = reporter_names(imputed, labels)
    result["panel_missing_reporters"] = reporter_names(panel.isna(), labels)
    result["panel_unresolved_reporters"] = reporter_names(adjusted.isna(), labels)
    result["rolling12_panel_imputed_months"] = imputed.any(axis=1).rolling(ROLLING_MONTHS).sum().astype("Int64")
    return result, adjusted, membership


def build_hhi(exports):
    """Return HHI series, fixed panel membership, and the monthly coverage audit."""
    if exports.empty or exports["month"].isna().any() or exports["country_code"].isna().any():
        raise ValueError("Exports must include dated observations with reporter codes.")
    if exports.duplicated(["month", "country_code"]).any():
        raise ValueError("Exports contain duplicate reporter-month pairs.")
    reported = exports["export_value_usd"].dropna()
    if not np.isfinite(reported).all() or reported.lt(0).any():
        raise ValueError("HHI requires finite, nonnegative export values.")

    values = exports.pivot(index="month", columns="country_code", values="export_value_usd")
    values = values.sort_index().asfreq("MS")
    coverage = screen_coverage(values)
    retained = values.loc[~coverage["dropped"]]

    panel = pd.DataFrame({
        "observed_months": retained.count(),
        "coverage": retained.notna().mean(),
        "export_value_usd": retained.sum(min_count=1),
    })
    panel = (
        panel.loc[panel["coverage"].ge(MIN_PANEL_COVERAGE)]
        .reset_index()
        .sort_values(["export_value_usd", "country_code"], ascending=[False, True])
        .head(PANEL_SIZE)
    )
    if panel.empty:
        raise ValueError("No reporters meet the fixed-panel coverage threshold.")
    labels = exports.sort_values("month").groupby("country_code")["country"].last()
    panel["country"] = panel["country_code"].map(labels)

    panel_values = retained.loc[:, panel["country_code"]]
    panel_reporter_count = panel_values.count(axis=1)
    # A missing member would change the panel's denominator and can inflate HHI.
    complete_panel = panel_reporter_count.eq(len(panel))
    monthly = pd.DataFrame({
        "hhi_fixed_panel": calculate_hhi(panel_values).where(complete_panel),
        "hhi_all_reporters": calculate_hhi(retained),
        "panel_reporter_count": panel_reporter_count,
        "all_reporter_count": coverage.loc[retained.index, "reporter_count"],
    }).reset_index()
    return monthly, panel, coverage


def write_hhi_report(path, monthly, panel, coverage, gaps):
    """Record the coverage screen, membership, and differences between HHI series."""
    lines = [
        "# Legacy export concentration and reporter coverage", "",
        "See [Fixed-panel HHI coverage](panel_coverage.md) for the current panel and gap audit.", "",
        "## Coverage screen", "",
        f"The latest {RECENT_MONTHS} calendar months are screened. A month is dropped "
        f"when its count of reporters with observed export values is below "
        f"{MIN_RECENT_COVERAGE:.0%} of the mean count in the previous {TRAILING_MONTHS} calendar "
        "months. The baseline excludes the month being screened and uses observed counts "
        "even if an earlier month failed the screen.",
        "",
        "| Month | Reporters | Prior 12-month mean | Ratio | Decision |",
        "| --- | ---: | ---: | ---: | --- |",
    ]
    for month, row in coverage.tail(RECENT_MONTHS).iterrows():
        decision = "Drop" if row["dropped"] else "Keep"
        average = row["trailing_12_month_average"]
        ratio = row["coverage_ratio"]
        mean_label = f"{average:.2f}" if pd.notna(average) else "Unavailable"
        ratio_label = f"{ratio:.2%}" if pd.notna(ratio) else "Unavailable"
        lines.append(
            f"| {month:%Y-%m} | {row['reporter_count']} | {mean_label} | {ratio_label} | {decision} |"
        )

    lines.extend([
        "", "## Fixed panel", "",
        f"Up to {PANEL_SIZE} reporters are selected by total observed exports over the "
        f"{len(monthly)} retained months, among those with at least "
        f"{MIN_PANEL_COVERAGE:.0%} monthly coverage. A reporter's share is its fraction of "
        "the panel's total exports that month. The fixed-panel HHI is blank when any member "
        "has no observed value or the panel total is zero.",
        "",
        "Panel selection uses the full retained sample. Forecast backtests should "
        "freeze panel selection using information available at the forecast origin.",
        "",
        "| Reporter | Code | Observed months | Coverage | Exports (USD) |",
        "| --- | ---: | ---: | ---: | ---: |",
    ])
    for row in panel.itertuples(index=False):
        lines.append(
            f"| {row.country} | {row.country_code} | {row.observed_months} | "
            f"{row.coverage:.1%} | {row.export_value_usd:,.2f} |"
        )

    comparison = monthly[["hhi_fixed_panel", "hhi_all_reporters"]].dropna()
    lines.extend([
        "", "## All-reporters sensitivity", "",
        "The all-reporters HHI uses all observed reporters within each retained month. "
        "All series sum squared export shares on the 0–10,000 scale.",
        "",
        f"- Months dropped by the recent coverage screen: {int(coverage['dropped'].sum())}.",
        f"- Retained months without a fixed-panel HHI: {monthly['hhi_fixed_panel'].isna().sum()}.",
        f"- Months with both HHI values: {len(comparison)}.",
    ])
    if not comparison.empty:
        for column, name in (
            ("hhi_fixed_panel", "Fixed panel"), ("hhi_all_reporters", "All reporters")
        ):
            mean = comparison[column].mean()
            lines.append(f"- {name} mean HHI over comparable months: {mean:,.2f}.")

    missing = gaps.loc[gaps.ne("")]
    lines.extend([
        "", "## Top-five reporting gaps", "",
        f"At least one top-five exporter is missing in {len(missing)} calendar months. "
        "The legacy HHI series are blank in these months and in trailing windows that include them. "
        "Other concentration measures describe observed exports only and should be read "
        "with the gap flags. The table includes months already dropped by the 80% screen.",
        "", "| Month | Missing reporters | Result of the 80% screen |",
        "| --- | --- | --- |",
    ])
    for month, names in missing.items():
        decision = "Dropped" if coverage.at[month, "dropped"] else "Passed"
        lines.append(f"| {month:%Y-%m} | {names} | {decision} |")
    lines.extend([
        "", "## China and Hong Kong sensitivity", "",
        "The combined series pools exports reported by China (156) and Hong Kong SAR (344) "
        "into one share while keeping the same export total in comparable months. "
        "Goods shipped from China and re-exported through Hong Kong can appear as exports "
        "at both points. The extract uses world totals and export flow X, so this grouping "
        "leaves possible double counting in the shipment values.",
    ])
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_panel_audit(path, fixed, membership, labels, legacy_gaps, shares, china_sensitivity):
    """List legacy and panel missing reports by year and summarize usable HHI dates."""
    lines = ["# Fixed-panel HHI coverage", ""]
    for heading, gap_names in (
        ("Earlier top-five gaps by year", legacy_gaps),
        ("Fixed-panel reporters missing before interpolation, by year", fixed["panel_missing_reporters"]),
    ):
        lines.extend([f"## {heading}", "", "| Year | Reporter | Months missing |", "| --- | --- | --- |"])
        reporters = gap_names.loc[gap_names.ne("")].str.split("; ").explode()
        for (year, name), months in reporters.groupby([reporters.index.year, reporters]):
            lines.append(f"| {year} | {name} | {', '.join(months.index.strftime('%b'))} |")
        lines.append("")

    lines.extend([
        "## HHI availability", "",
        "The panel includes all reporters with at least 171 of 180 observations in 2010–2024 "
        "and at least one observation in each of 2025 and 2026. HHI uses each reporter's "
        "share of the panel total. Monthly HHI requires a complete panel, and rolling HHI "
        "requires a complete panel throughout the trailing 12 calendar months.", "",
        "Interpolation fills only runs of one or two missing months with positive observations "
        "at both ends. The strict variant uses the same panel and reported values only. "
        "The earlier all-reporter coverage screen is retained in the legacy sensitivity output.", "",
        "| Version | Monthly observations | Last month | Rolling observations | Last rolling month |",
        "| --- | ---: | --- | ---: | --- |",
    ])
    for name, suffix in (("Log interpolation", ""), ("Strict", "_strict")):
        monthly = fixed[f"hhi_fixed_panel{suffix}"].dropna()
        rolling = fixed[f"rolling12_hhi_fixed_panel{suffix}"].dropna()
        monthly_end = monthly.index[-1].strftime("%Y-%m") if len(monthly) else "Unavailable"
        rolling_end = rolling.index[-1].strftime("%Y-%m") if len(rolling) else "Unavailable"
        lines.append(f"| {name} | {len(monthly)} | {monthly_end} | {len(rolling)} | {rolling_end} |")
    count = fixed["panel_reporters_imputed"].sum()
    months = fixed["panel_reporters_imputed"].gt(0).sum()
    lines.extend([
        "", f"Interpolated {count} reporter-month values across {months} calendar months.", "",
        "## 2025–2026 panel reporting", "",
        "| Month | Observed | Imputed reporters | Unresolved reporters |",
        "| --- | ---: | --- | --- |",
    ])
    for month, row in fixed.loc["2025":"2026"].iterrows():
        filled = row["panel_imputed_reporters"] or "—"
        unresolved = row["panel_unresolved_reporters"] or "—"
        lines.append(f"| {month:%Y-%m} | {row['panel_reporters_observed']}/{len(membership)} | {filled} | {unresolved} |")

    lines.extend([
        "", "## Panel membership", "",
        "| Reporter | Code | Coverage in 2010–2024 | 2025 observations | 2026 observations |",
        "| --- | ---: | ---: | ---: | ---: |",
    ])
    for code, row in membership.iterrows():
        lines.append(f"| {labels.loc[code]} | {code} | {row['coverage']:.1%} | {int(row['observed_2025'])} | {int(row['observed_2026'])} |")
    lines.extend([
        "", "## Share of reported HS 8542 exports", "",
        "Shares use observed values only, summed over each calendar year.", "",
        "| Year | Panel exports (USD) | All reported exports (USD) | Panel share |",
        "| --- | ---: | ---: | ---: |",
    ])
    for year, row in shares.iterrows():
        lines.append(f"| {year} | {row['panel_usd']:,.2f} | {row['reported_usd']:,.2f} | {row['share']:.2%} |")

    if not china_sensitivity.empty:
        lines.extend([
            "", "## Mainland China sensitivity (2010–2024)", "",
            "This comparison adds mainland China to the same fixed panel. "
            "It uses centered short-gap interpolation for the descriptive series.", "",
            "| Frequency | Overlap | First month | Last month | Fixed-panel mean | Mean with China | Mean change |",
            "| --- | ---: | --- | --- | ---: | ---: | ---: |",
        ])
        for frequency, base in (("Monthly", "hhi_fixed_panel"), ("Rolling 12 months", "rolling12_hhi_fixed_panel")):
            added = f"{base}_with_china"
            paired = fixed[[base]].join(china_sensitivity[[added]]).dropna()
            if not paired.empty:
                original, updated = paired.mean()
                lines.append(f"| {frequency} | {len(paired)} | {paired.index[0]:%Y-%m} | "
                             f"{paired.index[-1]:%Y-%m} | {original:,.2f} | {updated:,.2f} | {updated - original:+,.2f} |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def save_concentration_figures(directory, summary, values, labels, top_five):
    """Plot strict and interpolated rolling HHI and leading fixed-panel shares."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.dates as mdates
    import matplotlib.pyplot as plt
    from matplotlib.ticker import PercentFormatter, StrMethodFormatter

    directory.mkdir(parents=True, exist_ok=True)
    with plt.rc_context({
        "font.size": 11, "axes.spines.top": False, "axes.spines.right": False,
        "axes.spines.left": False, "axes.spines.bottom": False, "axes.axisbelow": True,
        "axes.grid": True, "axes.grid.axis": "y", "grid.alpha": 0.25,
        "axes.titleweight": "bold", "axes.titlelocation": "left",
    }):
        fig, ax = plt.subplots(figsize=(10, 4.6), layout="constrained")
        ax.plot(summary["month"], summary["rolling12_hhi_fixed_panel"],
                color="#194f87", label="Fixed panel with log interpolation", linewidth=2.3)
        ax.plot(summary["month"], summary["rolling12_hhi_fixed_panel_strict"],
                color="#a14524", label="Same panel, reported values only", linewidth=1.6,
                linestyle="--")
        if "rolling12_hhi_fixed_panel_with_china" in summary:
            ax.plot(summary["month"], summary["rolling12_hhi_fixed_panel_with_china"],
                    color="#28796f", label="Fixed panel plus mainland China", linewidth=2.0)
        ax.set(title="Rolling integrated circuit export concentration", ylabel="HHI")
        ax.set_xlim(values.index.min(), values.index.max())
        ax.yaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
        ax.xaxis.set_major_locator(mdates.YearLocator(2))
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
        ax.legend(title="Trailing 12-month export sums", loc="best", frameon=False)
        fig.savefig(directory / "rolling_hhi.png", dpi=170)
        plt.close(fig)

        totals = values.sum(axis=1, min_count=1)
        shares = values.loc[:, top_five].div(totals.where(totals.gt(0)), axis=0)
        missing = values.isna().any(axis=1)
        flagged = summary.set_index("month")["panel_reporters_imputed"].reindex(values.index).gt(0) & ~missing
        shares = shares.where(~missing, axis=0)
        # Give each month both boundary points so its area reaches the next month
        # even when the next month's shares are missing.
        month_end = shares.index + pd.offsets.MonthBegin()
        boundaries = np.column_stack([shares.index.to_numpy(), month_end.to_numpy()]).ravel()
        fig, ax = plt.subplots(figsize=(10, 4.8), layout="constrained")
        ax.stackplot(boundaries, np.repeat(shares.to_numpy().T, 2, axis=1),
                     labels=labels.loc[top_five].tolist(),
                     colors=["#23466b", "#327b80", "#6e9364", "#d3a448", "#a35751"])
        ax.bar(shares.index[missing], 1, width=shares.index[missing].days_in_month,
               color="#dfe3e9", align="edge", label="Panel incomplete", zorder=0)
        ax.bar(shares.index[flagged], 0.025, width=shares.index[flagged].days_in_month,
               bottom=0.975, color="#ae5d28", align="edge", label="Interpolation used")
        ax.set(title="Monthly shares of the five largest fixed-panel exporters",
               ylabel="Share of fixed-panel exports", ylim=(0, 1))
        ax.set_xlim(values.index.min(), values.index.max() + pd.offsets.MonthBegin())
        ax.yaxis.set_major_formatter(PercentFormatter(1))
        ax.xaxis.set_major_locator(mdates.YearLocator(2))
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
        ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.08), ncols=4, frameon=False)
        fig.savefig(directory / "top5_exporter_shares.png", dpi=170)
        plt.close(fig)


def main(root=ROOT):
    """Read cleaned exports and write the concentration tables, figures, and audit."""
    processed = root / "data" / "processed"
    source = processed / "exports_monthly.csv"
    if not source.is_file():
        raise SystemExit("Missing required file: data/processed/exports_monthly.csv")
    exports = pd.read_csv(source, parse_dates=["month"])
    monthly, panel, coverage = build_hhi(exports)
    retained = exports.loc[exports["month"].isin(monthly["month"])]
    summary = monthly_concentration(retained)
    rolling = rolling_concentration(retained).set_index("month").add_prefix("rolling12_")
    values, labels = export_matrix(exports)
    _, gaps = top_five_coverage(values, labels, coverage)
    fixed, adjusted, membership = build_fixed_panel(values, labels)
    shares = annual_panel_share(values, membership.index)
    sensitivity = pd.DataFrame(index=values.index[:0])
    if CHINA_CODE in values and CHINA_CODE not in membership.index:
        sensitivity = china_panel_sensitivity(values, adjusted)
    screened = values.where(~coverage["dropped"], axis=0)
    valid_hhi = gaps.eq("") & ~coverage["dropped"]
    valid_rolling = valid_hhi.rolling(ROLLING_MONTHS).sum().eq(ROLLING_MONTHS)
    # A fixed-panel rolling window requires 12 observations for every member.
    panel_sums = screened.loc[:, panel["country_code"]].rolling(ROLLING_MONTHS).sum()
    rolling_panel = calculate_hhi(panel_sums).where(panel_sums.notna().all(axis=1) & valid_rolling)
    combined = combine_china_hong_kong(screened)
    rolling_combined = combined.fillna(0).rolling(ROLLING_MONTHS).sum()

    monthly = monthly.set_index("month")
    monthly["hhi_fixed_panel"] = monthly["hhi_fixed_panel"].where(valid_hhi)
    monthly["hhi_all_reporters"] = monthly["hhi_all_reporters"].where(valid_hhi)
    monthly["hhi_china_hong_kong_combined"] = calculate_hhi(combined).where(valid_hhi)
    monthly["top5_missing_reporters"] = gaps
    summary = summary.set_index("month").join(rolling).join(monthly[[
        "hhi_fixed_panel", "hhi_china_hong_kong_combined", "top5_missing_reporters",
    ]])
    summary["hhi"] = summary["hhi"].where(valid_hhi)
    summary["rolling12_hhi"] = summary["rolling12_hhi"].where(valid_rolling)
    summary["rolling12_hhi_fixed_panel"] = rolling_panel
    complete_pooled_window = combined.notna().any(axis=1).rolling(ROLLING_MONTHS).sum().eq(ROLLING_MONTHS)
    summary["rolling12_hhi_china_hong_kong_combined"] = calculate_hhi(rolling_combined).where(
        valid_rolling & complete_pooled_window
    )
    summary["rolling12_hhi_coverage_pass"] = valid_rolling
    summary = summary.loc[monthly.index].rename(columns={
        "hhi_fixed_panel": "hhi_legacy_fixed_panel",
        "rolling12_hhi_fixed_panel": "rolling12_hhi_legacy_fixed_panel",
    }).reindex(values.index).join(fixed).join(sensitivity).reset_index()

    reports = root / "outputs" / "tables"
    reports.mkdir(parents=True, exist_ok=True)
    series = monthly.rename(columns={"hhi_fixed_panel": "hhi_legacy_fixed_panel"})
    # Centered estimates feed the descriptive figures, away from processed features.
    series = series.reindex(values.index).join(fixed[[
        "hhi_fixed_panel_strict", "rolling12_hhi_fixed_panel_strict",
        "panel_reporters_observed", "panel_missing_reporters",
    ]])
    series.reset_index().to_csv(processed / "hhi_monthly.csv", index=False, date_format="%Y-%m-%d")
    write_hhi_report(reports / "hhi_coverage.md", monthly, panel, coverage, gaps)
    write_panel_audit(reports / "panel_coverage.md", fixed, membership, labels, gaps, shares, sensitivity)
    summary.to_csv(reports / "concentration_monthly.csv", index=False, date_format="%Y-%m-%d")
    panel_leaders = values.loc[:, membership.index].sum().nlargest(5).index
    save_concentration_figures(root / "outputs" / "figures", summary, adjusted, labels, panel_leaders)


if __name__ == "__main__":
    main()
