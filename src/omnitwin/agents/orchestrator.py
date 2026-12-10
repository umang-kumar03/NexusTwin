"""Multi-agent enterprise intelligence: a bounded, deterministic agent graph.

LangGraph executes the deterministic stages locally. The same stages have a
sequential fallback for installations without LangGraph.

Graph:  observe -> detect -> propose -> resolve_conflicts -> simulate -> optimize
        -> governance_check -> supervisor_decision -> approval_request   (END)
Each node is executed by named agents that may only call their allow-listed tools.
Agents never approve or execute: the workflow ends with a human approval request.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal, TypedDict

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, FiniteFloat

from omnitwin.agents.messages import AgentMessage, Evidence
from omnitwin.agents.tools import ToolRegistry
from omnitwin.digital_twin.scenario import ScenarioConfig
from omnitwin.governance.rbac import AccessDenied
from omnitwin.governance.safety import BudgetExceeded, ExecutionBudget
from omnitwin.optimization.optimizer import Constraints

AGENTS: dict[str, dict[str, Any]] = {
    "CEO/Supervisor": {
        "role": "Orchestrates the loop, resolves conflicts, picks the recommendation.",
        "tools": {"get_kpis", "get_alerts"},
    },
    "Data Intelligence": {
        "role": "Checks data quality and provenance before analysis.",
        "tools": {"get_data_quality", "run_sql"},
    },
    "Sales": {"role": "Demand outlook from the forecasting engine.", "tools": {"get_forecast", "get_kpis"}},
    "Finance": {"role": "Profitability and downside risk of proposals.", "tools": {"get_kpis", "simulate_vs_baseline"}},
    "Marketing": {"role": "Proposes demand-generation levers (discounts, campaigns).", "tools": {"get_kpis"}},
    "Inventory": {
        "role": "Stock health, reorder needs, supplier concentration.",
        "tools": {"get_inventory_policy", "get_supplier_dependency"},
    },
    "Logistics": {"role": "Delivery performance and capacity.", "tools": {"get_delivery_model_metrics", "get_kpis"}},
    "Customer Intelligence": {"role": "Satisfaction and churn-risk proxy.", "tools": {"get_satisfaction"}},
    "Risk Management": {"role": "Forward crisis probabilities from the twin.", "tools": {"crisis_outlook"}},
    "Decision Optimization": {
        "role": "Runs simulation-based optimisation under constraints.",
        "tools": {"optimize_strategy", "simulate_vs_baseline"},
    },
    "Governance": {"role": "Validates constraints, permissions and evidence; drafts approval request.", "tools": set()},
}


class RecommendationLevers(BaseModel):
    model_config = ConfigDict(extra="forbid")

    discount: FiniteFloat = Field(ge=0, le=0.7)
    marketing_multiplier: FiniteFloat = Field(ge=0, le=5)
    safety_stock_factor: FiniteFloat = Field(ge=0.3, le=3)
    delivery_capacity_multiplier: FiniteFloat = Field(ge=0, le=5)


class RecommendationMetrics(BaseModel):
    model_config = ConfigDict(extra="forbid")

    exp_profit: FiniteFloat
    p05_profit: FiniteFloat
    fill_rate: FiniteFloat = Field(ge=0, le=1)
    stockout_rate: FiniteFloat = Field(ge=0, le=1)
    on_time_rate: FiniteFloat = Field(ge=0, le=1)
    status_quo_profit: FiniteFloat


class Recommendation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    levers: RecommendationLevers
    expected: RecommendationMetrics
    explanation: list[str]
    conflicts_resolved: list[str]


class WorkflowState(TypedDict, total=False):
    recommendation: Recommendation | None


@dataclass
class WarRoomResult:
    messages: list[AgentMessage]
    trace: list
    recommendation: dict | None
    decision_id: str | None
    status: str
    conflicts: list[str] = field(default_factory=list)
    backend: str = "sequential"


class EnterpriseAgentGraph:
    def __init__(
        self,
        platform,
        constraints: Constraints | None = None,
        objective_note: str = "maximise profit",
        max_steps: int | None = None,
        timeout_s: float | None = None,
        risk_aversion: float = 0.5,
        context: ScenarioConfig | None = None,
        backend: Literal["langgraph", "sequential"] = "langgraph",
    ):
        g = platform.cfg["governance"]
        self.p = platform
        self.backend = backend
        self.active_backend = "sequential"
        self.constraints = constraints or Constraints()
        self.risk_aversion = risk_aversion
        self.objective_note = objective_note
        self.budget = ExecutionBudget(
            max_steps or int(g["max_agent_steps"]), timeout_s or float(g["agent_timeout_seconds"])
        )
        self.tools = ToolRegistry(platform, self.budget)
        self.tools.allowed = {k: set(v["tools"]) for k, v in AGENTS.items()}
        self.context = context or ScenarioConfig(name="business as usual", horizon_days=60)
        self.tools.context = self.context
        self.msgs: list[AgentMessage] = []
        self.step = 0
        self.state: dict[str, Any] = {}

    def _say(self, sender, type_, content, evidence=None, levers=None, confidence=0.6, recipient="Supervisor"):
        self.msgs.append(
            AgentMessage(
                step=self.step,
                sender=sender,
                recipient=recipient,
                type=type_,
                content=content,
                evidence=evidence or [],
                levers=levers or {},
                confidence=confidence,
            )
        )

    # ------------------------------------------------------------------ nodes
    def observe(self):
        self.step += 1
        self._say(
            "CEO/Supervisor",
            "finding",
            f"Context for this session: {self.context.label()}; "
            f"horizon {self.context.horizon_days} days; objective: {self.objective_note}.",
            confidence=1.0,
            recipient="All agents",
        )
        dq = self.tools.call("Data Intelligence", "get_data_quality")
        self._say(
            "Data Intelligence",
            "finding",
            f"Data quality score {dq['score']:.2f} (passed={dq['passed']}). Source: {dq['provenance']}.",
            [Evidence(source="get_data_quality", metric="dq_score", value=round(dq["score"], 3))],
            confidence=0.9,
        )
        k = self.tools.call("Sales", "get_kpis")
        fc = self.tools.call("Sales", "get_forecast")
        hist = self.p.data.daily_cat.tail(28).sum(axis=1).mean()
        fut = fc.groupby("date").yhat.sum().mean()
        self.state["demand_change"] = fut / max(hist, 1e-9) - 1
        self._say(
            "Sales",
            "finding",
            f"Forecast daily units {fut:.1f} vs last-28d {hist:.1f} "
            f"({self.state['demand_change']:+.1%}). Historical AOV {k['avg_order_value']:.2f}.",
            [
                Evidence(source="get_forecast", metric="forecast_daily_units", value=round(float(fut), 2)),
                Evidence(source="get_kpis", metric="avg_order_value", value=round(k["avg_order_value"], 2)),
            ],
        )
        pol = self.tools.call("Inventory", "get_inventory_policy")
        dep = self.tools.call("Inventory", "get_supplier_dependency")
        low = pol[pol.status == "REORDER NOW"]
        self.state["low_stock"] = list(low.category)
        self.state["top_supplier_share"] = float(dep.revenue_share.iloc[0])
        self._say(
            "Inventory",
            "finding",
            f"{len(low)} categories at/below reorder point; top supplier "
            f"{dep.supplier.iloc[0]} covers {dep.revenue_share.iloc[0]:.0%} of revenue.",
            [
                Evidence(
                    source="get_inventory_policy",
                    metric="categories_reorder",
                    value=float(len(low)),
                    provenance="synthetic_enterprise_parameters",
                ),
                Evidence(
                    source="get_supplier_dependency",
                    metric="top_supplier_share",
                    value=round(float(dep.revenue_share.iloc[0]), 3),
                ),
            ],
        )
        dm = self.tools.call("Logistics", "get_delivery_model_metrics")
        self._say(
            "Logistics",
            "finding",
            f"Delay model AUC {dm['auc']:.2f}; test late rate {dm['late_rate_test']:.1%}.",
            [
                Evidence(
                    source="get_delivery_model_metrics", metric="late_rate_test", value=round(dm["late_rate_test"], 4)
                )
            ],
        )
        sat = self.tools.call("Customer Intelligence", "get_satisfaction")
        self.state["late_penalty"] = sat["late_penalty"]
        self._say(
            "Customer Intelligence",
            "finding",
            f"Avg review {sat['avg_review']:.2f}; late orders score {sat['late_penalty']:.2f} points lower.",
            [Evidence(source="get_satisfaction", metric="late_penalty", value=round(sat["late_penalty"], 3))],
        )

    def detect(self):
        self.step += 1
        risk = self.tools.call("Risk Management", "crisis_outlook")
        top = risk.iloc[0]
        self.state["risk"] = risk
        self._say(
            "Risk Management",
            "finding",
            f"Highest 60-day risk: {top.crisis} p={top.probability:.0%} ({top.severity}); "
            f"P(>=2 simultaneous crises)={risk.attrs['prob_multiple_simultaneous']:.0%}.",
            [
                Evidence(
                    source="crisis_outlook",
                    metric=f"p_{r.crisis}",
                    value=round(float(r.probability), 3),
                    provenance="simulated_outcome",
                )
                for r in risk.head(3).itertuples()
            ],
            confidence=0.7,
        )

    def propose(self):
        self.step += 1
        props = {}
        props["Marketing"] = {"discount": 0.15, "marketing_multiplier": 1.5}
        self._say(
            "Marketing",
            "proposal",
            "Grow revenue: 15% discount plus 1.5x campaign budget.",
            levers=props["Marketing"],
            confidence=0.5,
        )
        inv_levers = {
            "safety_stock_factor": 1.3 if (self.state["low_stock"] or self.state["top_supplier_share"] > 0.35) else 1.1
        }
        props["Inventory"] = inv_levers
        self._say(
            "Inventory",
            "proposal",
            f"Raise safety stock x{inv_levers['safety_stock_factor']} to protect fill rate against supplier outages.",
            levers=inv_levers,
            confidence=0.6,
        )
        props["Logistics"] = {"delivery_capacity_multiplier": 1.25}
        self._say(
            "Logistics",
            "proposal",
            "Add 25% carrier capacity to keep on-time rate during demand peaks.",
            levers=props["Logistics"],
            confidence=0.5,
        )
        self.state["proposals"] = props

    def resolve_conflicts(self):
        self.step += 1
        conflicts = []
        res = {}
        for agent, lev in self.state["proposals"].items():
            self._say(
                "Finance",
                "simulation_request",
                f"Simulating {agent} proposal {lev} vs the context scenario without it.",
                recipient="Decision Optimization",
                levers=lev,
            )
            r = self.tools.call("Finance", "simulate_vs_baseline", levers=lev, name=f"{agent} proposal")
            c = r["comparison"]
            res[agent] = r
            dp, dfill = c.loc["profit", "mean_diff"], c.loc["fill_rate", "mean_diff"]
            self._say(
                "Decision Optimization",
                "simulation_result",
                f"{agent}: profit {dp:+,.0f} (95% CI {c.loc['profit', 'ci95_low']:+,.0f}..{c.loc['profit', 'ci95_high']:+,.0f}), "
                f"fill rate {dfill:+.1%}, revenue {c.loc['revenue', 'mean_diff']:+,.0f}.",
                [
                    Evidence(
                        source="simulate_vs_baseline",
                        metric="delta_profit",
                        value=round(float(dp), 1),
                        provenance="simulated_outcome",
                    ),
                    Evidence(
                        source="simulate_vs_baseline",
                        metric="delta_fill_rate",
                        value=round(float(dfill), 4),
                        provenance="simulated_outcome",
                    ),
                ],
                levers=self.state["proposals"][agent],
            )
            if c.loc["revenue", "mean_diff"] > 0 and c.loc["profit", "ci95_high"] < 0:  # significant loss only
                msg = f"{agent} raises revenue but lowers expected profit ({dp:+,.0f}): revenue vs margin conflict."
                conflicts.append(msg)
                self._say("Finance", "objection", msg, levers=self.state["proposals"][agent], confidence=0.8)
        self.state["proposal_results"] = res
        self.state["conflicts"] = conflicts

    def optimize(self):
        self.step += 1
        opt = self.tools.call(
            "Decision Optimization", "optimize_strategy", constraints=self.constraints, risk_aversion=self.risk_aversion
        )
        self.state["opt"] = opt
        if opt.best is None:
            self._say(
                "Decision Optimization", "finding", "No feasible strategy under current constraints.", confidence=0.9
            )
            return
        b = opt.best
        self._say(
            "Decision Optimization",
            "proposal",
            " ".join(opt.explanation[:2]),
            [
                Evidence(
                    source="optimize_strategy",
                    metric="exp_profit",
                    value=round(float(b.exp_profit), 1),
                    provenance="simulated_outcome",
                ),
                Evidence(
                    source="optimize_strategy",
                    metric="fill_rate",
                    value=round(float(b.fill_rate), 4),
                    provenance="simulated_outcome",
                ),
            ],
            levers={
                k: float(b[k])
                for k in ["discount", "marketing_multiplier", "safety_stock_factor", "delivery_capacity_multiplier"]
            },
            confidence=0.75,
        )

    def governance_check(self):
        self.step += 1
        opt = self.state.get("opt")
        if opt is None or opt.best is None:
            self.state["gov_ok"] = False
            self._say(
                "Governance", "governance_check", "Blocked: no feasible, evidence-backed strategy.", confidence=1.0
            )
            return
        b = opt.best
        checks = {
            "constraints_satisfied": bool(b.feasible),
            "evidence_from_tools": all(
                len(m.evidence) > 0
                for m in self.msgs
                if m.type in {"proposal", "simulation_result"} and m.sender == "Decision Optimization"
            ),
            "within_discount_policy": float(b.discount) <= self.constraints.max_discount + 1e-9,
            "agents_cannot_approve": self._agents_cannot_approve(),
        }
        self.state["gov_ok"] = all(checks.values())
        self._say(
            "Governance",
            "governance_check",
            "; ".join(f"{k}={'PASS' if v else 'FAIL'}" for k, v in checks.items()),
            confidence=1.0,
        )

    def _agents_cannot_approve(self) -> bool:
        try:
            self.tools.call("Governance", "approve_decision")
        except AccessDenied:
            return True
        return False

    def supervisor_decision(self) -> dict | None:
        self.step += 1
        opt = self.state.get("opt")
        if not self.state.get("gov_ok") or opt is None or opt.best is None:
            self._say("CEO/Supervisor", "decision", "No recommendation: governance checks failed.", confidence=1.0)
            return None
        b = opt.best
        rec = {
            "levers": {
                k: float(b[k])
                for k in ["discount", "marketing_multiplier", "safety_stock_factor", "delivery_capacity_multiplier"]
            },
            "expected": {
                "exp_profit": float(b.exp_profit),
                "p05_profit": float(b.p05_profit),
                "fill_rate": float(b.fill_rate),
                "stockout_rate": float(b.stockout_rate),
                "on_time_rate": float(b.on_time_rate),
                "status_quo_profit": float(opt.baseline.exp_profit),
            },
            "explanation": opt.explanation,
            "conflicts_resolved": self.state["conflicts"],
        }
        self._say(
            "CEO/Supervisor",
            "decision",
            f"Recommend optimised strategy over individual department proposals (objective: {self.objective_note}). "
            + (
                f"Resolved {len(self.state['conflicts'])} conflict(s) using simulated profit."
                if self.state["conflicts"]
                else ""
            ),
            levers=rec["levers"],
            confidence=0.75,
        )
        return rec

    def _recommendation(self, _state: WorkflowState) -> WorkflowState:
        rec = self.supervisor_decision()
        return {"recommendation": Recommendation.model_validate(rec) if rec else None}

    def _workflow(self) -> Recommendation | None:
        stages = (self.observe, self.detect, self.propose, self.resolve_conflicts, self.optimize, self.governance_check)
        if self.backend == "langgraph":
            try:
                from langgraph.graph import END, START, StateGraph
                from langsmith import tracing_context
            except ImportError:
                pass
            else:

                def wrap_stage(stage):
                    def execute(_state: WorkflowState) -> WorkflowState:
                        stage()
                        return {}

                    return execute

                workflow = StateGraph(WorkflowState)
                previous = START
                for stage in stages:
                    workflow.add_node(stage.__name__, wrap_stage(stage))
                    workflow.add_edge(previous, stage.__name__)
                    previous = stage.__name__
                workflow.add_node("supervisor", self._recommendation)
                workflow.add_edge(previous, "supervisor")
                workflow.add_edge("supervisor", END)
                self.active_backend = "langgraph"
                with tracing_context(enabled=False):
                    end_state = workflow.compile().invoke({})
                return end_state.get("recommendation")

        for stage in stages:
            stage()
        return self._recommendation({}).get("recommendation")

    def run(self, submit_for_approval: bool = True) -> WarRoomResult:
        status, rec, did = "completed", None, None
        try:
            recommendation = self._workflow()
            rec = recommendation.model_dump() if recommendation else None
            if rec and submit_for_approval:
                did = self.p.gov.propose(
                    "War-room recommended strategy",
                    "CEO/Supervisor agent",
                    "agent",
                    rec["levers"],
                    {"messages": len(self.msgs), "tool_calls": len(self.tools.trace)},
                    rec["expected"],
                )
                self._say(
                    "Governance",
                    "approval_request",
                    f"Decision {did} submitted for HUMAN approval. Execution is sandbox-only after approval.",
                    recipient="Human approver",
                    confidence=1.0,
                )
        except BudgetExceeded as exc:
            status = f"stopped: {exc}"
            self._say("Governance", "error", f"Agent loop halted safely: {exc}", confidence=1.0)
        except Exception as exc:  # safe failure: never leave a half-made decision
            status = f"failed: {exc.__class__.__name__}: {exc}"
            self._say("Governance", "error", f"Agent loop failed safely: {exc}", confidence=1.0)
        return WarRoomResult(
            self.msgs, self.tools.trace, rec, did, status, self.state.get("conflicts", []), self.active_backend
        )


def summarize_numbers(values: list[float]) -> str:
    return f"mean {np.mean(values):.2f}"
