# Known issues and limitations

## Data & validity
1. The original simulation benchmark uses the synthetic Olist-schema sample. Independent Olist and U.S. retail model evaluation is in `reports/real_data`. M5 and DataCo remain pending authorized data access.
2. Enterprise costs, stock, supplier and capacity parameters are synthetic by necessity; profit and cash are therefore model estimates.
3. Regional profiles improve duration and distribution error on the documented Olist holdout. Punctuality varies by region and the holdout was examined in prior work. See [benchmark limitations](docs/release_0_2_benchmarks.md).
4. Elasticities are observational and can be confounded.

## Models
5. Delivery-delay classifier is modest (AUC ≈ 0.65).
6. Olist 80% intervals cover 73.2% after chronological calibration, up from 48.9% on the same fitted model. Coverage is still below target.
7. Crisis early-warning model detects crises well (AUC 0.94) but gives little advance warning (median lead ≈ 0 days); trained on simulated histories only.
8. TreeSHAP explains the forecast point model in log-mean units. Quantile, delivery and crisis explanations remain open.

## Decisions
9. No dual-sourcing / emergency-buy lever → long outages of the dominant supplier are unmitigable inside the action space (benchmark: no feasible policy).
10. Optimisation is a grid + refinement; with more levers switch to Bayesian/OR methods.
11. ROI for price cuts is shown but not meaningful (documented in UI).

## Engineering
12. Protected mode uses OIDC and per-identity SQLite workspaces for Streamlit and a separate bearer service principal for FastAPI. Keep demo mode on loopback and use TLS/private ingress for protected hosting. Hosted identity integration remains unverified.
13. The published baseline passed hosted GitHub Actions, including Docker and the dependency audit. See [run 48572138707](https://github.com/umang-kumar03/NexusTwin/actions/runs/48572138707).
14. Optional LLM narration (`agents/llm.py`) was not exercised against a real provider (no key/network).
15. In-process caches (Streamlit `cache_resource`, platform MC cache) are per process; multi-worker deployments need a shared cache.
16. Days with no shipments have undefined daily on-time rates. Monte Carlo aggregation preserves those missing values without emitting empty-slice warnings. The aggregate engine retains its existing no-shipment convention.
17. `/health` first call can take ~0.5 s (lazy data load).
