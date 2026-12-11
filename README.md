# Do shifts in which countries export HS 8542 integrated circuits help predict worldwide chip sales?

Adding export concentration, measured by the Herfindahl–Hirschman Index (HHI), did not reliably improve forecasts. At the default two-month publication lag, the paired one-month Diebold–Mariano test gave **p = 0.898**, and a placebo using HHI from 12 months earlier had lower mean absolute error than recent HHI in all nine lag–horizon comparisons.

## Three parts

1. **Concentration.** Track each exporter’s share and the rolling HHI. Check how panel coverage and including mainland China change the results.
2. **Sales forecast.** Backtest seasonal-naive and seasonal ARIMA forecasts at one, three, and six months. Compare errors before 2024 and from 2024 onward.
3. **Bridge.** Compare direct seasonal regressions with and without HHI on the same forecast dates. Test publication lags of two, four, and six months.

![Rolling export HHI for the fixed panel and the mainland China sensitivity](outputs/figures/rolling_hhi.png)

![Worldwide monthly chip sales, with January 2024 marked](outputs/figures/sales_monthly.png)

## Data sources

| Source | What it contains |
| --- | --- |
| [UN Comtrade](https://comtradeplus.un.org/) | Monthly HS 8542 exports to the world by reporting economy, in US dollars. |
| [WSTS](https://www.wsts.org/) | The Historical Billings Report provides monthly semiconductor sales for four regions. The project sums the regions to get worldwide sales. |
| [FRED IPG3344S](https://fred.stlouisfed.org/series/IPG3344S) | Monthly US industrial production index for semiconductors and other electronic components. |

## How to run

1. Use the archived raw inputs to reproduce the saved results. To refresh them, open [the download notebook](notebooks/01_download_data.ipynb) in Google Colab. In the **Secrets** sidebar, create `COMTRADE_KEY`, paste your UN Comtrade key as its value, and enable **Notebook access**. Add `FRED_KEY` the same way or [download the FRED CSV](https://fred.stlouisfed.org/graph/fredgraph.csv?id=IPG3344S) separately.
2. Download the WSTS Historical Billings Report manually. Put the inputs in `data/raw/` as `comtrade_8542_exports.csv`, `wsts_historical_billings.xlsx`, and `fred_ipg3344s.csv`.
3. Activate **Anaconda Python 3.14.6 on Windows**. Use the pins in [requirements.txt](requirements.txt) and install any missing packages with `python -m pip install -r requirements.txt`. The [reproduction check](docs/results.md#reproduction-check) records the byte-for-byte baseline match. Run from the repository root in this order.

```powershell
$env:OPENBLAS_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
python -m src.clean
python -m src.hhi
python -m src.forecast
python -m src.trade_backtest
python -m src.build_dashboard
python -m pytest -q
```

### Dashboard

Run `python -m src.build_dashboard` to rebuild [docs/index.html](docs/index.html) from the saved aggregate CSVs. Open the HTML directly to preview it. Charts load Plotly from its CDN. For GitHub Pages, commit the generated page, then choose **Settings → Pages → Deploy from a branch → `main` → `/docs`**.

## Repo layout

| Path | Contents |
| --- | --- |
| `notebooks/` | Colab data download |
| `data/raw/`, `data/processed/` | Source inputs and cleaned monthly CSVs |
| `src/`, `tests/` | Analysis and tests |
| `outputs/figures/`, `outputs/tables/` | Figures, errors, and coverage audits |
| [`docs/results.md`](docs/results.md) | Full findings and reproduction details |

## Limits

- The feature panel excludes mainland China, Korea, and Taiwan. Taiwan has no exporter rows in this Comtrade extract.
- Exports show where chips ship from. Hubs such as Hong Kong can re-export chips made elsewhere, and the same chip can be counted more than once.
- The extract is a current data vintage with no first-publication timestamps. The lags are assumptions, so the test is pseudo out-of-sample. The panel was ranked using 2018–2024 exports and screened for reporting in 2025 and 2026, information unavailable at early forecast dates.
- Values are nominal US dollars. Sales surged from 2024 into 2026, and dollar forecast errors rose as sales increased.
- Paired-test p-values use a normal reference and an overlap-adjusted long-run variance. They omit the Harvey–Leybourne–Newbold small-sample adjustment.
