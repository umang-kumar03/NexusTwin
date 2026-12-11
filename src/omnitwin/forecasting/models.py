"""Demand forecasting with chronological backtesting.

Models
------
* SeasonalNaive(7)      - baseline: value from same weekday last week.
* MovingAverage(28)     - baseline: flat mean of the last 28 days.
* LightGBMGlobal        - one global gradient-boosting model across categories with
                          lag/rolling/calendar features, direct multi-horizon (features
                          only use information available at forecast origin => no leakage),
                          plus quantile models (P10/P90) for prediction intervals.

All metrics come from a chronological train/test split: the model never sees the
test window. Intervals are checked for empirical coverage (calibration).
"""

from __future__ import annotations

from dataclasses import dataclass

import lightgbm as lgb
import numpy as np
import pandas as pd

from omnitwin.common.provenance import Provenance

LAGS = [7, 14, 21, 28]


def mae(y, p):
    return float(np.mean(np.abs(np.asarray(y) - np.asarray(p))))


def rmse(y, p):
    return float(np.sqrt(np.mean((np.asarray(y) - np.asarray(p)) ** 2)))


def wape(y, p):
    y, p = np.asarray(y, float), np.asarray(p, float)
    return float(np.sum(np.abs(y - p)) / max(np.sum(np.abs(y)), 1e-9))


@dataclass
class ForecastResult:
    model: str
    forecast: pd.DataFrame  # columns: date, category, yhat, lo, hi
    metrics: dict[str, float]
    provenance: str = Provenance.ESTIMATED.value


def _long(daily: pd.DataFrame) -> pd.DataFrame:
    df = daily.copy()
    df.index.name = "date"
    out = df.reset_index().melt(id_vars="date", var_name="category", value_name="y")
    return out.sort_values(["category", "date"]).reset_index(drop=True)


def make_features(long: pd.DataFrame, origin: pd.Timestamp, horizon: int) -> pd.DataFrame:
    """Direct-horizon features for every (category, target date) after `origin`.

    Each target row at horizon h uses only observations dated <= origin.
    """
    hist = long[long.date <= origin]
    rows = []
    cats = sorted(hist.category.unique())
    for cat in cats:
        s = hist[hist.category == cat].set_index("date").y
        if len(s) < 35:
            continue
        last7, last28 = s.iloc[-7:].mean(), s.iloc[-28:].mean()
        std28 = s.iloc[-28:].std()
        wk = s.iloc[-28:]
        dow_profile = (wk.groupby(wk.index.dayofweek).mean() / max(wk.mean(), 1e-6)).to_dict()
        for h in range(1, horizon + 1):
            tgt = origin + pd.Timedelta(days=h)
            same_dow = s.iloc[-7 + ((h - 1) % 7)] if len(s) >= 7 else last7
            rows.append(
                {
                    "category": cat,
                    "date": tgt,
                    "h": h,
                    "dow": tgt.dayofweek,
                    "month": tgt.month,
                    "doy": tgt.dayofyear,
                    "last7": last7,
                    "last28": last28,
                    "std28": std28,
                    "same_dow_last_week": same_dow,
                    "dow_factor": dow_profile.get(tgt.dayofweek, 1.0),
                    "trend": last7 - last28,
                    "lag364": s.get(tgt - pd.Timedelta(days=364), np.nan),
                }
            )
    f = pd.DataFrame(rows)
    f["category"] = f["category"].astype("category")
    return f


FEATURES = [
    "h",
    "dow",
    "month",
    "doy",
    "last7",
    "last28",
    "std28",
    "same_dow_last_week",
    "dow_factor",
    "trend",
    "lag364",
    "category",
]


