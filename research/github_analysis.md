# GitHub / GitLab repository analysis

Method: existence checked with `git ls-remote` over HTTPS (the GitHub REST API was not available in the sandbox); the eight domain repositories were shallow-cloned into an isolated folder and their file trees, READMEs and LICENSE files were read. **No code was copied** into NexusTwin. Library licences were read from installed package metadata (`importlib.metadata`).

## Domain repositories (inspected)
| Repo | Exists | Licence | What we inspected | Architecture / strengths | Limitations | What NexusTwin takes (ideas only) |
|---|---|---|---|---|---|---|
| samuelhtampubolon/process-mining-digital-twin | ✅ | README says **MIT**, but **no LICENSE file** at the root | tree, README | FastAPI + DuckDB + SimPy + Streamlit; DFG explorer, Little's-law framing, ADRs, Docker, 2 test files | process-only; README "enterprise-grade" claims not verified by us | ADR habit; Plotly-only process graph (no Graphviz binary) |
| sohumdhole/ai-supply-chain-digital-twin | ✅ | **no licence found** → all rights reserved by default: do not reuse code | tree, README | SimPy (s,S) policies, disruption injection, SQLite ledgers, rule-based "AI decision engine", Streamlit | no tests folder found; single-domain supply chain | baseline-vs-disrupted-vs-mitigated comparison → our paired scenario comparison |
| INSM-TUM/SimuBridge | ✅ | MIT | tree, LICENSE | bridges SIMOD discovery and Scylla simulation via containers | heavy multi-container toolchain | idea: separate discovery from simulation |
| LarrySnyder/stockpyl | ✅ | MIT | tree, LICENSE | inventory-optimisation library with tests and datasets | single/multi-echelon inventory only | textbook safety-stock / EOQ formulas reimplemented and unit-tested |
| process-intelligence-solutions/pm4py | ✅ | **AGPL-3.0** | LICENSE | reference process-mining library (Inductive Miner, token replay) | AGPL obligations for distributed/networked software | **optional extra only**; core DFG/conformance in pandas |
| ElsevierSoftwareX/SOFTX-D-24-00535 (SIMOD) | ✅ | Apache-2.0 | tree, README | Poetry project, tests, benchmarking dir, Docker | Java 1.8 + Python 3.9 toolchain | calibration/fidelity mindset |
| sanjaypotnuru/Brazilian-Ecommerce-DataPipeline | ✅ | no licence found | tree, README | Azure ADF → Databricks medallion → Synapse | cloud-only; contains a copy of the Olist CSVs | medallion layering idea (raw → validated → facts). **We did not use its data copy** (Kaggle blocked in sandbox; policy: no mirrors) |
| umair-yaqoob/ecommerce-analytics-pipeline | ✅ | no licence found | tree, README | pandas ingest → Postgres → dbt staging/marts → Power BI | BI only, no prediction | staging vs marts separation → `fact_order_items` table |

## Libraries used as dependencies (licence verified from package metadata)
scikit-learn BSD-3 · LightGBM MIT · SimPy MIT · NetworkX BSD-3 · OR-Tools Apache-2.0 · FastAPI MIT · Streamlit Apache-2.0 · Plotly MIT · SQLAlchemy MIT · pydantic MIT · pandas BSD-3 · NumPy BSD-3 (+bundled) · SciPy BSD · uvicorn BSD-3 · pm4py AGPL-3.0 (optional).

## Listed but not used (and why)
| Repo | Decision |
|---|---|
| dmlc/xgboost | LightGBM covers the same model family faster on CPU |
| Nixtla statsforecast / mlforecast / neuralforecast, unit8co/darts | not needed for the baseline set (seasonal-naive, moving-average, LightGBM); candidates for a future model zoo |
| online-ml/river | streaming learning out of scope for the batch prototype |
| shap/shap | planned; gain importance used for now |
| projectmesa/mesa | agent behaviour is represented inside SimPy processes; Mesa would add a second simulation kernel without clear benefit |
| langgraph / langchain / autogen / crewAI / llama_index | deterministic offline agent graph chosen (testable, no paid LLM); node structure maps to LangGraph – see docs/agents.md |
| modelcontextprotocol/python-sdk, langfuse | future: expose tools via MCP; trace agents in Langfuse |
| apache/airflow, kafka, spark, mlflow, evidently, dvc | "advanced optional infrastructure"; not required for laptop scale. Local registry + PSI/KS drift implemented instead |
| DataTalksClub zoomcamps, system-design-primer, ai-agents-for-beginners | learning material; not dependencies |

Existence of the non-domain repositories above was **not individually re-checked** in this session (they are widely used projects); licences for those not installed are not stated.
