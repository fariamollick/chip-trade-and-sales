"""Evaluate the lagged HHI feature. Run with python -m src.trade_backtest."""

from functools import partial

import numpy as np
import pandas as pd
from scipy.stats import norm

from src.forecast import BACKTEST_START, HORIZONS, ROOT, TRAINING_START, load_sales, rolling_backtest
from src.hhi import (available_panel_values, backtest_hhi_features, export_matrix,
                     origin_panel, select_fixed_panel, top_feature_panel)

PUBLICATION_LAGS = (2, 4, 6)


def direct_forecast(train, steps, features, *, with_hhi):
    """Fit direct seasonal regressions using only information known at each origin."""
    log_sales = np.log(train)
    growth = log_sales.diff(12).rename("growth")
    log_hhi = np.log(features["hhi"]).rename("log_hhi")
    inputs = ["growth", "log_hhi"] if with_hhi else ["growth"]
    current = np.array([1.0, *pd.concat([growth, log_hhi], axis=1).iloc[-1][inputs]])
    predictions = []
    for horizon in range(1, steps + 1):
        # Both the historical target and its year-ago reference must be in training.
        target = log_sales.shift(-horizon).sub(log_sales.shift(12 - horizon)).rename("target")
        fitted_rows = pd.concat([growth, log_hhi, target], axis=1).dropna()
        design = np.column_stack([np.ones(len(fitted_rows)), fitted_rows[inputs]])
        coefficients, _, rank, _ = np.linalg.lstsq(design, fitted_rows["target"], rcond=None)
        if rank < design.shape[1]:
            raise ValueError(f"Insufficient training variation for the {horizon}-month forecast.")
        predictions.append(np.exp(log_sales.iloc[horizon - 13] + current @ coefficients))
    return predictions


def reporter_blockers(values, labels, origins, first_origin):
    """Count blocked origins per reporter under the previous three-month cap."""
    fixed = select_fixed_panel(values).index
    rows = []
    for lag in PUBLICATION_LAGS:
        for name, panel in (("fixed_47", fixed), ("previous_origin_panel", origin_panel(values, first_origin, lag))):
            missing = available_panel_values(values.loc[:, panel], lag, 3).reindex(origins).isna()
            total = missing.sum(axis=1)
            for code in panel:
                rows.append({
                    "panel": name, "publication_lag_months": lag,
                    "country_code": code, "reporter": labels.loc[code],
                    "origins_blocked": int(missing[code].sum()),
                    "origins_blocked_by_this_reporter_only": int((missing[code] & total.eq(1)).sum()),
                    "origins_blocked_by_any_reporter": int(total.gt(0).sum()),
                })
    return pd.DataFrame(rows)


def diebold_mariano(baseline, alternative, horizon):
    """Compare paired absolute errors using a calendar-aware Bartlett HAC variance."""
    difference = baseline.sub(alternative).dropna()
    n = len(difference)
    result = {"n": n, "mean_absolute_error_gain_usd": difference.mean(), "dm_stat": np.nan, "p_value": np.nan}
    if n <= horizon:
        return result
    centered = difference.sub(difference.mean())
    variance = centered.dot(centered) / n
    for lag in range(1, horizon):
        # Align actual month distances, including when the strict panel skips origins.
        covariance = centered.mul(centered.shift(lag, freq="MS")).sum() / n
        variance += 2 * (1 - lag / horizon) * covariance
    if variance > 0:
        statistic = difference.mean() / np.sqrt(variance / n)
        result.update(dm_stat=statistic, p_value=2 * norm.sf(abs(statistic)))
    return result


