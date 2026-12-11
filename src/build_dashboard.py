"""Build the static project dashboard with python -m src.build_dashboard."""

import json
from datetime import date
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_LAG = 2
CONCENTRATION_COLUMNS = {
    "month": "month",
    "rolling12_hhi_fixed_panel_strict": "strict",
    "rolling12_hhi": "all",
    "rolling12_hhi_china_hong_kong_combined": "pooled",
}


def load_dashboard_data(root):
    """Collect chart data and model summaries from allowlisted aggregate columns."""
    tables = root / "outputs" / "tables"
    processed = root / "data" / "processed"
    inputs = {
        "concentration": (tables / "concentration_monthly.csv", [
            *CONCENTRATION_COLUMNS, "panel_missing_reporters", "hhi", "top5_missing_reporters",
        ]),
        "panel": (tables / "trade_panel_features.csv", lambda name: name in {
            "available_month", "rolling12_hhi", "publication_lag_months",
        } or (name.startswith("share_") and name[6:].isdigit())),
        "exports": (processed / "exports_monthly.csv", ["month", "country_code", "country", "export_value_usd"]),
        "sales": (processed / "sales_monthly.csv", ["month", "sales_usd"]),
        "forecast": (tables / "baseline_forecast_monthly.csv", ["month", "forecast_usd"]),
        "baseline": (tables / "baseline_errors.csv", ["model", "horizon", "period", "mae_usd", "mape_pct"]),
        "bridge": (tables / "trade_lag_backtest.csv", [
            "panel", "publication_lag_months", "model", "horizon", "evaluated_origins", "mae_usd", "mape_pct",
        ]),
        "tests": (tables / "trade_dm_tests.csv", [
            "panel", "publication_lag_months", "horizon", "comparison", "p_value", "mean_absolute_error_gain_usd",
        ]),
    }
    frames = {}
    for name, (path, columns) in inputs.items():
        if not path.is_file():
            raise SystemExit(f"Missing required dashboard input: {path}")
        frames[name] = pd.read_csv(path, usecols=columns)

    panel = frames["panel"].loc[frames["panel"]["publication_lag_months"].eq(DEFAULT_LAG)].copy()
    panel["month"] = (pd.to_datetime(panel["available_month"]) - pd.DateOffset(months=DEFAULT_LAG)).dt.strftime("%Y-%m-%d")
    share_cols = [name for name in panel.columns if name.startswith("share_")]
    codes = [int(name.removeprefix("share_")) for name in share_cols]

    # The reporter-month table supplies missing-report flags and names only.
    selected = frames["exports"].loc[frames["exports"]["country_code"].isin(codes)]
    names = selected.groupby("country_code")["country"].last()
    reported = selected.pivot(index="month", columns="country_code", values="export_value_usd")
    concentration = frames["concentration"]
    months = concentration["month"]
    covered = reported.reindex(index=months, columns=codes).notna().all(axis=1)
    chart = concentration[list(CONCENTRATION_COLUMNS)].rename(columns=CONCENTRATION_COLUMNS)
    chart["top10"] = chart["month"].map(panel.set_index("month")["rolling12_hhi"])
    chart["miss_top10"] = ~covered.to_numpy()
    chart["miss_strict"] = concentration["panel_missing_reporters"].notna()
    chart["miss_legacy"] = concentration["top5_missing_reporters"].notna() | concentration["hhi"].isna()
    leaders = [{"label": str(names.loc[code]), "column": col} for code, col in zip(codes[:5], share_cols[:5])]
    shares = panel[["month", *(leader["column"] for leader in leaders)]]
    sales = frames["sales"].merge(frames["forecast"], on="month", how="left", validate="one_to_one").sort_values("month")
    bridge = frames["bridge"].loc[frames["bridge"]["panel"].eq("top10") & frames["bridge"]["model"].isin(
        ["seasonal_regression", "seasonal_regression_hhi"]
    )].drop(columns="panel")
    tests = frames["tests"].loc[frames["tests"]["panel"].eq("top10") & frames["tests"]["comparison"].isin(
        ["hhi_vs_baseline", "hhi_vs_placebo"]
    )].drop(columns="panel")
    p_value = tests.loc[tests["publication_lag_months"].eq(DEFAULT_LAG) & tests["horizon"].eq(1)
                        & tests["comparison"].eq("hhi_vs_baseline"), "p_value"].item()
    latest = pd.Timestamp(max(sales["month"].max(), chart["month"].max())).strftime("%B %Y")
    return {
        "latest": latest, "p_value": p_value, "leaders": leaders,
        **{name: frame.astype(object).where(frame.notna(), None).to_dict(orient=orientation) for name, frame, orientation in (
            ("concentration", chart, "list"), ("shares", shares, "list"), ("sales", sales, "list"),
            ("baseline", frames["baseline"], "records"), ("bridge", bridge, "records"), ("tests", tests, "records"),
        )},
    }


PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="description" content="Export concentration, worldwide chip sales and paired forecast tests for integrated circuits.">
<title>Chip trade and sales</title>
<script defer src="https://cdn.plot.ly/plotly-3.5.0.min.js"></script>
<style>
:root {
  color-scheme: light; --ink: #15233b; --subtle: #485a70; --line: #dbe4ee;
  --paper: #f2f6fa; --navy: #10253e; --blue: #164b82; --teal: #08756c;
}
* { box-sizing: border-box; }
body { margin: 0; background: var(--paper); color: var(--ink); font: 1rem/1.55 system-ui, sans-serif; }
.wrap { max-width: 76rem; margin-inline: auto; padding-inline: clamp(1rem, 4vw, 3rem); }
header { background: var(--navy); color: #fff; border-bottom: .35rem solid #49bca9; padding-block: 1.2rem clamp(2.5rem, 7vw, 4.9rem); }
nav { display: flex; flex-wrap: wrap; align-items: center; gap: .5rem 1.6rem; padding-bottom: clamp(1.45rem, 5vw, 3.8rem); }
nav a { color: #dfeaf7; font-weight: 600; font-size: .95rem; }
nav .brand { color: #fff; font-weight: 750; margin-right: auto; text-decoration: none; }
h1 { font-size: clamp(2.0rem, 5vw, 4.05rem); max-width: 23ch; line-height: 1.06; letter-spacing: -.045em; margin: 0; text-wrap: balance; }
.answer { color: #e0eefb; max-width: 66ch; font-size: clamp(1.05rem, 2.3vw, 1.25rem); margin: 1.15rem 0 1rem; }
.answer strong { color: #a8f0de; white-space: nowrap; }
.stamp { margin: 0; color: #c2d8eb; font-size: .9rem; }
main { padding-block: 2rem 3rem; }
section { margin-block: 0 2.75rem; scroll-margin-top: 1rem; }
h2 { font-size: clamp(1.55rem, 3.2vw, 2.05rem); line-height: 1.15; letter-spacing: -.025em; margin: 0 0 .8rem; }
h3 { margin: 0 0 .28rem; font-size: 1.07rem; line-height: 1.3; }
.card p { margin: 0; }
.detail { color: var(--subtle); font-size: .93rem; }
.grid { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: .9rem; }
.card { min-width: 0; padding: clamp(.8rem, 2vw, 1.15rem); background: #fff; border: 1px solid var(--line); border-radius: .75rem; }
.card + .spaced { margin-top: .9rem; }
.chart { width: 100%; height: 18rem; margin-top: .65rem; }
.chart.sales { height: 21rem; }
.chart.compare { height: 13rem; }
.controls { display: flex; flex-wrap: wrap; gap: .8rem; margin: .75rem 0; }
label { display: grid; gap: .25rem; font-size: .91rem; font-weight: 650; max-width: 100%; }
select { max-width: 100%; border: 1px solid #8a9eb5; border-radius: .4rem; padding: .52rem .7rem; background: #fff; color: var(--ink); font: inherit; min-height: 2.6rem; }
:focus-visible { outline: 3px solid #0a766c; outline-offset: 3px; }
header :focus-visible { outline-color: #a8f0de; }
.table-scroll { overflow-x: auto; margin-top: .6rem; }
table { width: 100%; border-collapse: collapse; font-size: .9rem; font-variant-numeric: tabular-nums; }
caption { text-align: left; color: var(--subtle); padding-bottom: .28rem; }
th, td { padding: .5rem .48rem; text-align: right; border-bottom: 1px solid var(--line); }
th:first-child, td:first-child { text-align: left; }
thead { background: #edf3f9; }
td { white-space: nowrap; }
.limits { background: #e7f4f1; border-color: #a9d5cd; }
.limits ul { margin: .45rem 0 0; padding-left: 1.2rem; }
.links { display: flex; flex-wrap: wrap; gap: .45rem 1.4rem; margin: 0; padding: 0; list-style: none; }
a { color: #135687; text-underline-offset: .16em; }
.metrics { display:grid; grid-template-columns: 1fr 2fr; gap: .7rem; margin: .6rem 0 0; }
.metrics div { padding: .7rem; border-radius: .45rem; background: #edf4f9; }
.metrics dt { font-weight: 700; font-size: .9rem; }
.metrics dd { margin: .2rem 0 0; }
.status { padding: .7rem; border: 1px solid #a9d5cd; border-radius: .45rem; }
@media (max-width: 760px) {
  .grid, .metrics { grid-template-columns: minmax(0, 1fr); }
  nav .brand { width: 100%; }
  section { margin-bottom: 2rem; }
  .chart { height: 17rem; }
  .chart.sales { height: 18rem; }
  th, td { padding-inline: .32rem; }
}
</style>
</head>
<body>
<header>
  <div class="wrap">
    <nav aria-label="Dashboard sections">
      <a class="brand" href="#top">Chip trade and sales</a>
      <a href="#concentration">Concentration</a><a href="#sales">Sales</a><a href="#bridge">Bridge</a>
    </nav>
    <h1 id="top">Do shifts in which countries export HS 8542 integrated circuits help predict worldwide chip sales?</h1>
    <p class="answer">Adding export concentration (HHI) did not reliably improve the sales forecast (paired Diebold–Mariano test at a one-month forecast horizon and two-month publication lag, <strong>p = __P_VALUE__</strong>).</p>
    <p class="stamp">Data through __LATEST__; built __BUILT__</p>
  </div>
</header>
<main class="wrap">
  <p id="chart-status" class="status" role="status" hidden>Charts need Plotly from the CDN. The tables and findings are available below.</p>
  <noscript><p>Enable JavaScript to view charts and forecast comparisons.</p></noscript>
  <section id="concentration" aria-labelledby="concentration-title">
    <h2 id="concentration-title">Export concentration</h2>
    <div class="grid">
      <article class="card">
        <h3>Rolling export concentration</h3>
        <p class="detail" id="hhi-note">HHI on trailing 12-month export totals.</p>
        <div class="controls"><label for="series">HHI series
          <select id="series">
            <option value="top10">Top-ten panel</option>
            <option value="strict">Strict 47 panel</option>
            <option value="all">All reporters (screened)</option>
            <option value="pooled">China + Hong Kong pooled</option>
          </select>
        </label></div>
        <div id="hhi-chart" class="chart" role="img" aria-label="Rolling export concentration in HHI points"></div>
      </article>
      <article class="card">
        <h3>Export shares of the five largest panel members</h3>
        <p class="detail">Shares of the top-ten panel total. Shading marks months when an original report was missing, including values carried forward.</p>
        <div id="share-chart" class="chart" role="img" aria-label="Stacked area chart of exporter shares in percent"></div>
      </article>
    </div>
  </section>
  <section id="sales" aria-labelledby="sales-title">
    <h2 id="sales-title">Worldwide chip sales</h2>
    <article class="card">
      <h3>Monthly sales and the one-month baseline forecast</h3>
      <p class="detail">Seasonal ARIMA forecasts begin in January 2018. The dashed marker is January 2024.</p>
      <div id="sales-chart" class="chart sales" role="img" aria-label="Global monthly chip sales and baseline forecast in US dollars"></div>
    </article>
    <article class="card spaced">
      <h3>Baseline errors before and from 2024</h3>
      <p class="detail">Mean absolute error (MAE) in billions of US dollars. Mean absolute percentage error (MAPE) in percent.</p>
      <div id="baseline-tables" class="grid"></div>
    </article>
  </section>
  <section id="bridge" aria-labelledby="bridge-title">
    <h2 id="bridge-title">Does export concentration improve the forecast?</h2>
    <article class="card">
      <p class="detail">Matched forecasts from the sales-only seasonal regression and the same regression plus monthly HHI.</p>
      <div class="controls">
        <label for="lag">Publication lag<select id="lag"><option value="2">2 months</option><option value="4">4 months</option><option value="6">6 months</option></select></label>
        <label for="horizon">Forecast horizon<select id="horizon"><option value="1">1 month</option><option value="3">3 months</option><option value="6">6 months</option></select></label>
      </div>
      <div id="bridge-chart" class="chart compare" role="img" aria-label="Comparison of mean absolute forecast errors"></div>
      <p id="bridge-summary" class="detail" aria-live="polite"></p>
      <dl class="metrics" aria-live="polite">
        <div><dt>Paired Diebold–Mariano test</dt><dd id="paired"></dd></div>
        <div><dt>Placebo using HHI from 12 months earlier</dt><dd id="placebo"></dd></div>
      </dl>
    </article>
  </section>
  <section id="limits" class="card limits" aria-labelledby="limits-title">
    <h2 id="limits-title">Limits</h2>
    <ul>
      <li>The feature panel excludes mainland China, Korea, and Taiwan.</li>
      <li>Exports show where chips ship from. Trading hubs can re-export chips made elsewhere.</li>
      <li>Release dates are unavailable in this current data vintage. Publication lags are assumed, and panel selection uses later coverage, so the test is pseudo out-of-sample.</li>
      <li>Paired-test p-values use a normal reference and an overlap-adjusted variance. They omit the Harvey–Leybourne–Newbold small-sample adjustment.</li>
    </ul>
  </section>
  <section id="sources" aria-labelledby="sources-title">
    <h2 id="sources-title">Sources and findings</h2>
    <ul class="links">
      <li><a href="https://comtradeplus.un.org/">UN Comtrade</a></li>
      <li><a href="https://www.wsts.org/">WSTS</a></li>
      <li><a href="https://fred.stlouisfed.org/series/IPG3344S">FRED IPG3344S</a></li>
      <li><a href="https://github.com/fariamollick/chip-trade-and-sales">GitHub repository</a></li>
      <li><a href="https://github.com/fariamollick/chip-trade-and-sales/blob/HEAD/docs/results.md">Full findings (docs/results.md)</a></li>
    </ul>
  </section>
</main>
<script type="application/json" id="dashboard-data">__PAYLOAD__</script>
<script defer type="module">
const data = JSON.parse(document.getElementById('dashboard-data').textContent);
const el = id => document.getElementById(id);
const usd = x => x == null ? '—' : '$' + (x / 1e9).toFixed(2) + 'B';
const percent = x => x == null ? '—' : x.toFixed(2) + '%';
const pText = x => x == null ? 'Unavailable' : (x < 0.001 ? 'p < 0.001' : 'p = ' + x.toFixed(3));
const config = {responsive: true, displaylogo: false, displayModeBar: false};
const palette = ['#214c78', '#148375', '#a26a11', '#65539a', '#ad4b43'];
const axis = title => ({title: {text: title, standoff: 8}, automargin: true, gridcolor: '#e6edf5'});
const legend = {orientation:'h', x:0, y:-0.20, font:{size:11}};
const layout = (unit, extra = {}) => ({
  margin: {l:56, r:12, t:10, b:48}, font: {family:'system-ui, sans-serif', color:'#15233b', size:12},
  paper_bgcolor:'#fff', plot_bgcolor:'#fff', xaxis:{...axis('Month'), type:'date', tickformat:'%Y'},
  yaxis:axis(unit), hovermode:'closest', ...extra
});

function shade(months, flags) {
  const shapes = [];
  for (let i = 0; i < flags.length; i++) {
    if (!flags[i]) continue;
    const start = months[i];
    while (i + 1 < flags.length && flags[i + 1]) i++;
    const [year, month] = months[i].split('-').map(Number);
    const end = new Date(Date.UTC(year, month, 1)).toISOString().slice(0, 10);
    shapes.push({type:'rect', x0:start, x1:end, y0:0, y1:1, yref:'paper', fillcolor:'#dbe4ee', line:{width:0}, layer:'below'});
  }
  return shapes;
}

const chart = (id, traces, settings) => {
  if (window.Plotly) window.Plotly.react(el(id), traces, settings, config);
};

function drawHHI() {
  const c = data.concentration;
  const selected = el('series').value;
  const {text} = el('series').selectedOptions[0];
  const coverage = selected === 'top10' ? c.miss_top10 : selected === 'strict' ? c.miss_strict : c.miss_legacy;
  const shaded = selected === 'top10' ? 'an original panel report was missing, including carried values'
       : selected === 'strict' ? 'a member of the 47-reporter panel was missing'
       : 'the all-reporter coverage screen found a gap';
  el('hhi-note').textContent = 'HHI on trailing 12-month totals. Shading marks months when ' + shaded + '.';
  chart('hhi-chart', [{
    x:c.month, y:c[selected], name:text, mode:'lines', connectgaps:false,
    line:{color:palette[0],width:2.5}, hovertemplate:'%{x|%b %Y}<br>%{y:,.0f} HHI points<extra>%{fullData.name}</extra>'
  }], layout('HHI (points)', {shapes:shade(c.month, coverage), uirevision:'hhi'}));
}

function drawShares() {
  const shares = data.shares;
  const cumulative = shares.month.map(() => 0);
  const traces = data.leaders.map(({label, column}, i) => {
    const y = shares[column].map((share, j) => share == null ? null : (cumulative[j] += share));
    return {x:shares.month, y, customdata:shares[column], name:label, mode:'lines',
      fill:i === 0 ? 'tozeroy' : 'tonexty', fillcolor:palette[i], connectgaps:false, line:{color:palette[i],width:0.7},
      hovertemplate:'%{x|%b %Y}<br>%{customdata:.1f}%<extra>%{fullData.name}</extra>'};
  });
  const c = data.concentration;
  chart('share-chart', traces, layout('Share of panel exports (%)', {
    shapes:shade(c.month, c.miss_top10), legend, yaxis:{...axis('Share of panel exports (%)'), range:[0,100], ticksuffix:'%'},
    margin:{l:55, r:10, t:10, b:78}
  }));
}

function drawSales() {
  const s = data.sales;
  const trace = (name, series, color, dash) => ({
    x:s.month, y:series.map(v => v == null ? null : v / 1e9), name, mode:'lines',
    line:{color,width:2,dash}, hovertemplate:'%{x|%b %Y}<br>$%{y:,.2f}B<extra>%{fullData.name}</extra>'
  });
  chart('sales-chart', [
    trace('Reported sales', s.sales_usd, palette[0], 'solid'),
    trace('SARIMA forecast', s.forecast_usd, palette[2], 'solid')
  ], layout('Billions of US dollars', {
    margin:{l:58,r:10,t:10,b:64}, legend,
    shapes:[{type:'line', x0:'2024-01-01', x1:'2024-01-01', y0:0, y1:1, yref:'paper', line:{color:'#8c5860',dash:'dash',width:1.5}}]
  }));
}

function drawBaselineTables() {
  for (const [model, label] of [['seasonal_naive','Seasonal naive'],['sarima_log','Seasonal ARIMA']]) {
    const scroll = document.createElement('div');
    scroll.className = 'table-scroll';
    const table = document.createElement('table');
    const caption = table.createCaption();
    caption.textContent = label;
    const headings = table.createTHead().insertRow();
    for (const text of ['Horizon','MAE before','MAPE before','MAE from 2024','MAPE from 2024']) {
      const th = document.createElement('th');
      th.scope = 'col'; th.textContent = text; headings.append(th);
    }
    const tbody = table.createTBody();
    for (const horizon of [1,3,6]) {
      const period = id => data.baseline.find(row => row.model === model && row.horizon === horizon && row.period === id);
      const before = period('before_2024');
      const after = period('2024_onward');
      const row = tbody.insertRow();
      for (const value of [horizon + ' mo.', usd(before?.mae_usd), percent(before?.mape_pct), usd(after?.mae_usd), percent(after?.mape_pct)]) {
        row.insertCell().textContent = value;
      }
    }
    scroll.append(table); el('baseline-tables').append(scroll);
  }
}

function drawBridge() {
  const lag = Number(el('lag').value);
  const horizon = Number(el('horizon').value);
  const match = row => row.publication_lag_months === lag && row.horizon === horizon;
  const a = data.bridge.find(row => match(row) && row.model === 'seasonal_regression');
  const b = data.bridge.find(row => match(row) && row.model === 'seasonal_regression_hhi');
  const dm = data.tests.find(row => match(row) && row.comparison === 'hhi_vs_baseline');
  const placebo = data.tests.find(row => match(row) && row.comparison === 'hhi_vs_placebo');
  const gain = dm?.mean_absolute_error_gain_usd;
  const change = gain == null ? '' : gain === 0 ? 'MAE tied. ' :
    'Adding HHI ' + (gain > 0 ? 'lowered' : 'raised') + ' MAE by $' + (Math.abs(gain) / 1e6).toFixed(2) + 'M. ';
  el('paired').textContent = change + pText(dm?.p_value);
  if (placebo?.mean_absolute_error_gain_usd == null) {
    el('placebo').textContent = 'Unavailable on matched forecast dates.';
  } else {
    const gap = placebo.mean_absolute_error_gain_usd;
    const description = gap === 0 ? 'The models tied' : (gap > 0 ? 'Recent HHI' : 'Older HHI') + ' had lower MAE by $' + (Math.abs(gap) / 1e6).toFixed(1) + 'M';
    el('placebo').textContent = description + ' (' + pText(placebo.p_value) + ').';
  }
  if (!a || !b || a.mae_usd == null || b.mae_usd == null) {
    el('bridge-summary').textContent = 'No matched forecasts for this setting.';
    if (window.Plotly) window.Plotly.purge(el('bridge-chart'));
    return;
  }
  el('bridge-summary').textContent = a.evaluated_origins + ' paired forecasts. MAE: ' + usd(a.mae_usd) + ' baseline, ' +
    usd(b.mae_usd) + ' with HHI. MAPE: ' + percent(a.mape_pct) + ' baseline, ' + percent(b.mape_pct) + ' with HHI.';
  chart('bridge-chart', [{
    type:'bar', orientation:'h', y:['Baseline + HHI','Sales-only baseline'],
    x:[b.mae_usd / 1e9, a.mae_usd / 1e9], marker:{color:[palette[1],palette[0]]},
    hovertemplate:'%{y}<br>$%{x:,.2f}B MAE<extra></extra>'
  }], layout('', {
    xaxis:{...axis('MAE (billions of US dollars)'), rangemode:'tozero'},
    yaxis:{type:'category', automargin:true}, margin:{l:115,r:15,t:10,b:45}
  }));
}

function start() {
  if (!window.Plotly) el('chart-status').hidden = false;
  drawHHI();
  drawShares();
  drawSales();
  drawBaselineTables();
  drawBridge();
  el('series').addEventListener('change', drawHHI);
  el('lag').addEventListener('change', drawBridge);
  el('horizon').addEventListener('change', drawBridge);
}
if (document.readyState === 'complete') start();
else window.addEventListener('load', start, {once:true});
</script>
</body>
</html>
"""


def main(root=ROOT):
    """Serialize aggregate dashboard data and write the single GitHub Pages file."""
    data = load_dashboard_data(root)
    # A literal less-than sign could terminate a JSON script element in HTML.
    payload = json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":")).replace("<", "\\u003c")
    page = (PAGE.replace("__P_VALUE__", f"{data['p_value']:.3f}")
                .replace("__LATEST__", data["latest"])
                .replace("__BUILT__", date.today().isoformat())
                .replace("__PAYLOAD__", payload))
    destination = root / "docs" / "index.html"
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(page, encoding="utf-8")
    print(f"Wrote {destination}")


if __name__ == "__main__":
    main()
