# Test results

**Executed:** 2026-12-10 17:40 IST · Python 3.13 · Linux, 2 vCPU · `pytest -p no:cacheprovider` (JUnit: `reports/junit.xml`)

| Suite | Tests | Result |
|---|---|---|
| unit (data, forecasting, business calculations, governance, monitoring, graph, process mining) | 42 | ✅ all passed |
| simulation (business invariants, reproducibility, CRN, levers, constraint satisfaction) | 10 | ✅ all passed |
| integration (platform, agents, assistant, FastAPI endpoints & workflow) | 12 | ✅ all passed |
| end_to_end (all 16 Streamlit pages render; Scenario Lab run + save; Ask; Crisis + Command Center buttons) | 19 | ✅ all passed |
| **Total** | **83** | **83 passed, 0 failed, 0 skipped – 55.4 s** |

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

## Bugs found by the tests and fixed during the build
1. `/simulate` dashboard "saved scenarios" used `pd.read_json(str)` – pandas 3 treats strings as paths → crash (end-to-end test).
2. Model registry stored paths relative to the project → broke for registries elsewhere (unit test).
3. Registry rollback returned to the latest *validated* version even if it was never champion → now returns to the previous champion (unit test).
4. Agent tool router argument clash (`name`) → loop failed safely; fixed (integration run).

## Not executed
- Docker build / compose, GitHub Actions (no Docker daemon or GitHub in the sandbox).
- Real LLM provider calls (optional feature, no key).
- Pipeline on the real Olist CSVs (not downloadable in the sandbox).

## Other verification performed
- Live boot: `streamlit run dashboard/app.py` → `/_stcore/health` = ok, page 200; `uvicorn api.main:app` → `/health` ok, `/docs` 200.
- Visual check with headless Chromium screenshots (Command Center, Digital Twin, Sales, Scenario Lab, War Room); fixed partial-week chart artefact, graph layout/arrows, collapsed navigation and a cold-start routing conflict (`pages/` → `views/`).
- CLI vertical slice `python scripts/run_demo.py` completed end to end.
