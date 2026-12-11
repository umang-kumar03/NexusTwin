"""Data ingestion: load real Olist CSVs when present, else the synthetic sample.

Produces an `EnterpriseData` bundle with validated tables, an analysis-ready
order-item fact table, daily demand matrices, enterprise parameters and lineage.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from omnitwin.common.config import get_config, resolve_path
from omnitwin.common.logging import get_logger, log_event
from omnitwin.common.provenance import Provenance
from omnitwin.data_engineering.enterprise_generator import EnterpriseParams, generate_enterprise_params
from omnitwin.data_engineering.olist_schema import (
    BRAZIL_REGIONS,
    BRAZIL_STATE_CENTROIDS,
    OLIST_COLUMNS,
    OLIST_FILES,
)
from omnitwin.data_engineering.sample_generator import SampleSpec, generate_olist_sample
from omnitwin.data_engineering.validation import DataQualityReport, coerce_timestamps, validate_tables

log = get_logger("omnitwin.data")


@dataclass
class LineageStep:
    step: str
    inputs: list[str]
    outputs: list[str]
    rows_out: int
    ts: str = field(default_factory=lambda: datetime.now(UTC).isoformat(timespec="seconds"))


@dataclass
class EnterpriseData:
    tables: dict[str, pd.DataFrame]
    provenance: Provenance
    quality: DataQualityReport
    fact: pd.DataFrame  # one row per order item, enriched
    orders: pd.DataFrame  # one row per order, enriched
    daily_cat: pd.DataFrame  # units/day per modelled category
    daily_revenue: pd.Series
    top_categories: list[str]
    enterprise: EnterpriseParams
    lineage: list[LineageStep]

    @property
    def is_real(self) -> bool:
        return self.provenance == Provenance.REAL


def real_olist_available(raw_dir: Path) -> bool:
    return all((raw_dir / f).exists() for f in OLIST_FILES.values())


def load_raw_tables(
    raw_dir: Path | None = None, seed: int | None = None, n_orders: int | None = None, source: str | None = None
) -> tuple[dict[str, pd.DataFrame], Provenance]:
    cfg = get_config()
    raw_dir = raw_dir or resolve_path(cfg["paths"]["raw_olist_dir"])
    source = source or cfg.get("dataset", {}).get("source", "auto")
    if source not in {"auto", "olist", "synthetic"}:
        raise ValueError(f"Unknown enterprise dataset: {source}")
    available = real_olist_available(raw_dir)
    if source == "olist" and not available:
        raise ValueError("Olist selection requires all nine source CSVs.")
    if source != "synthetic" and available:
        tables = {k: pd.read_csv(raw_dir / f) for k, f in OLIST_FILES.items()}
        log_event(log, "loaded real Olist CSVs", source=str(raw_dir))
        return tables, Provenance.REAL
    spec = SampleSpec(
        n_orders=n_orders or int(cfg["sample_data"]["n_orders"]),
        start_date=cfg["sample_data"]["start_date"],
        end_date=cfg["sample_data"]["end_date"],
        seed=seed if seed is not None else int(cfg["project"]["default_seed"]),
    )
    log_event(
        log,
        "generating synthetic Olist-schema sample",
        n_orders=spec.n_orders,
        seed=spec.seed,
    )
    return generate_olist_sample(spec), Provenance.SYNTHETIC_SAMPLE


def _haversine(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 6371.0 * 2 * np.arcsin(np.sqrt(a))


def build_fact_tables(t: dict[str, pd.DataFrame]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Clean + join the relational tables into analysis-ready facts."""
    orders = t["orders"].copy()
    orders = orders.drop_duplicates("order_id")
    cust = t["customers"][["customer_id", "customer_unique_id", "customer_state", "customer_zip_code_prefix"]]
    orders = orders.merge(cust, on="customer_id", how="left")
    rev = (
        t["reviews"]
        .sort_values("review_creation_date")
        .drop_duplicates("order_id", keep="last")[["order_id", "review_score", "review_comment_message"]]
    )
    orders = orders.merge(rev, on="order_id", how="left")
    p = orders["order_purchase_timestamp"]
    orders["purchase_date"] = p.dt.normalize()
    orders["delivery_days"] = (orders.order_delivered_customer_date - p).dt.total_seconds() / 86400
    orders["promised_days"] = (orders.order_estimated_delivery_date - p).dt.total_seconds() / 86400
    orders["late_days"] = (
        orders.order_delivered_customer_date - orders.order_estimated_delivery_date
    ).dt.total_seconds() / 86400
    orders["is_late"] = (orders.late_days > 0).astype(float).where(orders.order_delivered_customer_date.notna())
    orders["handling_days"] = (
        orders.order_delivered_carrier_date - orders.order_approved_at
    ).dt.total_seconds() / 86400
    orders["customer_region"] = orders.customer_state.map(BRAZIL_REGIONS)

    prod = t["products"].merge(t["category_translation"], on="product_category_name", how="left")
    prod["category"] = prod.product_category_name_english.fillna(prod.product_category_name).fillna("unknown")
    items = t["order_items"].merge(prod[["product_id", "category", "product_weight_g"]], on="product_id", how="left")
    items = items.merge(t["sellers"][["seller_id", "seller_state"]], on="seller_id", how="left")
    items = items.merge(
        orders[
            [
                "order_id",
                "order_status",
                "order_purchase_timestamp",
                "purchase_date",
                "customer_state",
                "customer_region",
                "customer_unique_id",
                "delivery_days",
                "promised_days",
                "late_days",
                "is_late",
                "review_score",
            ]
        ],
        on="order_id",
        how="left",
    )
    cen = pd.DataFrame(BRAZIL_STATE_CENTROIDS, index=["lat", "lng"]).T
    s = cen.reindex(items.seller_state)
    c = cen.reindex(items.customer_state)
    items["distance_km"] = _haversine(s.lat.values, s.lng.values, c.lat.values, c.lng.values)
    items["same_state"] = (items.seller_state == items.customer_state).astype(int)
    items["revenue"] = items.price
    items = items[~items.order_status.isin(["canceled", "unavailable"])]
    return items.reset_index(drop=True), orders


