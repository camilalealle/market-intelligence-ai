🌐 Language: **English** | [Español](README_ES.md)

# Market Intelligence AI | Colombia

**Automated market intelligence · Python · Forecasting · AI**

[**Explore the live dashboard**](https://camilalealle.github.io/market-intelligence-ai/) | [Executive report](https://camilalealle.github.io/market-intelligence-ai/report-en.html) | [Automation history](https://github.com/camilalealle/market-intelligence-ai/actions/workflows/update_market_data.yml)

This project turns public economic data into a market intelligence platform for monitoring Colombian retail and consumer confidence. It is not a dashboard built once and left unchanged: the entire data-to-publication workflow is designed to run automatically.

When new data become available, the pipeline downloads and validates them, recalculates indicators, updates six-month forecasts and regenerates the dashboard and executive reports. It runs in the cloud using publicly available data, open-source libraries and free service tiers, with no paid BI subscription or personal computer running in the background.

## What you can explore

- **Market overview:** growth, trends, seasonality and performance across 16 retail categories.
- **Consumer confidence:** how households perceive their current economic situation and future prospects.
- **Forecasts:** what the next six published months could look like, with uncertainty ranges.
- **AI assistant:** ask questions about retail in everyday language. The model interprets the question; verified data and predefined calculations provide the answer.
- **Executive report:** a short summary of what is growing, what needs attention and what to monitor next, including automatic screening alerts.

[<img src="images/dashboard-preview.jpg" alt="Live dashboard at launch: retail indicators, AI assistant and consumer confidence" width="680">](https://camilalealle.github.io/market-intelligence-ai/)

*Dashboard preview at launch (December 2026). Open the live version for the latest validated data; both the dashboard and report are available in English and Spanish.*

## How it updates

```text
DANE (Excel) + Fedesarrollo (PDF)
                 ↓
      Python: extraction & validation
                 ↓
   Indicators, alerts & statistical forecasts
                 ↓
       GitHub Pages: dashboard & reports
                 └──→ validated data → AI assistant
```

**GitHub Actions** orchestrates the whole pipeline and checks for new monthly releases and revisions every day at 8:17 a.m. Colombia time. There is no need to download files, retrain models or refresh the dashboard manually. If mandatory validation fails, publication stops rather than replacing valid data with questionable results.

The workflow has been successfully triggered manually; the first unattended update with a new release is still to be observed.

## Results at launch — December 2026

| Evidence | Result |
|---|---:|
| Retail data (Jan 2013–Oct 2026) | 6,640 observations |
| Checks against comparable DANE figures | 96 passed |
| Consumer confidence history (Nov 2001–Nov 2026) | 301 months |
| Forecasts | 17 real-index series × 6 months |
| Historical forecast evaluations | 816 |
| Forecast MAE improvement over seasonal baseline | 22.5% |
| Automated tests | 21 Python + 5 JavaScript passed |

The forecast selection policy reduced average absolute error from **11.91 to 9.23 index points** in retrospective testing. This is historical evidence, not a guarantee of future performance.

## Tools and sources

| Tool | Purpose |
|---|---|
| Python, pandas, openpyxl, pypdf | Data extraction, transformation and quality checks |
| statsmodels | Statistical time-series forecasting |
| JavaScript, Plotly | Interactive bilingual dashboard |
| GitHub Actions & Pages | Scheduled execution and web publishing |
| Cloudflare Workers AI (Llama 3.3) | Natural-language queries with controlled tools |

Data: [DANE — Monthly Retail Survey (EMC)](https://www.dane.gov.co/index.php/estadisticas-por-tema/comercio-interno/encuesta-mensual-de-comercio-emc) and [Fedesarrollo — Consumer Opinion Survey (EOC)](https://www.fedesarrollo.org.co/series/encuesta-opinion-del-consumidor).

## Technical details

- [Forecast methodology and validation](FORECAST_README.md)
- [Model comparison experiments](FORECAST_COMPARISON_README.md)
- [AI assistant: architecture, tools and tests](ASSISTANT_README.md)
- [Processed data and validation artifacts](data/processed)
- [Automated workflow](.github/workflows/update_market_data.yml)

<details>
<summary>Methodology, quality controls and limitations</summary>

- Retail indices use base 2019 = 100. The headline aggregate T01 excludes other vehicles. Real growth is not sales revenue in pesos, market share or brand-specific demand.
- The pipeline calculates real and nominal year-over-year growth, unadjusted month-over-month growth, year-to-date and trailing 12-month growth, and three-month average annual growth. Acceleration compares the latest three-month average with the preceding three months.
- Screening uses historical absolute acceleration thresholds (75th percentile, minimum 1 percentage point) and robust z-scores against the prior 36 months (|z| ≥ 3.5). These are review signals, not significance tests or evidence of causes. Descriptive seasonality uses median ratios to a centered 12-month moving average, normalized to mean 100. C16 implicit price growth is excluded; C01/C10 and T01/T03 are excluded from the direct official-annex comparisons due to differences in scope. C16 is checked separately.
- Forecast candidates are Seasonal Naive, seasonal drift and Holt-Winters. Selection and empirical uncertainty bands use rolling historical validation. The retrospective periods were inspected during research and historical data can be revised; this is not independent prospective validation. At launch, 12 of 17 series beat the seasonal baseline in MAE; mean MASE was 0.84.
- Fedesarrollo EOC extracts confidence, expectations and current conditions (ICC, IEC, ICE), checks continuity and bounds, the headline, and consistency with 60% IEC + 40% ICE allowing for rounding. The scanner was verified against three consecutive 2026 annexes (September–November). Five-city survey coverage dates from November 2013; it is not a national census. Opinion balances are not sales growth. They are shown as context, not used as forecasting inputs or to infer causation.
- The sources have independent publication periods. A failed EOC refresh retains the last validated observation with a status notice (or marks it unavailable); a failed mandatory DANE or forecast validation stops publication.
- The read-only assistant supports DANE retail questions only, within a fixed set of seven tools. It can select an incorrect supported query; the interpretation, source and period are displayed for verification. Reports and alert files are generated from validated calculations, not invented by the language model. Alerts are published on the site, not sent by email or push notification.
- Current operation uses the free public-repository runner and hosting tiers and Workers Free limits. Source changes, quotas and service availability can require maintenance; GitHub may disable scheduled workflows after 60 days of repository inactivity. If data dates stop advancing, inspect the Actions history.

</details>

<details>
<summary>Run locally</summary>

Python 3.14 and Node.js, from the repository root in an active virtual environment:

```bash
python -m pip install -r requirements.txt
python main.py
python -m src.consumer
python -m src.forecast
python -m unittest discover -s tests
python dashboard/build.py
node --test assistant/worker.test.mjs
python -m http.server 8000 --directory site
```

Open http://localhost:8000. Internet access is needed for live sources, Plotly and the deployed AI endpoint. See the assistant documentation for its one-time deployment. For offline DANE processing, place matching source Excel files in `data/raw` and run `python main.py --local --period YYYY-MM`. Historical data are reprocessed for revisions; identical validated forecast inputs are cached. Consumer data can be retained from the validated JSON artifact.

</details>

---

**Camila Leal Ledesma** — Production Engineer | Data Analyst
