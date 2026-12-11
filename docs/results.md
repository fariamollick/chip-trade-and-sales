# Analysis 1

1. The previous top-five screen flagged 95 months. Mainland China is missing for every month of 2025 and January–October 2026. The Republic of Korea is missing for January–October 2026, Singapore for April–October, and Hong Kong SAR for October. The coverage audit lists every affected reporter and month by year.
2. The new fixed panel contains 47 reporters. Each reported in at least 171 of the 180 months from 2010 through 2024 and at least once in each of 2025 and 2026. Mainland China and the Republic of Korea do not meet the recent reporting requirement.
3. Log interpolation filled 24 reporter-month values across 23 months. These include Hong Kong SAR in July 2018 and the Philippines in October 2025. The monthly CSV names the reporters filled in each month and counts how many months in each trailing window used interpolation.
4. The interpolated rolling HHI rose from 1,754 in December 2010 to 2,236 in March 2026. The strict rolling series ends in September 2025. The Philippines gap in October 2025 breaks every trailing window through March 2026, the last month with complete panel reporting.
5. April–October 2026 still fail the panel screen. Singapore is the only panel reporter missing in April and May, but its gap continues through October and has no later reported value to anchor interpolation. By October, 11 of 47 panel reporters have observations. This pattern is consistent with incomplete recent reporting. The extract cannot establish whether the missing reports will arrive later.

## Panel membership and mainland China sensitivity

| Reporter | In the 47-reporter panel? | Months reported in 2010–2024 | 2025 | 2026 through October |
| --- | --- | ---: | ---: | ---: |
| Mainland China | No | 141 | 0 | 0 |
| Hong Kong SAR | Yes | 179 | 12 | 9 |
| Republic of Korea | No | 144 | 12 | 0 |
| Singapore | Yes | 179 | 12 | 3 |
| Malaysia | Yes | 179 | 12 | 10 |

The fixed panel excludes mainland China, the Republic of Korea, and Taiwan.

The fixed panel accounted for **64.44%** of reported HS 8542 export value in 2018 ($383.37B of $594.90B) and **66.92%** in 2024 ($583.53B of $871.94B). These annual shares sum observed values across months and use all reporters in the extract as the denominator.

Mainland China's monthly exports are missing from the project's Comtrade extract for 2025 and 2026. The available extract ends in October 2026. The historical sensitivity adds mainland China to the existing panel through December 2024. Adding China lowers mean HHI in both comparisons; the two monthly series have a correlation of 0.990 across the overlapping months.

| HHI series | Overlapping observations | Fixed panel mean | Mean including China | Change |
| --- | ---: | ---: | ---: | ---: |
| Monthly | 141 | 1,907.44 | 1,620.20 | −287.25 |
| Rolling 12 months | 119 | 1,909.28 | 1,620.53 | −288.74 |

The centered estimates in the concentration table support the descriptive figures. The China-inclusive line has gaps where the augmented panel lacks complete values.

## HHI availability

| Version | Monthly observations | Last monthly observation | Rolling observations | Last rolling observation |
| --- | ---: | --- | ---: | --- |
| Fixed panel with log interpolation | 195 | March 2026 | 184 | March 2026 |
| Same panel, reported values only | 172 | March 2026 | 40 | September 2025 |

Both versions calculate each reporter's share of the same 47-reporter panel. An estimate fills a whole run of at most two missing months only when positive observations bound both ends. Monthly HHI requires a complete panel. Rolling HHI uses trailing 12-calendar-month sums and requires a complete panel in every month of the window. The figures mark imputed months and show when missing observations still prevent calculation.

## Taiwan and re-exports

Taiwan does not appear as an exporter in this extract. Code 490 (S19), labeled `Other Asia, nes`, appears only as a second partner in the raw file and provides no Taiwan exporter observations.

