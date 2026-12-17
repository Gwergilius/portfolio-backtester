"""Dividend history per ticker (yfinance), cached; split-adjusted to today's basis."""
from __future__ import annotations

from collections.abc import Callable

import pandas as pd

from backtester.cache import DataCache, EmptyDataError


class DividendStore:
    """Cached access to per-share dividends indexed by ex-date."""

    def __init__(self, cache: DataCache, loader: Callable[[str], pd.Series] | None) -> None:
        """Create a store; `loader` is only called on a cache miss."""
        self._cache = cache
        self._loader = loader

    def dividends(self, ticker: str) -> pd.Series:
        """Dividends per share; an empty series is valid for non-payers. Loader errors propagate."""
        def load() -> dict:
            series = self._loader(ticker)
            return {"dividends": [[ts.strftime("%Y-%m-%d"), float(v)] for ts, v in series.items()]}

        rows = self._cache.json(f"dividends/{ticker}", load)["dividends"]
        if not rows:
            return pd.Series(dtype=float, index=pd.DatetimeIndex([]))
        return pd.Series([v for _, v in rows], index=pd.to_datetime([d for d, _ in rows]), dtype=float)


def yfinance_dividend_loader(ticker: str) -> pd.Series:
    """Dividends of a ticker from Yahoo (split-adjusted). No price history at all (e.g. a delisted ticker) raises `EmptyDataError`, never 'no dividend'."""
    import yfinance as yf

    history = yf.Ticker(ticker.replace(".", "-")).history(period="max", auto_adjust=False, actions=True)
    if history.empty:
        raise EmptyDataError(f"yfinance returned no history for {ticker}")
    series = history["Dividends"]
    series = series[series > 0]
    series.index = pd.DatetimeIndex(series.index).tz_localize(None).normalize()
    return series.astype(float)
