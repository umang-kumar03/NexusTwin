"""Download the public Olist dataset with the Kaggle API (requires your own Kaggle token).

Kaggle requires an authenticated account, so this cannot run anonymously:
  1. Create an API token at https://www.kaggle.com/settings  -> ~/.kaggle/kaggle.json (chmod 600)
  2. pip install kaggle
  3. python scripts/download_data.py
Manual alternative: download https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce and unzip the
nine CSVs into data/raw/olist/. Licence: CC BY-NC-SA 4.0 (non-commercial, share-alike, attribution).
Without these files OmniTwin runs on its synthetic Olist-schema sample and labels everything accordingly.
"""
import _bootstrap  # noqa: F401
import subprocess
import sys

from omnitwin.common.config import get_config, resolve_path
from omnitwin.data_engineering.loader import real_olist_available

raw = resolve_path(get_config()["paths"]["raw_olist_dir"])
if real_olist_available(raw):
    print(f"Olist CSVs already present in {raw}")
    sys.exit(0)
try:
    subprocess.run(["kaggle", "datasets", "download", "-d", "olistbr/brazilian-ecommerce", "-p", str(raw), "--unzip"],
                   check=True)
except (FileNotFoundError, subprocess.CalledProcessError) as exc:
    print(f"Kaggle download failed ({exc}). Follow the manual steps in this file's docstring.")
    sys.exit(1)
print("ok" if real_olist_available(raw) else "download finished but expected files are missing")
