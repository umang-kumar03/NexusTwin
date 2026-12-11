"""Regression coverage of the isolated anonymous portfolio surface."""

from dataclasses import replace
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from omnitwin.common.provenance import Provenance
from omnitwin.data_engineering.loader import load_enterprise_data, load_raw_tables
from omnitwin.portfolio import PortfolioPlatform

DASH = Path(__file__).resolve().parents[2] / "dashboard"


def test_synthetic_source_never_checks_raw_data(monkeypatch):
    from omnitwin.data_engineering import loader

    def denied(*args):
        pytest.fail("Portfolio loader accessed the enterprise data directory")

    monkeypatch.setattr(loader, "resolve_path", denied)
    monkeypatch.setattr(loader, "real_olist_available", denied)
    monkeypatch.setenv("NEXUSTWIN_DATASET__SOURCE", "olist")
    tables, provenance = load_raw_tables(source="synthetic", n_orders=100, seed=42)
    assert provenance == Provenance.SYNTHETIC_SAMPLE and len(tables["orders"]) == 100


def test_portfolio_has_no_enterprise_storage_or_operations():
    data = load_enterprise_data(source="synthetic", n_orders=800, seed=42)
    first, second = PortfolioPlatform(data), PortfolioPlatform(data)
    assert first._mc_cache is not second._mc_cache
    for attr in ("gov", "registry", "db_url", "artifacts"):
        assert not hasattr(first, attr)
    with pytest.raises(PermissionError):
        first.sql("SELECT 1")
    with pytest.raises(PermissionError):
        first.ensure_database()
    with pytest.raises(PermissionError):
        first.train_models()
    with pytest.raises(ValueError):
        PortfolioPlatform(replace(data, provenance=Provenance.REAL))


def test_public_route_allowlist_preserves_enterprise_navigation(monkeypatch):
    monkeypatch.syspath_prepend(str(DASH))
    from components import navigation

    monkeypatch.setattr(navigation.st, "Page", lambda path, **kwargs: path.name)
    portfolio = [path for pages in navigation.navigation_pages(portfolio=True).values() for path in pages]
    enterprise = [path for pages in navigation.navigation_pages().values() for path in pages]
    assert len(portfolio) == 13 and len(enterprise) == 16
    assert set(enterprise) - set(portfolio) == {"12_war_room.py", "13_ask.py", "15_audit.py"}


@pytest.mark.slow
def test_portfolio_simulation_history_is_session_local(monkeypatch):
    monkeypatch.syspath_prepend(str(DASH))
    path = DASH / "views" / "09_scenario_lab.py"

    def start():
        app = AppTest.from_file(str(path), default_timeout=180)
        app.session_state["_nexustwin_portfolio"] = True
        return app.run()

    first = start()
    first.text_input[0].set_value("Visitor one")
    first.slider[-1].set_value(5)
    next(b for b in first.button if "Run simulation" in b.label).click().run()
    assert not first.exception
    next(b for b in first.button if "Save comparison" in b.label).click().run()
    assert first.session_state["portfolio_scenarios"][0]["Scenario"] == "Visitor one"
    second = start()
    assert not second.exception and "portfolio_scenarios" not in second.session_state
    assert first.session_state["_portfolio_platform"] is not second.session_state["_portfolio_platform"]
