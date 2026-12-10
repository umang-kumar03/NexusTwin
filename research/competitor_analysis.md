# Industry competitor analysis (public information only)

Sources: official product pages and documentation found via web search on 2026-12-10, plus independent reviews where noted. No proprietary code or interfaces were reproduced. Claims are paraphrased; "not verified" means we only saw marketing statements.

| Product | Public positioning (paraphrased) | Simulation | Optimisation | AI / agents | Governance | What NexusTwin learns / differs |
|---|---|---|---|---|---|---|
| **Celonis** (Process Intelligence Graph) | object-centric data model unifying multi-system process data into a "living digital twin of operations"; platform to analyse, design and operate processes and agents (Celosphere 2025) | process-level; not a general DES | opportunity recommendations | copilots, agents on top of the graph | enterprise | object-centric thinking → NexusTwin's fact tables link orders, items, sellers, reviews. NexusTwin adds stochastic forward simulation of departments, which Celonis' public material does not emphasise |
| **Palantir Foundry / AIP** | Ontology models decisions as data + logic + actions + security; decision lineage captured; agents get security scopes from users/projects; logging of every human/agent action | via customer-built logic | yes (customer-built) | LLM agents bound to Ontology actions | strong: fine-grained permissions, lineage | direct inspiration for NexusTwin's *tool allow-lists, agent role without approval rights, decision lineage + hash-chained audit* |
| **AnyLogic / anyLogistix** | supply-chain digital twin combining network optimisation, dynamic simulation, risk analysis, safety-stock estimation, what-if experiments | yes (multi-method) | yes (network, inventory, transport) | limited; an independent review (Lokad) argues claims rest mostly on simulation + rule-based optimisation rather than adaptive AI | n/a | NexusTwin mirrors simulation+optimisation coupling at laptop scale and adds learned forecasting + crisis prediction |
| **Microsoft Azure Digital Twins** | PaaS for modelling environments as twin graphs (DTDL) integrated with Azure services; mostly physical/IoT spaces | graph state; simulation not built-in | no | via Azure AI | Azure RBAC | graph-of-entities idea; NexusTwin applies it to business departments |
| **Siemens Xcelerator** | industrial digital-twin portfolio (product/production); not verified in detail this session | yes (engineering) | yes | yes | yes | mostly physical twins; out of NexusTwin's business scope |
| **SAP Signavio** | business process transformation & process mining suite; not verified in detail this session | process simulation | – | – | – | process discovery/conformance → NexusTwin process tab |
| **o9 Solutions** | integrated planning on an enterprise knowledge graph ("digital brain") | scenario planning | yes | AI assisted | enterprise | knowledge-graph framing ≈ dependency graph |
| **Kinaxis Maestro** | concurrent planning: demand, supply, inventory, capacity evaluated together; agents embedded in platform; humans set goals and approve trade-offs | what-if scenarios | yes | Maestro agents + agent studio | approval of trade-offs | the "humans set goals, approve trade-offs" model is exactly NexusTwin's approval workflow |

## Differentiation opportunities (proposed, not proven)
1. **Transparency:** every NexusTwin number carries a provenance tag (real / synthetic / estimated / simulated) and every agent claim cites the tool that produced it.
2. **Paired (common-random-number) scenario comparison** with confidence intervals surfaced in the UI – rarely visible in vendor demos.
3. **Open, reproducible, laptop-scale** – the whole loop (data → forecast → twin → optimisation → agents → approval → sandbox) runs offline in minutes.
4. **Honest benchmarking against baselines** including cases where NexusTwin does *not* help (see benchmark: supplier-outage context).

## Limits of this analysis
Vendor capabilities are taken from public marketing/docs; we could not test any product. Siemens Xcelerator and SAP Signavio pages were not opened in this session (summarised from general knowledge, flagged above).
