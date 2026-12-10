# Changelog

## 0.1.0 — initial local release

- Imported the digital twin, forecasting and scenario engines, offline agents, FastAPI service and 16-page Streamlit dashboard with synthetic sample data.
- Corrected KPI date scoping and API serialization of unavailable metrics. Added regression coverage for empty date windows and read-only SQL aggregates.
- Bounded SQLite query execution and result sizes. Enforced permission and state checks before sandbox execution and prevented concurrent transitions from overwriting a newer status.
- Added dark and light dashboards, private local Compose defaults, dependency auditing, CI smoke checks and GitHub contribution templates.
- Retained the MIT license and third-party data and dependency terms. Hosted CI and publication await access to a private GitHub repository.

See [TEST_RESULTS.md](TEST_RESULTS.md) and [KNOWN_ISSUES.md](KNOWN_ISSUES.md) for verified behavior and deployment limits.
