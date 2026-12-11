"""OmniTwinPlatform: single facade used by the API, the dashboard and the agents.

Keeps one consistent business state (data + trained models + governance store) and
exposes deterministic analytical tools. Nothing here fabricates numbers: every value
is computed from data, a trained model, or a simulation, and carries a provenance label.
"""

from __future__ import annotations

import json
import time
from functools import cached_property
from pathlib import Path

import numpy as np
import pandas as pd

from omnitwin.common.config import PROJECT_ROOT, database_url, get_config
from omnitwin.common.logging import get_logger, log_event
from omnitwin.common.provenance import Provenance
from omnitwin.crisis_prediction.early_warning import EarlyWarningModel, forward_risk, train_early_warning
from omnitwin.customers import analytics as cust
from omnitwin.data_engineering.database import get_engine, read_only_query, write_tables
from omnitwin.data_engineering.loader import EnterpriseData, load_enterprise_data
from omnitwin.dependency_graph import graph as dg
from omnitwin.digital_twin.scenario import ScenarioConfig
from omnitwin.finance import analytics as fin
from omnitwin.forecasting.models import forecast_future, rolling_backtest
from omnitwin.governance.rbac import Permission, require
from omnitwin.monitoring.drift import delivery_performance_windows
from omnitwin.governance.sql_guard import validate_readonly_sql
from omnitwin.governance.store import GovernanceStore
from omnitwin.inventory import analytics as inv
from omnitwin.logistics import analytics as lgx
from omnitwin.monitoring.registry import ModelRegistry
from omnitwin.optimization.optimizer import Constraints, optimize_strategy
from omnitwin.sales import analytics as sales
from omnitwin.scenario_engine.monte_carlo import MonteCarloResult, compare, department_health, run_monte_carlo

log = get_logger("omnitwin.platform")


