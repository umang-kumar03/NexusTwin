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
