# Roadmap

**Next (highest value)**
1. Run on real Olist data (`scripts/download_data.py`), regenerate all reports.
2. Dual-sourcing / emergency-buy lever in the twin (the benchmark shows outages are currently unmitigable).
3. Regional transit model to fix the −2-day delivery-time calibration gap; calibrate parameters automatically against history (SIMOD-style search).
4. Early-warning model with longer look-ahead labels and lead-time-weighted training.
5. OIDC authentication; Postgres default in docker-compose; Alembic migrations.

**Later**
- SHAP explanations for forecaster and delay model; MLflow tracking; scheduled retraining on drift.
- Model zoo (StatsForecast ETS/ARIMA, N-BEATS) behind the same backtest.
- LLM-backed LangGraph planner node over the existing tool registry; MCP server exposing tools; Langfuse tracing.
- Object-centric event log (OCEL) and per-seller process twins.
- Decision-focused learning (train forecaster on downstream profit loss); performative effects (published forecasts influence orders).
- Separate benchmark track on M5 / DataCo (never merged with Olist).