Exports show where chips ship from. A chip fabricated elsewhere can be shipped through a trading hub. The legacy China–Hong Kong sensitivity groups their reported shares but retains the gross shipment values, so a chip shipped from mainland China and re-exported from Hong Kong can still contribute to both totals. The legacy all-reporter and pooled series remain in the statistics table.

[Gap audit by year and panel membership](../outputs/tables/panel_coverage.md) · [Monthly and rolling statistics](../outputs/tables/concentration_monthly.csv) · [Rolling HHI chart](../outputs/figures/rolling_hhi.png) · [Fixed-panel shares chart](../outputs/figures/top5_exporter_shares.png)

# Analysis 2

Worldwide chip sales averaged $43.9 billion per month in 2023, $52.5 billion in 2024, and $66.3 billion in 2025. The average reached $141.6 billion for January–October 2026. The acceleration is visible in both the dollar and log series. [Sales in dollars](../outputs/figures/sales_monthly.png) · [Log sales](../outputs/figures/log_sales_monthly.png)

## Backtest and model choice

The first one-month forecast targets January 2018, with 96 months of initial training from January 2010 through December 2017. Each successive forecast adds one newly observed month to the training data. The seasonal-naive baseline forecasts the same month a year earlier. The seasonal ARIMA fits natural-log sales and exponentiates the log point forecast to get a dollar median under the model.

The AIC grid fixes one ordinary difference for growth and one 12-month seasonal difference for annual seasonality. On each side, it compares no lag term, one autoregressive term, and one moving-average term. The nine candidates share the same differencing and omit a deterministic trend, which keeps the initial comparison focused on the lag terms.

| Nonseasonal order | Seasonal (0,1,0,12) | Seasonal (1,1,0,12) | Seasonal (0,1,1,12) |
| --- | ---: | ---: | ---: |
| (0,1,0) | −267.97 | −291.47 | −286.22 |
| (1,1,0) | −284.63 | −300.66 | −299.82 |
| (0,1,1) | −282.32 | **−300.84** | −299.89 |

SARIMA(0,1,1)×(1,1,0)₁₂ had the lowest AIC on January 2010–December 2017. The order stays fixed throughout the backtest and its parameters are refitted at every origin. The error split uses the month being forecast. A forecast for January 2024 belongs to the 2024-onward group even when it was issued in 2023.

The saved baselines use sales only. Centered interpolation is reserved for the descriptive figures.

## Forecast errors

| Model | Horizon | MAE before 2024 | MAE from 2024 | MAPE before 2024 | MAPE from 2024 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Seasonal naive | 1 month | $5.72B | $31.06B | 13.67% | 28.76% |
| Seasonal naive | 3 months | $5.71B | $31.06B | 13.58% | 28.76% |
| Seasonal naive | 6 months | $5.67B | $31.06B | 13.41% | 28.76% |
| Seasonal ARIMA | 1 month | $1.65B | $3.72B | 3.91% | 4.17% |
| Seasonal ARIMA | 3 months | $3.03B | $8.74B | 7.38% | 8.54% |
| Seasonal ARIMA | 6 months | $5.28B | $16.84B | 13.01% | 15.72% |

Seasonal ARIMA had lower dollar and percentage errors at every horizon in both periods. Its one-month percentage error rose only slightly after the split. Six months out, the typical error grew by more than $11 billion, which shows how much harder the higher-sales period was to forecast in dollars. The 2024-onward naive errors match across horizons because those horizons score the same 34 target months and always use sales from one year earlier. [Complete error table](../outputs/tables/baseline_errors.csv)

## Publication lag sensitivity

The earlier backtest used 54 reporters frozen at the first origin. Its three-month carry limit blocked 105, 103, and 101 origins at publication lags of 2, 4, and 6 months. At lag 2, Austria was unavailable at 90 origins and was the sole blocker at 23. Peru was unavailable at 53 and was the sole blocker at four. Under the same cap, the retrospective 47-reporter panel loses one origin at lag 2 because Singapore is unavailable, and none at lags 4 and 6. The audit lists every reporter and distinguishes overlapping gaps from sole blockers. [Reporter-level audit](../outputs/tables/panel_origin_blockers.csv)

