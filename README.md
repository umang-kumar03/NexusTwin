# OmniTwin

**Enterprise digital twin · predictive intelligence · decision optimisation · governed AI agents**

OmniTwin simulates an e-commerce enterprise (sales, inventory, suppliers, warehouse, delivery, customers, marketing, finance), predicts problems before they happen, tests decisions in a sandbox, recommends constrained optimal strategies and lets specialised AI agents debate them, while a human approves.

> **Data honesty.** The repository runs out of the box on a **synthetic dataset that follows the Olist schema**. It is not real data. Drop the real Kaggle Olist CSVs into `data/raw/olist/` and every engine switches to real data automatically. Costs, inventory, suppliers and capacities are always **synthetic assumptions** (Olist does not publish them), and every scenario result is **simulated**. Each number in the UI carries its provenance.

## Quick start (laptop, no GPU, no API key)
```bash
python3.13 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt && pip install -e .
python scripts/initialize_database.py      # data -> validation -> SQLite
python scripts/train_models.py             # forecaster, delay model, crisis early-warning (~40 s)
streamlit run dashboard/app.py --server.address 127.0.0.1  # dashboard on port 8501
uvicorn api.main:app --port 8009          # API docs at /docs (use a separate terminal)
pytest                                     # unit, simulation, integration and Streamlit tests
python scripts/run_benchmarks.py           # regenerates reports/benchmark_report.md (~5 min)
```
Or `make install db train app`, or `docker compose up --build`.

## What's inside
| Engine | Implementation |
|---|---|
| Data intelligence | Olist schema, loader, 15 validation checks, lineage, SQLite/Postgres |
| Sales / Finance / Customers / Inventory / Logistics / Marketing | KPIs, Isolation-Forest anomalies, P&L + revenue-at-risk, RFM segments, safety stock/EOQ/LP allocation, LightGBM delay models, elasticity + budget allocation |
| Forecasting | LightGBM global direct multi-horizon + quantile intervals; chronological backtest vs 2 baselines |
| Process mining | event log, DFG, bottlenecks, variants, conformance (PM4Py optional) |
| Dependency graph | NetworkX, data-estimated weights, cascading propagation, criticality |
| **Digital twin** | SimPy DES with supplier outages, capacities, backorders, satisfaction feedback loop |
| Scenarios | Monte Carlo with common random numbers, paired CIs, best/expected/worst |
| Crisis prediction | forward risk probabilities + calibrated learned early-warning model |
| Optimisation | OR-Tools LP; CVaR-penalised simulation optimisation with constraints + Pareto front |
| Agents | 11 agents, tool allow-lists, structured messages, budgets, human approval, sandbox |
| Governance | RBAC, read-only SQL guard, hash-chained audit, decision state machine, injection screen |
| MLOps | registry with validated promotion & rollback, PSI/KS drift, pipeline health |
| UI / API | 16-page Streamlit app, 16-endpoint FastAPI |

## Measured results (synthetic sample; see `reports/benchmark_report.md`)
- Forecast WAPE **0.338** (LightGBM) vs 0.350 moving average vs 0.455 seasonal naive; 80% interval coverage 0.74.
- Peak-season (+80% demand) decision test on held-out seeds: OmniTwin was the **only policy meeting all service constraints**, with +6.5k expected profit vs status quo (simulated).
- Supplier-outage context: **no policy met the constraints**. The current lever set lacks dual sourcing (documented gap).
- Crisis early warning AUC 0.94 vs 0.90 for a simple rule; little lead time (median ≈0 days).
- See [TEST_RESULTS.md](TEST_RESULTS.md) for independent validation of the application.

## Documentation
`ARCHITECTURE.md` · `docs/` (datasets, ML and twin methodology, assumptions, security, API, agents, user guide, roadmap, portfolio kit) · `research/` (literature review, matrix, GitHub & competitor analysis, limitations, BibTeX) · `TEST_RESULTS.md` · `KNOWN_ISSUES.md` · `DEPLOYMENT.md` · `CODEX_HANDOFF.md`.

## Status
A **working, tested prototype**, not a production system. Known gaps are listed in `KNOWN_ISSUES.md` and `IMPLEMENTATION_STATUS.md`.

Licence: MIT (code). Olist data: CC BY-NC-SA 4.0. Optional pm4py: AGPL-3.0.

## Screenshots
| Command Center | Digital Twin |
|---|---|
| ![](docs/screenshots/command_center.png) | ![](docs/screenshots/digital_twin.png) |
