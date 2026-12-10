# Independent verification

Executed 2026-12-10 in Codex Cloud on Linux with Python 3.12.14, a two-CPU quota, and synthetic Olist-schema inputs. The uploaded baseline passed 83 tests. The integrated suite includes four additional regressions.

| Suite | Passed |
|---|---:|
| Unit | 43 |
| Integration | 15 |
| Simulation | 10 |
| Streamlit end to end | 19 |
| **Total** | **87** |

`pytest --junitxml=reports/junit.xml` completed in 49.02 s on the release tree. The suites cover chronology and leakage, paired simulations, inventory and capacity invariants, optimization feasibility, monitoring, agent budgets and tool permissions, and human approval followed by sandbox execution. Regressions cover date-filtered financial metrics, undefined delivery metrics in JSON, SQL row limits, and concurrent state transitions with audit continuity.

## Additional checks

- The editable installation, `pip check`, `ruff format --check`, and `ruff check` passed.
- SQLite initialization created 14 tables. Data validation passed with 30,000 generated orders, and all three model families trained and promoted initial versions. `scripts/run_demo.py` completed from forecasting through optimization and the deterministic agent recommendation.
- Chromium loaded all 16 routes, ran Scenario Lab, and received an offline assistant answer. The Command Center rendered at 390 px without document overflow. Streamlit's AppTest suite also exercises scenario saving, injection screening, and crisis and command-center actions.
- `pip-audit` found no reported vulnerabilities in the 60 resolved application and PostgreSQL-driver packages. The source scan found no matching private-key blocks or credential token formats in the release files. The direct runtime dependency declarations were reviewed for license compatibility with the existing MIT license. Optional AGPL-licensed PM4Py stays outside the default runtime and image.

The suite emitted one Starlette TestClient deprecation warning and four NumPy warnings for all-missing shipment days during stress simulations. Undefined aggregate delivery metrics are returned as JSON null.

## Verification gaps

A hosted Streamlit Community Cloud deployment remains unverified. Real Olist input, a live LLM provider, and production identity integration were outside this synthetic offline run.

## Batch benchmark and live backend

- The full synthetic benchmark regenerated the benchmark report and CSVs in 388 s. Forecast WAPE was 0.3375 against 0.3497 for the better baseline. In the held-out peak-season simulation, OmniTwin was the only evaluated policy that met the configured operational constraints. No tested policy met the constraints in the supplier-outage context.
- Independent HTTP requests to the running FastAPI service returned successful responses for health, KPIs, alerts, forecast, simulation, comparison, risks, optimization, graph propagation, offline assistant, read-only SQL, agent execution, decisions, audit, model registry, and OpenAPI. Automated integration tests also exercised decision approval and sandbox execution.

## Themes and container checks

- Chromium confirmed the configured light and dark palettes under the respective browser preferences and switched between light and dark using the toolbar controls.
- Docker Compose validated the default configuration and the Docker image built successfully. The Cloud Docker daemon uses the VFS storage driver and exhausted available disk while creating the application containers. The [GitHub Docker job](https://github.com/umang-kumar03/NexusTwin/actions/runs/48547331633) verified default Compose startup, Streamlit health, FastAPI health, and the KPI endpoint. The optional PostgreSQL profile remains unverified.

The initial GitHub dependency audit flagged vulnerabilities in the runner's bundled pip 25.0.1. The audit environment and Docker image now install pip 26.3.1.
