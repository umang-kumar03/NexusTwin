# OmniTwin project state

_2026-12-10 · v0.1.1_

OmniTwin runs locally with synthetic Olist-schema data and no LLM key. The public entry points are the 16-page Streamlit dashboard and FastAPI backend. The single facade, deterministic agent graph, SimPy twin, and simulation-based optimization remain the architectural basis.

## Verification and release

See TEST_RESULTS.md for commands, results, and gaps. The local Git history and v0.1.1 tag record the integration. GitHub denied repository creation to the connected integration. Once an authorized private repository is available, verify its current branch and contents before pushing or creating a release.

## Remaining engineering work

1. Run Actions on the private GitHub repository.
2. Re-run the pipeline with appropriately licensed real Olist input and a fresh artifacts directory.
3. Add real identity verification before exposing either service outside a private demo.
4. Evaluate dual sourcing, regional transit calibration, and model governance enhancements. Details are in KNOWN_ISSUES.md.

See RELEASE_NOTES.md for the integration changes and CODEX_HANDOFF.md for project handoff commands.
