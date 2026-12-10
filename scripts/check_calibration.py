"""Chronological Olist delivery calibration and forecast interval evaluation."""

import json
from dataclasses import replace

import _bootstrap  # noqa: F401
import numpy as np
import pandas as pd
from scipy.stats import wasserstein_distance

from omnitwin.common.config import PROJECT_ROOT
from omnitwin.data_engineering.enterprise_generator import generate_enterprise_params
from omnitwin.data_engineering.loader import (
    fit_delivery_profile,
    fit_regional_delivery_profile,
    load_enterprise_data,
    observed_delivery_pairs,
)
from omnitwin.digital_twin.scenario import ScenarioConfig
from omnitwin.digital_twin.engine import simulate
from omnitwin.forecasting.models import rolling_backtest


def score(samples, observed):
    mean = float(np.average(samples.days, weights=samples.weight))
    on_time = float(np.average(samples.on_time, weights=samples.weight))
    target_rate = float((observed.delivery_days <= observed.promised_days).mean())
    target_mean = float(observed.delivery_days.mean())
    return {
        "observed_count": len(observed),
        "observed_mean_days": target_mean,
        "observed_on_time": target_rate,
        "avg_delivery_days": mean,
        "on_time_rate": on_time,
        "mean_error_days": abs(mean - target_mean),
        "on_time_error": abs(on_time - target_rate),
        "distribution_wasserstein_days": float(
            wasserstein_distance(samples.days, observed.delivery_days, u_weights=samples.weight)
        ),
    }


def main() -> None:
    data = load_enterprise_data(source="olist")
    cutoff = data.daily_cat.index[-57]
    profile = fit_delivery_profile(data.orders, cutoff)
    historical = observed_delivery_pairs(data.orders)
    holdout = historical[historical.purchase_date.gt(cutoff) & historical.purchase_date.le(data.daily_cat.index[-1])]
    known = historical[historical.order_delivered_customer_date.lt(cutoff)]
    prices = data.fact[data.fact.purchase_date.le(cutoff)].groupby("category").price.median()
    calibration = generate_enterprise_params(data.daily_cat.loc[:cutoff], prices, known.delivery_days.median())
    regional_pairs, regions, window = fit_regional_delivery_profile(data.orders, cutoff)
    scenario = ScenarioConfig(horizon_days=56)
    results = {}
    for name, params in (
        ("historical_gamma", calibration),
        ("prior_pooled", replace(calibration, delivery_profile=profile)),
        ("regional", replace(calibration, delivery_profile=regional_pairs, delivery_regions=regions)),
    ):
        simulations = [
            simulate(params, scenario, seed, cutoff + pd.Timedelta(days=1), capture_delivery=True)
            for seed in range(42000, 42030)
        ]
        samples = pd.concat([run.delivery_samples for run in simulations], ignore_index=True)
        results[name] = score(samples, holdout)
        results[name]["regional"] = {
            region: score(samples[samples.region.eq(region)] if name == "regional" else samples, group)
            for region, group in holdout.groupby("customer_region")
        }
    forecasts, _, _ = rolling_backtest(data.daily_cat)
    report = {
        "holdout_first": str((cutoff + pd.Timedelta(days=1)).date()),
        "holdout_last": str(data.daily_cat.index[-1].date()),
        "delivery_holdout_orders": len(holdout),
        "selected_regional_window_days": window,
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
