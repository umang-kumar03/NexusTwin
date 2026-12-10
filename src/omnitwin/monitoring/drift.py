"""Data / model drift detection (PSI + Kolmogorov-Smirnov) and data-quality checks."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.metrics import brier_score_loss, roc_auc_score


def psi(reference: np.ndarray, current: np.ndarray, bins: int = 10) -> float:
    ref = np.asarray(reference, float)
    cur = np.asarray(current, float)
    ref, cur = ref[np.isfinite(ref)], cur[np.isfinite(cur)]
    if len(ref) < 10 or len(cur) < 10:
        return float("nan")
    edges = np.unique(np.quantile(ref, np.linspace(0, 1, bins + 1)))
    if len(edges) == 1:
        edges = np.array([-np.inf, edges[0], np.nextafter(edges[0], np.inf), np.inf])
    else:
        edges[0], edges[-1] = -np.inf, np.inf
    r = np.histogram(ref, edges)[0] / len(ref)
    c = np.histogram(cur, edges)[0] / len(cur)
    r, c = np.clip(r, 1e-4, None), np.clip(c, 1e-4, None)
    return float(np.sum((c - r) * np.log(c / r)))


def drift_report(reference: pd.DataFrame, current: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    rows = []
    for col in columns:
        a = reference[col].to_numpy(dtype=float, na_value=np.nan)
        b = current[col].to_numpy(dtype=float, na_value=np.nan)
        a, b = a[np.isfinite(a)], b[np.isfinite(b)]
        p = psi(a, b)
        ks = stats.ks_2samp(a, b) if len(a) > 5 and len(b) > 5 else None
        level = "insufficient" if np.isnan(p) else "none" if p < 0.1 else "moderate" if p < 0.25 else "significant"
        rows.append(
            {
                "feature": col,
                "psi": p,
                "reference_missing_rate": 1 - len(a) / len(reference) if len(reference) else np.nan,
                "current_missing_rate": 1 - len(b) / len(current) if len(current) else np.nan,
                "ks_stat": ks.statistic if ks else np.nan,
                "ks_pvalue": ks.pvalue if ks else np.nan,
                "ref_mean": float(np.mean(a)) if len(a) else np.nan,
                "cur_mean": float(np.mean(b)) if len(b) else np.nan,
                "drift": level,
            }
        )
    return pd.DataFrame(rows)


def window_split(df: pd.DataFrame, date_col: str, current_days: int = 60, reference_days: int = 180):
    end = df[date_col].max()
    cur = df[df[date_col] > end - pd.Timedelta(days=current_days)]
    ref = df[
        (df[date_col] <= end - pd.Timedelta(days=current_days))
        & (df[date_col] > end - pd.Timedelta(days=current_days + reference_days))
    ]
    return ref, cur


def pipeline_health(daily_counts: pd.Series, expected_min: float | None = None) -> dict[str, float | bool]:
    """Detect pipeline failures: missing days, zero-volume days, sudden volume collapse."""
    s = daily_counts
    full = pd.date_range(s.index.min(), s.index.max(), freq="D")
    missing = len(full.difference(s.index))
    zeros = int((s.reindex(full, fill_value=0) == 0).sum())
    recent = s.tail(7).mean()
    prior = s.iloc[-35:-7].mean() if len(s) > 35 else s.mean()
    collapse = bool(prior > 0 and recent < 0.4 * prior)
    return {
        "missing_days": float(missing),
        "zero_volume_days": float(zeros),
        "recent_vs_prior": float(recent / prior) if prior else float("nan"),
        "volume_collapse": collapse,
        "healthy": bool(missing == 0 and not collapse and (expected_min is None or recent >= expected_min)),
    }


def delivery_performance_windows(test: pd.DataFrame) -> pd.DataFrame:
    """Monitor held-out discrimination and probability calibration by chronological half."""
    half = len(test) // 2
    rows = []
    for name, window in (("earlier", test.iloc[:half]), ("recent", test.iloc[half:])):
        known = window[["is_late", "p_late"]].dropna()
        y, p = known.is_late, known.p_late
        rows.append(
            {
                "window": name,
                "observations": len(known),
                "observed_late_rate": y.mean(),
                "predicted_late_rate": p.mean(),
                "brier": brier_score_loss(y, p, pos_label=1) if len(y) else np.nan,
                "auc": roc_auc_score(y, p) if y.nunique() == 2 else np.nan,
            }
        )
    return pd.DataFrame(rows)
