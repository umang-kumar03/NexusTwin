"""Train, validate and register all models (forecaster, delivery-delay, crisis early-warning)."""

import json

import _bootstrap  # noqa: F401

from omnitwin.platform import OmniTwinPlatform

p = OmniTwinPlatform()
out = p.train_models(early_warning_histories=100)
for name, v in out.items():
    print(f"{name}: v{v['record']['version']} -> {v['promotion'][1]}")
    print("   ", json.dumps({k: round(x, 4) for k, x in v["record"]["metrics"].items()}))
