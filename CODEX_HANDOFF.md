# CODEX_HANDOFF

Read with `AGENTS.md` (rules), `PROJECT_STATE.md` (state), `ARCHITECTURE.md` (design).

## Project objective
NexusTwin: an open, laptop-scale enterprise digital twin for an e-commerce business. It forecasts demand, simulates decisions (SimPy + Monte Carlo with common random numbers), predicts crises, optimises strategies under constraints, and runs governed multi-agent analysis with human approval and sandbox execution. 16-page Streamlit UI and FastAPI backend.

## Architecture (one paragraph)
`src/omnitwin` holds all logic. `data_engineering` loads the Olist CSVs (or generates a labelled synthetic sample), validates them, builds facts and daily matrices, and derives synthetic enterprise parameters. Department modules compute analytics. `forecasting` trains a LightGBM global model. `digital_twin` + `scenario_engine` simulate. `crisis_prediction`, `optimization`, `dependency_graph` and `process_mining` build on those. `agents` orchestrate tools under `governance`. `monitoring` tracks models and drift. `platform.OmniTwinPlatform` is the single facade used by `api/main.py` and `dashboard/app.py` (pages in `dashboard/views/`).

## Repository structure
See ARCHITECTURE.md › Package map and `FILE_MANIFEST.json`. Deviations from the brief's suggested tree: `platform.py` facade added; department code in `<dept>/analytics.py`; `dashboard/views/` instead of `pages/`; `simulation/` and `benchmarks/` folders exist but logic lives in `src/` and `scripts/run_benchmarks.py`.

## Implemented / unimplemented
See `IMPLEMENTATION_STATUS.md` (✅/🟡/❌ per engine). Not implemented: LangGraph/LLM planner, SHAP, Alembic, MLflow, Kafka/Spark/Airflow/K8s, extra datasets, automatic retraining triggers, OIDC.

## Commands
```bash
# install
python3.13 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt && pip install -e .
# database
python scripts/initialize_database.py
# models
python scripts/train_models.py
# UI / API
streamlit run dashboard/app.py                       # :8501
uvicorn api.main:app --reload --port 8009            # :8009/docs
# tests / benchmarks
pytest                                               # unit, integration, simulation and UI
pytest -m "not slow"
python scripts/run_benchmarks.py [--quick]           # ~5 min full
# docker
docker compose up --build -d
bash scripts/smoke_services.sh
docker compose down
# manifest
python scripts/build_manifest.py
```

## Environment variables
`NEXUSTWIN_<SECTION>__<KEY>` overrides `configs/nexustwin.yaml`, e.g. `NEXUSTWIN_DATABASE__URL`, `NEXUSTWIN_SAMPLE_DATA__N_ORDERS`, `NEXUSTWIN_LLM__PROVIDER`, `NEXUSTWIN_LLM__MODEL`; plus secret `NEXUSTWIN_LLM_API_KEY`. See `.env.example`.

## Dependency versions
Pinned in `requirements.txt` (tested together on Python 3.13): numpy 2.5.3, pandas 3.0.5, scipy 1.18.1, scikit-learn 1.9.1, lightgbm 4.7.0, simpy 4.1.2, networkx 3.7, ortools 9.15.6755, SQLAlchemy 2.1.10, pydantic 2.13.5, PyYAML 6.0.3, fastapi 0.166.0, uvicorn 0.54.0, httpx 0.29.0, streamlit 1.68.0, plotly 7.2.0, tabulate 0.10.0; dev: pytest 9.1.1. Optional: pm4py 2.7.23.16 (AGPL).
Python 3.13 is the supported runtime for these pins.

## Known issues
See `KNOWN_ISSUES.md`.

## GitHub setup
```bash
git remote add origin https://github.com/<owner>/NexusTwin.git
git push -u origin main
```
The local repository already has the project history. Use the commands above after an authorized private repository exists and the GitHub integration has write access.

`artifacts/` is git-ignored: CI regenerates DB and models. Do not commit Olist CSVs (licence: CC BY-NC-SA; size).

## CI/CD
`.github/workflows/ci.yml`: installs dependencies, checks style, audits packages, initializes data, trains models, runs pytest and smoke-tests Compose. Hosted execution runs in the authorized NexusTwin repository. See FINAL_VERIFICATION_REPORT.md.

## Deployment requirements
2 vCPU, ~1.5 GB RAM, no GPU; persistent volume for `artifacts/`; replace demo auth before public exposure. See DEPLOYMENT.md.

## Remaining development tasks (prioritised)
1. Run CI on GitHub; fix any environment drift.
2. Real Olist run; regenerate `reports/` and update README numbers from `reports/benchmarks/benchmark.json`.
3. Dual-sourcing / emergency-procurement lever (benchmark shows the gap).
4. Regional transit model; automatic parameter calibration against history.
5. OIDC authentication; Postgres as compose default; Alembic.
6. SHAP explanations; MLflow tracking; drift-triggered retraining job.
7. Optional LLM planner node (LangGraph) over `ToolRegistry`; MCP tool server.