def build_daily_matrices(fact: pd.DataFrame, top_n: int) -> tuple[pd.DataFrame, pd.Series, list[str]]:
    top = fact.category.value_counts().head(top_n).index.tolist()
    full_idx = pd.date_range(fact.purchase_date.min(), fact.purchase_date.max(), freq="D")
    daily_cat = (
        fact[fact.category.isin(top)]
        .groupby(["purchase_date", "category"])
        .size()
        .unstack(fill_value=0)
        .reindex(full_idx, fill_value=0)[top]
    )
    daily_cat.index.name = "date"
    daily_rev = fact.groupby("purchase_date").revenue.sum().reindex(full_idx, fill_value=0.0)
    daily_rev.index.name = "date"
    return daily_cat, daily_rev, top


def observed_delivery_pairs(orders: pd.DataFrame) -> pd.DataFrame:
    """Keep completed orders with consistent purchase, carrier, delivery and promise times."""
    valid = (
        orders.order_status.eq("delivered")
        & orders.delivery_days.gt(0)
        & orders.promised_days.gt(0)
        & orders.order_delivered_customer_date.ge(orders.order_delivered_carrier_date)
    )
    return orders.loc[valid]


def fit_delivery_profile(orders: pd.DataFrame, cutoff: pd.Timestamp) -> tuple[tuple[float, float], ...]:
    """Sample a compact paired empirical distribution from deliveries known at cutoff."""
    completed = observed_delivery_pairs(orders)
    completed = completed[completed.order_delivered_customer_date < cutoff]
    recent = completed[completed.purchase_date.ge(cutoff - pd.Timedelta(days=90))]
    if len(recent) >= 100:
        completed = recent
    if len(completed) < 100:
        return ()
    completed = completed.sort_values(["delivery_days", "order_id"])
    positions = np.linspace(0, len(completed), min(2048, len(completed)), endpoint=False).astype(int)
    return tuple(completed.iloc[positions][["delivery_days", "promised_days"]].itertuples(index=False, name=None))


