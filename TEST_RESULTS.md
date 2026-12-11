# Test results

Independent validation on 2026-12-10 used CPython 3.13.5 on Linux and the bundled synthetic Olist-schema workflow. The data initializer wrote 30,000 orders and 14 tables to SQLite, and the training command produced three model champions.

```bash
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 pytest -o addopts='' -q --junitxml=reports/junit.xml
```

| Suite | Passed |
|---|---:|
| Unit | 42 |
| Simulation | 10 |
| Integration | 14 |
| Streamlit end to end | 19 |
| Total | 85 |

The run took 181.56 seconds with zero failures and zero skips. Starlette warned about its legacy HTTPX test adapter, and NumPy warned about missing delivery metrics in a scenario with no shipments.

The live service smoke check exercised dashboard health, API health and audit-chain validation, KPIs, and an SQLite aggregate query. An empty KPI date window returned HTTP 200 with unavailable metrics serialized as null. Headless Chromium navigated all 16 pages and checked a Sales category selection, chart rendering, dark and light backgrounds, and the landing page at 390 px. The CLI demo completed forecasting, paired scenario comparison, optimization, offline Q&A and an agent proposal awaiting human approval.

Ruff formatting and lint checks passed. Installed dependency compatibility passed. The PyPI advisory scan reported zero known vulnerabilities across 63 installed third-party packages.

The Docker image built with TLS verification using the cloud CA as a BuildKit secret. An isolated Compose project initialized SQLite and trained models, then passed the same live service smoke check against both containers.

Hosted GitHub Actions, PostgreSQL, Streamlit Community Cloud, real Olist data and live LLM provider calls remain unverified.

## Spec invariants → tests
| Required invariant | Test |
|---|---|
| Inventory never negative (no backorder modelled as negative stock) | `test_inventory_never_negative_and_conservation` (normal + stress) |
| Orders not fulfilled beyond capacity | `test_orders_never_exceed_capacity`, `test_warehouse_shutdown_stops_picking` |
| Financial calculations consistent | `test_financials_are_consistent`, `test_pnl_is_internally_consistent`, `test_revenue_at_risk` |
| Unauthorized actions blocked | `test_rbac_agents_cannot_approve`, `test_tool_permissions_are_enforced`, `test_decision_state_machine`, `test_rbac_and_validation` (API 403/400/422) |
| Identical seeds reproduce | `test_identical_seeds_reproduce`, `test_sample_is_deterministic`, CRN self-difference = 0 |
| Optimised strategies satisfy constraints | `test_optimized_strategies_satisfy_declared_constraints`, `test_lp_satisfies_constraints` |
| Security | SQL guard (10 cases), audit tamper detection, prompt-injection screen, execution budget |
| Failure recovery | `test_agent_loop_respects_budget` (safe stop), registry rollback, LP infeasibility reported, API 409 on illegal transitions |
| No data leakage | `test_features_do_not_leak_future`, `test_backtest_is_chronological_and_complete` |

## Scientific follow-up on published main

- Full local suite: 90 passed in 134.57 seconds on Python 3.13. The focused governance and monitoring suite passed again after the constant-reference PSI adjustment. No failures or skips.
- Olist holdout: `python scripts/check_calibration.py` measured delivery and forecast interval calibration. `python scripts/benchmark_eurostat.py` reproduced the commit-pinned 24-month Eurostat evaluation. [Methods and exact evidence](docs/scientific_followup.md).
- LangGraph and sequential execution were checked against the same budget stop and tool traces. A request-local scenario seed regression verifies both runs share the seed and leave the platform seed intact. The TreeSHAP regression verifies additivity and checks that future values cannot change fitted intervals.
- Ruff format, lint and installed compatibility checks passed. PyPI dependency audit reported zero known advisories for 86 installed third-party packages.
- Hosted [baseline CI](https://github.com/umang-kumar03/NexusTwin/actions/runs/48572138707) passed tests, dependency audit and Docker smoke. Follow-up verification was performed locally.
- Headless Chromium verified the Sales chart, ran a paired Scenario Lab comparison, completed the War Room with the LangGraph backend and opened the TreeSHAP explanation in MLOps.

## v0.2.0 release verification

- The full local suite passed 92 tests with zero failures or skips. It includes protected API header-spoofing, OIDC identity allowlist, LangGraph fallback, interval leakage, TreeSHAP, and scenario-seed tests. The hosted test job provides a JUnit artifact.
- Headless Chromium opened all 16 dashboard pages in both synthetic and Olist modes and produced 32 screenshots.
- Reproduction entry points and exact generated outputs are documented in [the release benchmark](docs/release_0_2_benchmarks.md). Hosted CI is recorded in the [main branch runs](https://github.com/umang-kumar03/NexusTwin/actions?query=branch%3Amain).
- A local OIDC provider verified authorization-code login in Chromium, viewer route restriction, admin access, logout and isolation between two browser contexts. External identity-provider registration remains pending.

## Protected-host follow-up

- Chromium reopened all 16 pages in each dataset mode and captured 32 screenshots. A separate Chromium flow used a local OIDC provider to check login, viewer restrictions, admin audit access, session separation, and logout.
- The hosted Docker job exercises the protected host overlay and verifies that API port publication is absent, guarded API calls behave correctly, and storage survives API container recreation.
- See [chronological calibration evidence](docs/fresh_calibration.md) for the two periods outside the v0.2.0 benchmark.

## Public portfolio entrypoint

- The full local suite passed 96 tests. Four portfolio security regressions verify that synthetic loading skips enterprise paths, public analytical sessions have no governance store or SQL capability, the route allowlist excludes War Room, Ask and Audit, and saved scenario comparisons stay in the current session.
- Chromium rendered all 13 portfolio views. A separate desktop and mobile browser context verified that upload data and saved comparisons do not cross sessions. Chromium also ran a paired scenario, verified upload validation and opened TreeSHAP without model-management controls.
- This was a local browser and test-suite verification. Community Cloud was not authenticated or deployed.
- Additional Chromium checks exercised marketing simulation, finance scenario comparison, crisis prediction and read-only optimization. Direct URLs for nonpublic pages exposed only the portfolio shell, and the API URL returned Streamlit HTML. The configured enterprise entrypoint still required sign-in.
