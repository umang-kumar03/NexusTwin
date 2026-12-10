import pandas as pd
import pytest

from omnitwin.forecasting.research import evaluate_monthly, read_demand_csv


def test_monthly_upload_validation_and_chronological_evaluation():
    dates = pd.date_range("2010-01-01", periods=84, freq="MS")
    frame = pd.DataFrame({"date": dates.strftime("%Y-%m-%d"), "demand": range(100, 184)})
    series = read_demand_csv(frame.to_csv(index=False).encode())
    scores, forecasts, _ = evaluate_monthly(series)
    assert len(forecasts) == 24
    assert scores["WAPE"].notna().all()
    changed = series.copy()
    changed.iloc[-1] += 1000
    _, repeated, _ = evaluate_monthly(changed)
    pd.testing.assert_frame_equal(forecasts.drop(columns="actual"), repeated.drop(columns="actual"))

    with pytest.raises(ValueError, match="without gaps"):
        read_demand_csv(frame.drop(index=25).to_csv(index=False).encode())
    with pytest.raises(ValueError, match="exactly two"):
        read_demand_csv(b"date,value\n2020-01-01,10")
