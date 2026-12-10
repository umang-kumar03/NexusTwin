# Deployment

## Local demonstration

Use Python 3.13, 2 CPU cores and about 1.5 GB of available RAM. The bundled synthetic data and deterministic assistant require zero external services or API keys.

```bash
python3.13 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt -e .
python scripts/initialize_database.py
python scripts/train_models.py
```

Run the dashboard and API from separate terminals with the same virtual environment active.

```bash
streamlit run dashboard/app.py --server.address 127.0.0.1 --server.port 8501
uvicorn api.main:app --host 127.0.0.1 --port 8009
```

Open the dashboard on port 8501 and the API documentation at `/docs` on port 8009. Run `bash scripts/smoke_services.sh` to check both services and query the sample database. `python scripts/run_demo.py` exercises the same offline workflow from the command line.

## Docker Compose

```bash
docker compose up --build -d
bash scripts/smoke_services.sh
docker compose down
```

The initialization service populates SQLite and trains the models before the two app services start. The artifact volume retains the database, models and governance state. Both ports bind to localhost. Set `OMNITWIN_DASHBOARD_PORT` and `OMNITWIN_API_PORT` to select alternate host ports. The optional `.env` file can set application configuration. Keep it local.

When a managed network intercepts TLS, supply its verified CA bundle as a BuildKit secret, then use the prebuilt image.

```bash
docker build --secret id=pip_ca,src=/path/to/trusted-ca-bundle.pem -t omnitwin:local .
docker compose up --no-build -d
```

## Hosted deployment options

- **Streamlit Community Cloud** can use `dashboard/app.py`, Python 3.13 and `requirements.txt`. The dashboard trains models on first use if artifacts are absent. Keep this deployment private while it uses demo roles and treat locally stored state as disposable on restart. Compatibility with the hosted runtime still needs validation.
- **Separate FastAPI service** can use the same image with `uvicorn api.main:app --host 0.0.0.0 --port 8000`. Initialize data and train models before startup, use persistent storage for `/app/artifacts`, and put it behind authenticated private ingress. Replace demo role headers with trusted identity and authorization before any public exposure.
- **External PostgreSQL** requires `psycopg[binary]`, an explicit `OMNITWIN_DATABASE__URL` and database initialization. Interactive SQL is available with SQLite. PostgreSQL deployment still needs its own validation.
- The local synthetic demo has zero cloud service cost. A paid deployment would incur provider-specific compute, storage, database and egress charges. Pricing depends on the target and workload.

## Real data

Use a separate private data and artifacts directory for real-data runs. Mount the nine Olist CSVs under `data/raw/olist/` and initialize the selected deployment. Olist is licensed CC BY-NC-SA 4.0 for noncommercial use. Keep dataset files and generated model artifacts outside Git and container images.
