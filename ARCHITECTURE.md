# NexusTwin architecture

## System overview
```mermaid
flowchart TB
  subgraph Data["Engine 1 · Enterprise Data Intelligence"]
    RAW[(Olist CSVs<br/>or synthetic sample)] --> VAL[validate] --> FACT[facts + daily matrices]
    FACT --> ENT[synthetic enterprise<br/>parameters]
    FACT --> DB[(SQLite / Postgres)]
  end
  subgraph Analytics["Engines 2-8 · Department intelligence"]
    SAL[Sales + anomalies] ; FIN[Finance] ; CUS[Customers] ; INV[Inventory] ; LOG[Logistics models] ; MKT[Marketing] ; PM[Process mining]
  end
  FACT --> Analytics
  FACT --> FC[Forecasting<br/>LightGBM global + quantiles]
  ENT --> TWIN[Engine 10 · SimPy digital twin]
  FC --> INV
  TWIN --> MC[Engine 12 · Monte Carlo + CRN scenarios]
  MC --> CR[Engine 11 · Crisis prediction<br/>forward risk + learned early warning]
  MC --> OPT[Engine 13 · Optimisation<br/>OR-Tools LP + simulation optimisation]
  ENT --> G[Engine 9 · Dependency graph]
  MC --> G
  subgraph Gov["Engines 15-17 · Decide, govern, learn"]
    AG[Engine 14 · Agent graph] --> APR[approval workflow] --> SBX[sandbox execution in twin]
    AUD[(hash-chained audit)] ; REG[model registry + drift]
  end
  OPT --> AG ; CR --> AG ; Analytics --> AG
  PLAT[OmniTwinPlatform facade] --- API[FastAPI] & UI[Streamlit 16 pages]
  TWIN & OPT & AG & REG --- PLAT
```

## Key decisions
| Decision | Choice | Why |
|---|---|---|
| Single facade | `omnitwin.platform.OmniTwinPlatform` used by API, UI and agents | one consistent business state; no duplicated logic |
| Storage | SQLite default, Postgres via URL | laptop-first; same SQLAlchemy code |
| Simulation | SimPy, day granularity, aggregated cohorts | fast (~28 replications/s of 90 days) while still event-driven |
| Comparison | common random numbers + paired CIs | statistically efficient what-if |
| Optimisation | grid + successive refinement over the twin; OR-Tools LP for allocation | levers are few and discrete; the twin is the objective |
| Agents | deterministic graph, no mandatory LLM | offline, testable, no fabricated numbers |
| Process mining | own pandas DFG/conformance, PM4Py optional | PM4Py is AGPL-3.0 |
| Registry | JSON + pickle | zero services; MLflow optional |
| Structure deviation from brief | department modules hold `analytics.py`; `platform.py` added; `simulation/` and `benchmarks/` dirs kept but logic lives in `src/` and `scripts/` | keep importable code in one package |

## Data flow
```mermaid
flowchart LR
  A[download_data.py / sample_generator] --> B[loader.load_raw_tables]
  B --> C[validation.validate_tables] --> D[build_fact_tables] --> E[build_daily_matrices]
  E --> F[generate_enterprise_params]
  D & E & F --> G[EnterpriseData bundle + lineage]
  G --> H[platform.ensure_database] --> I[(omnitwin.db)]
  G --> J[train_models -> registry]
  G --> K[simulate / optimize / agents]
  K --> L[(governance.db: audit, decisions, scenarios)]
```

## ER diagram (Olist core + governance)
```mermaid
erDiagram
  CUSTOMERS ||--o{ ORDERS : places
  ORDERS ||--|{ ORDER_ITEMS : contains
  PRODUCTS ||--o{ ORDER_ITEMS : "sold as"
  SELLERS ||--o{ ORDER_ITEMS : ships
  ORDERS ||--o{ PAYMENTS : "paid by"
  ORDERS ||--o{ REVIEWS : "reviewed in"
  CATEGORY_TRANSLATION ||--o{ PRODUCTS : names
  DECISIONS ||--o{ AUDIT_LOG : "transitions logged"
  SCENARIOS }o--|| AUDIT_LOG : "save logged"
  CUSTOMERS { string customer_id PK string customer_unique_id string customer_state }
  ORDERS { string order_id PK string customer_id FK string order_status timestamp order_purchase_timestamp timestamp order_delivered_customer_date timestamp order_estimated_delivery_date }
  ORDER_ITEMS { string order_id FK int order_item_id string product_id FK string seller_id FK float price float freight_value }
  DECISIONS { string id PK string status string proposed_by string approver json levers json expected json outcome }
  AUDIT_LOG { int id PK string actor string role string action string prev_hash string hash }
```

## Package map
`src/omnitwin/`: `common` (config, logging, provenance) · `data_engineering` · `sales` · `finance` · `customers` · `inventory` · `logistics` · `marketing` · `forecasting` · `process_mining` · `dependency_graph` · `digital_twin` · `scenario_engine` · `crisis_prediction` · `optimization` · `agents` · `governance` · `monitoring` · `platform.py`.
