# Independent verification

Executed 2026-12-10 in Codex Cloud on Linux with Python 3.12.14, a two-CPU quota, and synthetic Olist-schema inputs. The uploaded baseline passed 83 tests. The integrated suite includes four additional regressions.

| Suite | Passed |
|---|---:|
| Unit | 43 |
| Integration | 15 |
| Simulation | 10 |
| Streamlit end to end | 19 |
| **Total** | **87** |

`pytest --junitxml=reports/junit.xml` completed in 131.24 s alongside browser and container work. The suites cover chronology and leakage, paired simulations, inventory and capacity invariants, optimization feasibility, monitoring, agent budgets and tool permissions, and human approval followed by sandbox execution. Regressions cover date-filtered financial metrics, undefined delivery metrics in JSON, SQL row limits, and concurrent state transitions with audit continuity.

## Additional checks

- The editable installation, `pip check`, `ruff format --check`, and `ruff check` passed.
- SQLite initialization created 14 tables. Data validation passed with 30,000 generated orders, and all three model families trained and promoted initial versions. `scripts/run_demo.py` completed from forecasting through optimization and the deterministic agent recommendation.
- Chromium loaded all 16 routes, ran Scenario Lab, and received an offline assistant answer. The Command Center rendered at 390 px without document overflow. Streamlit's AppTest suite also exercises scenario saving, injection screening, and crisis and command-center actions.
- `pip-audit` found no reported vulnerabilities in the 60 resolved application and PostgreSQL-driver packages. The source scan found no matching private-key blocks or credential token formats in the release files. The direct runtime dependency declarations were reviewed for license compatibility with the existing MIT license. Optional AGPL-licensed PM4Py stays outside the default runtime and image.

The suite emitted one Starlette TestClient deprecation warning and four NumPy warnings for all-missing shipment days during stress simulations. Undefined aggregate delivery metrics are returned as JSON null.

## Verification gaps

GitHub Actions and a hosted Streamlit Community Cloud deployment require an authorized repository. Real Olist input, a live LLM provider, and production identity integration were outside this synthetic offline run.
