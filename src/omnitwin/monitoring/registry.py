"""Lightweight model registry with validated promotion and rollback.

JSON-backed so it works offline; MLflow can be layered on top (see docs/mlops.md).
Promotion rule: a challenger replaces the champion only if (a) it passed validation
and (b) its primary metric improves by at least `min_improvement` (relative).
An inferior or unvalidated model is never promoted automatically.
"""

from __future__ import annotations

import json
import pickle
from datetime import datetime, timezone
from pathlib import Path

from omnitwin.common.config import PROJECT_ROOT


class ModelRegistry:
    def __init__(self, root: str | Path | None = None):
        self.root = Path(root) if root else PROJECT_ROOT / "artifacts" / "models"
        self.root.mkdir(parents=True, exist_ok=True)
        self.index_path = self.root / "registry.json"
        self.index = json.loads(self.index_path.read_text()) if self.index_path.exists() else {}

    def _save(self) -> None:
        self.index_path.write_text(json.dumps(self.index, indent=2, default=str))

    def register(
        self,
        name: str,
        model,
        metrics: dict,
        primary_metric: str,
        lower_is_better: bool = True,
        validated: bool = True,
        notes: str = "",
    ) -> dict:
        entry = self.index.setdefault(name, {"versions": [], "champion": None, "events": []})
        version = len(entry["versions"]) + 1
        path = self.root / f"{name}_v{version}.pkl"
        with path.open("wb") as fh:
            pickle.dump(model, fh)
        rec = {
            "version": version,
            "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "metrics": metrics,
            "primary_metric": primary_metric,
            "lower_is_better": lower_is_better,
            "validated": validated,
            "path": path.name,
            "notes": notes,
        }
        entry["versions"].append(rec)
        self._save()
        return rec

    def promote_if_better(self, name: str, version: int, min_improvement: float = 0.01) -> tuple[bool, str]:
        entry = self.index[name]
        cand = entry["versions"][version - 1]
        if not cand["validated"]:
            return self._event(name, False, f"v{version} not promoted: failed validation")
        champ_v = entry["champion"]
        if champ_v is None:
            entry["champion"] = version
            entry.setdefault("champion_history", []).append(version)
            return self._event(name, True, f"v{version} promoted (first champion)")
        champ = entry["versions"][champ_v - 1]
        m = cand["primary_metric"]
        a, b = cand["metrics"][m], champ["metrics"][m]
        better = (a < b * (1 - min_improvement)) if cand["lower_is_better"] else (a > b * (1 + min_improvement))
        if better:
            entry["champion"] = version
            entry.setdefault("champion_history", []).append(version)
            return self._event(name, True, f"v{version} promoted: {m} {a:.4f} vs champion v{champ_v} {b:.4f}")
        return self._event(
            name, False, f"v{version} kept as challenger: {m} {a:.4f} not better than v{champ_v} {b:.4f}"
        )

    def rollback(self, name: str) -> tuple[bool, str]:
        """Return to the PREVIOUS champion (never to a challenger that was not promoted)."""
        entry = self.index[name]
        hist = entry.setdefault("champion_history", [])
        champ = entry["champion"]
        if len(hist) < 2:
            return self._event(name, False, "rollback impossible: no previous champion")
        hist.pop()
        entry["champion"] = hist[-1]
        return self._event(name, True, f"rolled back from v{champ} to previous champion v{hist[-1]}")

    def _event(self, name: str, ok: bool, msg: str) -> tuple[bool, str]:
        self.index[name]["events"].append(
            {"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), "ok": ok, "message": msg}
        )
        self._save()
        return ok, msg

    def load_champion(self, name: str):
        entry = self.index.get(name)
        if not entry or entry["champion"] is None:
            return None
        rec = entry["versions"][entry["champion"] - 1]
        with (self.root / Path(rec["path"]).name).open("rb") as fh:
            return pickle.load(fh)

    def summary(self) -> list[dict]:
        out = []
        for name, e in self.index.items():
            for v in e["versions"]:
                out.append(
                    {
                        "model": name,
                        "version": v["version"],
                        "champion": v["version"] == e["champion"],
                        "created": v["created"],
                        "validated": v["validated"],
                        "primary_metric": v["primary_metric"],
                        **{f"m_{k}": val for k, val in v["metrics"].items()},
                    }
                )
        return out

    def events(self) -> list[dict]:
        return [{"model": n, **ev} for n, e in self.index.items() for ev in e["events"]]
