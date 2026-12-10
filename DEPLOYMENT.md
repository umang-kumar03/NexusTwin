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

The initialization service populates SQLite and trains the models before the two app services start. The artifact volume retains the database, models and governance state. Both ports bind to localhost. Set `NEXUSTWIN_DASHBOARD_PORT` and `NEXUSTWIN_API_PORT` to select alternate host ports. The optional `.env` file can set application configuration. Keep it local.

When a managed network intercepts TLS, supply its verified CA bundle as a BuildKit secret, then use the prebuilt image.

```bash
docker build --secret id=pip_ca,src=/path/to/trusted-ca-bundle.pem -t omnitwin:local .
docker compose up --no-build -d
```

## Hosted deployment options

- **Streamlit Community Cloud** can use `dashboard/app.py`, Python 3.13 and `requirements.txt`. The dashboard trains models on first use if artifacts are absent. Keep this deployment private while it uses demo roles and treat locally stored state as disposable on restart. Compatibility with the hosted runtime still needs validation.
- **Separate FastAPI service** can use the same image with `uvicorn api.main:app --host 0.0.0.0 --port 8000`. Initialize data and train models before startup, use persistent storage for `/app/artifacts`, and put it behind authenticated private ingress. Replace demo role headers with trusted identity and authorization before any public exposure.
- **External PostgreSQL** requires `psycopg[binary]`, an explicit `NEXUSTWIN_DATABASE__URL` and database initialization. Interactive SQL is available with SQLite. PostgreSQL deployment still needs its own validation.
- The local synthetic demo has zero cloud service cost. A paid deployment would incur provider-specific compute, storage, database and egress charges. Pricing depends on the target and workload.

## Real data

Use a separate private data and artifacts directory for real-data runs. Mount the nine Olist CSVs under `data/raw/olist/` and initialize the selected deployment. Olist is licensed CC BY-NC-SA 4.0 for noncommercial use. Keep dataset files and generated model artifacts outside Git and container images.

## NexusTwin research and provider configuration

For a local noncommercial Olist run, `python scripts/download_data.py --pinned-mirror` downloads and verifies the nine snapshots. Run `python scripts/run_real_data_experiments.py` to recreate `reports/real_data` and local model files. Select Olist in the dashboard sidebar. The API honors `NEXUSTWIN_DATASET__SOURCE=olist`; use an independent database and artifacts for a different dataset.

Install the PostgreSQL driver with `pip install -r requirements-postgres.txt -e .`. Set `NEXUSTWIN_DATABASE__URL` privately and run the database initializer. PostgreSQL 16 was tested with real Olist tables. The interactive arbitrary-query tool remains SQLite-only by design, and governance storage remains SQLite.

Optional assistant narration uses `NEXUSTWIN_LLM__PROVIDER`, `NEXUSTWIN_LLM__MODEL` and `NEXUSTWIN_LLM_API_KEY`. Store the key in the hosting platform's secrets or the process environment. The app sends only the generated analytical reply after explicit opt-in, uses no provider tools, and falls back to the offline response on request or validation failure. Provider calls need outbound HTTPS to the configured provider. Never commit secrets or a filled `.env`.

For a private Streamlit Community Cloud instance, point the authorized host at this repository and `dashboard/app.py`, choose Python 3.13 and set optional provider credentials securely. The checked-in benchmark report and the synthetic enterprise sample work without fetching Olist. Olist use requires approved noncommercial access and privately mounted source files. Demo roles make a private test deployment the appropriate configuration until an identity provider is integrated.

## Protected private deployment for v0.2.0

The default Compose configuration is a loopback demonstration. To configure an authorized private deployment, use the protected overlay.

```bash
docker compose -f docker-compose.yml -f docker-compose.protected.yml up --build -d
```

The overlay requires `NEXUSTWIN_STREAMLIT_SECRETS` (absolute path to a private Streamlit secrets file), `NEXUSTWIN_OIDC_ROLES` (JSON mapping issuer to subject to role), and `NEXUSTWIN_API_TOKEN_SHA256` (the SHA-256 digest of a randomly generated, high-entropy service token). Set `NEXUSTWIN_API_ROLE` only when the service needs privileges above viewer. Supply the plaintext token only to the authorized API consumer. Protected API requests use the Authorization Bearer header. Its unauthenticated health endpoint returns only liveness. Demo identity headers cannot override protected roles.

Configure the Streamlit secrets file privately with an `[auth]` section containing `redirect_uri`, `cookie_secret`, `client_id`, `client_secret`, and `server_metadata_url`. Register the dashboard's exact HTTPS `/oauth2callback` with the identity provider. The role map uses opaque OIDC subjects and exact issuers. A missing match denies entry. Each identity and dataset gets a distinct workspace. The bearer API has a separate service workspace. Different sessions for the same authorized identity may share that identity's persistent workspace.

Keep the API behind private ingress, terminate TLS at a trusted proxy, and mount a persistent volume for the artifacts. The dashboard and API both publish to loopback in the supplied Compose configuration. Use separate credentials and storage for each deployment. The minimum account-owner action is to authorize a reachable private container host for the repository and create or authorize an OIDC client for that host's dashboard callback, then inject the deployment secrets through that host's protected configuration. No paid resources were provisioned.

GitHub reports no existing deployment records or configured Pages site. GitHub Pages serves static files and cannot run Streamlit or FastAPI. Streamlit Community Cloud, Hugging Face Spaces, Render, Railway and the earlier Fly.io probe were blocked by cloud egress. GHCR responded with an authentication challenge and is a registry rather than an application host.
