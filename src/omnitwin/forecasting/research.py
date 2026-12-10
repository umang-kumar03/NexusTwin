"""Time-ordered one-step evaluation for aggregate demand series."""

from __future__ import annotations

from io import BytesIO

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

UPLOAD_MAX_BYTES = 2_000_000
LAGS = (1, 2, 3, 6, 12)


def read_demand_csv(payload: bytes) -> pd.Series:
    """Validate a regular monthly, nonnegative series from a two-column CSV."""
    if not payload or len(payload) > UPLOAD_MAX_BYTES:
        raise ValueError("Upload a nonempty CSV of at most 2 MB.")
    frame = pd.read_csv(BytesIO(payload))
    if set(frame.columns) != {"date", "demand"}:
        raise ValueError("Expected exactly two columns named date and demand.")
    if not frame["date"].astype("string").str.fullmatch(r"\d{4}-\d{2}-01").fillna(False).all():
        raise ValueError("Dates must be month starts in YYYY-MM-01 format.")
    dates = pd.to_datetime(frame["date"], format="%Y-%m-%d", errors="coerce")
    values = pd.to_numeric(frame["demand"], errors="coerce")
    if dates.isna().any() or not np.isfinite(values.to_numpy(dtype=float)).all() or (values < 0).any():
        raise ValueError("Dates must be valid and demand must be finite and nonnegative.")
    series = pd.Series(values.to_numpy(dtype=float), index=pd.DatetimeIndex(dates), name="actual").sort_index()
    if not 60 <= len(series) <= 3000 or series.index.has_duplicates:
        raise ValueError("Provide 60 to 3,000 unique monthly observations.")
    expected = pd.date_range(series.index[0], periods=len(series), freq="MS")
    if not series.index.equals(expected):
        raise ValueError("Provide every month in the date range, without gaps.")
    return series


def monthly_features(series: pd.Series) -> pd.DataFrame:
    """Build one-step features using observed history only."""
    features = pd.DataFrame({f"lag_{lag}": series.shift(lag) for lag in LAGS})
    features["month"] = series.index.month
    return features


def evaluate_monthly(series: pd.Series) -> tuple[pd.DataFrame, pd.DataFrame, HistGradientBoostingRegressor]:
    """Train once, then predict the last 24 months using only history known each month."""
    features = monthly_features(series)
    holdout = len(series) - 24
    model = HistGradientBoostingRegressor(max_iter=100, max_leaf_nodes=12, min_samples_leaf=6, random_state=42)
    model.fit(features.iloc[max(LAGS) : holdout], series.iloc[max(LAGS) : holdout])
    predictions = pd.DataFrame(
        {
            "actual": series.iloc[holdout:],
            "seasonal_naive_12": features["lag_12"].iloc[holdout:],
            "previous_month": features["lag_1"].iloc[holdout:],
            "hist_gradient_boosting": model.predict(features.iloc[holdout:]).clip(min=0),
        }
    )
    errors = predictions.drop(columns="actual").sub(predictions["actual"], axis=0)
    absolute = errors.abs()
    total = predictions["actual"].sum()
    metrics = pd.DataFrame(
        {
            "MAE": absolute.mean(),
            "RMSE": errors.pow(2).mean().pow(0.5),
            "WAPE": absolute.sum() / total if total else np.nan,
        }
    )
    return metrics, predictions, model
