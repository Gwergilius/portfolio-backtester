"""Unadjusted daily bars and split ratios, cached; Alpaca is the network source."""
from __future__ import annotations

from collections.abc import Callable
from datetime import date

import pandas as pd

from backtester.cache import DataCache

BAR_COLUMNS = ["open", "high", "low", "close", "volume"]


class PriceStore:
    """Cached access to raw (unadjusted) daily bars and split ratios per ticker."""

    def __init__(
        self,
        cache: DataCache,
        bar_loader: Callable[[str], pd.DataFrame] | None,
        split_loader: Callable[[str], pd.Series] | None,
        predecessors: dict[str, str] | None = None,
    ) -> None:
        """Create a store; loaders are only called on a cache miss.

        `predecessors` maps a ticker to the earlier symbol of the same company (e.g. after a
        rename); the earlier symbol's data fills the time before the ticker's own first bar.
        """
        self._predecessors = predecessors or {}
        self._cache = cache
        self._bar_loader = bar_loader
        self._split_loader = split_loader

    def bars(self, ticker: str, refresh: bool = False) -> pd.DataFrame:
        """Unadjusted daily bars (date index, `BAR_COLUMNS`). Empty data raises `EmptyDataError`.

        `refresh=True` reloads from the loader even when cached (for example after the data window grew).
        """
        return self._cache.frame(f"prices/{ticker}", lambda: self._stitched_bars(ticker), refresh=refresh)

    def _stitched_bars(self, ticker: str) -> pd.DataFrame:
        """Own bars, preceded by the predecessor symbol's bars from before the first own bar."""
        old = self._predecessors.get(ticker)
        if old is None:
            return self._bar_loader(ticker)
        try:
            own = self._bar_loader(ticker)
        except Exception:
            own = pd.DataFrame(columns=BAR_COLUMNS)
        earlier = self._bar_loader(old)
        if own.empty:
            return earlier
        return pd.concat([earlier[earlier.index < own.index.min()], own])

    def splits(self, ticker: str) -> pd.Series:
        """Split ratios `new/old` indexed by ex-date; empty when the ticker never split."""
        def load() -> dict:
            series = self._split_loader(ticker)
            old = self._predecessors.get(ticker)
            if old is not None:
                try:
                    own_bars = self._bar_loader(ticker)
                except Exception:
                    own_bars = pd.DataFrame()
                first_bar = own_bars.index.min() if not own_bars.empty else pd.Timestamp.max
                earlier = self._split_loader(old)
                if earlier.empty:
                    earlier = pd.Series(dtype=float, index=pd.DatetimeIndex([]))
                if series.empty:
                    series = pd.Series(dtype=float, index=pd.DatetimeIndex([]))
                series = pd.concat([earlier[earlier.index < first_bar], series]).sort_index()
            return {"splits": [[ts.strftime("%Y-%m-%d"), float(r)] for ts, r in series.items()]}

        rows = self._cache.json(f"splits/{ticker}", load)["splits"]
        if not rows:
            return pd.Series(dtype=float, index=pd.DatetimeIndex([]))
        return pd.Series([r for _, r in rows], index=pd.to_datetime([d for d, _ in rows]), dtype=float)


def split_factor(splits: pd.Series, after: date, through: date) -> float:
    """Product of split ratios with `after < ex_date <= through` (1.0 when none)."""
    if splits.empty:
        return 1.0
    ex = splits.index.date
    mask = [after < d <= through for d in ex]
    return float(splits[mask].prod()) if any(mask) else 1.0


def alpaca_loaders(key: str, secret: str, start: date, end: date):
    """Return `(bar_loader, split_loader)` backed by Alpaca (raw SIP daily bars, forward and reverse splits)."""
    from alpaca.data.enums import Adjustment, DataFeed
    from alpaca.data.historical import StockHistoricalDataClient
    from alpaca.data.historical.corporate_actions import CorporateActionsClient
    from alpaca.data.requests import CorporateActionsRequest, StockBarsRequest
    from alpaca.data.timeframe import TimeFrame

    stock = StockHistoricalDataClient(key, secret)
    actions = CorporateActionsClient(key, secret)

    def bar_loader(ticker: str) -> pd.DataFrame:
        request = StockBarsRequest(
            symbol_or_symbols=ticker, timeframe=TimeFrame.Day, start=pd.Timestamp(start).to_pydatetime(),
            end=pd.Timestamp(end).to_pydatetime(), adjustment=Adjustment.RAW, feed=DataFeed.SIP,
        )
        frame = stock.get_stock_bars(request).df
        if frame.empty:
            return pd.DataFrame(columns=BAR_COLUMNS)
        frame = frame.droplevel("symbol")
        frame.index = frame.index.tz_convert("America/New_York").tz_localize(None).normalize()
        return frame[BAR_COLUMNS].sort_index()

    def split_loader(ticker: str) -> pd.Series:
        request = CorporateActionsRequest(symbols=[ticker], types=["forward_split", "reverse_split"], start=start, end=end)
        data = actions.get_corporate_actions(request).data
        rows = {}
        for kind in ("forward_splits", "reverse_splits"):
            for item in data.get(kind, []):
                rows[pd.Timestamp(item.ex_date)] = float(item.new_rate) / float(item.old_rate)
        return pd.Series(rows, dtype=float).sort_index()

    return bar_loader, split_loader


def load_price_predecessors(path) -> dict[str, str]:
    """Read a `ticker,predecessor,note` CSV into a ticker -> earlier-symbol mapping."""
    frame = pd.read_csv(path, dtype=str)
    return dict(zip(frame["ticker"].str.strip(), frame["predecessor"].str.strip()))
