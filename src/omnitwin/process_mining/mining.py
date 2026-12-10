"""Business process mining on the order-to-cash event log.

Event log: one case per order; activities derived from Olist lifecycle timestamps.
Core discovery (directly-follows graph, performance, bottlenecks, conformance against
the reference model) is implemented in pandas so it has no copyleft dependency.

PM4Py (AGPL-3.0) is supported as an OPTIONAL extra for Inductive Miner + token-based
replay. See research/research_limitations.md for the licensing note.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

ACTIVITY_COLUMNS = [
    ("Order Placed", "order_purchase_timestamp"),
    ("Payment Approved", "order_approved_at"),
    ("Handed to Carrier", "order_delivered_carrier_date"),
    ("Delivered", "order_delivered_customer_date"),
    ("Review Submitted", "review_creation_date"),
]
REFERENCE_SEQUENCE = [a for a, _ in ACTIVITY_COLUMNS]


def build_event_log(
    orders: pd.DataFrame, reviews: pd.DataFrame | None = None, max_cases: int | None = None, seed: int = 42
) -> pd.DataFrame:
    o = orders.copy()
    if reviews is not None and "review_creation_date" not in o.columns:
        o = o.merge(
            reviews[["order_id", "review_creation_date"]].drop_duplicates("order_id"), on="order_id", how="left"
        )
    if max_cases and len(o) > max_cases:
        o = o.sample(max_cases, random_state=seed)
    frames = []
    for act, col in ACTIVITY_COLUMNS:
        if col in o.columns:
            e = (
                o[["order_id", col, "order_status"]]
                .dropna(subset=[col])
                .rename(columns={"order_id": "case_id", col: "timestamp"})
            )
            e["activity"] = act
            frames.append(e)
    log = pd.concat(frames, ignore_index=True)
    log["timestamp"] = pd.to_datetime(log.timestamp)
    log["order"] = log.activity.map({a: i for i, a in enumerate(REFERENCE_SEQUENCE)})
    return log.sort_values(["case_id", "timestamp", "order"]).reset_index(drop=True)


def directly_follows(log: pd.DataFrame) -> pd.DataFrame:
    l2 = log.copy()
    l2["next_activity"] = l2.groupby("case_id").activity.shift(-1)
    l2["next_ts"] = l2.groupby("case_id").timestamp.shift(-1)
    l2 = l2.dropna(subset=["next_activity"])
    l2["hours"] = (l2.next_ts - l2.timestamp).dt.total_seconds() / 3600
    dfg = l2.groupby(["activity", "next_activity"]).agg(
        frequency=("case_id", "size"),
        mean_hours=("hours", "mean"),
        median_hours=("hours", "median"),
        p90_hours=("hours", lambda s: s.quantile(0.9)),
    )
    return dfg.reset_index().sort_values("frequency", ascending=False)


def variants(log: pd.DataFrame, top: int = 10) -> pd.DataFrame:
    v = log.groupby("case_id").activity.agg(" > ".join).value_counts()
    out = v.head(top).to_frame("cases")
    out["share"] = out.cases / v.sum()
    return out


def bottlenecks(dfg: pd.DataFrame) -> pd.DataFrame:
    d = dfg.copy()
    d["total_wait_hours"] = d.frequency * d.mean_hours
    d["share_of_cycle_time"] = d.total_wait_hours / d.total_wait_hours.sum()
    return d.sort_values("total_wait_hours", ascending=False)


def conformance(log: pd.DataFrame) -> pd.DataFrame:
    """Rule-based conformance vs the reference order-to-cash model.

    A case conforms if its observed activities are a prefix-ordered subsequence of the
    reference sequence (no reordering, no skipped intermediate step before a later one).
    Deviation types reported: out_of_order, skipped_step.
    """
    ref = {a: i for i, a in enumerate(REFERENCE_SEQUENCE)}
    rows = []
    for case, grp in log.groupby("case_id", sort=False):
        seq = [ref[a] for a in grp.activity]
        out_of_order = any(b < a for a, b in zip(seq, seq[1:]))
        present = set(seq)
        skipped = any(i not in present for i in range(max(seq) + 1) if i < 4) if seq else False
        rows.append((case, not out_of_order and not skipped, out_of_order, skipped, len(seq)))
    df = pd.DataFrame(rows, columns=["case_id", "conforming", "out_of_order", "skipped_step", "n_events"])
    return df


def cycle_times(log: pd.DataFrame) -> pd.Series:
    g = log.groupby("case_id").timestamp
    return ((g.max() - g.min()).dt.total_seconds() / 86400).rename("cycle_days")


def pm4py_discovery(log: pd.DataFrame, max_cases: int = 3000) -> dict:
    """Optional: Inductive Miner + token-based replay fitness via PM4Py (AGPL-3.0)."""
    try:
        import pm4py  # noqa: WPS433
    except ImportError:
        return {"available": False, "reason": "pm4py not installed (optional, AGPL-3.0)"}
    cases = log.case_id.drop_duplicates().head(max_cases)
    df = log[log.case_id.isin(cases)].rename(
        columns={"case_id": "case:concept:name", "activity": "concept:name", "timestamp": "time:timestamp"}
    )
    df = pm4py.format_dataframe(
        df, case_id="case:concept:name", activity_key="concept:name", timestamp_key="time:timestamp"
    )
    net, im, fm = pm4py.discover_petri_net_inductive(df)
    fit = pm4py.fitness_token_based_replay(df, net, im, fm)
    return {
        "available": True,
        "places": len(net.places),
        "transitions": len(net.transitions),
        "fitness": {k: float(v) for k, v in fit.items() if isinstance(v, (int, float, np.floating))},
    }
