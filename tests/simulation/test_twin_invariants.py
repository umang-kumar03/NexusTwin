"""Business invariants of the digital twin (the spec's required invariants)."""

import numpy as np
import pandas as pd
import pytest

from omnitwin.digital_twin.engine import EnterpriseTwin, simulate
from omnitwin.digital_twin.scenario import Outage, ScenarioConfig
from omnitwin.optimization.optimizer import Constraints, StrategySearchSpace, optimize_strategy
from omnitwin.scenario_engine.monte_carlo import compare, run_monte_carlo

SHOCK = ScenarioConfig(
    name="stress",
    horizon_days=60,
    demand_growth=1.5,
    inventory_multiplier=0.3,
    supplier_failure_multiplier=5,
    outages=[Outage(target="WAREHOUSE", start_day=10, duration_days=3)],
)


@pytest.mark.parametrize("sc", [ScenarioConfig(horizon_days=60), SHOCK])
def test_inventory_never_negative_and_conservation(ent, sc):
    twin = EnterpriseTwin(ent, sc, seed=3)
    r = twin.run()
    assert (r.daily.inventory_units >= -1e-9).all()
    assert all(c.level >= 0 for c in twin.stock.values())
    k = r.kpis
    # every demanded unit is fulfilled, lost, or still waiting (no unit created or destroyed)
    assert np.isclose(k["demand_units"], k["fulfilled_units"] + k["lost_units"] + k["ending_backlog_units"])
    assert (r.daily.fulfilled_units <= r.daily.demand_units.cumsum() + 1e-6).all()


def test_orders_never_exceed_capacity(ent):
    r = simulate(ent, SHOCK, seed=4)
    assert (r.daily.orders_picked <= ent.warehouse_capacity_per_day + 1e-6).all()
    assert (r.daily.orders_shipped <= ent.delivery_capacity_per_day + 1e-6).all()
    assert (r.daily.warehouse_util <= 1 + 1e-9).all()


def test_warehouse_shutdown_stops_picking(ent):
    r = simulate(ent, SHOCK, seed=5)
    assert (r.daily.orders_picked.iloc[10:13] == 0).all()


def test_financials_are_consistent(ent):
    r = simulate(ent, ScenarioConfig(horizon_days=45), seed=6)
    d = r.daily
    profit = d.revenue - d.cogs - d.freight_cost - d.holding_cost - d.marketing - d.opex
    assert np.allclose(profit, d.profit)
    assert np.allclose(ent.initial_cash + d.profit.cumsum(), d.cash)
    assert np.isclose(r.kpis["profit"], d.profit.sum())


def test_identical_seeds_reproduce(ent):
    a = simulate(ent, SHOCK, seed=11)
    b = simulate(ent, SHOCK, seed=11)
    pd.testing.assert_frame_equal(a.daily, b.daily)
    assert a.kpis == b.kpis
    assert simulate(ent, SHOCK, seed=12).kpis["revenue"] != a.kpis["revenue"]


def test_common_random_numbers_give_zero_self_difference(ent):
    sc = ScenarioConfig(horizon_days=30)
    a = run_monte_carlo(ent, sc, 5, base_seed=1)
    b = run_monte_carlo(ent, sc, 5, base_seed=1)
    c = compare(a, b)
    assert np.allclose(c.mean_diff, 0)
    with pytest.raises(ValueError):
        compare(a, run_monte_carlo(ent, sc, 5, base_seed=2))


def test_levers_move_kpis_in_expected_direction(ent):
    base = run_monte_carlo(ent, ScenarioConfig(horizon_days=45), 8, base_seed=3).runs.mean(numeric_only=True)
    disc = run_monte_carlo(ent, ScenarioConfig(horizon_days=45, discount=0.3), 8, base_seed=3).runs.mean(
        numeric_only=True
    )
    out = run_monte_carlo(
        ent,
        ScenarioConfig(
            horizon_days=45, outages=[Outage(target=s.supplier, start_day=0, duration_days=45) for s in ent.suppliers]
        ),
        8,
        base_seed=3,
    ).runs.mean(numeric_only=True)
    assert disc.demand_units > base.demand_units
    assert disc.profit < base.profit  # 30% discount is unprofitable under the default elasticity
    assert out.fill_rate < base.fill_rate  # all suppliers down -> service collapses
    assert out.supplier_down_days >= 45 * len(ent.suppliers) - 1


def test_scenario_validation_rejects_bad_input():
    with pytest.raises(Exception):
        ScenarioConfig(discount=0.95)
    with pytest.raises(Exception):
        ScenarioConfig(horizon_days=30, outages=[Outage(target="SUP-A", start_day=40, duration_days=2)])


def test_optimized_strategies_satisfy_declared_constraints(ent):
    cons = Constraints(
        min_fill_rate=0.92,
        max_stockout_rate=0.12,
        min_on_time_rate=0.85,
        max_discount=0.1,
        max_marketing_multiplier=1.5,
    )
    space = StrategySearchSpace(
        discount=[0.0, 0.1, 0.3],
        marketing_multiplier=[1.0, 1.5, 2.0],
        safety_stock_factor=[1.0, 1.3],
        delivery_capacity_multiplier=[1.0],
    )
    res = optimize_strategy(
        ent, ScenarioConfig(horizon_days=40), cons, space, screen_runs=3, final_runs=6, keep_top=3, seed=9
    )
    final = res.candidates[res.candidates.stage == "final"]
    assert final.discount.max() <= 0.1 and final.marketing_multiplier.max() <= 1.5
    if res.best is not None:
        b = res.best
        assert b.fill_rate >= 0.92 and b.stockout_rate <= 0.12 and b.on_time_rate >= 0.85
        assert b.feasible
    for _, r in res.pareto.iterrows():
        assert r.feasible