The new feature panel requires at least 98% observed coverage from 2010 through 2024 and at least one report in each of 2025 and 2026. Among eligible reporters, the ten largest by observed 2018–2024 export value are Hong Kong SAR, Singapore, Malaysia, USA, Japan, Philippines, Germany, Netherlands, Thailand, and Ireland. The HHI and percentage shares use this panel's total. The six-month causal carry cap and membership were fixed before fitting, using coverage rules and export values. The strict 47-reporter sensitivity uses reported values only. Both panels exclude mainland China, the Republic of Korea, and Taiwan. [HHI and shares by assumed availability month](../outputs/tables/trade_panel_features.csv)

| Publication lag | Top ten evaluated (skipped) | Strict 47 evaluated (skipped) |
| --- | ---: | ---: |
| 2 months (default) | 106 (0) | 94 (12) |
| 4 months | 106 (0) | 96 (10) |
| 6 months | 106 (0) | 98 (8) |

Counts are out of 106 origins with an observed one-month target. The top-ten panel also covers all 104 three-month and 101 six-month origins. At each horizon, direct seasonal regressions with and without monthly HHI use the same training rows and forecast origins. [Forecast errors and counts](../outputs/tables/trade_lag_backtest.csv)

### Forecast tests and placebo

At the default two-month lag, top-ten HHI reduced one-month MAE by $3.64 million on a baseline of about $2.73 billion (Diebold–Mariano p = 0.898). It raised three- and six-month MAE. At six months, the four- and six-month publication lags raised MAE by $337 million and $405 million, with nominal p-values of 0.009 and 0.001. The strict panel shows the same direction at those longer lags.

The placebo replaces each month's available HHI with the value available 12 months earlier. The real and placebo HHI models were compared on the same training and evaluation dates. The placebo had lower MAE than the real top-ten HHI in all nine lag–horizon comparisons. The paired Diebold–Mariano tests use absolute forecast errors and a Bartlett-weighted variance through horizon minus one, aligned by calendar month. The p-values are exploratory given the nested regressions and multiple comparisons. The results provide little evidence that recent HHI improves forecasts. [Paired tests](../outputs/tables/trade_dm_tests.csv)

The Comtrade extract is a current data vintage and does not record when each report first appeared. Publication lags are assumptions, so this is pseudo out-of-sample. The retrospective panel selection also uses 2018–2024 export values and 2025–2026 reporting, which would have been unavailable at early forecast origins. Forecast features themselves use past-only fills under each assumed lag.

## Reproduction check

The saved order and error table come from the approved one-time run on Python 3.14.6 with statsmodels 0.14.6. A rerun on Python 3.12.10 installed all of the previous pins, including statsmodels 0.14.4. SciPy was unpinned and resolved to 1.18.1. At the first candidate fit, statsmodels passed `disp` to SciPy's L-BFGS optimizer and SciPy rejected the keyword. The rerun produced neither a selected order nor a new error table, so a numerical comparison was unavailable.

`requirements.txt` records the forecasting and plotting package versions from the successful run. These are pandas 3.0.3, NumPy 2.4.6, SciPy 1.18.0, statsmodels 0.14.6, Patsy 1.0.2, and Matplotlib 3.11.0.

A fresh Python 3.12.10 virtual environment installed the revised requirements, passed all 38 tests, and completed the full backtest. It selected the same SARIMA(0,1,1)×(1,1,0)₁₂ order and reproduced all forecast counts and seasonal-naive errors. Both metrics differed in all nine seasonal-ARIMA rows. The largest differences were at the six-month horizon from 2024 onward, where MAE rose by $1.76 million and MAPE by 0.00278 percentage points compared with the saved run.

A repeat run with **Anaconda Python 3.14.6 on Windows**, with OpenBLAS and MKL each limited to one thread, selected the same order and reproduced all 18 rows of `baseline_errors.csv` byte-for-byte.
