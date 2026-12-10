import numpy as np
import pandas as pd

from omnitwin.forecasting.models import (
    LightGBMGlobal,
    _long,
    mae,
    make_features,
    rmse,
    rolling_backtest,
    seasonal_naive,
    wape,
)


def test_metrics():
    y, p = np.array([1, 2, 3]), np.array([1, 3, 1])
    assert mae(y, p) == 1.0
    assert np.isclose(rmse(y, p), np.sqrt(5 / 3))
    assert np.isclose(wape(y, p), 3 / 6)


def test_features_do_not_leak_future(data):
    long = _long(data.daily_cat)
    origin = data.daily_cat.index[-40]
    f1 = make_features(long, origin, 14)
    tampered = long.copy()
    tampered.loc[tampered.date > origin, "y"] = 10_000  # change the future
    f2 = make_features(tampered, origin, 14)
    pd.testing.assert_frame_equal(f1.drop(columns="lag364"), f2.drop(columns="lag364"))
    assert (f1.date > origin).all()


def test_lightgbm_predictions_are_ordered_and_non_negative(data):
    origin = data.daily_cat.index[-29]
    m = LightGBMGlobal(horizon=14, seed=1).fit(data.daily_cat, origin)
    fc = m.predict(data.daily_cat.loc[:origin], origin)
    assert len(fc) == 14 * data.daily_cat.shape[1]
    assert (fc.yhat >= 0).all() and (fc.lo <= fc.yhat).all() and (fc.hi >= fc.yhat).all()


def test_backtest_is_chronological_and_complete(data):
    table, res, _ = rolling_backtest(data.daily_cat, test_days=28, horizon=14, seed=1)
    assert set(table.index) == {"seasonal_naive_7", "moving_average_28", "lightgbm_global"}
    first_test = data.daily_cat.index[-29]
    for r in res.values():
        assert (r.forecast.date > first_test).all()
    assert table.WAPE.between(0, 5).all()


def test_seasonal_naive_repeats_last_week(data):
    o = data.daily_cat.index[-10]
    fc = seasonal_naive(data.daily_cat, o, 7)
    c = data.daily_cat.columns[0]
    expected = data.daily_cat.loc[:o, c].iloc[-7:].values
    assert np.allclose(fc[fc.category == c].yhat.values, expected)


def test_calibration_cannot_use_holdout_and_shap_is_additive(data):
    from omnitwin.forecasting.models import fit_calibrated

    origin = data.daily_cat.index[-29]
    horizon = 14
    original = fit_calibrated(data.daily_cat, origin, horizon, 42)
    changed = data.daily_cat.copy()
    changed.loc[changed.index > origin] += 10_000
    repeated = fit_calibrated(changed, origin, horizon, 42)
    expected = original.predict(data.daily_cat, origin)
    pd.testing.assert_frame_equal(expected, repeated.predict(changed, origin))
    assert original.interval_adjustment >= 0
    category = original.categories[0]
    value = expected.loc[expected.category.eq(category), "yhat"].iloc[0]
    assert np.isclose(np.exp(original.explain(data.daily_cat, origin, category, 1).sum()), value)
