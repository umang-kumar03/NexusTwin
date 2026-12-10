# Known issues and limitations

## Data & validity
1. The original simulation benchmark uses the synthetic Olist-schema sample. Independent Olist and U.S. retail model evaluation is in `reports/real_data`. M5 and DataCo remain pending authorized data access.
2. Enterprise costs, stock, supplier and capacity parameters are synthetic by necessity; profit and cash are therefore model estimates.
3. The paired empirical Olist profile improves mean duration on the latest holdout, but worsens on-time-rate error. Regional calibration and separate validation of dispatch handling remain open. See [follow-up verification](docs/scientific_followup.md).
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
12. **Authentication is demo-grade** (`X-Role` header / sidebar role). Replace with OIDC before exposing the API.
13. The published baseline passed hosted GitHub Actions, including Docker and the dependency audit. See [run 48572138707](https://github.com/umang-kumar03/NexusTwin/actions/runs/48572138707).
14. Optional LLM narration (`agents/llm.py`) was not exercised against a real provider (no key/network).
15. In-process caches (Streamlit `cache_resource`, platform MC cache) are per process; multi-worker deployments need a shared cache.
16. Days with no shipments have undefined daily on-time rates. Monte Carlo aggregation preserves those missing values without emitting empty-slice warnings. The aggregate engine retains its existing no-shipment convention.
17. `/health` first call can take ~0.5 s (lazy data load).
