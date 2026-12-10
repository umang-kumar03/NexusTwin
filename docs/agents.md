# Multi-agent design

**Execution:** LangGraph's local StateGraph runs the bounded deterministic stages with tracing disabled. The same stages run in sequence when LangGraph is unavailable. Recommendations pass explicit lever and metric validation before the human approval request. Both paths use identical ToolRegistry permissions, budgets and audit events.

```mermaid
flowchart LR
  O[observe<br/>Data, Sales, Inventory, Logistics, Customer] --> D[detect<br/>Risk Management]
  D --> P[propose<br/>Marketing, Inventory, Logistics]
  P --> C[resolve_conflicts<br/>Finance requests simulations]
  C --> X[optimize<br/>Decision Optimization]
  X --> G[governance_check]
  G --> S[supervisor_decision]
  S --> H[(approval_request<br/>HUMAN)]
```

- **Messages:** pydantic `AgentMessage` (step, sender, recipient, type, content ≤1200 chars, evidence list of tool/metric/value/provenance, levers, confidence). Displayed in the War Room; private model reasoning is never shown because there is none – only decisions and tool traces.
- **Conflicts:** flagged when a proposal raises revenue but the profit CI upper bound is below zero (statistically significant loss).
- **Grounding rule:** agents never compute business metrics; numbers in messages come from tool outputs (`simulate_vs_baseline`, `crisis_outlook`, ...).
- **Context:** the session can run under a stressed context (peak season, supplier stress); all proposals are simulated *on top of* that context and compared with the context alone.
- **Extending with an LLM:** implement a node that asks the model to *choose* among tool calls/levers and to *word* messages; keep `ToolRegistry.call` as the only path to data; validate model output against `AgentMessage`; keep `ExecutionBudget`.
