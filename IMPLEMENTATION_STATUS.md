# Implementation status (2026-12-10)

Legend: ✅ implemented + tested · 🟡 implemented, partial or untested · ❌ not implemented

| Engine / requirement | Status | Notes |
|---|---|---|
| 1 Data ingestion, cleaning, validation, lineage, DB | ✅ | Olist and synthetic verified; PostgreSQL ingestion verified; streaming ❌ |
| 2 Sales: forecasting, regional, anomalies, seasonality, product | ✅ | |
| 3 Finance: P&L, cost, cash-flow sim, RaR, ROI | ✅ | costs synthetic |
| 4 Customers: segmentation, satisfaction, sentiment, CLV/churn proxies | ✅ | churn = proxy (no label); lexicon sentiment only |
| 5 Inventory: safety stock, ROP, EOQ, stockout prob., LP, supplier dependency | ✅ | |
| 6 Logistics: delay classifier/regressor, risk classes, capacity | ✅ | alternative delivery strategy only via capacity lever |
| 7 Marketing: elasticity, discount econ, budget allocation, campaign sim | ✅ | observational elasticity |
| 8 Process mining: log, DFG, conformance, bottlenecks, variants | ✅ | PM4Py optional path smoke-tested, not in CI |
| 9 Dependency graph: propagation, criticality, viz | ✅ | Neo4j not justified |
| 10 Digital twin (SimPy) | ✅ | regional Olist holdout evaluated; state sync with live data ❌ |
| 11 Crisis prediction (incl. multiple simultaneous, data-pipeline failure) | ✅/🟡 | pipeline failure = rule-based health check |
| 12 Scenario engine (all brief levers, CRN, distributions, save/compare) | ✅ | |
| 13 Optimisation (multi-objective, constraints, trade-offs) | ✅ | |
| 14 Multi-agent (11 agents) | ✅ | LangGraph with deterministic tools, validated recommendations and sequential offline fallback |
| 15 Closed loop observe→…→learn | 🟡 | "learn from feedback" = registry retraining + expected-vs-sandbox comparison; no automatic policy learning |
| 16 Governance & safety | ✅ | protected OIDC dashboard and bearer API, plus loopback demo |
| 17 Continuous learning / self-healing | 🟡 | drift, validated promotion, rollback ✅; automatic retraining triggers ❌ |
| FastAPI | ✅ | 16 endpoints |
| Streamlit (16 pages) | ✅ | Protected enterprise and separate 13-page synthetic public portfolio entrypoint |
| Tests | ✅ | Independent results in TEST_RESULTS.md |
| Benchmarks + ablations | ✅ | simulated |
| Docker / compose / CI | 🟡 | Published baseline passed hosted CI, including Docker. See TEST_RESULTS.md for follow-up checks. |
| Alembic migrations | ❌ | plain SQL migration 0001 provided |
| MLflow, Kafka, Spark, Airflow, K8s | ❌ | optional per brief |
| SHAP | ✅ | Exact LightGBM TreeSHAP for demand point forecasts |
| Additional datasets | 🟡 | U.S. retail, Eurostat electrical equipment, BPI 2019 procurement sample. M5 and DataCo remain blocked. |

The local integration uses Python 3.13 and SQLite. Interactive SQL requires SQLite. The CI workflow now checks formatting, lint, dependencies, tests, and Docker service startup. See TEST_RESULTS.md for executed checks.
