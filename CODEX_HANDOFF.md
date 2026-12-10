# OmniTwin handoff

Read AGENTS.md for contribution rules, PROJECT_STATE.md for the current state, and ARCHITECTURE.md for the system design. The Git inventory is in FILE_MANIFEST.json.

- **Business logic** lives in `src/omnitwin/`. Streamlit and FastAPI both use `OmniTwinPlatform`.
- **Data** comes from licensed Olist CSVs when all expected files are present, and otherwise from the deterministic synthetic generator. Keep raw input and generated CSVs outside Git.
- **Model state** lives in the artifacts directory. Rebuild model artifacts when moving between different datasets or Python/dependency versions. Keep pickle artifacts trusted and writable only by service operators.
- **Agents** use a bounded deterministic tool registry. Optional LLM narration requires an explicit provider and key. Approval and simulation results are recorded in the SQLite governance store.
- **Dependencies** use Python 3.12 for CI, Docker, and the verified local setup. PM4Py is optional and is AGPL-3.0. LangGraph, MLflow, and hosted identity integration are future work.

## Reproduce the release checks

```bash
python -m pip install -r requirements-dev.txt -e .
python scripts/initialize_database.py
python scripts/train_models.py
ruff format --check
ruff check
pytest --junitxml=reports/junit.xml
python scripts/run_demo.py
python scripts/run_benchmarks.py
python scripts/build_manifest.py
docker compose up --build --wait --wait-timeout 300
```

Keep the handoff, project state, implementation status, test report and manifest in sync when integrating new work. Branch from `omnitwin` for changes, verify checks before merging, and tag release commits with their version. Add a GitHub release from the corresponding tag in the NexusTwin repository without marking it the repository's latest release, using RELEASE_NOTES.md for the release body. Use DEPLOYMENT.md for hosting and configuration details.