class OmniTwinPlatform:
    def __init__(
        self,
        data: EnterpriseData | None = None,
        seed: int | None = None,
        artifacts_dir: str | Path | None = None,
        db_url: str | None = None,
    ):
        cfg = get_config()
        self.cfg = cfg
        self.seed = seed if seed is not None else int(cfg["project"]["default_seed"])
        self.artifacts = Path(artifacts_dir) if artifacts_dir else PROJECT_ROOT / "artifacts"
        self.artifacts.mkdir(parents=True, exist_ok=True)
        self._data = data
        self.db_url = db_url or (f"sqlite:///{self.artifacts / 'omnitwin.db'}" if artifacts_dir else database_url())
        self.gov = GovernanceStore(self.artifacts / "governance.db")
        self.registry = ModelRegistry(self.artifacts / "models")
        self._mc_cache: dict[str, MonteCarloResult] = {}
        self.start_date = None

    # ------------------------------------------------------------------ data
    @property
    def data(self) -> EnterpriseData:
        if self._data is None:
            self._data = load_enterprise_data(seed=self.seed)
        return self._data

    @property
    def sim_start(self) -> pd.Timestamp:
        return self.data.daily_cat.index[-1] + pd.Timedelta(days=1)

    def ensure_database(self) -> dict[str, int]:
        eng = get_engine(self.db_url)
        tables = dict(self.data.tables)
        f = self.data.fact.copy()
        tables["fact_order_items"] = f.drop(
            columns=[
                c
                for c in f.columns
                if f[c].dtype == "object"
                and c
                not in {"order_id", "category", "customer_state", "seller_state", "order_status", "customer_region"}
            ]
        )
        d = self.data.daily_cat.reset_index().melt(id_vars="date", var_name="category", value_name="units")
        tables["daily_category_units"] = d
        for k, v in self.data.enterprise.to_frames().items():
            tables[f"enterprise_{k}"] = v
        counts = write_tables(tables, eng)
        self.gov.log("system", "admin", "database.initialized", eng.dialect.name, {"tables": len(counts)})
        return counts

    # ------------------------------------------------------------------ models
    def train_models(self, early_warning_histories: int = 100) -> dict[str, dict]:
        out = {}
        t = time.time()
        table, fcs, model = rolling_backtest(
            self.data.daily_cat,
            test_days=int(self.cfg["forecasting"]["test_days"]),
            horizon=int(self.cfg["forecasting"]["horizon_days"]),
            seed=self.seed,
        )
        best_base = table.drop("lightgbm_global").WAPE.min()
        lgb_wape = table.loc["lightgbm_global", "WAPE"]
        metrics = {k: float(v) for k, v in table.loc["lightgbm_global"].items()}
        metrics["best_baseline_WAPE"] = float(best_base)
        rec = self.registry.register(
            "demand_forecaster",
            model,
            metrics,
            "WAPE",
            True,
            validated=bool(lgb_wape <= best_base * 1.05),
            notes="LightGBM global direct multi-horizon; validated if within 5% of best baseline",
        )
        out["demand_forecaster"] = {
            "record": rec,
            "promotion": self.registry.promote_if_better("demand_forecaster", rec["version"]),
        }
        table.to_csv(self.artifacts / "forecast_backtest.csv")
        pd.concat([r.forecast.assign(model=n) for n, r in fcs.items()]).to_csv(
            self.artifacts / "forecast_backtest_points.csv", index=False
        )

        dm = lgx.train_delay_model(self.data.fact, seed=self.seed)
        rec = self.registry.register(
            "delivery_delay",
            dm,
            dm.metrics,
            "brier",
            True,
            validated=bool(dm.metrics["brier"] <= dm.metrics["brier_baseline"]),
        )
        out["delivery_delay"] = {
            "record": rec,
            "promotion": self.registry.promote_if_better("delivery_delay", rec["version"]),
        }

        ew, _ = train_early_warning(self.data.enterprise, n_histories=early_warning_histories, seed=self.seed)
        rec = self.registry.register(
            "crisis_early_warning",
            ew,
            ew.metrics,
            "brier",
            True,
            validated=bool(ew.metrics["brier"] < ew.metrics["brier_climatology"]),
        )
        out["crisis_early_warning"] = {
            "record": rec,
            "promotion": self.registry.promote_if_better("crisis_early_warning", rec["version"]),
        }
        (self.artifacts / "training_summary.json").write_text(
            json.dumps(
                {k: {"metrics": v["record"]["metrics"], "promotion": v["promotion"]} for k, v in out.items()},
                indent=2,
                default=str,
            )
        )
        self.gov.log("system", "admin", "models.trained", "all", {"seconds": round(time.time() - t, 1)})
        log_event(log, "models trained", seconds=round(time.time() - t, 1))
        for attr in ("delay_model", "early_warning"):
            self.__dict__.pop(attr, None)
        return out

    @cached_property
    def delay_model(self) -> lgx.DelayModel:
        m = self.registry.load_champion("delivery_delay")
        return m if m is not None else lgx.train_delay_model(self.data.fact, seed=self.seed)

    @cached_property
    def early_warning(self) -> EarlyWarningModel:
        m = self.registry.load_champion("crisis_early_warning")
        if m is None:
            m, _ = train_early_warning(self.data.enterprise, n_histories=60, seed=self.seed)
        return m

    @cached_property
    def _future_forecast_fit(self):
        return forecast_future(self.data.daily_cat, int(self.cfg["forecasting"]["horizon_days"]), self.seed)

    @property
    def future_forecast(self) -> pd.DataFrame:
        return self._future_forecast_fit[0]

    def forecast_explanation(self, category: str, horizon_day: int) -> pd.Series:
        daily = self.data.daily_cat
        return self._future_forecast_fit[1].explain(daily, daily.index[-1], category, horizon_day)

    def delivery_monitoring(self) -> pd.DataFrame:
        return delivery_performance_windows(self.delay_model.test_frame)

    def backtest_table(self) -> pd.DataFrame:
        p = self.artifacts / "forecast_backtest.csv"
        if p.exists():
            saved = pd.read_csv(p, index_col=0)
            if "integer_demand_bounds" in saved:
                return saved
        table, _, _ = rolling_backtest(self.data.daily_cat, seed=self.seed)
        return table

    # ------------------------------------------------------------------ analytics tools
    def kpis(self, start=None, end=None) -> dict[str, float]:
        f = self.data.fact
        k = sales.kpis(f, start, end)
        o = self.data.orders
        if start is not None:
            o = o[o.purchase_date >= pd.Timestamp(start)]
        if end is not None:
            o = o[o.purchase_date <= pd.Timestamp(end)]
        if start is not None:
            f = f[f.purchase_date >= pd.Timestamp(start)]
        if end is not None:
            f = f[f.purchase_date <= pd.Timestamp(end)]
        p = fin.pnl(f, self.data.enterprise)
        k.update(
            {
                "estimated_profit": float(p.operating_profit.sum()),
                "operating_cost": float(p[["cogs", "freight_cost", "opex", "marketing"]].sum().sum()),
                "avg_review": float(o.review_score.mean()),
                "late_rate": float(o.is_late.mean()),
                "avg_delivery_days": float(o.delivery_days.mean()),
            }
        )
        return k

    def inventory_policy(self, service: float = 0.95) -> pd.DataFrame:
        return inv.policy_table(self.data.enterprise, self.future_forecast, service)

    def simulate(
        self, scenario: ScenarioConfig, n_runs: int | None = None, seed: int | None = None
    ) -> MonteCarloResult:
        n_runs = n_runs or int(self.cfg["twin"]["default_runs"])
        seed = seed if seed is not None else self.seed
        key = json.dumps([scenario.model_dump(), n_runs, seed], sort_keys=True, default=str)
        if key not in self._mc_cache:
            self._mc_cache[key] = run_monte_carlo(self.data.enterprise, scenario, n_runs, seed, self.sim_start)
        return self._mc_cache[key]

    def baseline(self, horizon: int = 90, n_runs: int | None = None) -> MonteCarloResult:
        return self.simulate(ScenarioConfig(name="baseline", horizon_days=horizon), n_runs)

    def compare_to_baseline(
        self,
        scenario: ScenarioConfig,
        n_runs: int | None = None,
        base_scenario: ScenarioConfig | None = None,
        *,
        seed: int | None = None,
    ) -> dict:
        base_scenario = base_scenario or ScenarioConfig(name="baseline", horizon_days=scenario.horizon_days)
        paired_seed = self.seed if seed is None else seed
        base = self.simulate(base_scenario, n_runs, paired_seed)
        alt = self.simulate(scenario, n_runs, paired_seed)
        cmp_ = compare(base, alt)
        b, a = base.runs.mean(numeric_only=True), alt.runs.mean(numeric_only=True)
        health = department_health(a, b)
        shocks = dg.shocks_from_kpis(a.to_dict(), b.to_dict())
        impact = dg.propagate(self.graph, shocks)
        rar = fin.revenue_at_risk(alt.runs.revenue.values, float(b["revenue"]))
        return {
            "baseline": base,
            "scenario": alt,
            "comparison": cmp_,
            "health": health,
            "baseline_health": department_health(b, b),
            "impact": impact,
            "revenue_at_risk": rar,
            "affected_departments": [n for n, v in impact.items() if v >= 0.15 and n in dg.DEPARTMENTS],
        }

    def crisis_outlook(self, scenario: ScenarioConfig | None = None, n_runs: int = 40) -> pd.DataFrame:
        return forward_risk(self.data.enterprise, scenario or ScenarioConfig(horizon_days=60), n_runs, self.seed)

    def early_warning_now(self, scenario: ScenarioConfig | None = None) -> pd.DataFrame:
        """Run the learned early-warning model along a simulated trajectory (twin state)."""
        from omnitwin.digital_twin.engine import simulate

        r = simulate(
            self.data.enterprise, scenario or ScenarioConfig(horizon_days=60), seed=self.seed, start_date=self.sim_start
        )
        p = self.early_warning.predict_proba(r.daily)
        return pd.DataFrame(
            {
                "p_crisis_next_14d": p,
                "fill_rate": r.daily.fulfilled_units / r.daily.demand_units.replace(0, np.nan),
                "suppliers_down": r.daily.suppliers_down,
                "satisfaction": r.daily.satisfaction,
            }
        )

    def optimize(
        self,
        constraints: Constraints | None = None,
        risk_aversion: float = 0.5,
        base: ScenarioConfig | None = None,
        **kw,
    ):
        return optimize_strategy(
            self.data.enterprise,
            base or ScenarioConfig(name="opt-base", horizon_days=60),
            constraints,
            risk_aversion=risk_aversion,
            seed=self.seed,
            **kw,
        )

    @cached_property
    def graph(self):
        pen = cust.satisfaction_summary(self.data.orders)["late_penalty"]
        return dg.build_graph(self.data.enterprise, pen)

    def sql(self, query: str, role: str = "analyst", actor: str = "user") -> pd.DataFrame:
        require(role, Permission.RUN_SQL_READONLY)
        chk = validate_readonly_sql(query, int(self.cfg["governance"]["sql_row_limit"]))
        self.gov.log(actor, role, "sql.query", "data_db", {"sql": query[:500], "ok": chk.ok, "reason": chk.reason})
        if not chk.ok:
            raise ValueError(f"SQL rejected: {chk.reason}")
        return read_only_query(chk.sql, self.db_url, int(self.cfg["governance"]["sql_row_limit"]))

    # ------------------------------------------------------------------ command center
    def alerts(self) -> list[dict]:
        out = []
        o = self.data.orders.dropna(subset=["purchase_date"])
        end = o.purchase_date.max()
        recent = o[o.purchase_date > end - pd.Timedelta(days=30)]
        prior = o[(o.purchase_date <= end - pd.Timedelta(days=30)) & (o.purchase_date > end - pd.Timedelta(days=90))]
        if recent.is_late.mean() > prior.is_late.mean() * 1.2:
            out.append(
                {
                    "severity": "HIGH",
                    "department": "Logistics",
                    "evidence": "orders (last 30d vs prior 60d)",
                    "message": f"Late-delivery rate rose to {recent.is_late.mean():.1%} from {prior.is_late.mean():.1%}.",
                }
            )
        an = sales.detect_anomalies(self.data.daily_revenue).tail(30)
        if an.is_anomaly.any():
            n = int(an.is_anomaly.sum())
            out.append(
                {
                    "severity": "MEDIUM",
                    "department": "Sales",
                    "evidence": "Isolation Forest on daily revenue",
                    "message": f"{n} anomalous revenue day(s) in the last 30 days.",
                }
            )
        pol = self.inventory_policy()
        for _, r in pol[pol.status == "REORDER NOW"].iterrows():
            out.append(
                {
                    "severity": "HIGH",
                    "department": "Inventory",
                    "evidence": "inventory policy (synthetic stock)",
                    "message": f"{r.category}: stock {r.stock:.0f} below reorder point {r.reorder_point:.0f}.",
                }
            )
        dep = inv.supplier_dependency(self.data.enterprise)
        top = dep.iloc[0]
        if top.revenue_share > 0.35:
            out.append(
                {
                    "severity": "MEDIUM",
                    "department": "Suppliers",
                    "evidence": "supplier dependency analysis",
                    "message": f"{top.supplier} supplies {top.revenue_share:.0%} of modelled revenue (concentration risk).",
                }
            )
        return out

    def provenance_note(self) -> str:
        return (
            "Data source: "
            + self.data.provenance.value
            + ". Costs, inventory and capacities: "
            + Provenance.SYNTHETIC_ENTERPRISE.value
            + ". Scenario outputs: "
            + Provenance.SIMULATED.value
            + "."
        )