class LightGBMGlobal:
    """Global direct multi-horizon LightGBM with quantile intervals."""

    def __init__(self, horizon: int = 28, seed: int = 42):
        self.horizon, self.seed = horizon, seed
        self.models: dict[str, lgb.LGBMRegressor] = {}
        self.categories: list[str] = []

    def _training_set(self, long: pd.DataFrame, train_end: pd.Timestamp) -> pd.DataFrame:
        origins = pd.date_range(
            long.date.min() + pd.Timedelta(days=60), train_end - pd.Timedelta(days=self.horizon), freq="7D"
        )
        frames = []
        y = long.set_index(["category", "date"]).y
        for o in origins:
            f = make_features(long[long.date <= train_end], o, self.horizon)
            f["y"] = y.reindex(list(zip(f.category.astype(str), f.date))).values
            frames.append(f)
        data = pd.concat(frames, ignore_index=True).dropna(subset=["y"])
        data["category"] = pd.Categorical(data.category.astype(str), categories=self.categories)
        return data

    def fit(self, daily: pd.DataFrame, train_end: pd.Timestamp) -> LightGBMGlobal:
        long = _long(daily)
        self.categories = sorted(long.category.unique())
        data = self._training_set(long, train_end)
        base = dict(
            n_estimators=300,
            learning_rate=0.04,
            num_leaves=31,
            min_child_samples=30,
            subsample=0.8,
            subsample_freq=1,
            colsample_bytree=0.9,
            random_state=self.seed,
            verbose=-1,
        )
        for name, obj in {
            "mean": dict(objective="poisson"),
            "lo": dict(objective="quantile", alpha=0.1),
            "hi": dict(objective="quantile", alpha=0.9),
        }.items():
            m = lgb.LGBMRegressor(**base, **obj)
            m.fit(data[FEATURES], data["y"])
            self.models[name] = m
        self.n_train_rows_ = len(data)
        return self

    def predict(self, daily: pd.DataFrame, origin: pd.Timestamp) -> pd.DataFrame:
        f = make_features(_long(daily), origin, self.horizon)
        f["category"] = pd.Categorical(f.category.astype(str), categories=self.categories)
        out = f[["date", "category"]].copy()
        out["category"] = out.category.astype(str)
        out["yhat"] = np.clip(self.models["mean"].predict(f[FEATURES]), 0, None)
        lo = np.clip(self.models["lo"].predict(f[FEATURES]), 0, None)
        hi = np.clip(self.models["hi"].predict(f[FEATURES]), 0, None)
        out["lo_raw"], out["hi_raw"] = np.minimum(lo, out.yhat), np.maximum(hi, out.yhat)
        adjustment = getattr(self, "interval_adjustment", 0.0)
        out["lo"] = (out.lo_raw - adjustment).clip(lower=0)
        out["hi"] = out.hi_raw + adjustment
        out["lo_pooled"], out["hi_pooled"] = out.lo, out.hi
        exponent = getattr(self, "interval_scale_exponent", 0.0)
        if exponent:
            scale = (out.hi_raw - out.lo_raw).clip(lower=1).pow(exponent)
            padding = self.interval_scaled_adjustment * scale
            out["lo"] = (out.lo_raw - padding).clip(lower=0)
            out["hi"] = out.hi_raw + padding
        if getattr(self, "interval_centers", None):
            center = out.category.map(self.interval_centers).fillna(0)
            out["lo"], out["hi"] = _asymmetric_bounds(out, center, exponent, self.interval_scaled_adjustment)
        return out.reset_index(drop=True)

    def explain(self, daily: pd.DataFrame, origin: pd.Timestamp, category: str, horizon_day: int) -> pd.Series:
        """Return exact LightGBM TreeSHAP contributions in raw Poisson log-mean units."""
        if not 1 <= horizon_day <= self.horizon:
            raise ValueError("Invalid forecast horizon")
        f = make_features(_long(daily), origin, horizon_day)
        row = f.loc[(f.category == category) & (f.h == horizon_day), FEATURES].copy()
        if len(row) != 1:
            raise ValueError("Invalid category or forecast horizon")
        row["category"] = pd.Categorical(row.category.astype(str), categories=self.categories)
        values = self.models["mean"].booster_.predict(row, pred_contrib=True)[0]
        return pd.Series(values, index=[*FEATURES, "base_value"], name="log_mean_contribution")

    def feature_importance(self) -> pd.Series:
        m = self.models["mean"]
        return pd.Series(m.booster_.feature_importance("gain"), index=FEATURES).sort_values(ascending=False)


def discrete_demand_bounds(frame: pd.DataFrame) -> tuple[pd.Series, pd.Series]:
    """Snap calibrated endpoints to the nearest integer demand, retaining the point estimate."""
    return np.minimum(frame.lo.round(), frame.yhat), np.maximum(frame.hi.round(), frame.yhat)


