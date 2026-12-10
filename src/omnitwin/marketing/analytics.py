"""Marketing intelligence: price-response estimation, discount and campaign economics.

IMPORTANT: elasticities are estimated from observational price variation. They are
correlational, may be confounded (seasonality, promotions, mix), and are NOT proven
causal effects. The digital twin therefore uses them as *priors* that the user can
override, and shows results under a range of elasticities.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression

DEFAULT_ELASTICITY = -1.6  # prior used when estimate is unstable (documented assumption)
MARKETING_HALF_SAT = 0.05  # spend/revenue ratio at which half the max uplift is reached
MARKETING_MAX_UPLIFT = 0.25  # max demand uplift from marketing (assumption)


def estimate_elasticity(fact: pd.DataFrame, category: str, freq: str = "W") -> dict[str, float]:
    """log(qty) ~ log(avg price) + month dummies, weekly aggregates. Observational."""
    f = fact[fact.category == category]
    w = f.groupby(pd.Grouper(key="purchase_date", freq=freq)).agg(q=("price", "size"), p=("price", "mean"))
    w = w[(w.q > 0) & (w.p > 0)]
    if len(w) < 20:
        return {"elasticity": DEFAULT_ELASTICITY, "n": float(len(w)), "r2": float("nan"), "used_prior": 1.0}
    X = pd.get_dummies(w.index.month, prefix="m", drop_first=True).astype(float)
    X.insert(0, "log_p", np.log(w.p.values))
    X["t"] = np.arange(len(w))
    y = np.log(w.q.values)
    lr = LinearRegression().fit(X, y)
    e = float(lr.coef_[0])
    stable = -4.0 < e < -0.2
    return {
        "elasticity": e if stable else DEFAULT_ELASTICITY,
        "raw_estimate": e,
        "n": float(len(w)),
        "r2": float(lr.score(X, y)),
        "used_prior": 0.0 if stable else 1.0,
    }


def discount_demand_multiplier(discount: float, elasticity: float = DEFAULT_ELASTICITY) -> float:
    """Constant-elasticity response: q1/q0 = (1 - d)^elasticity."""
    discount = float(np.clip(discount, 0, 0.9))
    return float((1 - discount) ** elasticity)


def marketing_demand_multiplier(spend_ratio: float) -> float:
    """Diminishing-returns (Michaelis-Menten) response to spend as share of revenue."""
    spend_ratio = max(spend_ratio, 0.0)
    return 1 + MARKETING_MAX_UPLIFT * spend_ratio / (spend_ratio + MARKETING_HALF_SAT)


def discount_economics(
    price: float, cost_ratio: float, base_qty: float, discounts: np.ndarray, elasticity: float = DEFAULT_ELASTICITY
) -> pd.DataFrame:
    rows = []
    unit_cost = price * cost_ratio
    for d in discounts:
        m = discount_demand_multiplier(d, elasticity)
        q = base_qty * m
        rev = q * price * (1 - d)
        rows.append(
            {"discount": d, "demand_multiplier": m, "units": q, "revenue": rev, "gross_margin": rev - q * unit_cost}
        )
    return pd.DataFrame(rows)


def breakeven_discount(cost_ratio: float, elasticity: float = DEFAULT_ELASTICITY) -> float:
    """Largest discount whose gross margin is >= margin at 0% (grid search)."""
    grid = np.linspace(0, 0.7, 141)
    base = 1 - cost_ratio
    ok = [d for d in grid if discount_demand_multiplier(d, elasticity) * ((1 - d) - cost_ratio) >= base]
    return float(max(ok)) if ok else 0.0


def allocate_budget(categories: pd.DataFrame, budget: float, steps: int = 40) -> pd.DataFrame:
    """Greedy marginal-return allocation of a marketing budget across categories.

    categories: columns [category, daily_revenue, margin_rate]. Concave response => greedy is optimal.
    """
    alloc = {c: 0.0 for c in categories.category}
    inc = budget / steps
    rev = dict(zip(categories.category, categories.daily_revenue))
    mar = dict(zip(categories.category, categories.margin_rate))

    def gain(c, s):
        return rev[c] * mar[c] * (marketing_demand_multiplier(s / max(rev[c], 1e-9)) - 1)

    for _ in range(steps):
        best = max(alloc, key=lambda c: gain(c, alloc[c] + inc) - gain(c, alloc[c]))
        alloc[best] += inc
    out = categories.copy()
    out["allocated_budget"] = out.category.map(alloc)
    out["expected_margin_uplift"] = [gain(c, alloc[c]) for c in out.category]
    out["roi"] = out.expected_margin_uplift / out.allocated_budget.replace(0, np.nan) - 1
    return out
