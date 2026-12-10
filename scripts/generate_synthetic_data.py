"""Write the synthetic Olist-schema sample (data/sample) and enterprise parameters (data/synthetic)."""

import argparse

import _bootstrap  # noqa: F401

from omnitwin.common.config import get_config, resolve_path
from omnitwin.data_engineering.loader import load_enterprise_data
from omnitwin.data_engineering.olist_schema import OLIST_FILES
from omnitwin.data_engineering.sample_generator import SampleSpec, generate_olist_sample

ap = argparse.ArgumentParser()
ap.add_argument("--orders", type=int, default=int(get_config()["sample_data"]["n_orders"]))
ap.add_argument("--seed", type=int, default=42)
a = ap.parse_args()
cfg = get_config()
sample_dir, syn_dir = resolve_path(cfg["paths"]["sample_dir"]), resolve_path(cfg["paths"]["synthetic_dir"])
tables = generate_olist_sample(
    SampleSpec(
        n_orders=a.orders,
        seed=a.seed,
        start_date=cfg["sample_data"]["start_date"],
        end_date=cfg["sample_data"]["end_date"],
    )
)
for k, f in OLIST_FILES.items():
    tables[k].to_csv(sample_dir / f, index=False)
d = load_enterprise_data(seed=a.seed, n_orders=a.orders)
for k, df in d.enterprise.to_frames().items():
    df.to_csv(syn_dir / f"enterprise_{k}.csv", index=False)
(sample_dir / "PROVENANCE.txt").write_text("SYNTHETIC data following the Olist schema. Not real transactions.\n")
print(f"wrote {len(tables)} sample tables to {sample_dir} and enterprise parameters to {syn_dir}")
