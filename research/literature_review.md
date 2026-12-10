# NexusTwin – Literature Review (Phase 0)

**Access-level legend** (required by the project brief; no source is claimed as read beyond its level):

| Code | Meaning |
|---|---|
| **A** | Abstract / summary read from the publisher, an index (DOAJ, Crossref, British Library, OUCI, researchr) or the authors' page |
| **D** | Official documentation / README read |
| **C** | Source code or repository file tree inspected (shallow clone) |
| **M** | Bibliographic metadata only (title/authors/venue/DOI confirmed by an index) |
| **P** | **Pending online verification**: details from established prior knowledge, *not re-fetched this session* – verify before citing in a publication |

No full papers were read end to end during this session. See `research_limitations.md`.

## 1. Digital twins of business processes and organisations

### 1.1 A digital twin framework for online optimization of supply chain business processes
- **Authors / year / venue:** Hector D. Perez, John M. Wassick, Ignacio E. Grossmann · 2022 · *Computers & Chemical Engineering* 166:107972 · https://doi.org/10.1016/j.compchemeng.2022.107972 · **Access: A + M**
- **Contribution:** an integrated digital-twin framework that treats supply-chain business processes (e.g. order-to-cash) as queueing networks of agents acting on orders, updated with live process data, with optimisation in offline or online (feedback-loop) mode.
- **Methodology / architecture:** discrete-event simulation of the process network coupled with scheduling/optimisation models; stochastic simulation environment for online optimisation.
- **Advantages:** couples simulation and optimisation in one loop; process view of orders. **Limitations (from abstract):** focuses on process scheduling, not cross-department finance/marketing interactions.
- **Relevance / inspiration for NexusTwin:** order-to-cash modelled as a flow through capacity-limited stages (`digital_twin/engine.py`: warehouse → carrier), and the *optimise-inside-a-stochastic-twin* loop used by `optimization/optimizer.py`.
- **Potential improvement:** add cross-functional KPIs (marketing response, satisfaction feedback) – done in NexusTwin.

### 1.2 Realizing a Digital Twin of an Organization Using Action-oriented Process Mining
- Gyunam Park, Wil M.P. van der Aalst · 2021 · ICPM 2021 (IEEE) · https://ieeexplore.ieee.org/document/9576846/ (DOI 10.1109/ICPM53251.2021.9576846) · **Access: M (Crossref) + A (authors' PDF first page via search excerpt)**
- **Contribution:** realises a Digital Twin of an Organization (DTO) with action-oriented process mining – evaluating constraint violations in event data and turning them into actions; evaluated on an artificial order-handling information system.
- **Relevance:** NexusTwin's closed loop *observe → detect → act (via approval)* mirrors this; our conformance checking + alerts are the "constraint monitoring" part, and decisions go through a governed action workflow instead of automatic actions.
- **Limitation (stated by authors):** concrete DTO realisations are rare in research and practice; their case study is artificial – the same caveat applies to NexusTwin's synthetic enterprise.

### 1.3 A Data-Driven Framework for the Development of Reliability-Aware Business Process Digital Twins
- Paolo Bocciarelli, Manuel Fiorelli, Andrea D'Ambrogio · 2026 · *Technologies* 14(2):136 (MDPI, CC BY 4.0) · https://doi.org/10.3390/technologies14020136 · **Access: A (DOAJ + university repository)**
- **Contribution:** automated generation of reliability-aware DTs from event *and state* logs, combining process mining, resource reliability modelling and model-driven transformations into executable simulations that predict resource failures; manufacturing case study reports reduced downtime.
- **Relevance:** supports NexusTwin's explicit modelling of *resource failure* (supplier outages, warehouse shutdowns) inside the simulation rather than only demand uncertainty.
- **Improvement for NexusTwin:** learn outage rates from state logs (currently synthetic parameters).

### 1.4 Process-aware digital twin cockpit synthesis from event logs
- Dorina Bano, Judith Michael, Bernhard Rumpe, Simon Varga, Mathias Weske · 2022 · *Journal of Computer Languages* 101121 · https://www.sciencedirect.com/science/article/pii/S2590118422000259 · **Access: A (GI-Edition summary + OUCI record)**
- **Contribution:** low-code generation of process-aware digital-twin *cockpits* (GUIs) from event logs using process mining; prototype on MIMIC-III hospital transport.
- **Relevance:** directly inspired the "cockpit" framing of the Streamlit app (process-mining tab inside the twin page, KPIs derived from the event log).

### 1.5 SIMOD: Automated discovery of business process simulation models
- David Chapela-Campa, Orlenys López-Pintado, Ihar Suvorau, Marlon Dumas · 2025 · *SoftwareX* 30 · https://doi.org/10.1016/j.softx.2025.102157 · **Access: M + D (readthedocs) + C (SoftwareX repository tree and README, Apache-2.0)**
- **Contribution:** Python package that discovers a BPMN process model from an event log and enhances it with simulation parameters, tuning them with TPE (hyper-parameter optimisation) to maximise similarity with the log; simulates with the embedded Prosimos simulator.
- **Limitations (from README):** requires Java 1.8 and Python 3.9 toolchain; process-centric (no finance/marketing).
- **Relevance:** the idea of *calibrating* the simulation to historical behaviour and *measuring fidelity* – NexusTwin reports a calibration check (KS test on daily demand, delivery days) in the benchmark.
- **Predecessor:** Camargo, Dumas, González-Rojas, "Automated Discovery of Business Process Simulation Models from Event Logs", arXiv:1910.05404 (2019) · Access: A.

