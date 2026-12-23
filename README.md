# Market Intelligence AI
An automated, bilingual market intelligence portfolio project for Colombian retail, using official DANE EMC data. The workflow validates and transforms the historical series, calculates commercial indicators and forecasts, builds a static dashboard and publishes it through GitHub Pages.

## Local use
Python 3.14 with the dependencies in requirements.txt. From the project root:

    python main.py
    python -m src.forecast
    python -m unittest discover -s tests
    python dashboard/build.py
    python -m http.server 8000 --directory site

For offline extraction use the two matching original DANE annexes in data/raw and run `python main.py --local --period 2026-10`. The pipeline reprocesses the full historical series to capture revisions. The first forecast calculation may take several minutes; unchanged validated inputs and code reuse cached outputs.

## Analytics (phase 2)
Run `python main.py` to refresh all outputs; offline: `python main.py --local --period 2026-10` with both matching DANE annexes in data/raw (only one of each). Run `python -m unittest discover -s tests` for synthetic tests.

- `market_kpis.csv`: YoY, unadjusted MoM, YTD and trailing 12-month growth, 3-month mean YoY, acceleration versus preceding 3 months, 36-month sample volatility, robust z-score against preceding 36 months.
- `category_signals.csv`: real category rankings, momentum signals (historical 75th percentile of absolute acceleration, minimum 1 pp), anomaly flag at |robust z| >= 3.5; missing history remains missing. Implicit price growth excludes C16 conservatively pending scope confirmation. Signals are screening heuristics, not statistical significance or investment recommendations.
- `seasonality.csv`: median ratio to centered 12-month moving average, normalized to mean 100; descriptive full-history estimate, not suitable as-is for backtesting.
- `market_snapshot.json`: latest T01 and category metrics; T01 excludes other vehicles.
- `validation_report.json`: 96 comparisons against DANE minorista sheet 1.1, tolerance 0.05 pp. C01/C10 are combined categories, T01/T03 have different scope from headline totals; excluded from this cross-check. C16 rates checked separately against official values.

The analytics layer uses pandas and NumPy. Forecasting adds statsmodels. Initial verification used pandas 2.2.3 in the build environment; repository retains its pinned direct versions. Monthly indices are not monetary sales or market shares. MoM is not seasonally adjusted. Publication occurs only after validation; scheduled run and future releases still require operational verification.

## Dashboard

Build from validated processed data: `python dashboard/build.py`. Preview with `python -m http.server 8000 --directory site`, then open `http://localhost:8000`. Plotly.js loads from a pinned CDN and requires internet. GitHub Actions builds and deploys the site after successful validation; configure Pages source as GitHub Actions. The dashboard contains descriptive analytics, predictive intelligence and a configurable read-only natural-language assistant. The assistant is enabled only after deploying its Cloudflare Worker and configuring its URL; dashboard analytics remain independent of the AI service.

## Predictive intelligence
The configured scheduled pipeline generates six-month real-sales index forecasts for 17 series, using Seasonal Naive, seasonal drift and Holt-Winters with rolling model selection, empirical prediction intervals and a retrospective backtest. Results are cached by validated input and implementation hashes. See [FORECAST_README.md](FORECAST_README.md) for methodology and caveats. Run `python -m src.forecast` before building the dashboard locally. Historical coverage is observed, not guaranteed future confidence.

## Market intelligence assistant

A Llama 3.3 model chooses an allow-listed analytical query. Deterministic tools retrieve published DANE KPIs, market signals, seasonality and six-month forecasts; the model never generates numerical claims. The public dashboard sends questions to a Cloudflare Worker only when requested. See [ASSISTANT_README.md](ASSISTANT_README.md) for deployment, tests and operational limits.

## Automated executive briefing and signals

The existing dashboard build also creates a Spanish/English decision-oriented monthly briefing (`site/report.html`, `site/report-en.html`), a Markdown job summary and `site/market_alerts.json`. Outputs are deterministic, require no paid API or new dependency, and refresh on each successful publication using the latest validated DANE period. The same input facts drive every output; opening the report or generating it does not use the AI quota. The report is print-ready (the browser can save it as PDF); no PDF service is necessary. The scheduled workflow also attaches the brief to its GitHub Actions job summary.

The report uses the observed real YoY growth of T01 and 16 categories, compares category rates against the previous published month, and presents the six-month forecast with empirical bands and historical MAE. Alert priority: anomaly review, screening for slowdown/deepening contraction and negative current real YoY, then accelerating expansion. Identify affected categories and verify against comparable internal data before changing plans. These are descriptive/retrospective signals, not causal findings or company-level forecasts. The alert file is machine-readable for future integrations; no email or push notifications are configured. The report always shows the latest period (and revisions), rather than claiming a new release every day; prior numerical artifacts remain in Git history.
