# %% [markdown]
# # NexusTwin EDA (percent-format notebook; open with Jupytext/VS Code or run as a script)
# Works on real Olist CSVs if present in data/raw/olist, otherwise on the labelled synthetic sample.
# %%
import sys

sys.path.insert(0, "../../src")
from omnitwin.data_engineering.loader import load_enterprise_data

d = load_enterprise_data()
print(d.provenance, d.quality.score)
# %%
print(d.fact.groupby("category").revenue.sum().sort_values(ascending=False).head(10))
# %%
print(d.orders.groupby("is_late").review_score.mean())  # late deliveries vs satisfaction
# %%
print(d.daily_cat.resample("MS").sum().tail(12))
