# December 2026 chronological calibration check

Run `python scripts/check_fresh_calibration.py` from a checkout containing the pinned Olist snapshot. The evaluation uses 28-day origins on May 7 and June 4, 2018. These are nonoverlapping holdouts outside the July–August evaluation published with v0.2.0. The existing v0.2.0 artifacts remain available unchanged.

The regional check compares the released promise calibrator against a recent purchase-cohort candidate. The candidate uses orders dispatched by the cutoff whose promise deadlines had already elapsed. It counts a delivery as on time only if it arrived by that deadline, even if its final delivery timestamp is missing. Regions with fewer than 1,000 eligible orders retain the original estimate. The other regional rates are regularized toward the pooled rate and blended with the released estimate. The check isolates this calibration by scoring the finite regional profile samples against the observed regional rates, before adding simulated queue delays. The benchmark describes completed observed orders, so censoring and changes in the order mix limit interpretation.

The interval check holds the point forecast and model family fixed. It compares released intervals, a category-level recentering candidate selected on earlier forecast windows, and nearest-integer endpoints for integer unit demand. Nearest-integer snapping preserves previously covered integer observations and contains the point forecast. It can include extra integer outcomes, so the report shows both coverage and interval width. Neither interval construction establishes guaranteed 80% coverage under temporal shifts.

[Generated metrics and region-level evidence](../reports/real_data/fresh_calibration.json)

## Results and rollout

| Forecast origin | Regional MAE, released → supported cohort | Coverage, released → integer bounds | Mean width, released → integer bounds |
|---|---:|---:|---:|
| 2018-05-07 | 4.46 → 4.44 pp | 68.30% → 72.32% | 19.246 → 19.250 units |
| 2018-06-04 | 10.43 → 9.67 pp | 89.29% → 89.73% | 20.137 → 20.138 units |

Across 448 category-day observations, aggregate coverage increased from 78.79% to 81.03%. Average width increased from 19.691 to 19.694 units. Mean interval score increased from 28.90 to 28.96, and the second window already over-covered. Thus the small aggregate calibration gain comes with a modest trade-off. The recentering candidate reduced May coverage to 62.50%, so it remains an experiment.

Mean regional error across the two origins fell from 7.44 to 7.05 percentage points. The average of the two order-weighted errors fell from 7.77 to 6.40 points. Default forecasts use the integer endpoints. The Olist delivery profile uses the supported cohort blend and falls back to the v0.2.0 estimator in smaller regions. This benchmark was exploratory, with candidate variants examined on these earlier periods. It does not replace independent new-data validation or measure the full simulation's regional errors after modeled queueing.