def recent_purchase_rates(orders: pd.DataFrame, cutoff: pd.Timestamp) -> pd.Series:
    """Estimate regional punctuality on recent purchase cohorts with resolved deadlines."""
    due = orders.order_estimated_delivery_date
    known = orders.loc[
        orders.purchase_date.between(cutoff - pd.Timedelta(days=56), cutoff - pd.Timedelta(days=21), inclusive="left")
        & orders.promised_days.gt(0)
        & due.lt(cutoff)
        & orders.order_delivered_carrier_date.lt(cutoff)
    ]
    if len(known) < 100:
        return pd.Series(dtype=float)
    on_time = known.order_delivered_customer_date.le(known.order_estimated_delivery_date)
    grouped = on_time.groupby(known.customer_region.fillna("Unknown")).agg(["sum", "size"])
    supported = grouped[grouped["size"].ge(1000)]
    return (supported["sum"] + 100 * on_time.mean()) / (supported["size"] + 100)


def fit_regional_delivery_profile(
    orders: pd.DataFrame, cutoff: pd.Timestamp, *, deadline_calibration: bool = False
) -> tuple[tuple[tuple[float, float], ...], tuple[str, ...], int]:
    """Select a recency window on earlier folds using regional and pooled delivery scores."""
    completed = observed_delivery_pairs(orders)
    completed = completed[completed.order_delivered_customer_date.lt(cutoff)].copy()
    completed["customer_region"] = completed.customer_region.fillna("Unknown")

    def cohort(when, days):
        known = completed[completed.order_delivered_customer_date.lt(when)]
        return known[known.purchase_date.ge(when - pd.Timedelta(days=days))]

    def loss(fit, target):
        from scipy.stats import wasserstein_distance

        def rate(frame):
            return (frame.delivery_days <= frame.promised_days).mean()

        def delivery_score(training, validation):
            return (
                abs(training.delivery_days.mean() - validation.delivery_days.mean())
                + wasserstein_distance(training.delivery_days, validation.delivery_days)
                + 14 * abs(rate(training) - rate(validation))
            )

        regional = [
            delivery_score(fit.loc[fit.customer_region.eq(region)], group)
            for region, group in target.groupby("customer_region")
            if len(group) >= 20 and fit.customer_region.eq(region).sum() >= 20
        ]
        return delivery_score(fit, target) + (float(np.mean(regional)) if regional else 0.0)

    folds = []
    for lag in (84, 56, 28):
        origin = cutoff - pd.Timedelta(days=lag + 14)
        target = completed[
            completed.purchase_date.ge(origin)
            & completed.purchase_date.lt(origin + pd.Timedelta(days=28))
            & completed.order_delivered_customer_date.lt(origin + pd.Timedelta(days=42))
        ]
        if len(target) >= 100 and len(cohort(origin, 28)) >= 100:
            folds.append((origin, target))
    windows = (28, 56, 90, 180)
    usable = [days for days in windows if len(cohort(cutoff, days)) >= 100]
    if not usable:
        return (), (), 0
    days = (
        min(usable, key=lambda days: np.mean([loss(cohort(origin, days), target) for origin, target in folds]))
        if folds
        else usable[-1]
    )
    training = cohort(cutoff, days).sort_values(["customer_region", "delivery_days", "order_id"])
    sample = training.iloc[np.linspace(0, len(training), min(2048, len(training)), endpoint=False).astype(int)]
    # Recent completed rows overrepresent fast deliveries. Estimate service rates
    # from a separate purchase cohort that had at least 28 days to mature.
    mature = completed[
        completed.purchase_date.between(
            cutoff - pd.Timedelta(days=118), cutoff - pd.Timedelta(days=28), inclusive="left"
        )
    ]
    deadline_rates = recent_purchase_rates(orders, cutoff) if deadline_calibration else pd.Series(dtype=float)
    if len(mature) >= 100:
        sample = sample.copy()
        overall = float((mature.delivery_days <= mature.promised_days).mean())
        for region, draws in sample.groupby("customer_region"):
            observed = mature[mature.customer_region.eq(region)]
            on_time = (float((observed.delivery_days <= observed.promised_days).sum()) + 50 * overall) / (
                len(observed) + 50
            )
            # Limit regional deviations where service rates can shift sharply between months.
            on_time = float(np.clip(on_time, overall - 0.02, overall + 0.02))
            on_time = (on_time + float(deadline_rates.get(region, on_time))) / 2
            margins = draws.delivery_days - draws.promised_days
            shift = float(margins.quantile(on_time, interpolation="higher"))
            sample.loc[draws.index, "promised_days"] = (draws.promised_days + shift).clip(lower=0.25)
    pairs = tuple(sample[["delivery_days", "promised_days"]].itertuples(index=False, name=None))
    return pairs, tuple(sample.customer_region), days


