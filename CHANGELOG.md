# Changelog

## 0.2.0

- Integrated the science-followup history, LangGraph, TreeSHAP and monitoring.
- Added regional delivery calibration, forecast interval score selection, and a reproducible BPI 2019 procurement sample benchmark.
- Added opt-in protected OIDC dashboard and bearer API deployment with separate workspaces.

## NexusTwin integration

- Renamed the website, configuration and documentation. The existing Python import namespace remains compatible with previously serialized model artifacts.
- Evaluated Olist and U.S. retail sales, added an About and research workspace, and verified PostgreSQL and dataset switching.
- Added aggregate monthly uploads, paired scenario CSV exports, and guardrails on optional assistant narration.

## 0.1.0 — initial local release

- Imported the digital twin, forecasting and scenario engines, offline agents, FastAPI service and 16-page Streamlit dashboard with synthetic sample data.
- Corrected KPI date scoping and API serialization of unavailable metrics. Added regression coverage for empty date windows and read-only SQL aggregates.
- Bounded SQLite query execution and result sizes. Enforced permission and state checks before sandbox execution and prevented concurrent transitions from overwriting a newer status.
- Added dark and light dashboards, private local Compose defaults, dependency auditing, CI smoke checks and GitHub contribution templates.
- Retained the MIT license and third-party data and dependency terms. Hosted CI and publication await access to a private GitHub repository.

See [TEST_RESULTS.md](TEST_RESULTS.md) and [KNOWN_ISSUES.md](KNOWN_ISSUES.md) for verified behavior and deployment limits.
