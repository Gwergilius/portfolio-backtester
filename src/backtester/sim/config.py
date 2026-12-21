"""Run configuration and cost model of the simulator."""
from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path

import yaml


@dataclass(frozen=True)
class CostModel:
    """Trading costs and taxes of the IBKR TBSZ account (all configuration values)."""

    commission_per_share: float
    commission_min_usd: float
    fx_fee: float
    slippage: float
    dividend_tax: float
    tbsz_monthly_fee_huf: float


@dataclass(frozen=True)
class RunConfig:
    """Everything one simulation run needs besides the data."""

    start: date
    end: date
    initial_huf: float
    monthly_huf: float
    stop: float | None
    band: float | None
    max_buys: int
    max_weight: float
    max_sector_weight: float
    costs: CostModel
    recalibration_months: int = 12  # weights are recomputed when (year * 12 + month - 1) is a multiple of this
    fractional: bool = True  # False buys whole shares only


def recalibration_calendar_months(period: int) -> tuple[int, ...]:
    """Calendar months of the universe lists a recalibration period needs (12 and 24: January only)."""
    return tuple(month for month in range(1, 13) if (month - 1) % period == 0) if period < 12 else (1,)


def load_run_config(path: Path, start: date, end: date, **overrides) -> RunConfig:
    """Read the ``simulation:`` section of a YAML file and apply field ``overrides``."""
    with open(path, encoding="utf-8") as handle:
        raw = yaml.safe_load(handle)["simulation"]
    costs = CostModel(**{key: float(value) for key, value in raw["costs"].items()})
    stop, band = raw["stop"], raw["band"]
    config = RunConfig(
        start=start,
        end=end,
        initial_huf=float(raw["initial_huf"]),
        monthly_huf=float(raw["monthly_huf"]),
        stop=None if stop is None else float(stop),
        band=None if band is None else float(band),
        max_buys=int(raw["max_buys"]),
        max_weight=float(raw["max_weight"]),
        max_sector_weight=float(raw["max_sector_weight"]),
        costs=costs,
        recalibration_months=int(raw.get("recalibration_months", 12)),
        fractional=bool(raw.get("fractional", True)),
    )
    return replace(config, **overrides)
