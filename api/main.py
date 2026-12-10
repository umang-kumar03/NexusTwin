"""NexusTwin FastAPI backend.

Run:  uvicorn api.main:app --reload --port 8000     (docs at /docs)
Local demo: `X-Role` and `X-User` headers.
Protected deployment: authenticated bearer service identity behind TLS.
"""

from __future__ import annotations

import math
import time
from contextvars import ContextVar
from datetime import date
from pathlib import Path
from functools import lru_cache

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from omnitwin import __version__
from omnitwin.agents.assistant import OmniTwinAssistant
from omnitwin.agents.orchestrator import EnterpriseAgentGraph
from omnitwin.digital_twin.scenario import ScenarioConfig
from omnitwin.governance.identity import Identity, api_identity, protected_mode
from omnitwin.governance.rbac import AccessDenied, Permission, require
from omnitwin.optimization.optimizer import Constraints
from omnitwin.platform import OmniTwinPlatform
from omnitwin.scenario_engine.monte_carlo import KEY_KPIS


def _json_value(value):
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, dict):
        return {key: _json_value(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_json_value(item) for item in value]
    return value


class AnalyticsResponse(JSONResponse):
    """Represent unavailable metrics as JSON null."""

    def render(self, content):
        return super().render(_json_value(content))


app = FastAPI(
    title="NexusTwin API",
    default_response_class=AnalyticsResponse,
    version=__version__,
    description="Enterprise digital twin, predictive intelligence and decision optimization. "
    "Scenario outputs are SIMULATED; costs/capacities are SYNTHETIC assumptions.",
)


_principal: ContextVar[Identity | None] = ContextVar("principal", default=None)


@app.middleware("http")
async def require_protected_identity(request: Request, call_next):
    if not protected_mode():
        return await call_next(request)
    if request.url.path == "/health":
        return JSONResponse({"status": "ok"})
    identity = api_identity(request.headers.get("authorization", ""))
    if identity is None:
        return JSONResponse(
            {"detail": "Authentication required"}, status_code=401, headers={"WWW-Authenticate": "Bearer"}
        )
    handle = _principal.set(identity)
    try:
        return await call_next(request)
    finally:
        _principal.reset(handle)


@lru_cache(maxsize=2)
def _platform(workspace: str) -> OmniTwinPlatform:
    if workspace:
        from omnitwin.common.config import PROJECT_ROOT

        instance = OmniTwinPlatform(artifacts_dir=Path(PROJECT_ROOT) / "artifacts" / "identities" / workspace)
        instance.ensure_database()
        return instance
    return OmniTwinPlatform()


def platform() -> OmniTwinPlatform:
    identity = _principal.get()
    return _platform(identity.workspace if identity else "")


class Caller(BaseModel):
    user: str
    role: str


def caller(x_role: str = Header("viewer"), x_user: str = Header("anonymous")) -> Caller:
    identity = _principal.get()
    if identity:
        return Caller(user=identity.name, role=identity.role)
    return Caller(user=x_user, role=x_role)


def guard(c: Caller, perm: Permission) -> None:
    try:
        require(c.role, perm)
    except AccessDenied as exc:
        platform().gov.log(c.user, c.role, "api.denied", perm.value, {})
        raise HTTPException(status_code=403, detail=str(exc)) from exc


class SimRequest(BaseModel):
    scenario: ScenarioConfig = Field(default_factory=ScenarioConfig)
    n_runs: int = Field(30, ge=2, le=300)
    seed: int = 42


class OptRequest(BaseModel):
    min_fill_rate: float = 0.9
    max_stockout_rate: float = 0.15
    min_on_time_rate: float = 0.85
    max_discount: float = 0.4
    max_marketing_multiplier: float = 2.0
    risk_aversion: float = 0.5
    min_profit: float | None = None
    quick: bool = True


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=2000)


class SqlRequest(BaseModel):
    query: str = Field(max_length=4000)


class DecisionAction(BaseModel):
    action: str = Field(pattern="^(approve|reject|execute|monitor|close|rollback)$")
    notes: str = Field("", max_length=2000)


@app.get("/health")
def health():
    p = platform()
    ok, n = p.gov.verify_chain()
    return {
        "status": "ok",
        "version": __version__,
        "data_provenance": p.data.provenance.value,
        "data_quality_passed": p.data.quality.passed,
        "audit_chain_valid": ok,
        "audit_entries": n,
    }


@app.get("/kpis")
def kpis(start: date | None = None, end: date | None = None, c: Caller = Depends(caller)):
    guard(c, Permission.READ_KPIS)
    if start and end and start > end:
        raise HTTPException(422, "start must be on or before end")
    return {"kpis": platform().kpis(start, end), "provenance": platform().provenance_note()}


@app.get("/alerts")
def alerts(c: Caller = Depends(caller)):
    guard(c, Permission.READ_KPIS)
    return platform().alerts()


@app.get("/forecast")
def forecast(category: str | None = None, c: Caller = Depends(caller)):
    guard(c, Permission.RUN_FORECAST)
    fc = platform().future_forecast
    if category:
        fc = fc[fc.category == category]
    return {
        "model": "lightgbm_global",
        "provenance": "estimated_from_data",
        "points": fc.assign(date=fc.date.astype(str)).to_dict("records"),
    }


