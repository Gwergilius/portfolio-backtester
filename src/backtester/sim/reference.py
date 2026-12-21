"""R1: the partner's reference portfolio, as the statement's actual result and as a fixed-portfolio replay."""
from __future__ import annotations

import csv
from dataclasses import replace
from datetime import date
from pathlib import Path

import pandas as pd

from backtester.sim.config import RunConfig
from backtester.sim.data import FxRates
from backtester.sim.engine import RunResult, run_backtest


def _rows(path: Path) -> list[dict[str, str]]:
    with open(path, encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def actual_return(summary_path: Path) -> float:
    """The statement's total return over the year, in EUR, as a fraction (``total_return`` of the summary file)."""
    values = {row["key"]: row["value"] for row in _rows(summary_path)}
    return float(values["total_return"])


def load_reference_weights(holdings_path: Path, mapping_path: Path) -> tuple[dict[str, float], list[str]]:
    """Weights by mapped ticker from the holdings' EUR values, renormalised over the included rows.

    Returns the weights and the names of the holdings left out (``include`` is not ``yes``).
    """
    mapping = {row["isin"]: row for row in _rows(mapping_path)}
    values: dict[str, float] = {}
    excluded: list[str] = []
    for row in _rows(holdings_path):
        entry = mapping[row["isin"]]
        if entry["include"] != "yes":
            excluded.append(row["name"])
            continue
        values[entry["ticker"]] = values.get(entry["ticker"], 0.0) + float(row["value_eur"])
    total = sum(values.values())
    return {ticker: value / total for ticker, value in values.items()}, excluded


def replay_result(bars: dict[str, pd.DataFrame], fx: FxRates, config: RunConfig, weights: dict[str, float]) -> RunResult:
    """Buy the weighted portfolio once at the start and hold it: no stop, no band, no deposits, no weight limits."""
    fixed = replace(config, stop=None, band=None, monthly_huf=0.0, max_weight=1.0, max_sector_weight=1.0)
    universe = {pd.Period(config.start, freq="M"): pd.Series(dict.fromkeys(weights, "R1"), dtype=object)}

    def fixed_weights(as_of: date, tickers, max_weight: float) -> dict[str, float]:
        return {t: weights[t] for t in tickers}

    return run_backtest({t: bars[t] for t in weights}, fx, universe, fixed, weights=fixed_weights)
