# Portfolio kit: résumé, LinkedIn, interview guide, 5-minute demo

## Résumé entry (pick 3-4 bullets)
**OmniTwin – Enterprise Digital Twin & Decision-Optimisation Platform** (Python, SimPy, LightGBM, OR-Tools, FastAPI, Streamlit)
- Built a SimPy discrete-event digital twin of an e-commerce enterprise (demand, inventory, suppliers, warehouse, carriers, finance, satisfaction feedback) with Monte Carlo + common random numbers for paired what-if analysis; 8 business invariants enforced by tests.
- Developed a LightGBM global multi-horizon demand forecaster with quantile intervals and leakage-tested features (WAPE 0.338 vs 0.350 best baseline in a chronological backtest, on a synthetic Olist-schema sample).
- Designed simulation-based constrained optimisation (CVaR-penalised objective, successive refinement, Pareto front); on held-out seeds it was the only policy meeting service constraints in a +80% demand peak (simulated).
- Implemented governed multi-agent "war room" (11 agents, tool allow-lists, execution budgets, hash-chained audit log, human approval + sandbox execution) plus a grounded Q&A assistant (100% of 12 scripted tasks; injection blocked).
- Shipped a 16-page Streamlit app and 16-endpoint FastAPI service with 83 automated tests (unit, simulation, API, headless UI).

## LinkedIn post (draft)
I built **OmniTwin**, an open-source digital twin of an e-commerce company. You can ask it "what if we cut prices 30%?" or "what if our main supplier goes down?". It simulates the whole business — inventory, suppliers, warehouse, delivery, customer satisfaction, cash — hundreds of times, and shows the range of outcomes rather than a single guess.
Under the hood: SimPy discrete-event simulation, LightGBM forecasting, OR-Tools/simulation optimisation, and AI agents that propose decisions but can never approve them — a human does, and execution happens only in a sandbox.
What I learned: the honest benchmark matters more than the demo. OmniTwin beat the rule-based and status-quo policies in a demand peak, but no policy could rescue a long outage of the dominant supplier. That tells you the next lever to build: dual sourcing.
(Results are simulated on a synthetic Olist-shaped dataset; the pipeline switches to the real Olist data when you add the CSVs.)

## Interview explanation guide
**30-second pitch:** "A digital twin is a simulation that behaves like the business. I calibrate it from order data, forecast demand with ML, and use it to test decisions before making them. Agents coordinate the analysis, but every number comes from a deterministic tool, and humans approve."

Likely questions and crisp answers:
1. *Why discrete-event simulation instead of a regression?* Decisions interact through constraints (stock, capacity) and feedback (late → bad reviews → less demand). A regression can't extrapolate to new policies; a mechanistic simulation can, as long as its assumptions are stated.
2. *What are common random numbers?* Both scenarios use the same random streams per process, so the difference reflects the lever, not noise. Variance of the paired difference drops sharply → narrow CIs with few runs.
3. *How do you avoid leakage in forecasting?* Features computed only from data ≤ origin; a test mutates the future and asserts features are unchanged; chronological backtest.
4. *Why LightGBM global?* Shares strength across categories, handles direct multi-horizon via an `h` feature, CPU-fast, quantile objective for intervals.
5. *How is optimisation done?* Grid over levers, screen cheaply, refine finalists with more replications on fresh seeds, check constraints, maximise E[profit] − λ·CVaR shortfall, report Pareto front.
6. *How do you stop agents from going rogue?* Role without approval rights, per-agent tool allow-lists, read-only SQL on a read-only connection, step/time budgets, structured outputs, audit hash chain, human approval, sandbox-only execution.
7. *What is CVaR?* Expected value in the worst α% tail; penalising its shortfall from the mean makes the optimiser prefer robust strategies.
8. *Safety stock formula?* SS = z·√(L σ_d² + μ_d² σ_L²); ROP = μ_d L + SS.
9. *What doesn't work?* Delivery-time calibration (−2 days), modest delay-model AUC (0.65), early warning has little lead time, no dual-sourcing lever, demo-grade auth, synthetic costs.
10. *How would you productionise?* Real data feeds + Postgres, OIDC auth, MLflow, scheduled retraining with drift triggers, calibrate twin parameters (SIMOD-style) and validate predictions against realised outcomes.

## Five-minute demo script
| Time | Page | Say / do |
|---|---|---|
| 0:00 | Command Center | "Historical KPIs on top, forward risk below. Note the provenance badges – synthetic sample, simulated forecasts." Click **Compute risk outlook**. |
| 0:45 | Digital Twin | Shock `SUP-C` at 100% → "61% of revenue flows through it; watch Inventory → Sales → Finance." |
| 1:30 | Scenario Lab | Discount 30%, 30 runs → Run. "Revenue up, profit down, stockouts up — paired CIs prove it's not noise." Save. |
| 2:30 | Optimization | Context *Peak season*, Quick → Optimise. Read the explanation: why the status quo is rejected. Submit for approval. |
| 3:30 | War Room | Convene (peak). Show Finance objection, simulation evidence, the *denied* approval attempt. |
| 4:15 | Audit | Change user name, approve, execute in sandbox; show expected vs outcome and valid hash chain. |
| 4:45 | Wrap | "Every number is reproducible from a seed; automated tests; honest benchmark including where it fails." |
