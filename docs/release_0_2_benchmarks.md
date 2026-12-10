# NexusTwin v0.2.0 benchmark

## Olist delivery and interval calibration

Run `python scripts/check_calibration.py` after verifying the Olist snapshot. The report compares the original gamma model, the pooled empirical model from the science follow-up, and the regional model using 30 identical simulation seeds and a late-2018 cohort of 11,933 completed orders. It includes absolute error in mean days and on-time rate, weighted Wasserstein distance for delivery duration, and all five regional results. Candidate recency windows are selected on earlier chronological folds with a combined loss for duration, distribution and on-time rate, both overall and by region. A separate mature cohort estimates punctuality, with regularization toward the pooled rate. Regional assignment is sampled from historical order mix and does not represent a simulated geographic routing network.

| Delivery measure | Historical gamma | Prior pooled | Regional |
|---|---:|---:|---:|
| Mean duration absolute error (days) | 2.621 | 2.053 | 0.843 |
| Duration Wasserstein distance (days) | 2.701 | 2.058 | 0.843 |
| Overall on-time absolute error (percentage points) | 0.96 | 3.69 | 0.95 |
| Mean absolute regional duration error (days) | 2.573 | 2.571 | 0.659 |
| Mean absolute regional on-time error (percentage points) | 2.01 | 1.74 | 4.46 |

The regional model improves all pooled objectives against the prior pooled model. It also improves regional duration, while regional on-time error increases. Observed deliveries averaged 8.37 days with 92.21% on time. Regional simulations averaged 7.53 days with 91.26% on time.

The forecast evaluation holds out 448 category-days. A width-scaled candidate is selected on pre-test interval score using chronological forecasts, then recalibrated on the full pre-test calibration window. The raw quantile coverage is 48.88%, and pooled and width-scaled coverage are both 73.21%. Mean width falls from 18.23 to 18.12 units. Point WAPE is 38.60%. The nominal 80% coverage target is still open.

Elapsed times and exact regional, distribution and interval statistics remain in [the generated Olist output](../reports/real_data/calibration.json). The delivery holdout was already seen in previous engineering work. Treat the comparison as a retrospective benchmark and validate on a new region and time split before operational use. Costs, capacities and decision outcomes remain simulated.

## Other real-data evaluations

- [U.S. retail and original Olist reports](../reports/real_data/experiments.json) preserve the earlier independent benchmark and model results.
- [Eurostat electrical-equipment orders](../reports/real_data/eurostat_electrical_equipment.json) contains 195 monthly observations. Gradient boosting achieved 4.18% WAPE on 24 held-out months versus 8.20% for seasonal naive.
- [BPI 2019 procurement](../reports/real_data/bpi2019_procurement.json) contains 11,973 sampled purchase-order item traces and 338,247 events. The workflow discovered 498 directly-follows activity pairs. This sample takes one trace per variant, so it is unsuitable for estimating population transition frequencies or inventory levels.

The [dataset guide](datasets.md) lists the published sources, pinned inputs, and reproduction commands. M5, DataCo, the original 4TU portal, UCI, and the Census and EIA endpoints were blocked by the cloud proxy. Inventory positions and operational-risk labels remain unvalidated on external data.
