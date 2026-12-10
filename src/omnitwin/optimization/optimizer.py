"""Decision optimization.

1. `optimize_inventory_lp` - OR-Tools (GLOP) linear program that allocates a limited
   purchasing budget and warehouse space across categories to maximise expected gross
   margin of covered demand, subject to minimum service-coverage constraints.

2. `optimize_strategy` - simulation-based optimisation over business levers (discount,
   marketing, safety-stock factor, delivery capacity). Candidates are screened with few
   replications and refined with more (successive halving), all under common random
   numbers. Objective = expected profit - risk_aversion * CVaR shortfall, subject to
   user constraints (service level, max stockout, budget, min profit). Returns feasible
   strategies, a Pareto front (profit vs fill rate vs downside risk) and trade-off notes.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from ortools.linear_solver import pywraplp

from omnitwin.data_engineering.enterprise_generator import EnterpriseParams
from omnitwin.digital_twin.scenario import ScenarioConfig
from omnitwin.scenario_engine.monte_carlo import run_monte_carlo


# ----------------------------------------------------------------- LP allocation
def optimize_inventory_lp(
    ent: EnterpriseParams,
    budget: float,
    storage_units: float,
    horizon_days: int = 30,
    min_coverage: float = 0.6,
    demand: dict[str, float] | None = None,
) -> pd.DataFrame:
    solver = pywraplp.Solver.CreateSolver("GLOP")
    if solver is None:
        raise RuntimeError("OR-Tools GLOP solver unavailable")
    x, rows = {}, []
    for c in ent.categories:
        d = (demand or {}).get(c.category, c.base_daily_demand) * horizon_days
        x[c.category] = solver.NumVar(0, d, c.category)
        rows.append((c, d))
    unit_cost = {c.category: c.unit_price * c.unit_cost_ratio for c, _ in rows}
    solver.Add(sum(unit_cost[k] * v for k, v in x.items()) <= budget)
    solver.Add(sum(x.values()) <= storage_units)
    for c, d in rows:
        solver.Add(x[c.category] >= min_coverage * d)
    solver.Maximize(sum((c.unit_price - unit_cost[c.category]) * x[c.category] for c, _ in rows))
    status = solver.Solve()
    feasible = status in (pywraplp.Solver.OPTIMAL, pywraplp.Solver.FEASIBLE)
    out = []
    for c, d in rows:
        q = x[c.category].solution_value() if feasible else 0.0
        out.append(
            {
                "category": c.category,
                "demand_horizon": d,
                "purchase_units": q,
                "coverage": q / d if d else 0,
                "unit_cost": unit_cost[c.category],
                "spend": q * unit_cost[c.category],
                "expected_margin": q * (c.unit_price - unit_cost[c.category]),
            }
        )
    df = pd.DataFrame(out)
    df.attrs.update(
        {
            "status": "OPTIMAL" if status == pywraplp.Solver.OPTIMAL else "FEASIBLE" if feasible else "INFEASIBLE",
            "budget": budget,
            "storage": storage_units,
            "objective": solver.Objective().Value() if feasible else float("nan"),
        }
    )
    return df


# ----------------------------------------------------------------- simulation optimisation
@dataclass
class Constraints:
    min_fill_rate: float = 0.90
    max_stockout_rate: float = 0.15
    min_on_time_rate: float = 0.85
    max_marketing_multiplier: float = 2.0
    max_discount: float = 0.4
    min_profit: float | None = None
    max_extra_delivery_capacity: float = 0.5


@dataclass
class StrategySearchSpace:
    discount: list[float] = field(default_factory=lambda: [0.0, 0.05, 0.10, 0.20, 0.30])
    marketing_multiplier: list[float] = field(default_factory=lambda: [0.5, 1.0, 1.5, 2.0])
    safety_stock_factor: list[float] = field(default_factory=lambda: [0.8, 1.0, 1.3, 1.6])
    delivery_capacity_multiplier: list[float] = field(default_factory=lambda: [1.0, 1.25])


@dataclass
class OptimizationResult:
    candidates: pd.DataFrame
    best: pd.Series | None
    pareto: pd.DataFrame
    baseline: pd.Series
    explanation: list[str]


def _cvar_shortfall(profits: np.ndarray, alpha: float = 0.1) -> float:
    q = np.quantile(profits, alpha)
    return float(profits.mean() - profits[profits <= q].mean())


def _evaluate(ent, base: ScenarioConfig, levers: dict, n_runs: int, seed: int, risk_aversion: float) -> dict:
    sc = base.model_copy(update=levers)
    mc = run_monte_carlo(ent, sc, n_runs=n_runs, base_seed=seed)
    r = mc.runs
    profit = r.profit.values  # capacity costs are charged inside the twin (engine.CAPACITY_COST_PER_SLOT)
    cvar = _cvar_shortfall(profit)
    return {
        **levers,
        "exp_profit": float(profit.mean()),
        "p05_profit": float(np.quantile(profit, 0.05)),
        "cvar_shortfall": cvar,
        "objective": float(profit.mean() - risk_aversion * cvar),
        "exp_revenue": float(r.revenue.mean()),
        "fill_rate": float(r.fill_rate.mean()),
        "stockout_rate": float(r.stockout_rate.mean()),
        "on_time_rate": float(r.on_time_rate.mean()),
        "satisfaction": float(r.avg_satisfaction.mean()),
        "n_runs": n_runs,
    }


def _feasible(row: dict, c: Constraints) -> tuple[bool, list[str]]:
    v = []
    if row["fill_rate"] < c.min_fill_rate:
        v.append(f"fill rate {row['fill_rate']:.1%} < {c.min_fill_rate:.0%}")
    if row["stockout_rate"] > c.max_stockout_rate:
        v.append(f"stockout {row['stockout_rate']:.1%} > {c.max_stockout_rate:.0%}")
    if row["on_time_rate"] < c.min_on_time_rate:
        v.append(f"on-time {row['on_time_rate']:.1%} < {c.min_on_time_rate:.0%}")
    if row["discount"] > c.max_discount + 1e-9:
        v.append("discount above limit")
    if row["marketing_multiplier"] > c.max_marketing_multiplier + 1e-9:
        v.append("marketing above budget")
    if row["delivery_capacity_multiplier"] - 1 > c.max_extra_delivery_capacity + 1e-9:
        v.append("capacity above limit")
    if c.min_profit is not None and row["exp_profit"] < c.min_profit:
        v.append("profit below target")
    return (not v), v


def pareto_front(df: pd.DataFrame, maximize=("exp_profit", "fill_rate", "p05_profit")) -> pd.DataFrame:
    vals = df[list(maximize)].values
    keep = []
    for i, v in enumerate(vals):
        dominated = np.any(np.all(vals >= v, axis=1) & np.any(vals > v, axis=1))
        keep.append(not dominated)
    return df[keep].sort_values("exp_profit", ascending=False)


def optimize_strategy(
    ent: EnterpriseParams,
    base: ScenarioConfig | None = None,
    constraints: Constraints | None = None,
    space: StrategySearchSpace | None = None,
    risk_aversion: float = 0.5,
    screen_runs: int = 8,
    final_runs: int = 30,
    keep_top: int = 6,
    seed: int = 101,
    max_candidates: int = 80,
) -> OptimizationResult:
    base = base or ScenarioConfig(name="optimisation-base", horizon_days=60)
    c = constraints or Constraints()
    sp = space or StrategySearchSpace()
    grid = [
        dict(zip(["discount", "marketing_multiplier", "safety_stock_factor", "delivery_capacity_multiplier"], g))
        for g in itertools.product(
            sp.discount, sp.marketing_multiplier, sp.safety_stock_factor, sp.delivery_capacity_multiplier
        )
    ]
    grid = [
        g
        for g in grid
        if g["discount"] <= c.max_discount + 1e-9
        and g["marketing_multiplier"] <= c.max_marketing_multiplier + 1e-9
        and g["delivery_capacity_multiplier"] - 1 <= c.max_extra_delivery_capacity + 1e-9
    ]
    rng = np.random.default_rng(seed)
    if len(grid) > max_candidates:
        grid = [grid[i] for i in rng.choice(len(grid), max_candidates, replace=False)]
    status_quo = {
        "discount": base.discount,
        "marketing_multiplier": base.marketing_multiplier,
        "safety_stock_factor": base.safety_stock_factor,
        "delivery_capacity_multiplier": base.delivery_capacity_multiplier,
    }
    if status_quo not in grid:
        grid.append(status_quo)
    # stage 1: screen
    screened = [_evaluate(ent, base, g, screen_runs, seed, risk_aversion) for g in grid]
    sdf = pd.DataFrame(screened)
    sdf["feasible"] = [_feasible(r, c)[0] for r in screened]
    ranked = sdf.sort_values(["feasible", "objective"], ascending=[False, False])
    finalists = ranked.head(keep_top).to_dict("records")
    # stage 2: refine finalists + status quo with more replications (same seeds => CRN)
    levers = ["discount", "marketing_multiplier", "safety_stock_factor", "delivery_capacity_multiplier"]
    pool = {tuple(f[k] for k in levers): {k: f[k] for k in levers} for f in finalists}
    pool[tuple(status_quo[k] for k in levers)] = status_quo
    final = []
    for lv in pool.values():
        r = _evaluate(ent, base, lv, final_runs, seed + 1, risk_aversion)
        ok, why = _feasible(r, c)
        r["feasible"], r["violations"] = ok, "; ".join(why)
        r["is_status_quo"] = lv == status_quo
        final.append(r)
    fdf = pd.DataFrame(final).sort_values(["feasible", "objective"], ascending=[False, False]).reset_index(drop=True)
    baseline = fdf[fdf.is_status_quo].iloc[0]
    feas = fdf[fdf.feasible]
    best = feas.iloc[0] if len(feas) else None
    pf = pareto_front(feas) if len(feas) else feas
    expl = (
        explain(best, baseline, c, fdf)
        if best is not None
        else ["No candidate satisfied all constraints; relax service-level or budget constraints."]
    )
    sdf["stage"] = "screen"
    fdf["stage"] = "final"
    return OptimizationResult(pd.concat([sdf, fdf], ignore_index=True), best, pf, baseline, expl)


def explain(best: pd.Series, baseline: pd.Series, c: Constraints, final: pd.DataFrame) -> list[str]:
    out = [
        (
            f"Recommended levers: discount {best.discount:.0%}, marketing x{best.marketing_multiplier:.2f}, "
            f"safety-stock factor x{best.safety_stock_factor:.2f}, delivery capacity x{best.delivery_capacity_multiplier:.2f}."
        ),
        (
            f"Expected profit {best.exp_profit:,.0f} vs status quo {baseline.exp_profit:,.0f} "
            f"({best.exp_profit - baseline.exp_profit:+,.0f}); 5th-percentile profit {best.p05_profit:,.0f} "
            f"vs {baseline.p05_profit:,.0f}."
        ),
        (
            f"Service: fill rate {best.fill_rate:.1%} (min {c.min_fill_rate:.0%}), stockout rate "
            f"{best.stockout_rate:.1%} (max {c.max_stockout_rate:.0%}), on-time {best.on_time_rate:.1%}."
        ),
    ]
    if not bool(baseline.feasible):
        out.insert(
            1,
            f"The status quo violates constraints ({baseline.violations}), so it cannot be kept even "
            "though its raw expected profit may be higher.",
        )
    infeasible = final[~final.feasible]
    if len(infeasible):
        top = infeasible.sort_values("exp_profit", ascending=False).iloc[0]
        if top.exp_profit > best.exp_profit:
            out.append(f"A higher-profit option ({top.exp_profit:,.0f}) was rejected because: {top.violations}.")
    if best.discount > 0:
        out.append(
            "Discount gains rely on an assumed price elasticity (observational, not causal); "
            "validate with a controlled pricing test before rollout."
        )
    out.append(
        "All figures are simulated outcomes from the digital twin (common random numbers), not verified "
        "financial results."
    )
    return out