@app.post("/simulate")
def simulate(req: SimRequest, c: Caller = Depends(caller)):
    guard(c, Permission.RUN_SIMULATION)
    t = time.time()
    mc = platform().simulate(req.scenario, req.n_runs, req.seed)
    platform().gov.log(c.user, c.role, "simulation.run", req.scenario.name, {"n_runs": req.n_runs})
    s = mc.summary()
    return {
        "scenario": req.scenario.label(),
        "provenance": "simulated_outcome",
        "seconds": round(time.time() - t, 2),
        "summary": s.reset_index(names="kpi").to_dict("records"),
        "profit_cases": mc.scenario_cases("profit"),
    }


@app.post("/compare")
def compare_endpoint(req: SimRequest, c: Caller = Depends(caller)):
    guard(c, Permission.RUN_SIMULATION)
    r = platform().compare_to_baseline(req.scenario, req.n_runs, seed=req.seed)
    return {
        "comparison": r["comparison"].reset_index().to_dict("records"),
        "health": r["health"],
        "affected_departments": r["affected_departments"],
        "revenue_at_risk": r["revenue_at_risk"],
        "provenance": "simulated_outcome",
    }


@app.get("/risks")
def risks(n_runs: int = Query(30, ge=2, le=200), c: Caller = Depends(caller)):
    guard(c, Permission.RUN_SIMULATION)
    df = platform().crisis_outlook(n_runs=n_runs)
    return {"risks": df.to_dict("records"), "prob_multiple_simultaneous": df.attrs["prob_multiple_simultaneous"]}


@app.post("/optimize")
def optimize(req: OptRequest, c: Caller = Depends(caller)):
    guard(c, Permission.RUN_OPTIMIZATION)
    cons = Constraints(
        min_fill_rate=req.min_fill_rate,
        max_stockout_rate=req.max_stockout_rate,
        min_on_time_rate=req.min_on_time_rate,
        max_discount=req.max_discount,
        max_marketing_multiplier=req.max_marketing_multiplier,
        min_profit=req.min_profit,
    )
    kw = dict(screen_runs=6, final_runs=16, max_candidates=30) if req.quick else {}
    res = platform().optimize(cons, req.risk_aversion, **kw)
    final = res.candidates[res.candidates.stage == "final"]
    return {
        "best": None if res.best is None else res.best.to_dict(),
        "explanation": res.explanation,
        "candidates": final.to_dict("records"),
        "provenance": "simulated_outcome",
    }


@app.get("/graph/impact")
def graph_impact(node: str, severity: float = 1.0, c: Caller = Depends(caller)):
    guard(c, Permission.READ_KPIS)
    from omnitwin.dependency_graph.graph import propagate

    g = platform().graph
    if node not in g.nodes:
        raise HTTPException(404, f"unknown node {node}")
    return propagate(g, {node: severity}).round(4).to_dict()


@app.post("/ask")
def ask(req: AskRequest, c: Caller = Depends(caller)):
    guard(c, Permission.READ_KPIS)
    a = OmniTwinAssistant(platform()).ask(req.question, actor=c.user)
    return {"intent": a.intent, "answer": a.text, "evidence": a.evidence, "blocked": a.blocked}


@app.post("/sql")
def sql(req: SqlRequest, c: Caller = Depends(caller)):
    guard(c, Permission.RUN_SQL_READONLY)
    try:
        df = platform().sql(req.query, role=c.role, actor=c.user)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"rows": df.astype(str).to_dict("records"), "n": len(df)}


@app.post("/agents/run")
def run_agents(c: Caller = Depends(caller)):
    guard(c, Permission.RUN_OPTIMIZATION)
    r = EnterpriseAgentGraph(platform()).run()
    return {
        "status": r.status,
        "decision_id": r.decision_id,
        "backend": r.backend,
        "recommendation": r.recommendation,
        "messages": [m.model_dump() for m in r.messages],
        "tool_trace": [t.model_dump() for t in r.trace],
    }


@app.get("/decisions")
def decisions(c: Caller = Depends(caller)):
    guard(c, Permission.READ_KPIS)
    return platform().gov.decisions_frame().to_dict("records")


@app.post("/decisions/{did}")
def decide(did: str, body: DecisionAction, c: Caller = Depends(caller)):
    p = platform()
    status = {
        "approve": "approved",
        "reject": "rejected",
        "execute": "executed_sandbox",
        "monitor": "monitored",
        "close": "closed",
        "rollback": "rolled_back",
    }[body.action]
    try:
        outcome = None
        if status == "executed_sandbox":
            guard(c, Permission.EXECUTE_SANDBOX)
            d = p.gov.get(did)
            if d["status"] != "approved":
                raise ValueError(f"illegal transition {d['status']} -> {status}")
            sc = ScenarioConfig(name=f"sandbox {did}", horizon_days=60, **d["levers"])
            mc = p.simulate(sc, 30)
            outcome = {k: float(mc.runs[k].mean()) for k in KEY_KPIS}
        return p.gov.transition(did, status, c.user, c.role, body.notes, outcome)
    except AccessDenied as exc:
        raise HTTPException(403, str(exc)) from exc
    except KeyError as exc:
        raise HTTPException(404, f"decision {did} not found") from exc
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc


@app.get("/audit")
def audit(limit: int = Query(200, ge=1, le=500), c: Caller = Depends(caller)):
    guard(c, Permission.VIEW_AUDIT)
    ok, n = platform().gov.verify_chain()
    return {"chain_valid": ok, "entries": n, "log": platform().gov.audit_frame(limit).to_dict("records")}


@app.get("/models")
def models(c: Caller = Depends(caller)):
    guard(c, Permission.READ_KPIS)
    return {"versions": platform().registry.summary(), "events": platform().registry.events()}
