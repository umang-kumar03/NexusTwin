"""Fetch the Olist source with Kaggle or verify and fetch a pinned public mirror."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from urllib.request import urlopen

import _bootstrap  # noqa: F401

from omnitwin.common.config import PROJECT_ROOT, get_config, resolve_path
from omnitwin.data_engineering.loader import real_olist_available


def fetch_pinned_mirror(raw) -> None:
    manifest = json.loads((PROJECT_ROOT / "docs/olist_snapshot.json").read_text())
    for name, spec in manifest["files"].items():
        target = raw / name
        size = spec["size"]
        prefix = f"blob {size}\0".encode()
        if target.is_file():
            payload = target.read_bytes()
            if len(payload) == size and hashlib.sha1(prefix + payload).hexdigest() == spec["git_blob_sha1"]:
                print(f"Verified {name}")
                continue
            raise ValueError(f"Existing {name} differs from the pinned snapshot. Use an empty raw Olist directory.")
        with urlopen(manifest["snapshot"] + name, timeout=90) as response:
            payload = response.read(size + 1)
        if len(payload) != size or hashlib.sha1(prefix + payload).hexdigest() != spec["git_blob_sha1"]:
            raise ValueError(f"Snapshot integrity check failed for {name}")
        temporary = target.with_suffix(".part")
        temporary.write_bytes(payload)
        temporary.replace(target)
        print(f"Fetched and verified {name}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--pinned-mirror", action="store_true", help="Use the Olist snapshot documented in docs/olist_snapshot.json."
    )
    args = parser.parse_args()
    raw = resolve_path(get_config()["paths"]["raw_olist_dir"])
    if args.pinned_mirror:
        fetch_pinned_mirror(raw)
    elif not real_olist_available(raw):
        subprocess.run(
            ["kaggle", "datasets", "download", "-d", "olistbr/brazilian-ecommerce", "-p", str(raw), "--unzip"],
            check=True,
        )
    if not real_olist_available(raw):
        raise SystemExit("Only a partial Olist snapshot is present.")
    print(f"All nine Olist CSVs are available in {raw}")


if __name__ == "__main__":
    main()
