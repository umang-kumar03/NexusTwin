# Deployment guide

## Lightweight (default)
```bash
pip install -r requirements.txt && pip install -e .
python scripts/initialize_database.py && python scripts/train_models.py
streamlit run dashboard/app.py --server.port 8501
uvicorn api.main:app --host 0.0.0.0 --port 8000
```
Requirements: Python ≥ 3.10 (tested on 3.13), ~1.5 GB RAM, 2 CPU cores, no GPU. Artifacts are written to `artifacts/`.

## Docker
```bash
cp .env.example .env
docker compose up --build                      # dashboard :8501, api :8000 (SQLite)
docker compose --profile postgres up --build   # adds PostgreSQL 16 (set OMNITWIN_DATABASE__URL)
```
For Postgres also `pip install "psycopg[binary]"` (see requirements-optional.txt). *Not executed in the build sandbox – see KNOWN_ISSUES #13.*

## Cloud (suggested)
- Streamlit Community Cloud / Hugging Face Spaces: entry `dashboard/app.py`, Python 3.11+, `requirements.txt`. Models train on first start (~40 s) – or commit `artifacts/models` produced by `train_models.py`.
- Container platforms (Cloud Run, Azure Container Apps, ECS): use the Dockerfile; mount a volume on `/app/artifacts`; run API and dashboard as two services.
- Before exposing publicly: replace demo auth with OIDC, put the API behind TLS, restrict `/sql`, set `OMNITWIN_DATABASE__URL` to a managed Postgres.

## Real data
Place the nine Olist CSVs in `data/raw/olist/` (or mount `./data/raw`), delete `artifacts/`, rerun the two scripts. Olist licence CC BY-NC-SA 4.0: **non-commercial** use only.
