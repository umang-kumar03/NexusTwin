"""Evaluate the approved local Olist snapshot and pinned U.S. retail series."""

from __future__ import annotations

import hashlib
import json
import pickle
import urllib.request
from pathlib import Path

import _bootstrap  # noqa: F401
import numpy as np
import pandas as pd

from omnitwin.common.config import PROJECT_ROOT
from omnitwin.data_engineering.loader import load_enterprise_data
from omnitwin.forecasting.research import evaluate_monthly, monthly_features, read_demand_csv
from omnitwin.platform import OmniTwinPlatform

RETAIL_URL = (
    "https://raw.githubusercontent.com/facebook/prophet/e51b42b3360d39b9cfe6247799905404aeed6735/"
    "examples/example_retail_sales.csv"
)
RETAIL_SHA256 = "6556f0683b78362c4bc4390b8feb66870beecd7189cc052e650ccac9b21cd65c"


def retail_series() -> pd.Series:
    source = PROJECT_ROOT / "data/raw/research/us_retail.csv"
    if source.is_file():
        contents = source.read_bytes()
    else:
        with urllib.request.urlopen(RETAIL_URL, timeout=30) as response:
            contents = response.read(50_000)
    if hashlib.sha256(contents).hexdigest() != RETAIL_SHA256:
        raise ValueError("U.S. retail source checksum did not match the pinned snapshot")
    from io import BytesIO

    frame = pd.read_csv(BytesIO(contents)).rename(columns={"ds": "date", "y": "demand"})
    return read_demand_csv(frame.to_csv(index=False).encode())


def run() -> None:
    reports = PROJECT_ROOT / "reports/real_data"
    reports.mkdir(parents=True, exist_ok=True)
    data = load_enterprise_data(source="olist")
    if not data.quality.passed:
        raise ValueError("Olist data failed required quality checks")
    platform = OmniTwinPlatform(data=data, artifacts_dir=PROJECT_ROOT / "artifacts/olist")
    trained = platform.train_models()
    forecast = pd.read_csv(platform.artifacts / "forecast_backtest.csv", index_col=0)
    forecast.to_csv(reports / "olist_forecasting.csv")
    olist_checks = data.quality.to_frame().loc[lambda d: ~d.passed].to_dict("records")
    metadata = {
        "olist": {
            "provenance": data.provenance.value,
            "table_rows": data.quality.row_counts,
            "null_rates": data.quality.null_rates,
            "quality_exceptions": olist_checks,
            "daily_first": str(data.daily_cat.index.min().date()),
            "daily_last": str(data.daily_cat.index.max().date()),
            "forecasts": forecast.reset_index(names="model").to_dict("records"),
            "training": {
                name: {
                    "metrics": result["record"]["metrics"],
                    "promoted": result["promotion"][0],
                    "provenance": "simulated_outcome" if name == "crisis_early_warning" else "real_world_data",
                }
                for name, result in trained.items()
            },
        }
    }
    retail = retail_series()
    metrics, predictions, model = evaluate_monthly(retail)
    predictions.to_csv(reports / "us_retail_predictions.csv", index_label="date")
    metrics.to_csv(reports / "us_retail_metrics.csv", index_label="model")
    # Round-trip only an artifact written by this process.
    artifact = Path(platform.artifacts.parent / "us_retail_model.pkl")
    artifact.write_bytes(pickle.dumps(model))
    restored = pickle.loads(artifact.read_bytes())
    restored_predictions = restored.predict(monthly_features(retail).loc[predictions.index]).clip(min=0)
    np.testing.assert_array_equal(restored_predictions, predictions["hist_gradient_boosting"])
    metadata["us_retail"] = {
        "source": RETAIL_URL,
        "sha256": RETAIL_SHA256,
        "observations": len(retail),
        "first": str(retail.index.min().date()),
        "last": str(retail.index.max().date()),
        "test_first": str(predictions.index.min().date()),
        "test_rows": len(predictions),
        "metrics": metrics.reset_index(names="model").to_dict("records"),
    }
    (reports / "experiments.json").write_text(json.dumps(metadata, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"olist": forecast["WAPE"].to_dict(), "us_retail": metrics["WAPE"].to_dict()}))


if __name__ == "__main__":
    run()
