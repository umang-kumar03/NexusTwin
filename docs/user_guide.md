# Streamlit user manual

Start: `streamlit run dashboard/app.py` → http://localhost:8501. First launch trains models if none are registered (~40 s). The app follows your browser theme preference. Use the theme controls in the Streamlit toolbar to change it.

**Sidebar:** demo role (viewer/analyst/manager/admin) and user name drive permissions and the audit trail. The data-provenance line tells you whether you are looking at real Olist data or the synthetic sample.

| Page | What to do there |
|---|---|
| 🏛️ Executive Command Center | Pick a date range and departments. KPI cards (historical + simulated revenue-at-risk), department health, alerts with evidence, **Compute risk outlook**, recommended actions. |
| 🕸️ Enterprise Digital Twin | Choose a shock origin and severity to watch it cascade through the dependency graph; inspect simulated resource utilisation and suppliers; mine the order-to-cash process (Sankey, bottlenecks, variants, conformance). |
| 📈 Sales | Category forecast with P10-P90 band, backtest table, regions, weekday seasonality, category growth, Isolation-Forest anomalies. |
| 💰 Finance | Monthly P&L (synthetic costs), cost breakdown, simulated cash band, revenue-at-risk, **Run ROI comparison**. |
| 📦 Inventory | Service-level slider → safety stock/reorder table; stockout probabilities; supplier dependency; **OR-Tools LP** allocation with budget/storage/coverage sliders. |
| 🧑‍🤝‍🧑 Customers | k-means segments, churn-risk proxy, late-vs-on-time review distributions, sentiment, retention suggestions. |
| 🚚 Logistics | Delay-model metrics, state map, risk classes vs realised lateness, feature importance, capacity utilisation. |
| 📣 Marketing | Elasticity table (observational!), discount economics with break-even, budget allocation, **Simulate campaign**. |
| 🧪 Scenario Lab | Set any lever/shock, runs and seed → **Run simulation** → KPIs, best/expected/worst, profit distributions, health, propagation, paired comparison → **Save scenario**; saved scenarios table. |
| 🚨 Crisis Center | Pick a context → **Predict crises** → probabilities with CIs, severity, horizon, mitigations, early-warning curve. |
| 🎯 Optimization | Objective, budget, constraints, context, depth → **Optimise** → explanation, trade-off scatter, strategy table → **Submit for approval**. |
| 🤖 War Room | Context + tool budget → **Convene** → structured messages with evidence, conflicts, supervisor decision, tool trace; recommendation goes to the approval queue. |
| 💬 Ask OmniTwin | Click an example or type a question; answers cite the tools used; expand evidence tables. Injection attempts are blocked. |
| 🛠️ MLOps | Versions, backtest WAPE, PSI drift, model-drift check, data quality, lineage; admin can **Retrain** or **Roll back**. |
| 📜 Audit | Approve/reject/execute-in-sandbox/monitor/close/rollback decisions (manager; not your own proposal), expected vs sandbox outcome, saved scenarios, audit log and incidents, chain validity. |
| 📚 Docs | All documentation rendered in-app. |

**Typical demo flow:** Scenario Lab (discount 30%) → Optimization (peak context) → Submit → switch user name → Audit: approve → execute in sandbox.
