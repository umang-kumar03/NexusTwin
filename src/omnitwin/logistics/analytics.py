"""Logistics intelligence: delivery-delay classifier, delivery-time regressor, capacity.

Models are trained with a chronological split (train on older orders, test on newer)
and only use features known at purchase time (no leakage from delivery timestamps).
"""

from __future__ import annotations

from dataclasses import dataclass

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.metrics import brier_score_loss, mean_absolute_error, roc_auc_score

FEATS = ["distance_km", "same_state", "price", "freight_value", "product_weight_g", "promised_days",
         "dow", "month", "load_7d", "seller_state", "customer_state", "category"]
CAT_FEATS = ["seller_state", "customer_state", "category"]


@dataclass
class DelayModel:
    classifier: lgb.LGBMClassifier
    regressor: lgb.LGBMRegressor
    metrics: dict[str, float]
    test_frame: pd.DataFrame
    categories: dict[str, list[str]]

    def _prep(self, df: pd.DataFrame) -> pd.DataFrame:
        X = df[FEATS].copy()
        for c in CAT_FEATS:
            X[c] = pd.Categorical(X[c].astype(str), categories=self.categories[c])
        return X

    def predict_proba(self, df: pd.DataFrame) -> np.ndarray:
        return self.classifier.predict_proba(self._prep(df))[:, 1]

    def predict_days(self, df: pd.DataFrame) -> np.ndarray:
        return self.regressor.predict(self._prep(df))


def build_frame(fact: pd.DataFrame) -> pd.DataFrame:
    f = fact.drop_duplicates("order_id").copy()
    f = f[f.delivery_days.notna()]
    f["dow"] = f.order_purchase_timestamp.dt.dayofweek
    f["month"] = f.order_purchase_timestamp.dt.month
    daily = fact.groupby("purchase_date").order_id.nunique()
    load = daily.rolling(7, min_periods=1).mean().shift(1)  # known at purchase time
    f["load_7d"] = f.purchase_date.map(load).fillna(daily.mean())
    return f.sort_values("order_purchase_timestamp").reset_index(drop=True)


def train_delay_model(fact: pd.DataFrame, test_frac: float = 0.2, seed: int = 42) -> DelayModel:
    f = build_frame(fact)
    cut = int(len(f) * (1 - test_frac))
    train, test = f.iloc[:cut], f.iloc[cut:].copy()
    cats = {c: sorted(f[c].astype(str).unique()) for c in CAT_FEATS}

    def prep(df):
        X = df[FEATS].copy()
        for c in CAT_FEATS:
            X[c] = pd.Categorical(X[c].astype(str), categories=cats[c])
        return X
    pos_rate = float(train.is_late.mean())
    clf = lgb.LGBMClassifier(n_estimators=300, learning_rate=0.05, num_leaves=31, min_child_samples=40,
                             random_state=seed, verbose=-1)
    clf.fit(prep(train), train.is_late.astype(int))
    reg = lgb.LGBMRegressor(n_estimators=300, learning_rate=0.05, num_leaves=31, min_child_samples=40,
                            random_state=seed, verbose=-1)
    reg.fit(prep(train), train.delivery_days)
    p = clf.predict_proba(prep(test))[:, 1]
    d = reg.predict(prep(test))
    test["p_late"], test["pred_days"] = p, d
    y = test.is_late.astype(int)
    metrics = {
        "train_rows": float(len(train)), "test_rows": float(len(test)), "late_rate_train": pos_rate,
        "late_rate_test": float(y.mean()),
        "auc": float(roc_auc_score(y, p)) if y.nunique() > 1 else float("nan"),
        "brier": float(brier_score_loss(y, p)), "brier_baseline": float(brier_score_loss(y, np.full(len(y), pos_rate))),
        "days_mae": float(mean_absolute_error(test.delivery_days, d)),
        "days_mae_baseline_median": float(mean_absolute_error(test.delivery_days,
                                                               np.full(len(test), train.delivery_days.median()))),
    }
    return DelayModel(clf, reg, metrics, test, cats)


def risk_class(p: np.ndarray) -> np.ndarray:
    return np.select([p >= 0.35, p >= 0.15], ["HIGH", "MEDIUM"], "LOW")


def performance_by(fact: pd.DataFrame, dim: str) -> pd.DataFrame:
    f = fact.drop_duplicates("order_id")
    g = f.groupby(dim).agg(orders=("order_id", "size"), avg_delivery_days=("delivery_days", "mean"),
                           late_rate=("is_late", "mean"), avg_review=("review_score", "mean"),
                           avg_freight=("freight_value", "mean"))
    return g.sort_values("orders", ascending=False)


def capacity_utilization(fact: pd.DataFrame, capacity_per_day: float) -> pd.DataFrame:
    d = fact.groupby("purchase_date").order_id.nunique().to_frame("orders")
    d["capacity"] = capacity_per_day
    d["utilization"] = d.orders / capacity_per_day
    d["over_capacity"] = d.utilization > 1
    return d