### 1.6 A digital supply chain twin for managing the disruption risks and resilience in the era of Industry 4.0
- Dmitry Ivanov, Alexandre Dolgui · *Production Planning & Control* 32(9):775–788 (online 2020, issue 2021) · https://doi.org/10.1080/09537287.2020.1768450 · **Access: A (British Library record) + M (CiNii/Crossref)**
- **Contribution:** theorises the digital SC twin as a model representing network states at any moment; combines model-based and data-driven approaches to connect risk data, disruption modelling and performance assessment (ripple effect).
- **Relevance:** the foundation for NexusTwin's disruption scenarios, ripple/cascade propagation (`dependency_graph`), recovery-time metric in the benchmark.

### 1.7 Additional resources discovered
| Resource | Year | Access | Use in NexusTwin |
|---|---|---|---|
| Fornari et al., "Digital Twins of Business Processes: A Research Manifesto", arXiv:2410.08219 | 2024 | A | terminology + open challenges (synchronisation, fidelity) |
| Park, Comuzzi, van der Aalst, "Analyzing Process-Aware Information System Updates Using Digital Twins of Organizations", arXiv:2203.12969 | 2022 | A | DTO used for *what-if before change*, like the Scenario Lab |
| Bocciarelli & D'Ambrogio, "Data-driven digital twin for the predictive maintenance of business processes", WSC 2025 | 2025 | A | reliability-aware simulation |
| Malekzadeh, Torabi, Sheikhalishahi, "A supply chain digital twin for resilience analysis under immediate and long-term disruptions", IJPR 63(24) | 2025 | A | short- vs long-term disruption scenarios |
| "A Theoretical Framework for Graph-based Digital Twins for Supply Chain Management and Optimization", arXiv:2504.03692 | 2025 | A | graph + DT layering (our dependency graph + twin) |
| "Digital twins of organization: implications for organization design", *J. Organization Design*, doi:10.1007/s41469-023-00151-z (authors not captured) | 2023 | A | critique: DTOs must model agency, conflict, emergence – motivates explicit agent conflicts in the War Room |

## 2. Machine learning and forecasting (all **P – pending online verification**)
| # | Paper | Authors | Venue/year | URL | How NexusTwin uses it |
|---|---|---|---|---|---|
| 7 | Temporal Fusion Transformers | Lim, Arık, Loeff, Pfister | arXiv 2019 / IJF 2021 | https://arxiv.org/abs/1912.09363 | *Not implemented* (GPU-light constraint); direct multi-horizon + quantile idea reused in LightGBM global model |
| 8 | XGBoost | Chen, Guestrin | KDD 2016 | https://arxiv.org/abs/1603.02754 | gradient boosting family; LightGBM chosen for speed |
| 9 | LightGBM | Ke et al. | NeurIPS 2017 | papers.nips.cc (6449f44a…) | forecaster, delay classifier/regressor |
| 10 | Isolation Forest | Liu, Ting, Zhou | ICDM 2008 | doi:10.1109/ICDM.2008.17 | sales anomaly detection |
| 11 | SHAP | Lundberg, Lee | NeurIPS 2017 | https://arxiv.org/abs/1705.07874 | *not yet integrated*; gain importance shown instead (KNOWN_ISSUES) |

## 3. Agentic and generative AI (**P**)
| # | Paper | Authors | Year | Use |
|---|---|---|---|---|
| 12 | ReAct | Yao et al. | 2022 (ICLR 2023) | reason→act→observe loop realised as tool calls with traces |
| 13 | AutoGen | Wu et al. | 2023 | multi-agent conversation pattern → structured `AgentMessage`s |
| 14 | Retrieval-Augmented Generation | Lewis et al. | NeurIPS 2020 | grounding principle; Ask NexusTwin grounds on *tool outputs* rather than retrieved text |

## 4. Production ML (**P**)
| 15 | Hidden Technical Debt in ML Systems | Sculley et al. | NeurIPS 2015 | motivates registry, validated promotion, drift monitoring, data lineage, config-driven pipeline |

## 5. Research themes requested in the brief – how they are addressed
| Theme | Status in NexusTwin |
|---|---|
| Enterprise digital twins / DTO | implemented (SimPy twin + dependency graph) |
| Business process mining / predictive process monitoring | DFG discovery, conformance, bottlenecks; delay prediction at purchase time |
| Discrete-event simulation, counterfactual simulation | implemented, with common random numbers |
| Cascading operational failures, supply-chain resilience | dependency-graph propagation; outage scenarios; recovery-time metric |
| Robust decision optimisation | CVaR-penalised objective; constraint feasibility on refined replications |
| Multi-agent coordination, agent reliability | bounded graph, allow-listed tools, budgets, safe failure, audit |
| Model drift / failure prediction | PSI/KS drift; learned crisis early-warning |
| Decision-focused learning, performative prediction | **not implemented** – noted as research extensions (forecast loss is not decision-aware; twin demand is not influenced by published forecasts) |
| Autonomous BPM | intentionally limited to *recommend + human approve + sandbox* |

## 6. Novelty assessment (proposed vs demonstrated)
Commercial platforms already cover large parts of this space (see `competitor_analysis.md`): Celonis (object-centric process "digital twin of operations" + agents), Palantir AIP (ontology, actions, agent governance), anyLogistix (supply-chain simulation + optimisation + risk), Kinaxis (concurrent planning + agents). **NexusTwin does not claim to be the first such system.** Its contribution is an *open, laptop-scale, fully reproducible* integration of cross-department forecasting, a SimPy enterprise twin with satisfaction feedback, dependency-graph cascades, CRN-based constrained optimisation, governed tool-using agents and a learned crisis early-warning model – with every number traceable to a tool and labelled by provenance. Demonstrated differences are limited to those measured in `reports/benchmark_report.md` (simulated).
