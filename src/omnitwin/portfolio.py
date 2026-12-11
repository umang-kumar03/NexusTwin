"""File-free analytical workspace for one anonymous portfolio session."""

from functools import cached_property

from omnitwin.common.provenance import Provenance
from omnitwin.crisis_prediction.early_warning import train_early_warning
from omnitwin.data_engineering.loader import EnterpriseData
from omnitwin.forecasting.models import rolling_backtest
from omnitwin.logistics.analytics import train_delay_model
from omnitwin.platform import OmniTwinPlatform


class PortfolioPlatform(OmniTwinPlatform):
    """Reuse analytical methods without initializing enterprise storage or credentials."""

    def __init__(self, data: EnterpriseData) -> None:
        if data.provenance != Provenance.SYNTHETIC_SAMPLE:
            raise ValueError("Portfolio sessions require synthetic enterprise data")
        self._data = data
        self.seed = 42
        self.cfg = {"forecasting": {"horizon_days": 28}, "twin": {"default_runs": 20}}
        self._mc_cache = {}

    def ensure_database(self):
        raise PermissionError("Portfolio sessions do not initialize databases")

    def train_models(self, early_warning_histories=100):
        raise PermissionError("Portfolio sessions do not modify model registries")

    def sql(self, query, role="analyst", actor="user"):
        raise PermissionError("Portfolio sessions do not execute SQL")

    @cached_property
    def delay_model(self):
        return train_delay_model(self.data.fact, seed=self.seed)

    @cached_property
    def early_warning(self):
        return train_early_warning(self.data.enterprise, n_histories=60, seed=self.seed)[0]

    @cached_property
    def _portfolio_backtest(self):
        return rolling_backtest(self.data.daily_cat, seed=self.seed)[0]

    def backtest_table(self):
        return self._portfolio_backtest

    def simulate(self, scenario, n_runs=None, seed=None):
        if len(self._mc_cache) >= 8:
            self._mc_cache.pop(next(iter(self._mc_cache)))
        return super().simulate(scenario, min(n_runs or 20, 40), seed)
