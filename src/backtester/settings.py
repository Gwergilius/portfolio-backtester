"""Configuration and environment of the universe build."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import yaml


@dataclass(frozen=True)
class Settings:
    """Immutable settings read from the YAML config and the environment."""

    data_dir: Path
    start: date
    end: date
    universe_size: int
    sector_cap: int
    keep_rank: int
    min_universe: int
    min_bars: int
    min_roe: float
    max_debt_to_equity: float
    weight_quality: float
    weight_valuation: float
    weight_dividend: float


def load_settings(config_path: Path, env: Mapping[str, str]) -> Settings:
    """Build `Settings` from a YAML file and an environment mapping.

    Raises `ValueError` when `BACKTESTER_DATA_DIR` is missing or empty.
    """
    data_dir = env.get("BACKTESTER_DATA_DIR", "").strip()
    if not data_dir:
        raise ValueError("BACKTESTER_DATA_DIR is not set (see .env.template)")
    with open(config_path, encoding="utf-8") as handle:
        raw = yaml.safe_load(handle)
    return Settings(
        data_dir=Path(data_dir),
        start=raw["start"],
        end=raw["end"],
        universe_size=int(raw["universe_size"]),
        sector_cap=int(raw["sector_cap"]),
        keep_rank=int(raw["keep_rank"]),
        min_universe=int(raw["min_universe"]),
        min_bars=int(raw["min_bars"]),
        min_roe=float(raw["min_roe"]),
        max_debt_to_equity=float(raw["max_debt_to_equity"]),
        weight_quality=float(raw["weight_quality"]),
        weight_valuation=float(raw["weight_valuation"]),
        weight_dividend=float(raw["weight_dividend"]),
    )
