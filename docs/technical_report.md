# OmniTwin – Technical project report

## 1. Problem
Business decisions such as a discount, a marketing push or a supplier change ripple across departments: stock, warehouse load, delivery, customer satisfaction and cash. Dashboards describe the past, and forecasts describe one variable. Neither tests a decision before it is executed.

## 2. Approach
1. **Ground in data.** Validated Olist-schema facts give observed demand, prices, delivery times and the late-delivery → review penalty.
2. **Predict.** A LightGBM global multi-horizon forecaster with quantile intervals, plus delivery-delay models.
3. **Simulate.** A SimPy discrete-event twin with supplier outages, capacities, backorders and a satisfaction feedback loop. Monte Carlo runs use common random numbers, so scenario differences are paired.
4. **Anticipate.** Forward crisis probabilities from the twin, plus a calibrated early-warning classifier trained on simulated histories.
5. **Decide.** CVaR-penalised constrained optimisation over the twin, and an OR-Tools LP for allocation.
6. **Coordinate and govern.** Eleven tool-using agents propose and debate, then submit for human approval. Execution happens only in the sandbox, and every step is recorded in a hash-chained audit log.

## 3. Results (synthetic data, simulated decisions)
See `reports/benchmark_report.md`:

- **Forecasting:** WAPE 0.338 vs 0.350 (moving average) and 0.455 (seasonal naive).
- **Decision tests:**
  - Peak season (+80% demand): OmniTwin was the only policy that met all constraints.
  - Business as usual: a small gain (+1.1k expected profit).
  - Supplier outage: no policy met the constraints, which exposes the missing dual-sourcing lever.
- **Ablations:** removing the operational levers or the refinement stage makes the peak-season strategy infeasible. The risk term made no difference in these contexts.
- **Crisis detection:** AUC 0.94, but with little lead time.
- **Engineering:** the automated suites cover unit, integration, simulation and dashboard workflows, and the twin runs about 28 replications of 90 days per second.

## 4. Validity threats
Synthetic data and parameters; observational elasticities; delivery-time calibration gap; agents are deterministic (no LLM reasoning evaluated); benchmark contexts chosen by the author.

## 5. Conclusion
The prototype shows an end-to-end, reproducible and governed decision loop that runs on a laptop. It does not yet show real-world financial value. That requires real data, calibrated parameters, and a comparison of predictions against realised outcomes.