def _asymmetric_bounds(frame: pd.DataFrame, center: pd.Series, exponent: float, radius: float):
    scale = (frame.hi_raw - frame.lo_raw).clip(lower=1).pow(exponent)
    lo = np.minimum(frame.lo_raw + center - radius * scale, frame.yhat).clip(lower=0)
    hi = np.maximum(frame.hi_raw + center + radius * scale, frame.yhat)
    return lo, hi


def fit_calibrated(
    daily: pd.DataFrame, origin: pd.Timestamp, horizon: int, seed: int, *, recenter: bool = False
) -> LightGBMGlobal:
    """Reserve two completed horizons for interval calibration before the forecast origin."""
    cutoff = origin - pd.Timedelta(days=2 * horizon)
    model = LightGBMGlobal(horizon=horizon, seed=seed)
    if cutoff - daily.index[0] < pd.Timedelta(days=75 + horizon):
        return model.fit(daily.loc[:origin], train_end=origin)
    model.fit(daily.loc[:cutoff], train_end=cutoff)
    calibration = []
    actuals = _long(daily.loc[:origin]).rename(columns={"y": "actual"})
    for start in (cutoff, cutoff + pd.Timedelta(days=horizon)):
        calibration.append(model.predict(daily.loc[:start], start).merge(actuals, on=["date", "category"]))

    def scales(frame, exponent):
        return (frame.hi_raw - frame.lo_raw).clip(lower=1).pow(exponent)

    def padding(frame, exponent):
        scores = np.sort(np.maximum(frame.lo_raw - frame.actual, frame.actual - frame.hi_raw) / scales(frame, exponent))
        rank = min(len(scores), int(np.ceil(0.8 * (len(scores) + 1))))
        return max(0.0, float(scores[rank - 1])) if rank else 0.0

    def loss(exponent):
        first, second = calibration
        pad = padding(first, exponent) * scales(second, exponent)
        lo, hi = (second.lo_raw - pad).clip(lower=0), second.hi_raw + pad
        penalty = (lo - second.actual).clip(lower=0) + (second.actual - hi).clip(lower=0)
        return float((hi - lo + 10 * penalty).mean())

    combined = pd.concat(calibration, ignore_index=True)
    model.interval_adjustment = padding(combined, 0.0)
    model.interval_scale_exponent = min((0.0, 0.25, 0.5, 1.0), key=loss)
    exponent = model.interval_scale_exponent
    model.interval_scaled_adjustment = padding(combined, exponent)
    if recenter:
        first, second = calibration

        def centers(frame):
            drift = (frame.actual - frame.yhat).groupby(frame.category).median()
            return 0.5 * drift

        def recentered(frame, adjustment):
            offset = frame.category.map(adjustment).fillna(0)
            return frame.assign(lo_raw=frame.lo_raw + offset, hi_raw=frame.hi_raw + offset)

        candidate = centers(first)
        radius = padding(recentered(first, candidate), exponent)
        lo, hi = _asymmetric_bounds(second, second.category.map(candidate).fillna(0), exponent, radius)
        miss = (lo - second.actual).clip(lower=0) + (second.actual - hi).clip(lower=0)
        if float((hi - lo + 10 * miss).mean()) < loss(exponent):
            model.interval_centers = centers(combined).to_dict()
            model.interval_scaled_adjustment = padding(recentered(combined, model.interval_centers), exponent)
    return model


def seasonal_naive(daily: pd.DataFrame, origin: pd.Timestamp, horizon: int) -> pd.DataFrame:
    hist = daily.loc[:origin]
    rows = []
    for c in daily.columns:
        s = hist[c]
        resid = (s - s.shift(7)).dropna().iloc[-56:]
        q_lo, q_hi = resid.quantile(0.1), resid.quantile(0.9)
        for h in range(1, horizon + 1):
            v = float(s.iloc[-7 + ((h - 1) % 7)])
            rows.append((origin + pd.Timedelta(days=h), c, v, max(v + q_lo, 0), v + q_hi))
    return pd.DataFrame(rows, columns=["date", "category", "yhat", "lo", "hi"])


