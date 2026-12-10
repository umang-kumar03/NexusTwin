# AGENTS.md – instructions for coding agents (Codex etc.)

## Setup
```bash
pip install -r requirements-dev.txt && pip install -e .
python scripts/initialize_database.py && python scripts/train_models.py
pytest                        # must stay green (83 tests); `pytest -m "not slow"` for a fast loop
```

## Rules
- All business logic lives in `src/omnitwin/`; the dashboard (`dashboard/`) and API (`api/`) only call `OmniTwinPlatform`. Do not compute metrics in UI code.
- **Never fabricate numbers.** Every value shown must come from data, a trained model or the twin, and keep its `Provenance` label.
- Agents may only reach data through `agents/tools.ToolRegistry.call`. Never give the `agent` role APPROVE/EXECUTE permissions.
- New twin features must preserve the invariants in `tests/simulation/test_twin_invariants.py` and the common-random-number stream layout (`engine.STREAMS`, per-category streams).
- Keep pm4py optional (AGPL-3.0).
- Time-series evaluation must stay chronological; add a leakage test for new features.
- Update `PROJECT_STATE.md`, `IMPLEMENTATION_STATUS.md`, `TEST_RESULTS.md` and regenerate `FILE_MANIFEST.json` (`python scripts/build_manifest.py`) when you change the project.
- Regenerate reports with `python scripts/run_benchmarks.py`; never edit numbers in reports by hand.

## Style
Python ≥ 3.10, type hints, docstrings on public functions, `ruff` clean, line length 120.
