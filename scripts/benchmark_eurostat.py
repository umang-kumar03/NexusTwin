"""Reproduce the Euro-area electrical-equipment demand benchmark."""

import hashlib
import json
from io import BytesIO
from urllib.request import urlopen

import _bootstrap  # noqa: F401
import pandas as pd

from omnitwin.common.config import PROJECT_ROOT
from omnitwin.forecasting.research import evaluate_monthly, read_demand_csv

SOURCE = (
    "https://raw.githubusercontent.com/vincentarelbundock/Rdatasets/"
    "cc03c29690889dbe83089f5206e2422db8c3f71f/csv/fpp2/elecequip.csv"
)
SHA256 = "ef19e11be33838fe182d52a7d63fb82eb304dd1ff4f190f9a154d5b08c3143f0"


def main() -> None:
    with urlopen(SOURCE, timeout=30) as response:
        payload = response.read(50_000)
    if hashlib.sha256(payload).hexdigest() != SHA256:
        raise ValueError("Unexpected Eurostat source checksum")
    frame = pd.read_csv(BytesIO(payload))
    dates = pd.date_range("1996-01-01", "2012-03-01", freq="MS")
    month_index = (frame.time * 12).round().astype(int)
    if not (month_index.to_numpy() == dates.year * 12 + dates.month - 1).all():
        raise ValueError("Unexpected Eurostat observation dates")
    csv = pd.DataFrame({"date": dates, "demand": frame.value}).to_csv(index=False)
    series = read_demand_csv(csv.encode())
    scores, predictions, _ = evaluate_monthly(series)
    result = {
        "source": SOURCE,
        "sha256": SHA256,
        "observations": len(series),
        "held_out_months": len(predictions),
        "held_out_first": str(predictions.index.min().date()),
        "held_out_last": str(predictions.index.max().date()),
        "metrics": scores.reset_index(names="model").to_dict("records"),
    }
    output = json.dumps(result, indent=2) + "\n"
    (PROJECT_ROOT / "reports/real_data/eurostat_electrical_equipment.json").write_text(output)
    print(output)


if __name__ == "__main__":
    main()
