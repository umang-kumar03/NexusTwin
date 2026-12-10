# OmniTwin 0.1.1

- Verified the synthetic-data pipeline, model training, deterministic agent workflow, FastAPI and the Streamlit dashboard using Python 3.12.
- Fixed date-filtered financial KPIs, nullable API metrics and scenario seeds. Bounded the simulation cache and kept scenario seeds local to each request or session.
- Made governance changes and their audit entries atomic. Added database-enforced read-only controls and query limits.
- Added CI for formatting, linting, tests, dependency auditing and Compose smoke tests. The Compose demo binds to loopback and prepares its database and models before starting.
- Retained the MIT code license and kept PM4Py optional under AGPL-3.0. Generated datasets, model artifacts and raw Olist files stay outside Git.

See TEST_RESULTS.md for execution details and KNOWN_ISSUES.md for remaining limitations. A local Git tag marks this release. GitHub can host a matching private release once the repository is available.
