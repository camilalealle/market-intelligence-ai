# Market Intelligence AI — fase 1
Extraer este ZIP dentro de la carpeta existente. No reemplaza data/raw ni .venv.
Ejecutar desde la raíz: python main.py
Prueba sin red con el histórico de octubre: python main.py --local --period 2026-10
Salida: data/processed/market_indices.csv. Incluye etiquetas originales y claves estables.
El CSV se sustituye de forma atómica tras validar las dos hojas históricas. La descarga en línea también obtiene el anexo minorista, pero aún no lo integra. Cada ejecución descarga y reprocesa; la detección de cambios y GitHub Actions quedan para la fase siguiente. Los cambios de etiquetas detienen el proceso para revisión. No incluye dashboard ni IA.

## Analytics (phase 2)
Run `python main.py` to refresh all outputs; offline: `python main.py --local --period 2026-10` with both matching DANE annexes in data/raw (only one of each). Run `python -m unittest discover -s tests` for synthetic tests.

- `market_kpis.csv`: YoY, unadjusted MoM, YTD and trailing 12-month growth, 3-month mean YoY, acceleration versus preceding 3 months, 36-month sample volatility, robust z-score against preceding 36 months.
- `category_signals.csv`: real category rankings, momentum signals (historical 75th percentile of absolute acceleration, minimum 1 pp), anomaly flag at |robust z| >= 3.5; missing history remains missing. Implicit price growth excludes C16 conservatively pending scope confirmation. Signals are screening heuristics, not statistical significance or investment recommendations.
- `seasonality.csv`: median ratio to centered 12-month moving average, normalized to mean 100; descriptive full-history estimate, not suitable as-is for backtesting.
- `market_snapshot.json`: latest T01 and category metrics; T01 excludes other vehicles.
- `validation_report.json`: 96 comparisons against DANE minorista sheet 1.1, tolerance 0.05 pp. C01/C10 are combined categories, T01/T03 have different scope from headline totals; excluded from this cross-check. C16 rates checked separately against official values.

No extra dependencies. Initial verification used pandas 2.2.3 in the build environment; repository retains its existing pinned versions. Monthly indices are not monetary sales or market shares. MoM is not seasonally adjusted. Publication occurs only after validation; scheduled run and future releases still require operational verification.

## Dashboard

Build from validated processed data: `python dashboard/build.py`. Preview with `python -m http.server 8000 --directory site`, then open `http://localhost:8000`. Plotly.js loads from a pinned CDN and requires internet. GitHub Actions builds and deploys the site after successful validation; configure Pages source as GitHub Actions. The dashboard is descriptive; forecasting and AI are not yet implemented.
