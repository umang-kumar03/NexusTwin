# NexusTwin

**Enterprise digital twin · predictive intelligence · decision optimisation · governed AI agents**

[![Launch Live Demo](https://img.shields.io/badge/Launch%20Live%20Demo-Streamlit-FF4B4B?logo=streamlit&logoColor=white)](https://nexustwin-qbsudb3xgcnoqrp4wahvm5.streamlit.app)

NexusTwin simulates an e-commerce enterprise (sales, inventory, suppliers, warehouse, delivery, customers, marketing, finance), predicts problems before they happen, tests decisions in a sandbox, recommends constrained optimal strategies and lets specialised AI agents debate them, while a human approves.

> **Data honesty.** The repository runs out of the box on a **synthetic dataset that follows the Olist schema**. It is not real data. With the licensed Olist snapshot in `data/raw/olist/`, choose Brazilian Olist in the dashboard sidebar. The API and CLI support explicit dataset configuration. Costs, inventory, suppliers and capacities are always **synthetic assumptions** (Olist does not publish them), and every scenario result is **simulated**. Each number in the UI carries its provenance.

## v0.2.0

NexusTwin adds regional Olist delivery calibration, width-aware forecast intervals, exact TreeSHAP explanations, and protected deployment with Streamlit OIDC and a bearer-authenticated service API. LangGraph workflows retain deterministic tools and human approval. The BPI 2019 procurement sample and Eurostat electrical-equipment benchmark complement Olist and U.S. retail data.

See the [release benchmark](docs/release_0_2_benchmarks.md), [verification report](FINAL_VERIFICATION_REPORT.md), and [protected deployment guide](DEPLOYMENT.md).

## Public portfolio

Open the [public Streamlit portfolio](https://nexustwin-qbsudb3xgcnoqrp4wahvm5.streamlit.app).

The separate `dashboard/portfolio_app.py` entrypoint presents 13 existing pages using synthetic data and no sign-in. Uploads and saved comparisons stay in the current session. Run `streamlit run dashboard/portfolio_app.py` locally or use the [Community Cloud configuration](DEPLOYMENT.md#public-portfolio-on-streamlit-community-cloud). The protected enterprise entrypoint retains all 16 pages.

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

## Real-data evaluation

- Brazilian Olist, 99,441 orders. LightGBM demand forecast WAPE was **38.13%**, compared with **40.16%** for the moving average and **43.53%** for weekly seasonal naive.
- U.S. retail, 293 monthly observations. Gradient boosting WAPE was **2.57%**, compared with **3.06%** for annual seasonal naive and **6.58%** for the previous-month baseline.
- The Olist delivery classifier was held back from promotion because its Brier score was worse than the baseline. Simulated crisis metrics are tracked separately.

See [dataset sources and terms](docs/datasets.md), [experiment output](reports/real_data/experiments.json), and the [reproduction notebook](notebooks/experiments/real_data_evaluation.ipynb).

## Measured results (synthetic sample; see `reports/benchmark_report.md`)
- Forecast WAPE **0.338** (LightGBM) vs 0.350 moving average vs 0.455 seasonal naive; 80% interval coverage 0.74.
- Peak-season (+80% demand) decision test on held-out seeds: NexusTwin was the **only policy meeting all service constraints**, with +6.5k expected profit vs status quo (simulated).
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
