# Market Intelligence Assistant

## Architecture

The existing Python build produces `site/assistant_data.json` from validated project artifacts: 17 series, latest 24 published months, 6 forecast months per series, seasonal indices and historical forecast metrics. It is a compact public, read-only data contract (not an independent database). The forecast and official-data validations in the existing pipeline still gate publication. GitHub Actions rebuilds it on publication.

The dashboard sends a question, language and its data period to a single Cloudflare Worker. The Worker retrieves the fixed GitHub Pages data URL, verifies matching periods, and calls Workers AI (Llama 3.3 70B Instruct) once for a strict JSON tool plan. Only the approved tool and parameters are executed by JavaScript; the tool is mandatory and irrelevant fields are omitted or normalized to safe defaults. For out-of-scope requests the server returns no data. Numerical results and wording are formatted deterministically. Source, interpreted query and data period are shown. Inference does not receive the numerical dataset. This is a constrained tool-using assistant, not open-ended conversational AI, a general RAG system or an autonomous decision-maker. It handles one supported operation per question. It has no conversation memory or write access.

## Tools

| Tool | Scope |
|---|---|
| overview | Latest national retail aggregate, real and nominal growth |
| ranking | 16 categories, ranked by latest real YoY growth |
| series | Single series, latest or a month within the most recent 24 published months |
| compare | Two series, same most recent or specified historical month |
| forecast | One series, six months from latest available data, 95% empirical bands and historical MAE |
| signals | Slowdown, contraction, anomaly or all; latest period |
| seasonality | One series, descriptive index, monthly mean 100 |

The DANE food and non-alcoholic beverages category is combined; the assistant cannot distinguish beverage-only or brand sales. The assistant is scoped to DANE retail data; the complementary Fedesarrollo confidence series appears in the dashboard and executive report but is not queried by the assistant. No geographic, company, market share or individual consumer-specific data are available. Forecast bands are not guarantees. The model can choose the wrong valid tool or series, so the selected query, source and scope remain visible; use the dashboard for verification. Factual numerical answers are not authored by the model.

## Local checks

From the repository root (Python virtualenv active; Node 22+ recommended for tooling):

    python dashboard/build.py
    node --test assistant/worker.test.mjs
    python -m unittest discover -s tests

The Node tests use the actual built data and a mocked inference service. They verify the contract, tool calculations, parameter validation, rate limiting, CORS, stale periods and graceful failure. They do not validate the live model's language comprehension. Before public release, test with real inference and business questions in Spanish and English.

## Deploy once

Stay on the Cloudflare Workers Free plan. Do not upgrade or add payment information for this project. The existing GitHub Pages dashboard stays on GitHub Pages. The model and provider may change availability and quotas. If inference is unavailable, the dashboard remains functional.

From the repo root, authenticate and deploy using the CLI (the browser opens for Cloudflare authorization):

    npx wrangler@4 deploy --config assistant/wrangler.jsonc

Check that the generated Worker URL ends in `.workers.dev`. Open `https://YOUR-WORKER.workers.dev/health` and verify that the AI and rate-limit bindings are true. The health endpoint does not call AI.

Add the actual URL to `dashboard/assistant_config.json`:

    {"endpoint":"https://YOUR-WORKER.workers.dev"}

Do not add an API key or secret to the repository or browser. Deploying the Worker uses the Cloudflare account's AI binding; the browser calls only the published Worker URL. Update the frontend config, build, commit and run the existing GitHub Actions workflow to publish both frontend and data. Until that publication, the assistant may return a data-unavailable error. The Worker reads `https://camilalealle.github.io/market-intelligence-ai/assistant_data.json`; if the Pages address is customized, update SITE and allowed origins in the Worker before deployment. The origin restriction is not authentication.

The project uses small questions (280 characters maximum), restricted CORS, approximate per-IP and location-wide rate limiting (5 and 25 requests per minute respectively), bounded JSON output, fixed data path, and a data-period check. Public endpoints can still be abused and limits are location-based, not a strict global daily budget. On the Free plan, exhausted AI quota means the assistant stops serving questions until quota resets, rather than falling back to paid usage. Other Workers AI use on the same account consumes the same free allocation. Do not submit personal or private data; questions are transmitted to Cloudflare. Request logging is not enabled in the Worker config.

## Prospective validation

Test at minimum: overall overview, ranking, food and beverage forecast, category comparison, slowdown, an unsupported brand-specific question, one historical month, English question, invalid prompt instructions, and rate/availability behavior. Confirm correct interpreted series, monthly period and numbers against dashboard/CSV. Live AI selection accuracy and operational integration are not established by local test mocks.

### Live validation (December 23, 2026)
The first model was unavailable in the Cloudflare catalog; it was replaced by Llama 3.3 70B Instruct. Live tests on the public dashboard verified forecast, ranking and comparison. An out-of-scope company-sales question and an English slowdown query initially failed closed with a generic interpretation message. The router contract was then simplified, without removing the allow-list or numerical validation. Real inference should be rechecked following deployment.