def load_enterprise_data(
    raw_dir: Path | None = None,
    seed: int | None = None,
    n_orders: int | None = None,
    trim_sparse_edges: bool = True,
    source: str | None = None,
) -> EnterpriseData:
    """Full ingestion pipeline: load -> validate -> clean -> join -> aggregate -> parameters."""
    cfg = get_config()
    seed = seed if seed is not None else int(cfg["project"]["default_seed"])
    lineage: list[LineageStep] = []
    tables, prov = load_raw_tables(raw_dir, seed, n_orders, source)
    lineage.append(LineageStep("ingest", [prov.value], list(tables), sum(len(v) for v in tables.values())))
    tables = {k: v[OLIST_COLUMNS[k]] if set(OLIST_COLUMNS[k]) <= set(v.columns) else v for k, v in tables.items()}
    tables = coerce_timestamps(tables)
    quality = validate_tables(tables)
    lineage.append(LineageStep("validate", list(tables), ["quality_report"], len(quality.checks)))
    fact, orders = build_fact_tables(tables)
    if trim_sparse_edges:
        # Olist (real) has a sparse ramp-up before 2017 and a truncated tail; trim to dense window.
        daily_n = fact.groupby("purchase_date").size()
        dense = daily_n[daily_n >= max(5, 0.1 * daily_n.median())].index
        if len(dense):
            lo, hi = dense.min(), dense.max()
            fact = fact[(fact.purchase_date >= lo) & (fact.purchase_date <= hi)]
    lineage.append(
        LineageStep(
            "join_clean",
            ["orders", "order_items", "products", "customers", "sellers", "reviews"],
            ["fact_items", "fact_orders"],
            len(fact),
        )
    )
    daily_cat, daily_rev, top = build_daily_matrices(fact, int(cfg["twin"]["top_categories"]))
    lineage.append(LineageStep("aggregate_daily", ["fact_items"], ["daily_cat", "daily_revenue"], len(daily_cat)))
    price = fact.groupby("category").price.median()
    deliv = float(np.nanmedian(orders.delivery_days))
    enterprise = generate_enterprise_params(daily_cat, price, deliv, seed=seed)
    if prov == Provenance.REAL:
        profile, regions, _ = fit_regional_delivery_profile(
            orders, daily_cat.index[-1] + pd.Timedelta(days=1), deadline_calibration=True
        )
        enterprise.delivery_profile, enterprise.delivery_regions = profile, regions
    lineage.append(
        LineageStep("enterprise_parameters", ["daily_cat"], ["enterprise_params"], len(enterprise.categories))
    )
    log_event(
        log,
        "enterprise data ready",
        provenance=prov.value,
        items=len(fact),
        categories=len(top),
        dq_score=round(quality.score, 3),
    )
    return EnterpriseData(tables, prov, quality, fact, orders, daily_cat, daily_rev, top, enterprise, lineage)
