"""Sales intelligence: KPIs, regional/product performance, seasonality, anomalies."""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest


def kpis(fact: pd.DataFrame, start=None, end=None) -> dict[str, float]:
    f = fact
    if start is not None:
        f = f[f.purchase_date >= pd.Timestamp(start)]
    if end is not None:
        f = f[f.purchase_date <= pd.Timestamp(end)]
    orders = f.order_id.nunique()
    rev = float(f.revenue.sum())
    return {
        "revenue": rev,
        "orders": float(orders),
        "items": float(len(f)),
        "avg_order_value": rev / max(orders, 1),
        "customers": float(f.customer_unique_id.nunique()),
    }


def by_dimension(fact: pd.DataFrame, dim: str) -> pd.DataFrame:
    g = fact.groupby(dim).agg(
        revenue=("revenue", "sum"),
        items=("order_id", "size"),
        orders=("order_id", "nunique"),
        avg_price=("price", "mean"),
        review=("review_score", "mean"),
        late_rate=("is_late", "mean"),
    )
    g["revenue_share"] = g.revenue / g.revenue.sum()
    return g.sort_values("revenue", ascending=False)


def growth_by_category(fact: pd.DataFrame, window_days: int = 90) -> pd.DataFrame:
    end = fact.purchase_date.max()
    cur = fact[fact.purchase_date > end - pd.Timedelta(days=window_days)]
    prev = fact[
        (fact.purchase_date <= end - pd.Timedelta(days=window_days))
        & (fact.purchase_date > end - pd.Timedelta(days=2 * window_days))
    ]
    a = cur.groupby("category").revenue.sum()
    b = prev.groupby("category").revenue.sum()
    out = pd.DataFrame({"current": a, "previous": b}).fillna(0)
    out["growth"] = (out.current - out.previous) / out.previous.replace(0, np.nan)
    return out.sort_values("current", ascending=False)


def seasonality(daily_revenue: pd.Series) -> dict[str, pd.Series]:
    s = daily_revenue[daily_revenue > 0]
    return {
        "weekday": s.groupby(s.index.dayofweek).mean() / s.mean(),
        "month": s.groupby(s.index.month).mean() / s.mean(),
    }


def detect_anomalies(daily_revenue: pd.Series, contamination: float = 0.02, seed: int = 42) -> pd.DataFrame:
    """Isolation Forest on detrended daily revenue features (Liu, Ting & Zhou 2008)."""
    s = daily_revenue.copy()
    trend = s.rolling(28, min_periods=7, center=True).median()
    df = pd.DataFrame({"revenue": s, "trend": trend})
    df["ratio"] = s / trend.replace(0, np.nan)
    df["dow"] = df.index.dayofweek
    df["chg"] = s.pct_change().replace([np.inf, -np.inf], np.nan)
    X = df[["ratio", "chg"]].fillna(0).clip(-10, 10)
    iso = IsolationForest(contamination=contamination, random_state=seed).fit(X)
    df["anomaly_score"] = -iso.score_samples(X)
    df["is_anomaly"] = iso.predict(X) == -1
    df["direction"] = np.where(df.ratio >= 1, "spike", "drop")
    return df
