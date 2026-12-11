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

## Single-host HTTPS deployment

Use an existing, authorized Linux Docker host with a DNS name, TLS ingress, Compose v2.24.4 or later, and a persistent Docker volume. [The host overlay](deployment/compose.host.yml) keeps Streamlit published to host loopback and removes FastAPI's host port entirely. Protected FastAPI uses a viewer-scoped service token and is reachable within the Compose network. Run administrative workflows through authorized dashboard identities.

1. Register an OIDC web client on the existing identity provider. Register the exact `https://<dashboard-host>/oauth2callback` URL. Record exact issuer and opaque subjects for the role allowlist.
2. Create the named persistent volume once. Store real configuration under a private host directory outside the checkout. Copy [the environment template](deployment/host.env.example) and [the Streamlit secrets template](deployment/streamlit-secrets.toml.example) into it. Make the mounted secrets readable by the container's application user while restricting access to the parent host directory. Generate separate random values for the Streamlit cookie secret and API bearer. Store only the bearer digest in the environment file.
3. Set the host proxy to forward HTTPS and WebSocket traffic to the loopback Streamlit port. [Caddy example](deployment/Caddyfile.example). Keep FastAPI internal and avoid a public proxy route to it.
4. Start the stack using the three Compose layers.

```bash
docker compose --env-file /private/nexustwin/host.env \
  -f docker-compose.yml -f docker-compose.protected.yml -f deployment/compose.host.yml \
  up -d --build --wait --wait-timeout 240
```

Back up the external artifact volume, which holds identity-scoped SQLite data, governance state, and models. Retain the volume across deploys and rollbacks. Do not share it between uncoordinated hosts. The example uses a single replica and an existing TLS endpoint.

Run [the host verifier](deployment/verify_host.sh) with `NEXUSTWIN_DEPLOY_ENV` pointing to the same settings file and supply the service bearer through standard input from the private secret source. Optionally set `NEXUSTWIN_VERIFY_URL` to the HTTPS dashboard origin. The verifier checks API port isolation, liveness, viewer privileges, denial without a bearer, resistance to demo-role spoofing, and dashboard health. Complete external verification in Chromium using authorized viewer and admin accounts, checking callback, page access, logout, and separate sessions.

### Hosting authorization

The connected GitHub repository has no configured deployment environment or deployment records. GitHub Pages cannot run the application. This cloud instance has no configured outbound deployment identity. Streamlit Community Cloud, Spaces, Render, Railway, and Fly.io returned proxy denials. The minimum owner action is to grant deployment access to one existing reachable Docker host and authorize the OIDC client for its HTTPS callback. Make the resulting credentials available through a protected secret channel. No hosting resource was provisioned.

## Public portfolio on Streamlit Community Cloud

Deploy the repository's `main` branch with **`dashboard/portfolio_app.py`** as the entrypoint and **Python 3.13** as the runtime. The root `requirements.txt` provides the pinned dependencies. Leave the app's visibility public and its secrets empty. This configuration runs only Streamlit, and the separate protected dashboard still starts from `dashboard/app.py`.

The public entrypoint shows 13 existing pages. It has no War Room, Ask, or Audit route. It disables decision submission, registry management, and enterprise SQL. Simulations use a generated 8,000-order synthetic dataset. Scenario comparisons stay in memory for the current Streamlit session, and CSV forecasting is separate from the enterprise dataset. Upload only synthetic aggregates without confidential information. Sessions limit saved comparisons and do not use enterprise databases, model artifacts, or OIDC settings.

After deployment, open the actual HTTPS origin in Chromium without an authenticated session. Verify the synthetic label, all 13 pages, the scenario and TreeSHAP controls, and the absence of login, API, and administrative routes. Test one valid and one invalid synthetic CSV and confirm a second browser context has neither upload nor simulation history. These are the same checks performed locally before publication.

**Hosting authorization.** Authorize the Streamlit Community Cloud GitHub integration for `umang-kumar03/NexusTwin` and make an authenticated Community Cloud deployment session available. The scope is one free public Streamlit app for the portfolio entrypoint. No Docker host, OIDC registration, or cloud credentials are required for this public configuration. The protected enterprise application keeps its separate deployment configuration and identity requirements.
