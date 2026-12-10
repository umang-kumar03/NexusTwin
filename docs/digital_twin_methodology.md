# Digital-twin methodology

## What the twin is
A **SimPy discrete-event simulation** of an e-commerce enterprise (`digital_twin/engine.py`). One time unit = one day; processes are offset within the day so events always happen in business order:

```mermaid
sequenceDiagram
    participant S as supplier_monitor (t+0.10)
    participant W as warehouse_monitor (t+0.15)
    participant D as demand(cat) (t+0.20)
    participant F as fulfilment (t+0.40)
    participant L as shipping (t+0.60)
    participant R as replenishment(cat) (t+0.80)
    participant A as accounting (t+0.90)
    S->>S: random/forced outages, reset daily capacity
    D->>F: NegBin demand -> backlog
    F->>L: pick under warehouse capacity (Container.get)
    L->>L: carrier capacity, transit ~ Gamma, lateness vs promise
    R->>S: (s,S) review -> supplier_shipment processes -> arrival after lead time
    A->>D: satisfaction feedback (late & lost share) -> next-day demand
```

## Demand model
`μ = base × weekday × (1+growth·ramp) × discount(1−d)^ε × marketing(Michaelis-Menten) × (1−downturn) × (1−churn·ramp) × satisfaction factor`; realised demand ~ Poisson-Gamma (negative binomial) matching the observed CV.

## Feedback loop
Satisfaction follows a smoothed target `4.35 − 1.6·late_share − 1.2·lost_share`; below 4.2 it reduces demand (up to −40%). Late deliveries therefore propagate into future revenue — the *cross-department interaction* the brief asks for.

## Monte Carlo & common random numbers
Each replication `i` uses seed `base_seed·1000+i`; each process has its own `numpy` stream (`default_rng([seed, stream])`). Two scenarios evaluated on the same seeds share demand/lead-time/outage randomness, so `compare()` reports **paired** differences with 95% CIs, and the probability that the scenario is better.

## Invariants (tested in `tests/simulation`)
non-negative inventory · demand = fulfilled + lost + backlog · picks ≤ warehouse capacity · shipments ≤ carrier capacity · daily profit identity · cash = initial + Σprofit · identical seeds reproduce exactly · warehouse shutdown ⇒ zero picks.

## Dependency graph
NetworkX DiGraph of 10 departments/processes + supplier nodes. Weights: assumptions with written rationale, plus data-estimated edges (supplier revenue share; late-delivery review penalty). Propagation: bounded fixed-point `x = clip(s + damping·Aᵀx·(1−s))`. Simulated KPI degradations are mapped to node shocks so a scenario lights up the graph.

## Department health (0-100)
Transparent formulas (`monte_carlo.department_health`), e.g. Inventory = 100·fill − 150·stockout rate; Customers = (satisfaction−1)/4·100.

## Optimisation over the twin
Grid of levers → screen with few replications → refine top-k and status quo with more replications on new seeds → feasibility against user constraints → objective `E[profit] − λ·CVaR₁₀ shortfall` → Pareto front (profit, fill, P05 profit) → plain-language explanation including why the status quo or a higher-profit option was rejected.

## Fidelity & limits
Calibration check (benchmark §7): simulated daily demand matches recent history (KS p≈0.99) but simulated delivery time is ~2 days shorter than observed (no regional transit model). There is no dual-sourcing lever, so a long outage of the dominant supplier cannot be mitigated inside the current action space.
