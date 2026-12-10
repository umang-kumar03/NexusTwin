import numpy as np
import pandas as pd
import pytest

from omnitwin.customers.analytics import lexicon_sentiment, rfm, segment
from omnitwin.finance.analytics import pnl, revenue_at_risk
from omnitwin.inventory.analytics import eoq, policy_table, safety_stock, stockout_probability, supplier_dependency
from omnitwin.marketing.analytics import (allocate_budget, breakeven_discount, discount_demand_multiplier,
                                          marketing_demand_multiplier)
from omnitwin.optimization.optimizer import optimize_inventory_lp


def test_safety_stock_formula():
    # z(0.95)=1.6449; sqrt(4*2^2 + 10^2*1^2) = sqrt(116)
    assert np.isclose(safety_stock(10, 2, 4, 1, 0.95), 1.644854 * np.sqrt(116), rtol=1e-4)
    assert safety_stock(10, 2, 4, 0, 0.99) > safety_stock(10, 2, 4, 0, 0.9)


def test_eoq_and_stockout_probability():
    assert np.isclose(eoq(1000, 50, 2), np.sqrt(50000))
    assert stockout_probability(100, 10, 3, 5) < stockout_probability(40, 10, 3, 5)


def test_policy_table_flags(ent):
    pol = policy_table(ent, stock_override={ent.categories[0].category: 0.0})
    row = pol[pol.category == ent.categories[0].category].iloc[0]
    assert row.status == "REORDER NOW" and row.recommended_order_qty > 0
    assert (pol.safety_stock >= 0).all()


def test_pnl_is_internally_consistent(data):
    p = pnl(data.fact, data.enterprise)
    recomputed = p.gross_profit + p.freight_revenue - p.freight_cost - p.opex - p.marketing
    assert np.allclose(recomputed, p.operating_profit)
    assert np.allclose(p.gross_profit, p.revenue - p.cogs)
    assert np.isclose(p.revenue.sum(), data.fact.revenue.sum())


def test_revenue_at_risk():
    sims = np.arange(1, 101, dtype=float)
    r = revenue_at_risk(sims, plan_revenue=50.0, alpha=0.05)
    assert r["p05_revenue"] == pytest.approx(np.quantile(sims, 0.05))
    assert r["revenue_at_risk"] == pytest.approx(50 - np.quantile(sims, 0.05))
    assert 0 <= r["prob_below_plan"] <= 1


def test_marketing_response_curves():
    assert discount_demand_multiplier(0.0) == 1.0
    assert discount_demand_multiplier(0.3, -1.6) > 1.0
    assert marketing_demand_multiplier(0.0) == 1.0
    assert marketing_demand_multiplier(0.2) - marketing_demand_multiplier(0.1) < \
        marketing_demand_multiplier(0.1) - marketing_demand_multiplier(0.0)  # diminishing returns
    assert breakeven_discount(0.9, -1.6) < breakeven_discount(0.3, -3.0)


def test_budget_allocation_spends_exactly_the_budget():
    cats = pd.DataFrame({"category": ["a", "b", "c"], "daily_revenue": [1000, 500, 100], "margin_rate": [.4, .4, .4]})
    out = allocate_budget(cats, 200, steps=40)
    assert np.isclose(out.allocated_budget.sum(), 200)
    assert out.set_index("category").allocated_budget["a"] >= out.set_index("category").allocated_budget["c"]


def test_lp_satisfies_constraints(ent):
    lp = optimize_inventory_lp(ent, budget=20000, storage_units=800, horizon_days=30, min_coverage=0.2)
    assert lp.attrs["status"] == "OPTIMAL"
    assert lp.spend.sum() <= 20000 + 1e-6
    assert lp.purchase_units.sum() <= 800 + 1e-6
    assert (lp.coverage >= 0.2 - 1e-9).all() and (lp.coverage <= 1 + 1e-9).all()


def test_lp_reports_infeasible(ent):
    lp = optimize_inventory_lp(ent, budget=1.0, storage_units=10, min_coverage=0.9)
    assert lp.attrs["status"] == "INFEASIBLE"


def test_segmentation_and_sentiment(data):
    s = segment(rfm(data.fact), k=4)
    assert s.segment.notna().all() and s.cluster.nunique() == 4
    assert lexicon_sentiment("otimo produto, recomendo") > 0
    assert lexicon_sentiment("atraso na entrega, pessimo") < 0
    assert np.isnan(lexicon_sentiment(None))


def test_supplier_dependency_shares_sum_to_one(ent):
    dep = supplier_dependency(ent)
    assert np.isclose(dep.revenue_share.sum(), 1.0)
