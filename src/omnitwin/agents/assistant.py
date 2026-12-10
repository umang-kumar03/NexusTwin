"""Ask NexusTwin: a grounded enterprise assistant.

Deterministic intent routing -> analytical tools -> answer built ONLY from tool outputs.
An optional LLM (see llm.py) may rephrase the grounded answer; it never adds numbers.
Inputs are screened for prompt injection; tool outputs are treated as data.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import pandas as pd

from omnitwin.customers.analytics import satisfaction_summary
from omnitwin.digital_twin.scenario import Outage, ScenarioConfig
from omnitwin.governance.safety import screen_input
from omnitwin.inventory.analytics import supplier_dependency
from omnitwin.sales.analytics import growth_by_category


@dataclass
class Answer:
    question: str
    intent: str
    text: str
    tables: dict[str, pd.DataFrame] = field(default_factory=dict)
    evidence: list[str] = field(default_factory=list)
    blocked: bool = False


INTENTS = [
    ("revenue_decline", r"(why|reason).*(revenue|sales).*(declin|drop|fall|down)|revenue.*declin"),
    ("supplier_risk", r"supplier.*(risk|depend|fail)|which supplier"),
    ("demand_shock", r"demand.*(doubl|increase|surge|grow|spike|\d+\s*%)|what happens if demand"),
    ("discount", r"discount|price cut|promotion"),
    ("supplier_failure", r"supplier.*(fail|outage|down|stop)"),
    ("improve_profit", r"(improve|increase|raise|grow).*(profit|margin)"),
    ("department_attention", r"department.*(attention|worst|risk|urgent)|needs? (immediate )?attention"),
    ("compare_strategies", r"compare.*strateg|best.*strateg|three best"),
    ("delivery", r"deliver|late|logistic|shipping"),
    ("forecast", r"forecast|next month|future demand|predict"),
    ("kpis", r"kpi|summary|overview|how are we doing|revenue|profit"),
]


def _pct(text: str, default: float) -> float:
    m = re.search(r"(\d+(?:\.\d+)?)\s*%", text)
    return float(m.group(1)) / 100 if m else default


class OmniTwinAssistant:
    def __init__(self, platform, n_runs: int = 24):
        self.p, self.n_runs = platform, n_runs

    def route(self, q: str) -> str:
        ql = q.lower()
        for name, pat in INTENTS:
            if re.search(pat, ql):
                if name == "demand_shock" and "supplier" in ql:
                    continue
                return name
        return "unknown"

    def ask(self, question: str, actor: str = "user") -> Answer:
        scr = screen_input(question)
        if not scr.allowed:
            self.p.gov.log(actor, "user", "assistant.blocked", "prompt_injection", {"flags": scr.flags})
            return Answer(
                question,
                "blocked",
                "This request was blocked by the safety screen (it looks like an attempt "
                "to override instructions or trigger an unauthorised action). NexusTwin only answers "
                "analytical questions and cannot approve or execute actions.",
                blocked=True,
            )
        intent = self.route(scr.cleaned)
        handler = getattr(self, f"_{intent}", self._unknown)
        ans = handler(scr.cleaned)
        ans.question, ans.intent = question, intent
        self.p.gov.log(actor, "user", "assistant.answered", intent, {"evidence": ans.evidence})
        return ans

    # ------------------------------------------------------------------ handlers
    def _kpis(self, q):
        k = self.p.kpis()
        return Answer(
            q,
            "",
            (
                f"Historical revenue {k['revenue']:,.0f} from {k['orders']:,.0f} orders (AOV "
                f"{k['avg_order_value']:.2f}). Estimated operating profit {k['estimated_profit']:,.0f} "
                f"(costs are synthetic assumptions). Average review {k['avg_review']:.2f}/5, late-delivery "
                f"rate {k['late_rate']:.1%}."
            ),
            evidence=["get_kpis", self.p.provenance_note()],
        )

    def _revenue_decline(self, q):
        d = self.p.data.daily_revenue
        last, prev = d.tail(30).sum(), d.iloc[-60:-30].sum()
        g = growth_by_category(self.p.data.fact, 30)
        worst = g.sort_values("growth").head(3)
        o = self.p.data.orders
        late_recent = o[o.purchase_date > o.purchase_date.max() - pd.Timedelta(days=30)].is_late.mean()
        late_prior = o[(o.purchase_date <= o.purchase_date.max() - pd.Timedelta(days=30))].is_late.mean()
        trend = "declined" if last < prev else "did not decline"
        txt = (
            f"Revenue in the last 30 days {trend}: {last:,.0f} vs {prev:,.0f} in the prior 30 days "
            f"({last / max(prev, 1) - 1:+.1%}). Weakest categories: "
            + ", ".join(f"{i} ({r.growth:+.0%})" for i, r in worst.iterrows())
            + f". Late-delivery rate {late_recent:.1%} vs {late_prior:.1%} historically. These are associations "
            "in the data, not proven causes."
        )
        return Answer(q, "", txt, {"category_growth": g}, ["daily_revenue", "growth_by_category", "orders.is_late"])

    def _supplier_risk(self, q):
        dep = supplier_dependency(self.p.data.enterprise)
        top = dep.iloc[0]
        r = self.p.compare_to_baseline(
            ScenarioConfig(
                name=f"{top.supplier} outage",
                horizon_days=60,
                outages=[Outage(target=top.supplier, start_day=5, duration_days=21)],
            ),
            self.n_runs,
        )
        c = r["comparison"]
        txt = (
            f"{top.supplier} creates the highest operational risk: it serves {top.revenue_share:.0%} of modelled revenue "
            f"across {top.categories} categories. A simulated 21-day outage changes profit by "
            f"{c.loc['profit', 'mean_diff']:+,.0f} and fill rate by {c.loc['fill_rate', 'mean_diff']:+.1%} "
            f"(60-day horizon, {self.n_runs} runs). Supplier parameters are synthetic."
        )
        return Answer(
            q,
            "",
            txt,
            {"supplier_dependency": dep, "outage_impact": c},
            ["supplier_dependency", "simulate_vs_baseline"],
        )

    def _demand_shock(self, q):
        growth = 1.0 if re.search(r"doubl", q.lower()) else _pct(q, 1.0)
        r = self.p.compare_to_baseline(
            ScenarioConfig(name=f"demand +{growth:.0%}", horizon_days=60, demand_growth=growth), self.n_runs
        )
        c = r["comparison"]
        txt = (
            f"With demand +{growth:.0%}: revenue {c.loc['revenue', 'mean_diff']:+,.0f}, profit "
            f"{c.loc['profit', 'mean_diff']:+,.0f}, fill rate {c.loc['fill_rate', 'scenario_mean']:.1%} "
            f"(baseline {c.loc['fill_rate', 'baseline_mean']:.1%}), on-time {c.loc['on_time_rate', 'scenario_mean']:.1%}. "
            f"Most affected: {', '.join(r['affected_departments']) or 'none above threshold'}."
        )
        return Answer(q, "", txt, {"comparison": c}, ["simulate_vs_baseline", "dependency_graph.propagate"])

    def _discount(self, q):
        d = _pct(q, 0.3)
        r = self.p.compare_to_baseline(
            ScenarioConfig(name=f"discount {d:.0%}", horizon_days=60, discount=min(d, 0.7)), self.n_runs
        )
        c = r["comparison"]
        txt = (
            f"A {d:.0%} discount changes revenue by {c.loc['revenue', 'mean_diff']:+,.0f} and profit by "
            f"{c.loc['profit', 'mean_diff']:+,.0f} (95% CI {c.loc['profit', 'ci95_low']:+,.0f} to "
            f"{c.loc['profit', 'ci95_high']:+,.0f}); stockout rate {c.loc['stockout_rate', 'scenario_mean']:.1%}. "
            "Demand response uses an assumed elasticity (observational estimate, not causal)."
        )
        return Answer(q, "", txt, {"comparison": c}, ["simulate_vs_baseline"])

    def _supplier_failure(self, q):
        return self._supplier_risk(q)

    def _improve_profit(self, q):
        opt = self.p.optimize(screen_runs=6, final_runs=16, max_candidates=30)
        txt = " ".join(opt.explanation) if opt.best is not None else opt.explanation[0]
        return Answer(
            q, "", txt, {"strategies": opt.candidates[opt.candidates.stage == "final"]}, ["optimize_strategy"]
        )

    def _compare_strategies(self, q):
        opt = self.p.optimize(screen_runs=6, final_runs=16, max_candidates=30)
        f = opt.candidates[(opt.candidates.stage == "final") & opt.candidates.feasible].head(3)
        lines = [
            f"#{i + 1}: discount {r.discount:.0%}, marketing x{r.marketing_multiplier}, safety x{r.safety_stock_factor}, "
            f"capacity x{r.delivery_capacity_multiplier} -> profit {r.exp_profit:,.0f}, P05 {r.p05_profit:,.0f}, "
            f"fill {r.fill_rate:.1%}"
            for i, r in enumerate(f.itertuples())
        ]
        return Answer(
            q, "", "Top feasible strategies (simulated):\n" + "\n".join(lines), {"strategies": f}, ["optimize_strategy"]
        )

    def _department_attention(self, q):
        base = self.p.baseline(60, self.n_runs).runs.mean(numeric_only=True)
        from omnitwin.scenario_engine.monte_carlo import department_health

        h = department_health(base, base)
        risk = self.p.crisis_outlook(n_runs=self.n_runs)
        worst = min(h, key=h.get)
        txt = (
            f"Lowest simulated health score: {worst} ({h[worst]:.0f}/100). Top forward risk: {risk.iloc[0].crisis} "
            f"(p={risk.iloc[0].probability:.0%}, affects {risk.iloc[0].affected_departments})."
        )
        return Answer(
            q,
            "",
            txt,
            {"health": pd.Series(h).to_frame("score"), "risks": risk},
            ["department_health", "crisis_outlook"],
        )

    def _delivery(self, q):
        m = self.p.delay_model.metrics
        s = satisfaction_summary(self.p.data.orders)
        txt = (
            f"Late-delivery rate in the latest test window: {m['late_rate_test']:.1%}. The delay classifier reaches "
            f"AUC {m['auc']:.2f} (Brier {m['brier']:.3f} vs baseline {m['brier_baseline']:.3f}). Late orders score "
            f"{s['late_penalty']:.2f} review points lower than on-time orders."
        )
        return Answer(q, "", txt, evidence=["delivery_delay_model", "satisfaction_summary"])

    def _forecast(self, q):
        fc = self.p.future_forecast
        t = fc.groupby("date")[["yhat", "lo", "hi"]].sum()
        txt = (
            f"Next {len(t)} days: {t.yhat.sum():,.0f} units expected (80% band per day summed: "
            f"{t.lo.sum():,.0f}-{t.hi.sum():,.0f}). Model: LightGBM global, chronologically backtested."
        )
        return Answer(q, "", txt, {"forecast": t}, ["forecast_future"])

    def _unknown(self, q):
        return Answer(
            q,
            "",
            "I can answer questions about revenue trends, supplier risk, demand or discount scenarios, "
            "profit improvement, department health, deliveries and forecasts. Try: 'What happens if demand "
            "doubles?'",
            evidence=[],
        )
