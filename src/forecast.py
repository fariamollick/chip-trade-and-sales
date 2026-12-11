"""Evaluate monthly chip-sales baselines. Run with python -m src.forecast."""

from functools import partial
from itertools import product
from pathlib import Path
import warnings

import numpy as np
import pandas as pd

from src.hhi import causal_log_fill

ROOT = Path(__file__).resolve().parents[1]
SEASON_LENGTH = 12
TRAINING_START = "2010-01-01"
BACKTEST_START = "2018-01-01"
REGIME_START = pd.Timestamp("2024-01-01")
HORIZONS = (1, 3, 6)
ORDERS = ((0, 1, 0), (1, 1, 0), (0, 1, 1))
SEASONAL_ORDERS = ((0, 1, 0, 12), (1, 1, 0, 12), (0, 1, 1, 12))


def load_sales(path):
    """Read a contiguous monthly series with positive sales in US dollars."""
    if not path.is_file():
        raise SystemExit(f"Missing required file: {path}")
    frame = pd.read_csv(path, parse_dates=["month"])
    sales = frame.set_index("month")["sales_usd"].sort_index()
    if not sales.index.is_unique:
        raise ValueError("Sales dates must be unique.")
    if sales.empty or sales.index.hasnans or not sales.index.is_month_start.all():
        raise ValueError("Sales dates must be month starts.")
    sales = sales.asfreq("MS")
    if not np.isfinite(sales).all() or not sales.gt(0).all():
        raise ValueError("Sales must be contiguous, finite, and positive.")
    return sales


def seasonal_naive(train, steps):
    """Forecast each target using the corresponding month of the last observed year."""
    if len(train) < SEASON_LENGTH:
        raise ValueError("The seasonal naive forecast needs 12 months of history.")
    return np.resize(train.iloc[-SEASON_LENGTH:].to_numpy(dtype=float), steps)


def fit_sarimax(train, order, seasonal_order):
    """Fit a seasonal ARIMA to natural-log sales, retrying with a second optimizer."""
    from statsmodels.tools.sm_exceptions import ConvergenceWarning
    from statsmodels.tsa.statespace.sarimax import SARIMAX

    model = SARIMAX(np.log(train), order=order, seasonal_order=seasonal_order, trend="n")
    for optimizer in ("lbfgs", "powell"):
        # Score only fitted likelihoods that the optimizer reports as converged.
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", ConvergenceWarning)
            fit = model.fit(method=optimizer, maxiter=150, disp=False)
        if fit.mle_retvals["converged"] and np.isfinite(fit.aic):
            return fit
    raise RuntimeError(f"SARIMAX {order} x {seasonal_order} did not converge.")


def select_order(train):
    """Choose the lowest converged AIC among nine simple seasonal candidates."""
    scores = []
    for order, seasonal_order in product(ORDERS, SEASONAL_ORDERS):
        try:
            aic = fit_sarimax(train, order, seasonal_order).aic
        except (RuntimeError, np.linalg.LinAlgError):
            aic = np.nan
        scores.append({"order": order, "seasonal_order": seasonal_order, "aic": aic})

    grid = pd.DataFrame(scores)
    if grid["aic"].isna().all():
        raise RuntimeError("None of the candidate SARIMAX orders converged.")
    best = grid.loc[grid["aic"].idxmin()]
    return best["order"], best["seasonal_order"], grid


def sarima_forecast(train, steps, *, order, seasonal_order):
    """Refit the selected model and exponentiate log forecasts to dollar medians."""
    fit = fit_sarimax(train, order, seasonal_order)
    return np.exp(np.asarray(fit.forecast(steps), dtype=float))


