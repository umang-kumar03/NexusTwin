"""SYNTHETIC enterprise parameters that the Olist data does not contain.

Olist publishes orders, not costs, inventory, suppliers or capacities. To build a
digital twin we need those, so they are generated here from a seed and *calibrated
to the observed demand* (e.g. warehouse capacity is set relative to observed peak
daily orders). Everything returned carries Provenance.SYNTHETIC_ENTERPRISE.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

import numpy as np
import pandas as pd

from omnitwin.common.provenance import Provenance


@dataclass
class CategoryParams:
    category: str
    unit_price: float  # observed median price (from data)
    unit_cost_ratio: float  # synthetic: COGS / price
    holding_cost_rate: float  # synthetic: per unit per day as share of cost
    base_daily_demand: float  # observed mean daily units (recent window)
    demand_cv: float  # observed coefficient of variation of daily units
    supplier: str
    lead_time_mean: float  # synthetic days
    lead_time_cv: float
    initial_stock: float
    reorder_point: float
    order_up_to: float


@dataclass
class SupplierParams:
    supplier: str
    capacity_per_day: float  # synthetic units/day the supplier can ship
    failure_rate_per_day: float  # synthetic probability that an outage starts on a day
    mean_outage_days: float
    categories: list[str] = field(default_factory=list)


@dataclass
class EnterpriseParams:
    categories: list[CategoryParams]
    suppliers: list[SupplierParams]
    warehouse_capacity_per_day: float  # orders picked per day
    delivery_capacity_per_day: float  # orders the carriers can take per day
    fixed_opex_per_day: float
    freight_cost_per_order: float
    marketing_budget_per_day: float
    initial_cash: float
    promised_delivery_days: float
    base_delivery_days: float
    provenance: str = Provenance.SYNTHETIC_ENTERPRISE.value
    delivery_profile: tuple[tuple[float, float], ...] = ()
    delivery_regions: tuple[str, ...] = ()

    def to_frames(self) -> dict[str, pd.DataFrame]:
        return {
            "categories": pd.DataFrame([asdict(c) for c in self.categories]),
            "suppliers": pd.DataFrame([{**asdict(s), "categories": ",".join(s.categories)} for s in self.suppliers]),
            "global": pd.DataFrame(
                [
                    {
                        k: v
                        for k, v in asdict(self).items()
                        if k not in {"categories", "suppliers", "delivery_profile", "delivery_regions"}
                    }
                ]
            ),
        }


def generate_enterprise_params(
    daily_cat: pd.DataFrame, price_by_cat: pd.Series, delivery_days: float, seed: int = 42, recent_days: int = 120
) -> EnterpriseParams:
    """Build enterprise parameters calibrated to observed demand.

    daily_cat: index = date, columns = categories, values = units sold per day.
    price_by_cat: median unit price per category (observed).
    delivery_days: observed median purchase->delivery days.
    """
    rng = np.random.default_rng(seed)
    recent = daily_cat.tail(recent_days)
    cats = list(daily_cat.columns)
    n_sup = max(2, min(5, len(cats) // 2))
    sup_names = [f"SUP-{chr(65 + i)}" for i in range(n_sup)]
    # concentrated sourcing: the first supplier serves more categories (dependency risk)
    assign = rng.choice(n_sup, size=len(cats), p=np.linspace(2, 1, n_sup) / np.linspace(2, 1, n_sup).sum())
    cat_params = []
    for i, c in enumerate(cats):
        mu = float(max(recent[c].mean(), 0.5))
        cv = float(np.clip(recent[c].std() / mu if mu > 0 else 1.0, 0.2, 2.0))
        lt = float(rng.uniform(4, 12))
        safety = 1.65 * cv * mu * np.sqrt(lt)
        rop = mu * lt + safety
        cat_params.append(
            CategoryParams(
                category=c,
                unit_price=float(price_by_cat.get(c, 100.0)),
                unit_cost_ratio=float(rng.uniform(0.48, 0.66)),
                holding_cost_rate=0.0008,
                base_daily_demand=mu,
                demand_cv=cv,
                supplier=sup_names[assign[i]],
                lead_time_mean=lt,
                lead_time_cv=float(rng.uniform(0.15, 0.35)),
                initial_stock=float(rop + mu * 14),
                reorder_point=float(rop),
                order_up_to=float(rop + mu * 21),
            )
        )
    suppliers = []
    for j, s in enumerate(sup_names):
        served = [cp for cp in cat_params if cp.supplier == s]
        dem = sum(cp.base_daily_demand for cp in served) or 1.0
        suppliers.append(
            SupplierParams(
                supplier=s,
                capacity_per_day=float(dem * rng.uniform(1.6, 2.4)),
                failure_rate_per_day=float(rng.uniform(0.002, 0.007)),
                mean_outage_days=float(rng.uniform(4, 10)),
                categories=[cp.category for cp in served],
            )
        )
    # orders/day: items per order ~1.15 in Olist-like data
    mean_orders = float(recent.sum(axis=1).mean() / 1.15)
    peak_orders = float(recent.sum(axis=1).quantile(0.95) / 1.15)
    total_rev = sum(cp.base_daily_demand * cp.unit_price for cp in cat_params)
    return EnterpriseParams(
        categories=cat_params,
        suppliers=suppliers,
        warehouse_capacity_per_day=max(peak_orders * 1.25, mean_orders * 1.4),
        delivery_capacity_per_day=max(peak_orders * 1.2, mean_orders * 1.35),
        fixed_opex_per_day=0.12 * total_rev,
        freight_cost_per_order=18.0,
        marketing_budget_per_day=0.03 * total_rev,
        initial_cash=30 * total_rev,
        promised_delivery_days=float(delivery_days + 9.0),
        base_delivery_days=float(delivery_days),
    )
