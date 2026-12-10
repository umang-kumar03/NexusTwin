# Known issues and limitations

## Data & validity
1. **All reported metrics come from the synthetic Olist-schema sample.** Real Olist could not be downloaded in the build sandbox (Kaggle blocked). Re-run `make train bench` on real data before quoting numbers.
2. Enterprise costs, stock, supplier and capacity parameters are synthetic by necessity; profit and cash are therefore model estimates.
3. Twin calibration: simulated delivery time ≈ 9.2 days vs 11.4 observed (no regional transit model).
4. Elasticities are observational and can be confounded.

## Models
5. Delivery-delay classifier is modest (AUC ≈ 0.65).
6. Forecast 80% intervals under-cover (0.74).
7. Crisis early-warning model detects crises well (AUC 0.94) but gives little advance warning (median lead ≈ 0 days); trained on simulated histories only.
8. No SHAP explanations yet.

## Decisions
9. No dual-sourcing / emergency-buy lever → long outages of the dominant supplier are unmitigable inside the action space (benchmark: no feasible policy).
10. Optimisation is a grid + refinement; with more levers switch to Bayesian/OR methods.
11. ROI for price cuts is shown but not meaningful (documented in UI).

## Engineering
12. **Authentication is demo-grade in both services** (`X-Role` header / sidebar role). Replace with OIDC before exposing the API.
13. GitHub Actions and hosted deployment require a private repository and deployment environment. See TEST_RESULTS.md for local container verification.
14. Optional LLM narration (`agents/llm.py`) was not exercised against a real provider (no key/network).
15. In-process caches (Streamlit `cache_resource`, platform MC cache) are per process; multi-worker deployments need a shared cache.
16. A scenario where every supplier is down for the whole horizon yields `on_time_rate = NaN` days (no shipments) → harmless numpy "mean of empty slice" warnings in tests.
17. `/health` first call can take ~0.5 s (lazy data load).
