"""Compare candidates on two Olist periods outside the v0.2.0 holdout."""

import json

import _bootstrap  # noqa: F401
import numpy as np
import pandas as pd

from omnitwin.common.config import PROJECT_ROOT
from omnitwin.data_engineering.loader import (
    fit_regional_delivery_profile,
    load_enterprise_data,
    observed_delivery_pairs,
)
from omnitwin.forecasting.models import discrete_demand_bounds, evaluate, fit_calibrated


def delivery_errors(orders, origin, holdout, candidate):
    pairs, regions, _ = fit_regional_delivery_profile(orders, origin, deadline_calibration=candidate)
    draws = pd.DataFrame(pairs, columns=["duration", "promise"]).assign(region=regions)
    fitted = (draws.duration <= draws.promise).groupby(draws.region).mean()
    observed = (holdout.delivery_days <= holdout.promised_days).groupby(holdout.customer_region).agg(["mean", "size"])
    observed = observed.join(fitted.rename("predicted")).dropna()
    errors = (observed["mean"] - observed.predicted).abs()
    return {
        "macro_rate_error": float(errors.mean()),
        "weighted_rate_error": float(np.average(errors, weights=observed["size"])),
        "regions": observed.to_dict("index"),
    }


def main():
    data = load_enterprise_data(source="olist")
    orders = observed_delivery_pairs(data.orders)
    results = {}
    for date in ("2018-05-07", "2018-06-04"):
        origin = pd.Timestamp(date)
        end = origin + pd.Timedelta(days=28)
        observed = orders.loc[orders.purchase_date.gt(origin) & orders.purchase_date.le(end)]
        delivery = {
            name: delivery_errors(data.orders, origin, observed, candidate)
            for name, candidate in (("released", False), ("deadline", True))
        }
        forecasts = {}
        for name, candidate in (("released", False), ("recentered", True)):
            model = fit_calibrated(data.daily_cat, origin, 28, 42, recenter=candidate)
            fc = model.predict(data.daily_cat.loc[:origin], origin)
            if name == "released":
                snapped = fc.copy()
                snapped["lo"], snapped["hi"] = discrete_demand_bounds(fc)
                forecasts["integer"] = {
                    **evaluate(snapped, data.daily_cat),
                    "width": float((snapped.hi - snapped.lo).mean()),
                }
            forecasts[name] = {
                **evaluate(fc, data.daily_cat),
                "width": float((fc.hi - fc.lo).mean()),
                "recentered": bool(getattr(model, "interval_centers", None)),
            }
        results[date] = {"through": str(end.date()), "delivery": delivery, "forecast": forecasts}
    output = json.dumps(results, indent=2, allow_nan=False) + "\n"
    (PROJECT_ROOT / "reports/real_data/fresh_calibration.json").write_text(output)
    print(output)


if __name__ == "__main__":
    main()
