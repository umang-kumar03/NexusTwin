"""Inventory intelligence: safety stock, reorder points, EOQ, stockout risk.

Inventory positions are SYNTHETIC (Olist publishes no stock data). Demand inputs come
from the forecasting engine (estimated). Formulas are standard textbook inventory theory.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from omnitwin.data_engineering.enterprise_generator import EnterpriseParams


def safety_stock(mu_d: float, sd_d: float, lead_mean: float, lead_sd: float, service: float) -> float:
    """SS = z * sqrt(L * sd_d^2 + mu_d^2 * sd_L^2) (demand and lead-time uncertainty)."""
    z = stats.norm.ppf(service)
    return float(z * np.sqrt(lead_mean * sd_d**2 + (mu_d**2) * lead_sd**2))


def eoq(annual_demand: float, order_cost: float, unit_holding_cost_year: float) -> float:
    return float(np.sqrt(2 * annual_demand * order_cost / max(unit_holding_cost_year, 1e-9)))


def stockout_probability(stock: float, mu: float, sd: float, days: float) -> float:
    """P(demand over `days` > stock) with normal approximation."""
    m, s = mu * days, max(sd * np.sqrt(days), 1e-9)
    return float(1 - stats.norm.cdf(stock, m, s))


def policy_table(
    ent: EnterpriseParams,
    forecast: pd.DataFrame | None = None,
    service: float = 0.95,
    order_cost: float = 150.0,
    stock_override: dict[str, float] | None = None,
) -> pd.DataFrame:
    rows = []
    for c in ent.categories:
        mu = c.base_daily_demand
        if forecast is not None and len(forecast):
            f = forecast[forecast.category == c.category]
            if len(f):
                mu = float(f.yhat.head(14).mean())
        sd = c.demand_cv * mu
        lsd = c.lead_time_cv * c.lead_time_mean
        ss = safety_stock(mu, sd, c.lead_time_mean, lsd, service)
        rop = mu * c.lead_time_mean + ss
        stock = (stock_override or {}).get(c.category, c.initial_stock)
        q = eoq(mu * 365, order_cost, c.unit_price * c.unit_cost_ratio * c.holding_cost_rate * 365)
        cover = stock / max(mu, 1e-9)
        p_so = stockout_probability(stock, mu, sd, c.lead_time_mean)
        status = "REORDER NOW" if stock <= rop else "OVERSTOCK" if cover > 60 else "HEALTHY"
        rows.append(
            {
                "category": c.category,
                "supplier": c.supplier,
                "forecast_daily": mu,
                "stock": stock,
                "days_of_cover": cover,
                "safety_stock": ss,
                "reorder_point": rop,
                "eoq": q,
                "stockout_prob_lead_time": p_so,
                "status": status,
                "recommended_order_qty": max(rop + q - stock, 0) if stock <= rop else 0.0,
            }
        )
    return pd.DataFrame(rows)


def supplier_dependency(ent: EnterpriseParams) -> pd.DataFrame:
    rev = {c.category: c.base_daily_demand * c.unit_price for c in ent.categories}
    tot = sum(rev.values()) or 1.0
    rows = []
    for s in ent.suppliers:
        share = sum(rev[c] for c in s.categories) / tot
        rows.append(
            {
                "supplier": s.supplier,
                "categories": len(s.categories),
                "revenue_share": share,
                "failure_rate_per_day": s.failure_rate_per_day,
                "mean_outage_days": s.mean_outage_days,
                "annual_outage_prob": 1 - (1 - s.failure_rate_per_day) ** 365,
                "expected_revenue_exposure_per_year": share * tot * 365 * s.failure_rate_per_day * s.mean_outage_days,
            }
        )
    return pd.DataFrame(rows).sort_values("revenue_share", ascending=False)