def evaluate_publication_lags(exports, sales):
    """Evaluate fixed panels and a past-only placebo on paired forecast origins."""
    start_pos = sales.index.get_loc(pd.Timestamp(BACKTEST_START))
    first_origin = sales.index[start_pos - 1]
    values, _ = export_matrix(exports)
    top = top_feature_panel(values).index
    strict = select_fixed_panel(values).index
    records = []
    tests = []
    feature_tables = []
    for panel, codes, cap in (("top10", top, 6), ("strict47", strict, 0)):
        for lag in PUBLICATION_LAGS:
            table = backtest_hhi_features(exports, first_origin, reporting_lag=lag, panel_codes=codes, carry_limit=cap)
            if panel == "top10":
                feature_tables.append(table.assign(publication_lag_months=lag).rename_axis("available_month").reset_index())
            features = table[["hhi"]]
            placebo = features.shift(12, freq="MS").reindex(features.index)
            common = features.notna() & placebo.notna()
            cases = {
                "seasonal_regression": (features, False),
                "seasonal_regression_hhi": (features, True),
                "placebo_sample_baseline": (features.where(common), False),
                "placebo_sample_hhi": (features.where(common), True),
                "placebo_hhi_12_months_older": (placebo.where(common), True),
            }
            forecasts = {
                name: rolling_backtest(partial(direct_forecast, with_hhi=use_hhi), sales,
                                       BACKTEST_START, HORIZONS, features=inputs, features_prepared=True)
                for name, (inputs, use_hhi) in cases.items()
            }
            for horizon in HORIZONS:
                possible = max(0, len(sales) - start_pos - horizon + 1)
                errors_by_model = {}
                for name, errors in forecasts.items():
                    group = errors.loc[errors["horizon"].eq(horizon)].set_index("origin")
                    errors_by_model[name] = group["absolute_error"]
                    records.append({
                        "panel": panel, "publication_lag_months": lag, "model": name, "horizon": horizon,
                        "candidate_origins": possible, "evaluated_origins": len(group),
                        "skipped_origins": possible - len(group), "first_origin": group.index.min(),
                        "last_origin": group.index.max(), "mae_usd": group["absolute_error"].mean(),
                        "mape_pct": group["absolute_percentage_error"].mean(),
                    })
                for name, left, right in (
                    ("hhi_vs_baseline", "seasonal_regression", "seasonal_regression_hhi"),
                    ("placebo_vs_baseline", "placebo_sample_baseline", "placebo_hhi_12_months_older"),
                    ("hhi_vs_placebo", "placebo_hhi_12_months_older", "placebo_sample_hhi"),
                ):
                    tests.append({"panel": panel, "publication_lag_months": lag, "horizon": horizon,
                                  "comparison": name, **diebold_mariano(errors_by_model[left], errors_by_model[right], horizon)})
    return pd.DataFrame(records), pd.DataFrame(tests), pd.concat(feature_tables, ignore_index=True)


def main(root=ROOT):
    """Run the trade lag comparison on the two cleaned inputs and save the results."""
    directory = root / "data" / "processed"
    sales = load_sales(directory / "sales_monthly.csv").loc[TRAINING_START:]
    source = directory / "exports_monthly.csv"
    if not source.is_file():
        raise SystemExit(f"Missing required file: {source}")
    exports = pd.read_csv(source, parse_dates=["month"])
    output = root / "outputs" / "tables"
    output.mkdir(parents=True, exist_ok=True)
    values, labels = export_matrix(exports)
    start = sales.index.get_loc(pd.Timestamp(BACKTEST_START))
    origins = sales.index[start - 1:-1]
    reporter_blockers(values, labels, origins, origins[0]).to_csv(output / "panel_origin_blockers.csv", index=False)
    results, tests, features = evaluate_publication_lags(exports, sales)
    results.to_csv(output / "trade_lag_backtest.csv", index=False, date_format="%Y-%m-%d")
    tests.to_csv(output / "trade_dm_tests.csv", index=False)
    features.to_csv(output / "trade_panel_features.csv", index=False, date_format="%Y-%m-%d")
    print(results.loc[results["model"].eq("seasonal_regression_hhi")].to_string(index=False))


if __name__ == "__main__":
    main()
