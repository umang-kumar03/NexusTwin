"""Configuration loading: YAML defaults + environment-variable overrides."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_CONFIG = PROJECT_ROOT / "configs" / "nexustwin.yaml"


def _coerce(value: str) -> Any:
    """Convert an env-var string into int/float/bool when it looks like one."""
    low = value.lower()
    if low in {"true", "false"}:
        return low == "true"
    for cast in (int, float):
        try:
            return cast(value)
        except ValueError:
            continue
    return value


def _apply_env_overrides(cfg: dict[str, Any], prefix: str = "NEXUSTWIN_") -> dict[str, Any]:
    for key, value in os.environ.items():
        if not key.startswith(prefix) or "__" not in key:
            continue
        section, _, name = key[len(prefix) :].lower().partition("__")
        cfg.setdefault(section, {})[name] = _coerce(value)
    return cfg


@lru_cache(maxsize=1)
def get_config(path: str | None = None) -> dict[str, Any]:
    """Return the merged configuration dictionary (cached)."""
    cfg_path = Path(path) if path else DEFAULT_CONFIG
    with cfg_path.open("r", encoding="utf-8") as fh:
        cfg = yaml.safe_load(fh) or {}
    _apply_env_overrides(cfg, prefix="OMNITWIN_")
    return _apply_env_overrides(cfg)


def resolve_path(relative: str) -> Path:
    """Resolve a config path relative to the project root and make sure it exists."""
    p = Path(relative)
    p = p if p.is_absolute() else PROJECT_ROOT / p
    p.mkdir(parents=True, exist_ok=True)
    return p


def database_url() -> str:
    url = str(get_config()["database"]["url"])
    if url.startswith("sqlite:///") and not url.startswith("sqlite:////"):
        rel = url.replace("sqlite:///", "", 1)
        abs_path = PROJECT_ROOT / rel
        abs_path.parent.mkdir(parents=True, exist_ok=True)
        url = f"sqlite:///{abs_path}"
    return url
