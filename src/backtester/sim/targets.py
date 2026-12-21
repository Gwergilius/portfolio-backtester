"""Universe lists from the M1 output and target weights."""
from __future__ import annotations

from collections.abc import Callable, Sequence
from datetime import date
from pathlib import Path

import pandas as pd

WeightFn = Callable[[date, Sequence[str], float], dict[str, float]]
"""Target weights from the decision date, the tickers and the maximum weight of one stock."""


def load_universe_lists(folder: Path) -> dict[pd.Period, pd.Series]:
    """Selected tickers per month from the ``universe_YYYY-MM.csv`` files: sector by ticker, sorted."""
    lists: dict[pd.Period, pd.Series] = {}
    for path in sorted(Path(folder).glob("universe_????-??.csv")):
        table = pd.read_csv(path, index_col="ticker", dtype={"selected": bool})
        chosen = table.loc[table["selected"].astype(bool), "sector"].sort_index()
        lists[pd.Period(path.stem.removeprefix("universe_"), freq="M")] = chosen.astype(object)
    return lists


def equal_weights(as_of: date, tickers: Sequence[str], max_weight: float) -> dict[str, float]:
    """1/N for each ticker, capped at ``max_weight``; the unallocated remainder stays cash."""
    if not tickers:
        return {}
    weight = min(1 / len(tickers), max_weight)
    return {ticker: weight for ticker in tickers}


def buy_limit(wanted: float, stock_value: float, sector_value: float, total: float,
              max_weight: float, max_sector_weight: float) -> float:
    """Reduce a buy so that neither the stock nor its sector exceeds its weight limit (the engine's rule)."""
    return max(0.0, min(wanted, max_weight * total - stock_value, max_sector_weight * total - sector_value))
