"""Command-line vertical slice: data -> forecast -> twin scenario -> optimisation -> agents (offline)."""

import _bootstrap  # noqa: F401

from omnitwin.agents.assistant import OmniTwinAssistant
from omnitwin.agents.orchestrator import EnterpriseAgentGraph
from omnitwin.digital_twin.scenario import ScenarioConfig
from omnitwin.platform import OmniTwinPlatform

p = OmniTwinPlatform()
print("1) Data:", p.provenance_note(), "| quality passed:", p.data.quality.passed)
print("2) Forecast next 28 days (units):", round(p.future_forecast.yhat.sum()))
r = p.compare_to_baseline(ScenarioConfig(name="discount 30%", horizon_days=60, discount=0.3), 20)
c = r["comparison"]
print(
    f"3) What if discount +30%? profit {c.loc['profit', 'mean_diff']:+,.0f}, revenue {c.loc['revenue', 'mean_diff']:+,.0f}"
    f" (simulated, 20 paired runs); affected: {', '.join(r['affected_departments'])}"
)
opt = p.optimize(screen_runs=5, final_runs=12, max_candidates=24)
print("4) Optimisation:", opt.explanation[0])
print("5) Ask NexusTwin:", OmniTwinAssistant(p, 8).ask("Which supplier creates the highest operational risk?").text)
w = EnterpriseAgentGraph(p).run()
print(f"6) War room: {w.status}; decision {w.decision_id} awaiting HUMAN approval; {len(w.trace)} tool calls")