def moving_average(daily: pd.DataFrame, origin: pd.Timestamp, horizon: int, window: int = 28) -> pd.DataFrame:
    hist = daily.loc[:origin]
    rows = []
    for c in daily.columns:
        s = hist[c].iloc[-window:]
        m, sd = float(s.mean()), float(s.std())
        for h in range(1, horizon + 1):
            rows.append((origin + pd.Timedelta(days=h), c, m, max(m - 1.2816 * sd, 0), m + 1.2816 * sd))
    return pd.DataFrame(rows, columns=["date", "category", "yhat", "lo", "hi"])


def evaluate(fc: pd.DataFrame, daily: pd.DataFrame) -> dict[str, float]:
    actual = _long(daily).rename(columns={"y": "actual"})
    m = fc.merge(actual, on=["date", "category"], how="inner")
    tot_a = m.groupby("date").actual.sum()
    tot_p = m.groupby("date").yhat.sum()
    return {
        "MAE": mae(m.actual, m.yhat),
        "RMSE": rmse(m.actual, m.yhat),
        "WAPE": wape(m.actual, m.yhat),
        "coverage_80": float(((m.actual >= m.lo) & (m.actual <= m.hi)).mean()),
        "interval_score": float(
            (m.hi - m.lo + 10 * ((m.lo - m.actual).clip(lower=0) + (m.actual - m.hi).clip(lower=0))).mean()
        ),
        "total_WAPE": wape(tot_a, tot_p),
        "n_points": float(len(m)),
    }


def rolling_backtest(
    daily: pd.DataFrame, test_days: int = 56, horizon: int = 28, seed: int = 42
) -> tuple[pd.DataFrame, dict[str, ForecastResult], LightGBMGlobal]:
    """Chronological backtest with non-overlapping origins inside the final `test_days`.

    The LightGBM model is trained once on data strictly before the first test origin.
    Returns a metrics table, per-model forecasts and the fitted model.
    """
    first_origin = daily.index[-test_days - 1]
    origins = [first_origin + pd.Timedelta(days=k) for k in range(0, test_days, horizon)]
    model = fit_calibrated(daily, first_origin, horizon, seed)
    results: dict[str, list[pd.DataFrame]] = {"seasonal_naive_7": [], "moving_average_28": [], "lightgbm_global": []}
    for o in origins:
        results["seasonal_naive_7"].append(seasonal_naive(daily, o, horizon))
        results["moving_average_28"].append(moving_average(daily, o, horizon))
        forecast = model.predict(daily.loc[:o], o)
        forecast["lo"], forecast["hi"] = discrete_demand_bounds(forecast)
        results["lightgbm_global"].append(forecast)
    out, table = {}, []
    for name, parts in results.items():
        fc = pd.concat(parts, ignore_index=True)
        fc = fc[fc.date <= daily.index[-1]]
        met = evaluate(fc, daily)
        raw = fc.assign(lo=fc.lo_raw, hi=fc.hi_raw) if name == "lightgbm_global" else fc
        met["coverage_raw_80"] = evaluate(raw, daily)["coverage_80"]
        met["interval_width"] = float((fc.hi - fc.lo).mean())
        met["integer_demand_bounds"] = name == "lightgbm_global"
        pooled = fc.assign(lo=fc.lo_pooled, hi=fc.hi_pooled) if name == "lightgbm_global" else fc
        met["coverage_pooled_80"] = evaluate(pooled, daily)["coverage_80"]
        met["interval_width_pooled"] = float((pooled.hi - pooled.lo).mean())
        met["interval_width_raw"] = float((raw.hi - raw.lo).mean())
        out[name] = ForecastResult(name, fc, met)
        table.append({"model": name, **met})
    return pd.DataFrame(table).set_index("model"), out, model


def forecast_future(daily: pd.DataFrame, horizon: int = 28, seed: int = 42) -> tuple[pd.DataFrame, LightGBMGlobal]:
    """Fit and calibrate on observed history and forecast `horizon` days beyond the last observation."""
    origin = daily.index[-1]
    model = fit_calibrated(daily, origin, horizon, seed)
    forecast = model.predict(daily, origin)
    forecast["lo"], forecast["hi"] = discrete_demand_bounds(forecast)
    return forecast, model
