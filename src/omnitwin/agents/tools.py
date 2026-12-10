"""Approved analytical tools available to agents, with permissions and traces.

Agents never compute business metrics themselves: they call these deterministic tools,
and every call is permission-checked, timed, recorded in a trace and audit-logged.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel

from omnitwin.digital_twin.scenario import ScenarioConfig
from omnitwin.governance.rbac import AccessDenied, Permission, has_permission
from omnitwin.governance.safety import ExecutionBudget


class ToolCall(BaseModel):
    agent: str
    tool: str
    args: dict
    status: str  # ok | denied | error | budget_exceeded
    seconds: float
    summary: str = ""


@dataclass
class Tool:
    name: str
    description: str
    permission: Permission
    fn: Callable[..., Any]


@dataclass
class ToolRegistry:
    platform: Any
    budget: ExecutionBudget
    role: str = "agent"
    trace: list[ToolCall] = field(default_factory=list)
    context: ScenarioConfig = field(default_factory=lambda: ScenarioConfig(name="context", horizon_days=60))
    allowed: dict[str, set[str]] = field(default_factory=dict)  # agent -> tool names
    tools: dict[str, Tool] = field(default_factory=dict)

    def __post_init__(self):
        p = self.platform
        n_runs = 24
        self._add("get_kpis", "Historical business KPIs", Permission.READ_KPIS, lambda: p.kpis())
        self._add("get_alerts", "Rule-based business alerts", Permission.READ_KPIS, lambda: p.alerts())
        self._add("get_forecast", "28-day category demand forecast", Permission.RUN_FORECAST, lambda: p.future_forecast)
        self._add(
            "get_inventory_policy", "Safety stock / reorder status", Permission.READ_DATA, lambda: p.inventory_policy()
        )
        self._add(
            "get_supplier_dependency",
            "Supplier concentration",
            Permission.READ_DATA,
            lambda: __import__("omnitwin.inventory.analytics", fromlist=["x"]).supplier_dependency(p.data.enterprise),
        )
        self._add(
            "get_delivery_model_metrics", "Delay model metrics", Permission.READ_DATA, lambda: p.delay_model.metrics
        )
        self._add(
            "get_satisfaction",
            "Customer satisfaction summary",
            Permission.READ_DATA,
            lambda: __import__("omnitwin.customers.analytics", fromlist=["x"]).satisfaction_summary(p.data.orders),
        )
        self._add(
            "get_data_quality",
            "Data-quality report",
            Permission.READ_DATA,
            lambda: {
                "passed": p.data.quality.passed,
                "score": p.data.quality.score,
                "provenance": p.data.provenance.value,
            },
        )
        self._add(
            "simulate_vs_baseline",
            "Monte Carlo: context + levers vs context",
            Permission.RUN_SIMULATION,
            lambda levers, name="proposal": p.compare_to_baseline(
                self.context.model_copy(update={**levers, "name": name}), n_runs, base_scenario=self.context
            ),
        )
        self._add(
            "crisis_outlook",
            "Forward crisis probabilities",
            Permission.RUN_SIMULATION,
            lambda: p.crisis_outlook(self.context, n_runs=24),
        )
        self._add(
            "optimize_strategy",
            "Simulation-based strategy optimisation",
            Permission.RUN_OPTIMIZATION,
            lambda **kw: p.optimize(base=self.context, screen_runs=6, final_runs=16, max_candidates=30, **kw),
        )
        self._add(
            "run_sql",
            "Validated read-only SQL",
            Permission.RUN_SQL_READONLY,
            lambda query: p.sql(query, role="agent", actor="agent"),
        )
        self._add(
            "approve_decision", "Approve a decision (humans only)", Permission.APPROVE_DECISION, lambda **kw: None
        )

    def _add(self, name, desc, perm, fn):
        self.tools[name] = Tool(name, desc, perm, fn)

    def call(self, agent: str, tool_name: str, /, **args) -> Any:
        name = tool_name
        t0 = time.monotonic()
        tool = self.tools.get(name)
        if tool is None:
            raise KeyError(name)
        if name not in self.allowed.get(agent, set()) or not has_permission(self.role, tool.permission):
            self.trace.append(
                ToolCall(
                    agent=agent,
                    tool=name,
                    args=_safe(args),
                    status="denied",
                    seconds=0.0,
                    summary=f"{agent} is not permitted to use {name}",
                )
            )
            self.platform.gov.log(agent, self.role, "tool.denied", name, {"args": _safe(args)})
            raise AccessDenied(f"{agent} may not call {name}")
        self.budget.tick(f"{agent}.{name}")
        try:
            out = tool.fn(**args)
            status = "ok"
            return out
        except Exception as exc:  # recorded, then re-raised for safe failure handling upstream
            status = f"error: {exc.__class__.__name__}"
            raise
        finally:
            dt = time.monotonic() - t0
            self.trace.append(ToolCall(agent=agent, tool=name, args=_safe(args), status=status, seconds=round(dt, 3)))
            self.platform.gov.log(agent, self.role, "tool.call", name, {"status": status, "seconds": round(dt, 3)})


def _safe(args: dict) -> dict:
    return {k: (v if isinstance(v, (int, float, str, bool, type(None))) else str(v)[:200]) for k, v in args.items()}
