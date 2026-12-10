# Deploy OmniTwin

## Local demonstration

Use Python 3.12 on Linux. Start with 2 CPU cores and approximately 1.5 GB RAM. A GPU and an LLM key are optional. The default dataset is synthetic.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python scripts/initialize_database.py
python scripts/train_models.py
streamlit run dashboard/app.py --server.address 127.0.0.1 --server.port 8501
```

Start FastAPI in a second terminal from the same checkout and environment.

```bash
uvicorn api.main:app --host 127.0.0.1 --port 8000
```

Open Streamlit at `http://localhost:8501` and the API reference at `http://localhost:8000/docs`. Use `python scripts/run_demo.py` for the offline command-line workflow. Generated artifacts live under `artifacts/`. Treat trained-model pickle files as trusted local artifacts. Limit access to that directory to service operators.

## Docker Compose

Use Docker Compose v2.30 or newer. No `.env` is needed for the default SQLite demonstration.

```bash
docker compose up --build --wait --wait-timeout 300
docker compose ps
```

The one-shot `prepare` service initializes data and trains models before the two application services start. Both ports bind to loopback. The named `artifacts` volume persists the databases and models across restarts. Run `docker compose down` to stop the services and retain the volume.

For optional PostgreSQL, copy `.env.example` to `.env`, set `POSTGRES_PASSWORD` to a local secret and set `OMNITWIN_DATABASE__URL=postgresql+psycopg://omnitwin:<encoded-password>@postgres:5432/omnitwin`. Start the database first, then the applications.

```bash
docker compose --profile postgres up -d --wait postgres
docker compose --profile postgres up --build --wait --wait-timeout 300
```

PostgreSQL holds analytics tables. Governance remains in the SQLite file on the artifacts volume. For a production SQL interface, use a separate restricted database identity with read grants only and permission to invoke approved functions. The demo uses the same analytics database identity for setup and reads.

## Hosted environments

- **Streamlit Community Cloud.** Deploy `dashboard/app.py` with Python 3.12, `requirements.txt`, and `packages.txt`. Use the synthetic, offline configuration and keep access private. The first dashboard session initializes data and trains models. Local writes are ephemeral on this hosting target. This configuration is prepared for evaluation and has no hosted verification yet.
- **Separate FastAPI.** Build the Docker image and run an initialization job against the selected database and artifacts volume. Run the container command `uvicorn api.main:app --host 0.0.0.0 --port 8000`, with the same configuration and trusted artifacts. Restrict access to a private network until real identity verification replaces the demo role headers and Streamlit's role selector.
- **Cost.** Local Python and Docker require no paid cloud service. Container hosting costs depend on compute time, persistent storage, managed database usage and network egress. Size the environment with the 2 CPU and 1.5 GB RAM starting point, then measure workload before selecting a paid plan.

## Optional real data

Place the nine licensed Olist CSVs in `data/raw/olist/`. Start with a fresh artifacts directory or volume for that dataset, then rerun initialization and training. The Kaggle Olist dataset uses CC BY-NC-SA 4.0. Synthetic enterprise costs and operational assumptions remain in effect.
