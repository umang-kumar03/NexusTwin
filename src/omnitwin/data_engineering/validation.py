"""Data validation and data-quality reporting for Olist-schema tables."""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from omnitwin.data_engineering.olist_schema import (
    FOREIGN_KEYS,
    OLIST_COLUMNS,
    PRIMARY_KEYS,
    TIMESTAMP_COLUMNS,
)


@dataclass
class CheckResult:
    table: str
    check: str
    passed: bool
    severity: str  # "error" | "warning" | "info"
    detail: str


@dataclass
class DataQualityReport:
    checks: list[CheckResult] = field(default_factory=list)
    row_counts: dict[str, int] = field(default_factory=dict)
    null_rates: dict[str, dict[str, float]] = field(default_factory=dict)

    @property
    def passed(self) -> bool:
        return all(c.passed for c in self.checks if c.severity == "error")

    @property
    def score(self) -> float:
        """Share of checks passed, weighting errors x3 and warnings x1."""
        w = {"error": 3.0, "warning": 1.0, "info": 0.0}
        tot = sum(w[c.severity] for c in self.checks)
        ok = sum(w[c.severity] for c in self.checks if c.passed)
        return 1.0 if tot == 0 else ok / tot

    def to_frame(self) -> pd.DataFrame:
        return pd.DataFrame([c.__dict__ for c in self.checks])


def validate_tables(tables: dict[str, pd.DataFrame]) -> DataQualityReport:
    rep = DataQualityReport()
    for name, cols in OLIST_COLUMNS.items():
        if name not in tables:
            rep.checks.append(CheckResult(name, "table_present", False, "error", "missing table"))
            continue
        df = tables[name]
        rep.row_counts[name] = len(df)
        missing = [c for c in cols if c not in df.columns]
        rep.checks.append(
            CheckResult(
                name,
                "schema_columns",
                not missing,
                "error",
                f"missing columns: {missing}" if missing else "all columns present",
            )
        )
        rep.checks.append(CheckResult(name, "non_empty", len(df) > 0, "error", f"{len(df)} rows"))
        rep.null_rates[name] = {c: float(df[c].isna().mean()) for c in df.columns}
        if name in PRIMARY_KEYS and not missing:
            dup = int(df.duplicated(PRIMARY_KEYS[name]).sum())
            rep.checks.append(CheckResult(name, "primary_key_unique", dup == 0, "error", f"{dup} duplicate keys"))
    for child, ccol, parent, pcol in FOREIGN_KEYS:
        if child in tables and parent in tables:
            orphans = int((~tables[child][ccol].isin(tables[parent][pcol])).sum())
            rep.checks.append(
                CheckResult(child, f"fk_{ccol}->{parent}", orphans == 0, "error", f"{orphans} orphan rows")
            )
    if "orders" in tables:
        o = tables["orders"]
        p = pd.to_datetime(o["order_purchase_timestamp"])
        d = pd.to_datetime(o["order_delivered_customer_date"])
        c = pd.to_datetime(o["order_delivered_carrier_date"])
        bad = int(((d < p) & d.notna()).sum())
        rep.checks.append(
            CheckResult(
                "orders", "delivered_after_purchase", bad == 0, "warning", f"{bad} orders delivered before purchase"
            )
        )
        bad2 = int(((d < c) & d.notna() & c.notna()).sum())
        rep.checks.append(
            CheckResult(
                "orders",
                "delivered_after_carrier",
                bad2 == 0,
                "warning",
                f"{bad2} orders delivered before carrier pickup",
            )
        )
        delivered_missing = int(((o.order_status == "delivered") & d.isna()).sum())
        rep.checks.append(
            CheckResult(
                "orders",
                "delivered_has_date",
                delivered_missing <= 0.01 * len(o),
                "warning",
                f"{delivered_missing} delivered orders without date",
            )
        )
    if "order_items" in tables:
        it = tables["order_items"]
        neg = int(((it.price <= 0) | (it.freight_value < 0)).sum())
        rep.checks.append(
            CheckResult(
                "order_items", "positive_prices", neg == 0, "error", f"{neg} non-positive prices or negative freight"
            )
        )
    if "reviews" in tables:
        r = tables["reviews"]
        bad = int((~r.review_score.between(1, 5)).sum())
        rep.checks.append(CheckResult("reviews", "score_range_1_5", bad == 0, "error", f"{bad} out of range"))
    return rep


def coerce_timestamps(tables: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    out = dict(tables)
    for name, cols in TIMESTAMP_COLUMNS.items():
        if name in out:
            df = out[name].copy()
            for c in cols:
                df[c] = pd.to_datetime(df[c], errors="coerce")
            out[name] = df
    return out
