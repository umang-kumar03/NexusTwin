# NexusTwin interview guide

1. **Explain the problem.** Demand forecasts alone do not answer how a supplier disruption changes service levels and profit. Discuss the separation of observed demand, assumptions on costs and capacity, and simulated decisions.
2. **Describe the architecture.** Follow one order from Olist validation through the order-item fact table, demand forecasting, simulation, and the reviewed recommendation. Explain how the Streamlit and FastAPI entry points share the platform facade.
3. **Defend the benchmark.** Use the actual WAPE tables in `reports/real_data`. Explain chronological holdouts, lag availability, why the delivery classifier was not promoted, and why simulated crisis metrics cannot establish real-world accuracy.
4. **Explain trade-offs.** Contrast interpretability and data needs for seasonal baselines and boosted models. Describe common random numbers, paired comparisons, capacity constraints and the dual-sourcing limitation.
5. **Show governance.** Run a synthetic scenario, save it, and walk through an agent proposal, human approval, sandbox execution and the audit trail. Explain demo identity and the deployment requirements for real authentication.
