"""Dividend history per ticker (yfinance, Alpaca fallback), cached; split-adjusted to today's basis."""
from __future__ import annotations

from collections.abc import Callable
from datetime import date

import pandas as pd

from backtester.cache import DataCache, EmptyDataError


class DividendStore:
    """Cached access to per-share dividends indexed by ex-date, remembering which source delivered them."""

    def __init__(
        self,
        cache: DataCache,
        loader: Callable[[str], pd.Series] | None,
        fallback: Callable[[str], pd.Series] | None = None,
    ) -> None:
        """Create a store; `loader` is only called on a cache miss.

        `fallback` is used only when `loader` raises `EmptyDataError` (no history at all, e.g. a
        delisted ticker); any other error propagates and is never turned into 'no dividend'.
        """
        self._cache = cache
        self._loader = loader
        self._fallback = fallback

    def _document(self, ticker: str, refresh: bool = False) -> dict:
        def load() -> dict:
            source = "yfinance"
            try:
                series = self._loader(ticker)
            except EmptyDataError:
                if self._fallback is None:
                    raise
                source, series = "alpaca", self._fallback(ticker)
            return {"source": source,
                    "dividends": [[ts.strftime("%Y-%m-%d"), float(v)] for ts, v in series.items()]}

        return self._cache.json(f"dividends/{ticker}", load, refresh=refresh)

    def dividends(self, ticker: str, refresh: bool = False) -> pd.Series:
        """Dividends per share; an empty series is valid for non-payers. Loader errors propagate.

        `refresh=True` reloads from the loader even when cached.
        """
        rows = self._document(ticker, refresh)["dividends"]
        if not rows:
            return pd.Series(dtype=float, index=pd.DatetimeIndex([]))
        return pd.Series([v for _, v in rows], index=pd.to_datetime([d for d, _ in rows]), dtype=float)

    def source(self, ticker: str) -> str:
        """`yfinance` or `alpaca`, whichever delivered the cached dividends of `ticker`."""
        return self._document(ticker).get("source", "yfinance")


def adjust_for_splits(dividends: pd.Series, splits: pd.Series) -> pd.Series:
    """Divide each dividend by every split ratio whose ex-date is after the dividend's (today's split basis)."""
    adjusted = dividends.astype(float).copy()
    for ex_date, ratio in splits.items():
        adjusted[adjusted.index < ex_date] /= ratio
    return adjusted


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


def alpaca_dividend_loader(
    key: str, secret: str, start: date, end: date, split_loader: Callable[[str], pd.Series]
) -> Callable[[str], pd.Series]:
    """Dividend loader backed by Alpaca corporate actions (history from 2016 only), adjusted with `split_loader`'s splits."""
    from alpaca.data.historical.corporate_actions import CorporateActionsClient
    from alpaca.data.requests import CorporateActionsRequest

    client = CorporateActionsClient(key, secret)

    def load(ticker: str) -> pd.Series:
        request = CorporateActionsRequest(symbols=[ticker], types=["cash_dividend"], start=start, end=end, limit=1000)
        rows = client.get_corporate_actions(request).data.get("cash_dividends", [])
        series = pd.Series(
            [float(r.rate) for r in rows], index=pd.DatetimeIndex([pd.Timestamp(r.ex_date) for r in rows]), dtype=float
        ).sort_index()
        series = series[series > 0]
        return adjust_for_splits(series, split_loader(ticker)) if len(series) else series

    return load
