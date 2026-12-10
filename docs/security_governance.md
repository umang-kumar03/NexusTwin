# Security, governance and AI safety

| Control | Implementation | Test |
|---|---|---|
| Role-based access | `governance/rbac.py`: viewer / analyst / manager / admin / **agent** | `test_rbac_agents_cannot_approve`, API 403 tests |
| Agents cannot approve or execute | `agent` role lacks APPROVE_DECISION / EXECUTE_SANDBOX; Governance agent *proves* it each run (expected "denied" trace row) | `test_tool_permissions_are_enforced` |
| Tool allow-lists per agent | `orchestrator.AGENTS[...]["tools"]` checked by `ToolRegistry.call` | same |
| Read-only SQL | `sql_guard.validate_readonly_sql`: single SELECT/WITH, forbidden keywords (DML/DDL/PRAGMA/ATTACH…), sensitive tables blocked, LIMIT enforced; executed on a `mode=ro` SQLite connection (SQLite authorizer plus read-only PostgreSQL transactions and bounded query execution) | 10 parametrised cases |
| Audit logging | tool calls, denials, simulations and state transitions are recorded. State changes and their audit entries commit together. | — |
| Tamper evidence | SHA-256 hash chain; `verify_chain()` pinpoints the first altered row | `test_audit_chain_detects_tampering` |
| Decision workflow | proposed → approved/rejected → executed_sandbox → monitored → closed / rolled_back; illegal transitions rejected | `test_decision_state_machine` |
| Separation of duties | proposer cannot approve own decision | same |
| Sandbox execution | "execute" = run the decision's levers in the digital twin and store the simulated outcome; **no external system is ever called** | API workflow test |
| Reversibility | `rolled_back` state; model registry rollback | registry test |
| Prompt-injection safeguards | input screening patterns; tool outputs treated as data; LLM (optional) may only rephrase grounded text and is told to change no numbers | `test_assistant_grounding_and_safety` |
| Execution limits | `ExecutionBudget` (max steps, timeout) → safe stop with an error message, no half-made decision | `test_agent_loop_respects_budget` |
| Safe failure | any exception inside the agent graph ends the run with status `failed:` and an `error` message | — |
| Secrets | `.env.example` only; no keys in code; Docker runs as non-root | — |
| Model version tracking | registry with versions, metrics, events | — |
| Privacy | Olist data is anonymised by the publisher; synthetic sample contains no personal data; SQL tool cannot read governance tables | — |

**Demo-grade authentication:** the API trusts `X-Role`/`X-User` headers and the dashboard has a role selector. This is deliberately a *demo* access model. Before any real deployment replace it with OAuth2/OIDC and server-side role assignment (see KNOWN_ISSUES).
