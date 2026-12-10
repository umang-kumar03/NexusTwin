import pandas as pd

from omnitwin.common.provenance import Provenance
from omnitwin.data_engineering.olist_schema import OLIST_COLUMNS
from omnitwin.data_engineering.sample_generator import SampleSpec, generate_olist_sample
from omnitwin.data_engineering.validation import coerce_timestamps, validate_tables


def test_sample_is_deterministic():
    a = generate_olist_sample(SampleSpec(n_orders=1500, seed=3))
    b = generate_olist_sample(SampleSpec(n_orders=1500, seed=3))
    for k in a:
        pd.testing.assert_frame_equal(a[k], b[k])


def test_sample_follows_olist_schema():
    t = generate_olist_sample(SampleSpec(n_orders=1000, seed=1))
    for name, cols in OLIST_COLUMNS.items():
        assert list(t[name].columns) == cols


def test_validation_passes_on_sample_and_catches_errors():
    t = coerce_timestamps(generate_olist_sample(SampleSpec(n_orders=1000, seed=2)))
    assert validate_tables(t).passed
    bad = dict(t)
    bad["reviews"] = t["reviews"].assign(review_score=9)
    bad["order_items"] = t["order_items"].assign(product_id="missing")
    rep = validate_tables(bad)
    failed = set(rep.to_frame().query("not passed").check)
    assert {"score_range_1_5", "fk_product_id->products"} <= failed
    assert not rep.passed


def test_missing_table_is_an_error():
    t = generate_olist_sample(SampleSpec(n_orders=500, seed=2))
    t.pop("sellers")
    assert not validate_tables(t).passed


def test_loader_labels_provenance_and_builds_facts(data):
    assert data.provenance == Provenance.SYNTHETIC_SAMPLE
    assert data.quality.passed
    assert {"category", "distance_km", "is_late", "revenue"} <= set(data.fact.columns)
    assert not data.fact.order_status.isin(["canceled", "unavailable"]).any()
    assert len(data.top_categories) == data.daily_cat.shape[1]
    assert data.daily_cat.index.is_monotonic_increasing
    assert [s.step for s in data.lineage][:2] == ["ingest", "validate"]


def test_enterprise_params_calibrated_to_demand(data):
    e = data.enterprise
    peak = data.daily_cat.tail(120).sum(axis=1).quantile(0.95) / 1.15
    assert e.warehouse_capacity_per_day >= peak
    assert all(c.reorder_point > 0 and c.order_up_to > c.reorder_point for c in e.categories)
    assert {c.supplier for c in e.categories} <= {s.supplier for s in e.suppliers}
