"""Builders for hand-made simulator inputs (shared by the tests/test_sim_engine_*.py modules)."""
from datetime import date

import pandas as pd

from backtester.sim.config import CostModel, RunConfig
from backtester.sim.data import FxRates

ZERO = CostModel(0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
ZERO_TAX = CostModel(0.0, 0.0, 0.0, 0.0, 0.30, 0.0)
DEFAULT_COSTS = CostModel(0.0035, 0.35, 0.0003, 0.0005, 0.30, 2000.0)


def bars(opens, closes, dates, dividends=None):
    """Bars frame with the columns the engine reads; ``dividends`` maps date text to an amount."""
    index = pd.to_datetime(list(dates))
    frame = pd.DataFrame({"open": opens, "close": closes, "dividend": 0.0}, index=index).astype(float)
    for day, amount in (dividends or {}).items():
        frame.loc[pd.Timestamp(day), "dividend"] = amount
    return frame


def fx(start="2023-12-01", end="2026-12-31", eurusd=1.0, eurhuf=400.0):
    """Constant daily rates over the given calendar range."""
    index = pd.date_range(start, end, freq="D")
    return FxRates(eurusd=pd.Series(eurusd, index=index), eurhuf=pd.Series(eurhuf, index=index))


def universe(*entries):
    """``universe(("2024-01", {"A": "S", "B": "S"}), ...)`` -> dict of Period to sector Series."""
    return {pd.Period(month, freq="M"): pd.Series(sectors, dtype=object).sort_index() for month, sectors in entries}


def config(**overrides):
    """A run config with zero costs, no stop, no band and loose limits unless overridden."""
    values = dict(
        start=date(2024, 1, 1), end=date(2026, 12, 31), initial_huf=400_000.0, monthly_huf=0.0, stop=None,
        band=None, max_buys=3, max_weight=1.0, max_sector_weight=1.0, costs=ZERO,
    )
    values.update(overrides)
    return RunConfig(**values)
