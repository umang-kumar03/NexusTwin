# Simulation assumptions (all synthetic unless stated)

| Area | Assumption | Where | Status |
|---|---|---|---|
| Items per order | 1.15 | engine.ITEMS_PER_ORDER | approximates Olist |
| Weekday factors | Mon 1.08 … Sat 0.85, Sun 0.90 | engine.DOW_FACTORS | synthetic |
| Demand distribution | Negative binomial with observed CV | engine.demand | estimated |
| Growth ramp | linear over 14 days | engine._demand_mean | assumption |
| Price response | constant elasticity, default −1.6 | marketing.DEFAULT_ELASTICITY | assumption (observational estimate optional) |
| Marketing response | 1 + 0.25·r/(r+0.05) | marketing | assumption |
| Backorders | customers wait 3 days, then lost | ScenarioConfig.backorder_days | assumption |
| Replenishment | periodic (s,S), planner anticipates 50% of announced growth | engine.replenishment | assumption |
| Supplier shipping | capped by daily capacity; zero when down | engine.supplier_shipment | synthetic |
| Lead time | Gamma(mean L, CV) ≥ 1 day | engine | synthetic |
| Transit time | Gamma(k=4, mean = observed median purchase→delivery) | engine.shipping | estimated (underestimates by ~2 days) |
| Promise | observed median + 9 days | enterprise_generator | estimated |
| Holding cost | 0.08% of unit cost per day | engine.accounting | assumption |
| Freight cost | R$ 18 per shipped order | enterprise_generator | synthetic |
| Extra capacity cost | R$ 6 per extra order-slot per day | engine.CAPACITY_COST_PER_SLOT | synthetic |
| Fixed opex | 12% of base daily revenue | enterprise_generator | synthetic |
| Satisfaction dynamics | smoothed target, demand penalty 12% per point below 4.2 | engine.accounting/_demand_mean | assumption calibrated to observed late-review gap |
| Crisis definition | threshold breached ≥ 3 consecutive days | early_warning.CRISIS_RULES | design choice |

Change any of these and rerun `make bench` — all reports regenerate from code.
