Notebooks are kept as percent-format `.py` files (diff-friendly, runnable as scripts). All production logic lives in `src/omnitwin`; notebooks only call it.
- `eda/01_olist_eda.py` – exploratory analysis. `forecasting/` and `experiments/` are reserved; the forecasting backtest and benchmarks are reproducible via `scripts/train_models.py` and `scripts/run_benchmarks.py`.
