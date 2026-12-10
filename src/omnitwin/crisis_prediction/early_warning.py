"""Future-crisis prediction.

Two complementary layers:

1. Forward risk from the digital twin (Monte Carlo): for each crisis type, the
   probability that a threshold is breached within the horizon, the expected first
   breach day (failure horizon), and the revenue/profit exposure. Probabilities are
   simulation frequencies under stated assumptions.

2. Learned early-warning classifier ("learn from historical failures"): many
   simulated histories with random disruptions are generated; for each day we build
   leading indicators from the PAST 14 days and label whether a crisis (fill rate
   < 85% over the next 14 days) occurs. A gradient-boosting classifier is trained on
   older histories and evaluated on held-out histories (AUC, Brier, lead time).
   Because the training histories are simulated, metrics measure detection within the
   twin, not proven real-world accuracy.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import brier_score_loss, roc_auc_score

from omnitwin.data_engineering.enterprise_generator import EnterpriseParams
from omnitwin.digital_twin.engine import simulate
from omnitwin.digital_twin.scenario import Outage, ScenarioConfig
from omnitwin.scenario_engine.monte_carlo import MonteCarloResult

CRISIS_RULES = {
    # name: (daily column, comparator, threshold, affected departments, description)
    "inventory_shortage": ("stockout_categories", ">=", 2, ["Inventory", "Sales"], "2+ categories out of stock"),
    "delivery_disruption": ("on_time_rate", "<", 0.85, ["Logistics", "Customers"], "on-time rate below 85%"),
    "customer_dissatisfaction": ("satisfaction", "<", 3.9, ["Customers", "Sales"], "satisfaction below 3.9/5"),
    "operational_bottleneck": ("warehouse_util", ">", 0.97, ["Warehouse", "Logistics"], "warehouse >97% utilised"),
    "supplier_failure": ("suppliers_down", ">=", 1, ["Suppliers", "Inventory"], "at least one supplier down"),
    "financial_loss": ("profit", "<", 0.0, ["Finance"], "daily operating loss"),
}


def _breach(series: np.ndarray, op: str, thr: float) -> np.ndarray:
    return {"<": series < thr, ">": series > thr, ">=": series >= thr}[op]


def forward_risk(
    ent: EnterpriseParams, scenario: ScenarioConfig, n_runs: int = 40, seed: int = 7, min_consecutive: int = 3
) -> pd.DataFrame:
    """Probability each crisis occurs (>= `min_consecutive` consecutive breach days)."""
    hits = {k: [] for k in CRISIS_RULES}
    first = {k: [] for k in CRISIS_RULES}
    revenue = []
    for i in range(n_runs):
        r = simulate(ent, scenario, seed=seed * 1000 + i)
        d = r.daily
        revenue.append(r.kpis["revenue"])
        for k, (col, op, thr, _, _) in CRISIS_RULES.items():
            b = _breach(d[col].fillna(1.0 if col == "on_time_rate" else 0).values, op, thr)
            run = np.convolve(b.astype(int), np.ones(min_consecutive, dtype=int), "valid") >= min_consecutive
            hit = bool(run.any())
            hits[k].append(hit)
            first[k].append(int(np.argmax(run)) if hit else np.nan)
    rows = []
    for k, (col, op, thr, depts, desc) in CRISIS_RULES.items():
        p = float(np.mean(hits[k]))
        n = len(hits[k])
        se = np.sqrt(p * (1 - p) / n)
        sev = "CRITICAL" if p >= 0.6 else "HIGH" if p >= 0.3 else "MEDIUM" if p >= 0.1 else "LOW"
        rows.append(
            {
                "crisis": k,
                "description": desc,
                "probability": p,
                "ci95_low": max(p - 1.96 * se, 0),
                "ci95_high": min(p + 1.96 * se, 1),
                "expected_first_day": float(np.nanmean(first[k])) if any(hits[k]) else np.nan,
                "severity": sev,
                "affected_departments": ", ".join(depts),
            }
        )
    df = pd.DataFrame(rows).sort_values("probability", ascending=False)
    p_multi = np.mean([sum(hits[k][i] for k in CRISIS_RULES) >= 2 for i in range(n_runs)])
    df.attrs["prob_multiple_simultaneous"] = float(p_multi)
    df.attrs["n_runs"] = n_runs
    return df


def risk_from_mc(mc: MonteCarloResult, plan_revenue: float) -> dict[str, float]:
    r = mc.runs
    return {
        "prob_revenue_below_plan": float((r.revenue < plan_revenue).mean()),
        "prob_loss": float((r.profit < 0).mean()),
        "prob_fill_below_90": float((r.fill_rate < 0.9).mean()),
        "prob_on_time_below_90": float((r.on_time_rate < 0.9).mean()),
    }


# ----------------------------------------------------------------------- learned model
INDICATORS = [
    "fill_14",
    "fill_7",
    "fill_trend",
    "stockout_mean_7",
    "inv_cover_trend",
    "on_time_7",
    "util_7",
    "sat_7",
    "sat_trend",
    "sup_down_7",
    "backlog_ratio_7",
]


def _indicators(daily: pd.DataFrame) -> pd.DataFrame:
    d = daily
    dem = d.demand_units.replace(0, np.nan)
    fill = (d.fulfilled_units / dem).clip(0, 1.5)
    inv_cover = d.inventory_units / d.demand_units.rolling(7, min_periods=1).mean().replace(0, np.nan)
    f = pd.DataFrame(index=d.index)
    f["fill_14"] = fill.rolling(14, min_periods=7).mean()
    f["fill_7"] = fill.rolling(7, min_periods=4).mean()
    f["fill_trend"] = f.fill_7 - f.fill_14
    f["stockout_mean_7"] = d.stockout_categories.rolling(7, min_periods=3).mean()
    f["inv_cover_trend"] = inv_cover.rolling(7, min_periods=3).mean().pct_change(7)
    f["on_time_7"] = d.on_time_rate.rolling(7, min_periods=3).mean()
    f["util_7"] = d.warehouse_util.rolling(7, min_periods=3).mean()
    f["sat_7"] = d.satisfaction.rolling(7, min_periods=3).mean()
    f["sat_trend"] = f.sat_7 - d.satisfaction.rolling(21, min_periods=7).mean()
    f["sup_down_7"] = d.suppliers_down.rolling(7, min_periods=3).mean()
    f["backlog_ratio_7"] = (d.backlog_units / dem).rolling(7, min_periods=3).mean()
    return f.replace([np.inf, -np.inf], np.nan)


def _labels(daily: pd.DataFrame, lookahead: int = 14, threshold: float = 0.85) -> pd.Series:
    dem = daily.demand_units[::-1].rolling(lookahead, min_periods=lookahead).sum()[::-1].shift(-1)
    ful = daily.fulfilled_units[::-1].rolling(lookahead, min_periods=lookahead).sum()[::-1].shift(-1)
    return (ful / dem < threshold).astype(float).where(dem.notna())


def random_disruption_scenario(rng: np.random.Generator, ent: EnterpriseParams, horizon: int) -> ScenarioConfig:
    outs = []
    if rng.random() < 0.6:
        s = ent.suppliers[int(rng.integers(len(ent.suppliers)))].supplier
        outs.append(
            Outage(target=s, start_day=int(rng.integers(20, horizon - 20)), duration_days=int(rng.integers(5, 35)))
        )
    if rng.random() < 0.2:
        outs.append(
            Outage(
                target="WAREHOUSE", start_day=int(rng.integers(20, horizon - 10)), duration_days=int(rng.integers(2, 6))
            )
        )
    return ScenarioConfig(
        name="history",
        horizon_days=horizon,
        outages=outs,
        demand_growth=float(rng.choice([0, 0, 0.3, 0.8, 1.5])),
        discount=float(rng.choice([0, 0, 0.1, 0.2])),
        inventory_multiplier=float(rng.uniform(0.6, 1.3)),
    )


def simulate_histories(
    ent: EnterpriseParams, n_histories: int = 120, horizon: int = 120, seed: int = 11
) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    frames = []
    for h in range(n_histories):
        sc = random_disruption_scenario(rng, ent, horizon)
        r = simulate(ent, sc, seed=seed * 10000 + h)
        f = _indicators(r.daily)
        f["label"] = _labels(r.daily)
        f["history"] = h
        f["day"] = np.arange(len(f))
        f["crisis_now"] = (r.daily.fulfilled_units / r.daily.demand_units.replace(0, np.nan)).rolling(14).mean() < 0.85
        frames.append(f)
    return pd.concat(frames, ignore_index=True)


@dataclass
class EarlyWarningModel:
    model: CalibratedClassifierCV
    metrics: dict[str, float]

    def predict_proba(self, daily: pd.DataFrame) -> pd.Series:
        f = _indicators(daily)[INDICATORS]
        return pd.Series(self.model.predict_proba(f)[:, 1], index=daily.index)


def train_early_warning(
    ent: EnterpriseParams, n_histories: int = 120, horizon: int = 120, seed: int = 11
) -> tuple[EarlyWarningModel, pd.DataFrame]:
    data = simulate_histories(ent, n_histories, horizon, seed).dropna(subset=["label"])
    data = data[data.day >= 21]
    cut = int(n_histories * 0.7)  # split by history => no leakage between train and test
    tr, te = data[data.history < cut], data[data.history >= cut]
    base = HistGradientBoostingClassifier(max_iter=200, learning_rate=0.06, random_state=seed)
    model = CalibratedClassifierCV(base, method="isotonic", cv=3).fit(tr[INDICATORS], tr.label.astype(int))
    p = model.predict_proba(te[INDICATORS])[:, 1]
    y = te.label.astype(int)
    te = te.assign(p=p)
    # lead time: for histories that enter crisis, how many days before onset did p first exceed 0.5?
    leads = []
    for _, g in te.groupby("history"):
        onset = g.index[g.crisis_now.fillna(False).values]
        if len(onset) == 0:
            continue
        day0 = g.loc[onset[0], "day"]
        warn = g[(g.p >= 0.5) & (g.day <= day0)]
        if len(warn):
            leads.append(day0 - warn.day.iloc[0])
    metrics = {
        "train_rows": float(len(tr)),
        "test_rows": float(len(te)),
        "positive_rate_test": float(y.mean()),
        "auc": float(roc_auc_score(y, p)) if y.nunique() > 1 else float("nan"),
        "brier": float(brier_score_loss(y, p)),
        "brier_climatology": float(brier_score_loss(y, np.full(len(y), tr.label.mean()))),
        "crisis_histories_test": float(te.groupby("history").crisis_now.any().sum()),
        "detected_before_onset": float(len(leads)),
        "median_lead_days": float(np.median(leads)) if leads else float("nan"),
    }
    return EarlyWarningModel(model, metrics), te
