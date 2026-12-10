"""Summarize a pinned BPI 2019 purchase-order event-log sample."""

import gzip
import hashlib
import json
from itertools import count
from urllib.request import urlopen
from xml.etree import ElementTree

import _bootstrap  # noqa: F401
import pandas as pd

from omnitwin.common.config import PROJECT_ROOT
from omnitwin.process_mining.mining import cycle_times, directly_follows, variants

SOURCE = (
    "https://raw.githubusercontent.com/pm4py/pm4py-core/ee87578a7fa26cdb6880d749667e8387486f169e/"
    "tests/compressed_input_data/16_bpic2019_1t_per_variant.xes.gz"
)
SHA256 = "9067f9a6b7ae68c2c4eae3f25286bbb39092bcac317df5448344f791b94bc2bc"


def main() -> None:
    with urlopen(SOURCE, timeout=60) as response:
        payload = response.read(2_000_000)
    if hashlib.sha256(payload).hexdigest() != SHA256:
        raise ValueError("Unexpected BPI 2019 sample checksum")
    root = ElementTree.fromstring(gzip.decompress(payload))
    events = []
    for case, trace in zip(count(1), root.findall("{*}trace")):
        for event in trace.findall("{*}event"):
            activity = event.find("{*}string[@key='concept:name']")
            timestamp = event.find("{*}date[@key='time:timestamp']")
            if activity is not None and timestamp is not None:
                events.append((case, activity.attrib["value"], timestamp.attrib["value"]))
    log = pd.DataFrame(events, columns=["case_id", "activity", "timestamp"])
    log["timestamp"] = pd.to_datetime(log.timestamp, format="mixed", utc=True)
    log = log.sort_values(["case_id", "timestamp"], kind="stable")
    dfg = directly_follows(log)
    report = {
        "source": SOURCE,
        "sha256": SHA256,
        "upstream": "https://doi.org/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1",
        "sampling": "One source trace per variant. Summary describes the sample, not population frequencies.",
        "cases": int(log.case_id.nunique()),
        "events": len(log),
        "distinct_activities": int(log.activity.nunique()),
        "directly_follows_edges": len(dfg),
        "distinct_variants": len(variants(log, top=len(log))),
        "sample_median_cycle_days": float(cycle_times(log).median()),
    }
    encoded = json.dumps(report, indent=2) + "\n"
    (PROJECT_ROOT / "reports/real_data/bpi2019_procurement.json").write_text(encoded)
    print(encoded)


if __name__ == "__main__":
    main()
