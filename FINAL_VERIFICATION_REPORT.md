# NexusTwin independent verification

## Source and release history

The NexusTwin integration descends from the verified `6b1cf7c` release commit and includes the previous NexusTwin GitHub commit as a merge ancestor. The existing `v0.1.0` tag identifies the original baseline. The owner approved publishing reviewed source and history to the public [NexusTwin repository](https://github.com/umang-kumar03/NexusTwin).

## Data and models

| Check | Method | Result |
|---|---|---|
| Olist data integrity | Compared all nine Git blob hashes against two independently hosted copies and verified download contents | Exact matches. 99,441 orders, 112,650 raw items, 112,072 cleaned facts, nine source tables. |
| Olist quality | Checked columns, primary keys, foreign keys, null rates and timestamps | Required checks passed. 23 carrier timestamp anomalies generated a quality warning. |
| Olist demand | Two chronological 28-day forecast windows, 448 category-day evaluations | LightGBM WAPE 38.13%, moving average 40.16%, seasonal naive 43.53%. Nominal 80% interval coverage was 48.88%. |
| Olist delivery | Chronological LightGBM evaluation | AUC 0.646, Brier 0.0571 vs 0.0514 baseline. Candidate was not promoted. |
| U.S. retail | Pinned Prophet example CSV, SHA-256 verification, final 24 monthly one-step tests | 293 observations. Gradient boosting WAPE 2.57%, annual seasonal naive 3.06%, previous month 6.58%. |
| Crisis model | LightGBM evaluation on simulated histories | AUC 0.979. This is a simulation result and does not validate real crisis prediction. |
| M5 and DataCo | Contacted official source routes | Egress proxy returned HTTP 403 for Kaggle, the organizer's Google Drive link, and Mendeley. Neither dataset was trained or integrated. |

See [experiment output](reports/real_data/experiments.json), [source and terms](docs/datasets.md), and the [reproduction notebook](notebooks/experiments/real_data_evaluation.ipynb). Aggregate evidence is stored in Git. The serialized retail model reproduced every held-out prediction after reloading. Olist files and locally trained model binaries stay outside the public repository.

## Application verification

- CPython 3.13.5, **87 automated tests passed**, with zero failures and skips. Covered unit, simulation, integration, browser-independent Streamlit workflows, CSV validation, forecasting leakage protection and mocked provider request handling. Ruff lint and formatting passed. Existing warnings cover the Starlette HTTPX adapter and undefined metrics in a no-shipment simulation.
- Headless Chromium visited all 16 pages under both synthetic and Olist selections, captured screenshots, checked About, uploaded an invalid and valid CSV, executed the monthly forecast, switched to Olist and checked the light mobile view. The suite additionally exercises scenario runs and saving, refusal of prompt injection, crisis prediction, and the command center. This does not cover every possible widget combination.
- PostgreSQL 16.16 ingested 14 tables. Direct PostgreSQL SQL confirmed 99,441 orders and 112,072 cleaned order items. FastAPI `/health` and `/kpis` returned HTTP 200 with Olist provenance while configured for PostgreSQL. The application continues to restrict interactive arbitrary SQL to SQLite.
- Provider transport and safe offline fallback were exercised with mocked OpenAI responses. The workspace had no live provider key and the proxy rejected both provider endpoints. Live OpenAI and Anthropic inference were not verified.
- Demo roles remain local demonstration controls. Uploads accept only bounded monthly aggregates and do not replace the shared enterprise or governance stores. Model binaries are loaded only from local trusted training artifacts.

## Hosted CI and deployment

The integration-branch [GitHub Actions run](https://github.com/umang-kumar03/NexusTwin/actions/runs/48571444608) passed the test, dependency-audit, and Docker smoke jobs. See [main-branch CI](https://github.com/umang-kumar03/NexusTwin/actions?query=branch%3Amain) for the published revision and JUnit artifacts.

The app ran in the cloud workspace. Streamlit Community Cloud was unavailable from this environment because the egress proxy returned HTTP 403 for `share.streamlit.io`. There is no verified hosted application URL. [Deployment instructions](DEPLOYMENT.md) describe local, Docker, and private hosted operation.

## v0.2.0 release follow-up

The release integrates science-followup commit `d2e473b` by fast-forward and preserves the published history. The [v0.2.0 benchmark](docs/release_0_2_benchmarks.md) reports delivery-duration and punctuality metrics, regional results, forecast coverage and width, and the procurement event-log evaluation. The About page draws its benchmark numbers from these generated artifacts.

The dashboard supports OIDC with server-assigned roles and identity-specific analytical and governance workspaces. The protected API accepts a server-configured bearer service identity and ignores spoofed demo role headers. Protected API liveness reveals no data. The default developer configuration is restricted to loopback in Compose. See [protected deployment](DEPLOYMENT.md) for the TLS, provider, and host prerequisites.

The published [main CI history](https://github.com/umang-kumar03/NexusTwin/actions?query=branch%3Amain) contains test, dependency audit, and Docker smoke evidence. Release-specific links are provided with the GitHub release. No external deployment or paid resources were provisioned.

## Protected-host and calibration follow-up

The Docker host overlay confines FastAPI to its Compose network, fixes the service role at viewer, and preserves artifacts on an external volume. The dashboard is loopback-bound behind the supplied HTTPS proxy template. The automated host check verifies API isolation and authorization, app health, and volume persistence through API container replacement. The external URL and real identity-provider callback remain pending authorization for a reachable host and OIDC client. No external service was provisioned.

The [fresh Olist benchmark](docs/fresh_calibration.md) shows results for the regional cohort calibration and integer-aligned forecast bounds. The older v0.2.0 evaluation is preserved at its original report path and tag. Chromium exercised all 16 pages in each dataset mode and OIDC authorization-code login against a local test provider.

## Public portfolio

The separate [Community Cloud configuration](DEPLOYMENT.md#public-portfolio-on-streamlit-community-cloud) runs `dashboard/portfolio_app.py` as a login-free Streamlit application. It reuses 13 existing views while avoiding enterprise paths, persistent session data, administrative operations and agent routes. The protected enterprise entrypoint keeps its full route set and identity requirements. The portfolio was verified locally in Chromium and automated tests.

### Community Cloud verification · 2026-12-11

The project owner reported the [public Streamlit deployment](https://nexustwin-qbsudb3xgcnoqrp4wahvm5.streamlit.app). During independent QA, the managed cloud egress proxy returned HTTP 403 to the HTTPS CONNECT request before the request reached Streamlit. The deployment URL is outside the environment's configured network allowlist. No Streamlit application response was observed, so the result does not establish the site's availability or indicate an application error.

Hosted page rendering, KPI and chart completeness, widget interactions, uploads, simulations, desktop and mobile layout, and session isolation remain unverified. The prior local Chromium run covered all 13 pages, mobile access, CSV validation, forecasts, scenario comparison, TreeSHAP, and separate browser sessions. The [portfolio implementation CI](https://github.com/umang-kumar03/NexusTwin/actions/runs/48727260533) passed tests, dependency audit, and Docker checks at `bd3cb69`.
