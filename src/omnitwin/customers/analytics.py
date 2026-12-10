"""Customer intelligence: RFM segmentation, CLV proxy, satisfaction, sentiment.

Churn note: in Olist-style marketplace data ~97% of customers buy once, so a
supervised "churn" label is not meaningful. NexusTwin therefore uses (a) repeat-
purchase rate and (b) a satisfaction-driven *churn-risk proxy* (low review score +
late delivery), and documents it as a proxy, not a trained churn model.
"""

from __future__ import annotations

import re

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler

POS = {
    "otimo",
    "ótimo",
    "excelente",
    "recomendo",
    "bom",
    "rapida",
    "rápida",
    "qualidade",
    "perfeito",
    "superou",
    "antes",
    "great",
    "good",
    "excellent",
    "fast",
}
NEG = {
    "nao",
    "não",
    "atraso",
    "pessimo",
    "péssimo",
    "defeito",
    "ruim",
    "demorou",
    "errado",
    "late",
    "bad",
    "broken",
    "never",
}


def rfm(fact: pd.DataFrame) -> pd.DataFrame:
    ref = fact.purchase_date.max() + pd.Timedelta(days=1)
    g = fact.groupby("customer_unique_id").agg(
        recency=("purchase_date", lambda s: (ref - s.max()).days),
        frequency=("order_id", "nunique"),
        monetary=("revenue", "sum"),
        avg_review=("review_score", "mean"),
        late_share=("is_late", "mean"),
        state=("customer_state", "first"),
    )
    return g


def segment(rfm_df: pd.DataFrame, k: int = 4, seed: int = 42) -> pd.DataFrame:
    X = np.column_stack([rfm_df.recency, np.log1p(rfm_df.frequency), np.log1p(rfm_df.monetary)])
    Xs = StandardScaler().fit_transform(X)
    km = KMeans(n_clusters=k, n_init=10, random_state=seed).fit(Xs)
    out = rfm_df.copy()
    out["cluster"] = km.labels_
    prof = out.groupby("cluster")[["recency", "frequency", "monetary"]].mean()
    # name clusters by value/recency ranks
    names = {}
    val_rank = prof.monetary.rank(ascending=False)
    rec_rank = prof.recency.rank()
    for c in prof.index:
        if prof.loc[c, "frequency"] > 1.2:
            names[c] = "Loyal repeaters"
        elif val_rank[c] == 1:
            names[c] = "High-value one-timers"
        elif rec_rank[c] <= 1.5:
            names[c] = "Recent low-value"
        else:
            names[c] = "Dormant"
    out["segment"] = out.cluster.map(names)
    return out


def segment_profile(seg: pd.DataFrame) -> pd.DataFrame:
    p = seg.groupby("segment").agg(
        customers=("monetary", "size"),
        avg_recency=("recency", "mean"),
        avg_frequency=("frequency", "mean"),
        avg_monetary=("monetary", "mean"),
        avg_review=("avg_review", "mean"),
        churn_risk=("churn_risk", "mean"),
    )
    p["share"] = p.customers / p.customers.sum()
    return p.sort_values("avg_monetary", ascending=False)


def churn_risk_proxy(seg: pd.DataFrame) -> pd.Series:
    """Heuristic 0-1 risk: low satisfaction, late deliveries, long recency (documented proxy)."""
    r = seg.avg_review.fillna(4)
    risk = (
        0.45 * np.clip((4.5 - r) / 3.5, 0, 1)
        + 0.25 * seg.late_share.fillna(0)
        + 0.30 * np.clip(seg.recency / 365, 0, 1)
    )
    return risk.clip(0, 1)


def clv_proxy(seg: pd.DataFrame, margin: float = 0.4, horizon_years: float = 2.0) -> pd.Series:
    repeat_rate = float((seg.frequency > 1).mean())
    expected_orders = 1 + repeat_rate * horizon_years
    return seg.monetary / seg.frequency * expected_orders * margin


def satisfaction_summary(orders: pd.DataFrame) -> dict[str, float]:
    o = orders.dropna(subset=["review_score"])
    late = o[o.is_late == 1].review_score.mean()
    ontime = o[o.is_late == 0].review_score.mean()
    return {
        "avg_review": float(o.review_score.mean()),
        "share_5_star": float((o.review_score == 5).mean()),
        "share_1_2_star": float((o.review_score <= 2).mean()),
        "avg_review_late": float(late),
        "avg_review_on_time": float(ontime),
        "late_penalty": float(ontime - late),
        "repeat_customer_rate": float((orders.groupby("customer_unique_id").order_id.nunique() > 1).mean()),
    }


def lexicon_sentiment(text: str | None) -> float:
    """Small bilingual (pt/en) lexicon score in [-1, 1]. Transparent baseline, not a trained model."""
    if not isinstance(text, str) or not text.strip():
        return np.nan
    toks = re.findall(r"\w+", text.lower())
    p = sum(t in POS for t in toks)
    n = sum(t in NEG for t in toks)
    return 0.0 if p + n == 0 else (p - n) / (p + n)


def sentiment_table(orders: pd.DataFrame) -> pd.DataFrame:
    o = orders.dropna(subset=["review_comment_message"]).copy()
    o["sentiment"] = o.review_comment_message.map(lexicon_sentiment)
    return o[["order_id", "review_score", "review_comment_message", "sentiment", "is_late"]]
