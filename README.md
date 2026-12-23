# Market Intelligence AI | Colombia

**From monthly market releases to actionable commercial intelligence — automatically.**

A bilingual portfolio project by **Camila Leal Ledesma** (Production Engineer & Data Analyst). It helps commercial intelligence, category management and planning teams monitor Colombian retail, spot emerging changes, understand consumer sentiment and prepare for the next six published months without manually assembling reports.

[**Open live dashboard**](https://camilalealle.github.io/market-intelligence-ai/) · [Executive briefing (ES)](https://camilalealle.github.io/market-intelligence-ai/report.html) · [Executive briefing (EN)](https://camilalealle.github.io/market-intelligence-ai/report-en.html) · [Automation runs](https://github.com/camilalealle/market-intelligence-ai/actions/workflows/update_market_data.yml)

## What you can do in the demo

- **Monitor the market:** real and nominal retail growth, 16 category rankings, year-to-date and rolling growth, seasonality and commercial screening signals.
- **Understand consumer sentiment:** confidence, expectations and current economic conditions, with publication periods shown independently.
- **Plan scenarios:** six-month real-index forecasts with uncertainty bands and historical performance against a seasonal baseline.
- **Ask in natural language:** e.g. “What categories are losing momentum?”, “Compare food and beverages with personal care”, or “Forecast food and non-alcoholic beverages”. The read-only AI assistant operates on DANE retail data; calculations are deterministic, not invented by the language model.
- **Read or print the executive briefing:** an automatically generated bilingual report turns the findings into a short list of follow-up priorities. The machine-readable alert file is included; no email or push notifications are configured.

## Evidence at the initial release (December 2026)

| Measure | Observed result |
|---|---:|
| DANE history, Jan 2013–Oct 2026 | 6,640 observations (20 series × 2 index types × 166 months) |
| Comparable rate checks against the DANE annex | 96 passed |
| Fedesarrollo EOC history, Nov 2001–Nov 2026 | 301 monthly observations × 3 indicators |
| Forecast coverage | 17 real series × 6 months |
| Retrospective backtest | 816 predictions |
| Forecast MAE, versus Seasonal Naive | 9.23 vs. 11.91 index points (22.5% lower) |
| Historical performance by series | 12/17 beat the baseline; mean MASE 0.84 |

*These are dated initial-release measurements, not live KPIs or guaranteed future accuracy. The retrospective periods were examined during development and DANE historical data may be revised. See the forecast methodology below.*

## Architecture

```text
DANE EMC Excel annexes ──→ validation, retail KPIs and forecast ──┐
Fedesarrollo EOC PDF ─────→ validation, consumer context ─────────┤
                                                                 ↓
      GitHub Actions (daily) → validated artifacts → GitHub Pages
                                                ├─ dashboard (ES/EN)
                                                ├─ executive briefing
                                                └─ read-only DANE data contract
                                                               ↑
                                        Cloudflare Worker + Llama 3.3
```

Python (pandas, openpyxl, statsmodels, pypdf), JavaScript, Plotly, GitHub Actions/Pages and Cloudflare Workers AI. No database server, paid BI subscription or continuously running personal computer is required for the current scale.

## Sources and analytical boundaries

- [DANE — Encuesta Mensual de Comercio](https://www.dane.gov.co/index.php/estadisticas-por-tema/comercio-interno/encuesta-mensual-de-comercio-emc): indices base 2019=100; official national historical Excel series and retail annex. T01 excludes other vehicles. Real YoY is not nominal peso sales, market share or a measure of brand-specific demand.
- [Fedesarrollo — Encuesta de Opinión del Consumidor](https://www.fedesarrollo.org.co/series/encuesta-opinion-del-consumidor): public historical annex and publication headline. Extracts the three numerical balances (ICC, IEC, ICE); checks continuous months beginning Nov 2001, valid bounds, consistency with the weighted components (60% IEC / 40% ICE, allowing rounding) and the published headline. The scanner was verified against the September, October and November 2026 annexes. The survey added Bucaramanga in November 2013; five-city coverage must not be confused with a census of Colombian consumers. Opinion balances and sales growth are different measures. The dashboard aligns reference months where available and never infers causation or treats confidence as a forecasting covariate.
- The new EOC source is complementary: if extraction or checks fail, its latest validated observation is explicitly marked retained (or unavailable if there is no history); DANE publication may continue. A failed mandatory DANE or forecast validation stops publication.

## Reproduce locally

Python 3.14, virtual environment, Node.js for assistant tests. From the repo root:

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

Open http://localhost:8000. Plotly requires a network connection; the optional assistant requires a deployed Worker and the project endpoint in `dashboard/assistant_config.json`. For offline DANE processing, use the original matching historical/monthly Excel annexes under `data/raw` and run `python main.py --local --period YYYY-MM`. The full history is reprocessed to capture revisions; unchanged validated forecast inputs are cached. The EOC source may be retained offline from its independently validated JSON artifact.

## Technical documentation

- [Forecast methodology](FORECAST_README.md): candidate selection (Seasonal Naive, seasonal drift, Holt-Winters), leakage-aware rolling backtest, empirical bands, MAE/RMSE/MASE/coverage and cache integrity.
- [Model comparison experiments](FORECAST_COMPARISON_README.md).
- [AI assistant](ASSISTANT_README.md): scope, seven allowed tools, read-only validation, live deployment, tests and rate/availability limits.
- [Processed data](data/processed): market indices, KPIs, signals, seasonality, source validation, forecast artifacts and independent consumer-confidence artifact. The EOC original PDF is linked, not redistributed.

### KPI and signal definitions

Real and nominal YoY, unadjusted MoM, YTD, trailing 12-month growth, rolling three-month mean YoY and its difference versus the preceding three months. Screening thresholds use historical 75th percentile absolute acceleration (minimum one percentage point) and robust z-score against prior 36 months (absolute z ≥ 3.5). These are screening rules, not statistical significance tests. Seasonality is descriptive (median ratio to centered 12-month moving average, mean 100); not a forecasting input. C16 implicit price growth is excluded conservatively; C01/C10 and T01/T03 are excluded from the direct official-annex rate checks because scopes differ. C16 rates are cross-checked separately.

## Operation and reliability

The pipeline is scheduled at 13:17 UTC (08:17 Colombia) each day to detect new monthly releases and revisions, not to imply that the sources release daily. GitHub Actions validates, refreshes artifacts and deploys the static site; it also posts the briefing to the job summary. Manual workflow runs have succeeded, and the scheduled trigger is configured; the first unattended new-release update remains to be observed. Review the Actions link if publication dates stop advancing. GitHub may disable scheduled workflows after 60 days without repository activity; third-party website changes, quota exhaustion and provider/model availability may require maintenance. The design uses standard free public-repo runners and the Workers Free tier, not a guarantee of free/uninterrupted service forever. The AI can select an incorrect supported query; verify its displayed interpretation and evidence. No private data or business decisions should be delegated to it.

**Business scope:** market-level external intelligence and decision support, not sales forecasting for Postobón or any particular company. No unsupported causality, individual consumer profiles, paid data integrations or measured labor savings are claimed.
