"""Chronological Olist delivery calibration and forecast interval evaluation."""

import json
from dataclasses import replace

import _bootstrap  # noqa: F401
import pandas as pd

from omnitwin.common.config import PROJECT_ROOT
from omnitwin.data_engineering.enterprise_generator import generate_enterprise_params
from omnitwin.data_engineering.loader import fit_delivery_profile, load_enterprise_data, observed_delivery_pairs
from omnitwin.digital_twin.scenario import ScenarioConfig
from omnitwin.forecasting.models import rolling_backtest
from omnitwin.scenario_engine.monte_carlo import run_monte_carlo


def main() -> None:
    data = load_enterprise_data(source="olist")
    cutoff = data.daily_cat.index[-57]
    profile = fit_delivery_profile(data.orders, cutoff)
    historical = observed_delivery_pairs(data.orders)
    holdout = historical[historical.purchase_date.gt(cutoff) & historical.purchase_date.le(data.daily_cat.index[-1])]
    known = historical[historical.order_delivered_customer_date.lt(cutoff)]
    prices = data.fact[data.fact.purchase_date.le(cutoff)].groupby("category").price.median()
    calibration = generate_enterprise_params(data.daily_cat.loc[:cutoff], prices, known.delivery_days.median())
    ent = replace(calibration, delivery_profile=profile)
    scenario = ScenarioConfig(horizon_days=56)
    columns = ["avg_delivery_days", "on_time_rate"]
    results = {}
    for name, params in (("historical_gamma", replace(ent, delivery_profile=())), ("paired_empirical", ent)):
        runs = run_monte_carlo(params, scenario, 30, start_date=cutoff + pd.Timedelta(days=1))
        results[name] = runs.runs[columns].mean().to_dict()
    forecasts, _, _ = rolling_backtest(data.daily_cat)
    report = {
        "holdout_first": str((cutoff + pd.Timedelta(days=1)).date()),
        "holdout_last": str(data.daily_cat.index[-1].date()),
        "delivery_holdout_orders": len(holdout),
        "delivery_observed": {
            "avg_delivery_days": float(holdout.delivery_days.mean()),
            "on_time_rate": float((holdout.delivery_days <= holdout.promised_days).mean()),
        },
        "delivery_simulated": results,
        "forecast": forecasts.loc["lightgbm_global"].to_dict(),
    }
    print(json.dumps(report, indent=2))
    (PROJECT_ROOT / "reports" / "real_data" / "calibration.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
