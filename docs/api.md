# API reference (FastAPI)

Run `uvicorn api.main:app --port 8000`; interactive OpenAPI docs at `/docs`. Demo auth headers: `X-Role`, `X-User`.

| Method | Path | Permission | Purpose |
|---|---|---|---|
| GET | /health | – | status, provenance, data-quality, audit-chain validity |
| GET | /kpis?start&end | read_kpis | historical KPIs |
| GET | /alerts | read_kpis | rule-based alerts with evidence |
| GET | /forecast?category | run_forecast | 28-day forecast points with intervals |
| POST | /simulate | run_simulation | Monte Carlo summary of a `ScenarioConfig` |
| POST | /compare | run_simulation | paired comparison vs baseline, health, RaR, affected departments |
| GET | /risks?n_runs | run_simulation | forward crisis probabilities |
| POST | /optimize | run_optimization | constrained strategy optimisation |
| GET | /graph/impact?node&severity | read_kpis | cascade impact |
| POST | /ask | read_kpis | grounded assistant |
| POST | /sql | run_sql_readonly | validated read-only SQL |
| POST | /agents/run | run_optimization | war-room run (proposes a decision) |
| GET | /decisions | read_kpis | decision list |
| POST | /decisions/{id} | approve/execute | `approve|reject|execute|monitor|close|rollback` |
| GET | /audit | view_audit | audit log + chain check |
| GET | /models | read_kpis | registry versions and events |

Errors: 403 permission, 400 rejected SQL, 404 unknown id/node, 409 illegal state transition, 422 schema validation (e.g. discount > 70%).

```bash
curl -s -X POST localhost:8000/compare -H 'X-Role: analyst' -H 'Content-Type: application/json' \
  -d '{"scenario": {"name": "discount30", "discount": 0.3, "horizon_days": 60}, "n_runs": 20}'
```
