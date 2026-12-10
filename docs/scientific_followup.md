# Scientific and engineering follow-up

## Delivery calibration

The Olist twin can sample observed purchase-to-delivery duration and promised duration as paired values from recent completed deliveries known at the cutoff. The simulation adds its own waiting time. The synthetic mode retains its original gamma distribution and shares the same random-stream layout. The paired Scenario Lab and API now pass request-local seeds to both simulations, so one dashboard session cannot change another session's seed.

The July 4 to August 28, 2018 holdout contains 11,933 completed orders. Thirty paired-seed simulations used the same pre-holdout demand and price inputs.

| Holdout measure | Observed | Original gamma | Paired empirical |
|---|---:|---:|---:|
| Mean delivery days | 8.370 | 10.991 | 10.424 |
| On-time rate | 92.21% | 93.17% | 95.90% |

The empirical profile reduces the mean-duration error by 0.57 days and increases on-time error by 2.73 percentage points. The current implementation pools orders across regions and excludes orders without completed delivery timestamps. The simulation adds modeled queueing to historical end-to-end duration, which can double count some processing time. Validate a component-level and regional calibration before using delivery forecasts for commitments.

## Forecasting and monitoring

A strictly earlier split fits the point and quantile models, then estimates a pooled interval expansion on two completed forecast horizons. The 448 held-out category-day observations yielded 48.88% raw versus 73.21% calibrated coverage for nominal 80% bands. The calibrated mean width was 18.23 units and point WAPE was 38.60%. Time-series dependence and shifts limit what pooled calibration can guarantee. The benchmark uses the existing fixed category set.

LightGBM computes exact TreeSHAP contributions for a selected day and category in raw Poisson log-mean units. The MLOps page also displays forecast coverage, interval width, missing-feature rates, and chronological delivery AUC, Brier score and observed versus predicted late rates. AUC is withheld for single-class windows. Monitoring remains retrospective and does not retrain or promote automatically.

## Agents

The default engine is an actual local LangGraph StateGraph. Existing deterministic tools, role and tool allow-lists, execution budgets and human approval boundaries apply unchanged. Recommendations validate the allowed lever fields, finite financial outputs and bounded service metrics before an approval request. Sequential fallback uses the same stages when LangGraph is unavailable. There is no requirement for an external model or tracing service.

## Reproduction

Run `python scripts/check_calibration.py` against the pinned Olist snapshot, and `python scripts/benchmark_eurostat.py` for the 195-month Eurostat series. In the Eurostat 24-month holdout, gradient boosting achieved 4.18% WAPE, versus 8.20% for seasonal naive and 9.91% for previous-month naive. [Calibration output](../reports/real_data/calibration.json) and [Eurostat output](../reports/real_data/eurostat_electrical_equipment.json) retain the unrounded metrics.

## Hosting and unavailable inputs

Connectivity probes for Streamlit Community Cloud, Hugging Face Spaces, Render, Fly.io and Railway all returned proxy HTTP 403. The current Docker image remains a self-hosting option behind private authenticated ingress on an authorized host. No service was provisioned. Demo roles are unsuitable for public administrative access. M5 and DataCo upstream access is still denied by the proxy.
