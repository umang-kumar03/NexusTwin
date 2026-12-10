"""Monte Carlo scenario engine with common random numbers and paired comparison."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from omnitwin.common.provenance import Provenance
from omnitwin.data_engineering.enterprise_generator import EnterpriseParams
from omnitwin.digital_twin.engine import simulate
from omnitwin.digital_twin.scenario import ScenarioConfig

KEY_KPIS = [
    "revenue",
    "profit",
    "fill_rate",
    "on_time_rate",
    "stockout_rate",
    "lost_sales_value",
    "avg_satisfaction",
    "avg_delivery_days",
    "min_cash",
    "operating_cost",
    "warehouse_util",
    "delivery_util",
    "supplier_down_days",
    "operating_margin",
]


@dataclass
class MonteCarloResult:
    scenario: ScenarioConfig
    runs: pd.DataFrame  # one row per replication (seed)
    daily_mean: pd.DataFrame  # mean daily trajectories
    daily_p10: pd.DataFrame
    daily_p90: pd.DataFrame
    category: pd.DataFrame  # mean per-category results
    seeds: list[int]
    provenance: str = Provenance.SIMULATED.value

    def summary(self) -> pd.DataFrame:
        r = self.runs[KEY_KPIS]
        return pd.DataFrame(
            {"mean": r.mean(), "p05": r.quantile(0.05), "p50": r.median(), "p95": r.quantile(0.95), "std": r.std()}
        )

    def scenario_cases(self, kpi: str = "profit") -> dict[str, float]:
        v = self.runs[kpi]
        return {
            "worst_case_p05": float(v.quantile(0.05)),
            "expected": float(v.mean()),
            "best_case_p95": float(v.quantile(0.95)),
        }


def run_monte_carlo(
    ent: EnterpriseParams, scenario: ScenarioConfig, n_runs: int = 60, base_seed: int = 42, start_date="2018-09-01"
) -> MonteCarloResult:
    seeds = [base_seed * 1000 + i for i in range(n_runs)]
    rows, dailies, cats = [], [], []
    for s in seeds:
        r = simulate(ent, scenario, seed=s, start_date=start_date)
        rows.append({"seed": s, **r.kpis})
        dailies.append(r.daily)
        cats.append(r.category)
    runs = pd.DataFrame(rows)
    stack = np.stack([d.values for d in dailies])
    idx, cols = dailies[0].index, dailies[0].columns
    flat = stack.reshape(n_runs, -1)
    present = ~np.isnan(flat).all(axis=0)
    moments = np.full((3, flat.shape[1]), np.nan)
    moments[0, present] = np.nanmean(flat[:, present], axis=0)
    moments[1:, present] = np.nanquantile(flat[:, present], [0.10, 0.90], axis=0)
    mean, p10, p90 = (pd.DataFrame(values.reshape(len(idx), len(cols)), index=idx, columns=cols) for values in moments)
    cat = pd.concat(cats).groupby(level=0).mean(numeric_only=True)
    return MonteCarloResult(scenario, runs, mean, p10, p90, cat, seeds)


def compare(base: MonteCarloResult, alt: MonteCarloResult, kpis: list[str] | None = None) -> pd.DataFrame:
    """Paired differences (alt - base) over identical seeds => tighter confidence intervals."""
    if base.seeds != alt.seeds:
        raise ValueError("Scenarios must share seeds for a paired (common-random-number) comparison")
    kpis = kpis or KEY_KPIS
    rows = []
    for k in kpis:
        diff = alt.runs[k].values - base.runs[k].values
        n = len(diff)
        se = diff.std(ddof=1) / np.sqrt(n) if n > 1 else float("nan")
        rows.append(
            {
                "kpi": k,
                "baseline_mean": base.runs[k].mean(),
                "scenario_mean": alt.runs[k].mean(),
                "mean_diff": diff.mean(),
                "ci95_low": diff.mean() - 1.96 * se,
                "ci95_high": diff.mean() + 1.96 * se,
                "prob_scenario_better": float(
                    (diff > 0).mean()
                    if k
                    not in {
                        "stockout_rate",
                        "lost_sales_value",
                        "avg_delivery_days",
                        "operating_cost",
                        "supplier_down_days",
                    }
                    else (diff < 0).mean()
                ),
            }
        )
    return pd.DataFrame(rows).set_index("kpi")


def department_health(kpis: dict[str, float] | pd.Series, baseline: dict[str, float] | None = None) -> dict[str, float]:
    """0-100 health scores per department from simulated KPIs (transparent formulas)."""
    k = dict(kpis)
    b = dict(baseline) if baseline is not None else k

    def clip(x):
        return float(np.clip(x, 0, 100))

    return {
        "Sales": clip(100 * k["revenue"] / max(b["revenue"], 1) * k["fill_rate"]),
        "Finance": clip(50 + 250 * k.get("operating_margin", 0)),
        "Inventory": clip(100 * k["fill_rate"] - 150 * k["stockout_rate"]),
        "Logistics": clip(100 * k["on_time_rate"] - 40 * max(k["delivery_util"] - 0.85, 0)),
        "Customers": clip((k["avg_satisfaction"] - 1) / 4 * 100),
        "Suppliers": clip(100 - 2.5 * k["supplier_down_days"]),
        "Warehouse": clip(100 - 120 * max(k["warehouse_util"] - 0.8, 0)),
        "Marketing": clip(100 * min(k["revenue"] / max(b["revenue"], 1), 1.2) / 1.2),
    }
