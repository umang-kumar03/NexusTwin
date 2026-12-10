# MLOps

- **Registry:** `artifacts/models/registry.json` + pickles. `scripts/train_models.py` registers the forecaster (primary metric WAPE), delivery-delay model (Brier) and crisis early-warning model (Brier). Validation gates: forecaster within 5% of best baseline WAPE; classifiers beat base-rate/climatology Brier.
- **Promotion:** only validated challengers that are ≥1% better replace the champion. **Rollback** returns to the previous champion. Events are logged and shown on the MLOps page.
- **Monitoring:** PSI + KS drift (last 60 vs previous 180 days), model-drift check (AUC across halves of the test window), data-quality score, pipeline health (missing days, volume collapse), lineage steps.
- **Reproducibility:** config + seeds; identical seeds give identical simulations (tested); requirements pinned.
- **Optional:** MLflow tracking can wrap `train_models` (not included to keep the core dependency-free).
