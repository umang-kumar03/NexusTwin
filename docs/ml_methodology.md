# Machine-learning methodology

## Demand forecasting (`forecasting/models.py`)
- **Target:** daily units per modelled category (top 8 by volume).
- **Models:** seasonal-naive(7) and moving-average(28) baselines; **LightGBM global direct multi-horizon** model (one model for all categories, horizon `h` is a feature). Features are computed from data *up to the forecast origin only* (last-7/28 means, std, same-weekday-last-week, weekday profile, trend, calendar, lag-364). A unit test proves that changing future values does not change features (no leakage).
- **Uncertainty:** separate LightGBM quantile models (α = 0.1, 0.9) → 80% interval; calibration measured as empirical coverage.
- **Objective:** Poisson (counts).
- **Validation:** chronological. The model is trained once on data before the first test origin; the last 56 days are forecast from non-overlapping 28-day origins. Metrics: MAE, RMSE, WAPE, total-level WAPE, coverage_80.
- **Result on the synthetic sample:** LightGBM WAPE 0.338 vs 0.350 (moving average) and 0.455 (seasonal naive); coverage 0.74 (slightly under-covering). See `reports/benchmark_report.md`.
- **Why not TFT / N-BEATS:** the brief requires laptop/CPU operation; gains on ~700 daily points per series are unlikely to justify them. They remain roadmap items.

## Delivery-delay models (`logistics/analytics.py`)
- Classifier P(late) and regressor (delivery days), LightGBM.
- Features known at purchase time only: seller-customer distance, same-state flag, price, freight, weight, promised days, weekday, month, 7-day lagged order load, seller/customer state, category.
- Chronological 80/20 split. Metrics: AUC, Brier vs base-rate Brier, MAE vs median baseline.
- Result (synthetic): AUC 0.65, Brier 0.141 vs 0.148, MAE 3.97 vs 4.43 days — modest but better than baselines; risk classes are monotone in realised late rate.

## Anomaly detection
Isolation Forest on detrended daily-revenue ratio and day-over-day change (contamination 2%).

## Customer analytics
RFM + k-means (k selectable). Churn is a **documented heuristic proxy** (low review, late share, recency), because ~97% one-time buyers make a supervised churn label meaningless. CLV proxy = AOV × expected orders × margin. Sentiment = transparent bilingual lexicon baseline.

## Marketing response
Log-log weekly regression of quantity on price with month dummies and trend → *observational* elasticity; estimates outside (-4, -0.2) fall back to the documented prior −1.6. The twin always exposes elasticity as a user-controlled assumption.

## Crisis early-warning model (`crisis_prediction/early_warning.py`)
- Training data: 80-120 **simulated** 120-day histories with random supplier/warehouse outages, demand surges, discounts and stock levels.
- Label: 14-day-ahead fill rate < 85%. Features: 11 leading indicators from the *past* 14 days.
- Model: HistGradientBoosting + isotonic calibration (3-fold). Split **by history** (70/30) to avoid leakage between correlated days.
- Result: AUC 0.94, Brier 0.074 vs climatology 0.227; but median warning lead time ≈0 days and 15/26 crises flagged before onset → good *nowcasting*, weak *early* warning (honest limitation).

## Model governance
Local registry (`monitoring/registry.py`) stores versions + metrics; a challenger is promoted only if validated and ≥1% better on the primary metric; rollback returns to the previous *champion*. Drift: PSI (10 quantile bins) and KS per feature, last 60 vs previous 180 days.