def rolling_backtest(model_fn, series, start, horizons=(1, 3, 6), *, features=None, features_prepared=False):
    """Return pointwise errors by horizon from expanding monthly training windows.

    Start is the first one-step target month. model_fn accepts the training
    series and a step count and returns its forecasts in original units.
    With features indexed by availability month, the model also receives their
    training history through the origin. Prepared features already enforce the
    carry limit and must not be filled again. Origins with missing inputs are skipped.
    """
    if not horizons or any(horizon < 1 for horizon in horizons):
        raise ValueError("Specify at least one positive forecast horizon.")
    first_target = pd.Timestamp(start)
    if first_target not in series.index or first_target == series.index[0]:
        raise ValueError("Backtest start must be an observed month with prior history.")

    feature_history = None
    if features is not None:
        feature_history = features.reindex(series.index)
        if not features_prepared:
            feature_history = causal_log_fill(feature_history)

    records = []
    first_position = series.index.get_loc(first_target)
    for train_size in range(first_position, len(series)):
        train = series.iloc[:train_size]
        available = [horizon for horizon in horizons if train_size + horizon <= len(series)]
        if not available:
            break
        steps = max(available)
        if feature_history is None:
            forecasts = model_fn(train, steps)
        else:
            # Only the feature snapshot available at this origin can enter a forecast.
            known = feature_history.iloc[:train_size]
            if known.iloc[-1].isna().any():
                continue
            forecasts = model_fn(train, steps, known)
        prediction = np.asarray(forecasts, dtype=float)
        if prediction.shape != (steps,) or not np.isfinite(prediction).all():
            raise ValueError(f"Invalid forecast through {train.index[-1]:%Y-%m}.")
        for horizon in available:
            position = train_size + horizon - 1
            actual = series.iloc[position]
            forecast = prediction[horizon - 1]
            error = abs(actual - forecast)
            records.append({
                "origin": train.index[-1],
                "target": series.index[position],
                "horizon": horizon,
                "actual": actual,
                "forecast": forecast,
                "absolute_error": error,
                "absolute_percentage_error": 100 * error / abs(actual),
            })
    return pd.DataFrame.from_records(records, columns=[
        "origin", "target", "horizon", "actual", "forecast", "absolute_error", "absolute_percentage_error",
    ])


def summarize_errors(backtests):
    """Aggregate MAE and MAPE by model, horizon, and realized sales month."""
    results = []
    for model, errors in backtests.items():
        for period, subset in (
            ("overall", errors),
            ("before_2024", errors.loc[errors["target"].lt(REGIME_START)]),
            ("2024_onward", errors.loc[errors["target"].ge(REGIME_START)]),
        ):
            for horizon, rows in subset.groupby("horizon", sort=True):
                results.append({
                    "model": model,
                    "horizon": horizon,
                    "period": period,
                    "n_forecasts": len(rows),
                    "mae_usd": rows["absolute_error"].mean(),
                    "mape_pct": rows["absolute_percentage_error"].mean(),
                })
    return pd.DataFrame.from_records(results)


def plot_sales(series, directory):
    """Save complete-history plots in dollar levels and natural logs."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.dates as mdates
    import matplotlib.pyplot as plt

    directory.mkdir(parents=True, exist_ok=True)
    for filename, values, title, ylabel in (
        ("sales_monthly.png", series / 1e9, "Worldwide monthly chip sales", "Billions of US dollars"),
        ("log_sales_monthly.png", np.log(series), "Worldwide monthly chip sales in logs", "Natural log of sales in US dollars"),
    ):
        fig, ax = plt.subplots(figsize=(9.6, 4.2), layout="constrained")
        ax.plot(series.index, values, color="#194f87", linewidth=1.4)
        ax.axvline(REGIME_START, color="#a14524", linestyle="--", linewidth=1.1, label="January 2024")
        ax.set(title=title, ylabel=ylabel)
        ax.title.set_fontweight("bold")
        ax.title.set_position((0, 1))
        ax.title.set_ha("left")
        ax.xaxis.set_major_locator(mdates.YearLocator(5))
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
        ax.grid(axis="y", alpha=0.25)
        ax.spines[["top", "right"]].set_visible(False)
        ax.legend(loc="upper left", frameon=False)
        fig.savefig(directory / filename, dpi=170)
        plt.close(fig)


def main(root=ROOT):
    """Fit and evaluate both sales baselines and write the requested outputs."""
    sales = load_sales(root / "data" / "processed" / "sales_monthly.csv")
    plot_sales(sales, root / "outputs" / "figures")
    # Match the trade history start while giving the first origin eight full years.
    model_sales = sales.loc[TRAINING_START:]
    initial_train = model_sales.loc[model_sales.index < pd.Timestamp(BACKTEST_START)]
    order, seasonal_order, grid = select_order(initial_train)
    print(grid.to_string(index=False))
    print(f"Selected SARIMAX {order} x {seasonal_order} on the initial training window.")

    models = {
        "seasonal_naive": seasonal_naive,
        "sarima_log": partial(sarima_forecast, order=order, seasonal_order=seasonal_order),
    }
    backtests = {
        name: rolling_backtest(model, model_sales, BACKTEST_START, HORIZONS)
        for name, model in models.items()
    }
    directory = root / "outputs" / "tables"
    directory.mkdir(parents=True, exist_ok=True)
    summarize_errors(backtests).to_csv(directory / "baseline_errors.csv", index=False)
    predictions = backtests["sarima_log"].loc[
        backtests["sarima_log"]["horizon"].eq(1), ["target", "forecast"]
    ].rename(columns={"target": "month", "forecast": "forecast_usd"})
    predictions.to_csv(directory / "baseline_forecast_monthly.csv", index=False, date_format="%Y-%m-%d")


if __name__ == "__main__":
    main()
