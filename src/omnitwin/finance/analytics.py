"""Finance intelligence: margin model, P&L, cash flow, revenue-at-risk, ROI.

Revenue is observed (from orders). Costs are SYNTHETIC enterprise parameters
(Olist does not publish them), so profit figures are estimates under stated assumptions.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from omnitwin.data_engineering.enterprise_generator import EnterpriseParams


def cost_ratio_map(ent: EnterpriseParams, default: float = 0.58) -> dict[str, float]:
    m = {c.category: c.unit_cost_ratio for c in ent.categories}
    m["__default__"] = default
    return m


def pnl(fact: pd.DataFrame, ent: EnterpriseParams, freq: str = "MS") -> pd.DataFrame:
    """Estimated monthly P&L. Revenue observed; COGS, freight cost and opex synthetic."""
    ratios = cost_ratio_map(ent)
    f = fact.copy()
    f["cogs"] = f.price * f.category.map(ratios).fillna(ratios["__default__"])
    f["purchase_day"] = f.purchase_date.dt.normalize()
    days = f.groupby(pd.Grouper(key="purchase_date", freq=freq)).purchase_day.nunique()
    g = f.groupby(pd.Grouper(key="purchase_date", freq=freq)).agg(
        revenue=("revenue", "sum"),
        freight_revenue=("freight_value", "sum"),
        cogs=("cogs", "sum"),
        orders=("order_id", "nunique"),
    )
    scale = g.revenue / max(g.revenue.max(), 1)
    g["freight_cost"] = g.orders * ent.freight_cost_per_order
    g["opex"] = days.reindex(g.index).fillna(30) * ent.fixed_opex_per_day * (0.5 + 0.5 * scale)
    g["marketing"] = days.reindex(g.index).fillna(30) * ent.marketing_budget_per_day * (0.5 + 0.5 * scale)
    g["gross_profit"] = g.revenue - g.cogs
    g["operating_profit"] = g.gross_profit + g.freight_revenue - g.freight_cost - g.opex - g.marketing
    g["operating_margin"] = g.operating_profit / g.revenue.replace(0, np.nan)
    return g


def cost_breakdown(p: pd.DataFrame) -> pd.Series:
    return p[["cogs", "freight_cost", "opex", "marketing"]].sum().sort_values(ascending=False)


def revenue_at_risk(sim_revenue: np.ndarray, plan_revenue: float, alpha: float = 0.05) -> dict[str, float]:
    """Revenue-at-Risk from a simulated revenue distribution.

    RaR_alpha = plan - quantile_alpha(revenue). CVaR-style expected shortfall in the tail.
    """
    q = float(np.quantile(sim_revenue, alpha))
    tail = sim_revenue[sim_revenue <= q]
    return {
        "plan": plan_revenue,
        "p05_revenue": q,
        "revenue_at_risk": max(plan_revenue - q, 0.0),
        "expected_shortfall": max(plan_revenue - float(tail.mean()), 0.0) if len(tail) else 0.0,
        "prob_below_plan": float((sim_revenue < plan_revenue).mean()),
    }


def roi(delta_profit: float, investment: float) -> float:
    return float("nan") if investment <= 0 else delta_profit / investment
