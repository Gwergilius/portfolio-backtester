"""Stores can force a reload of cached data (needed when the data window is extended)."""
import pandas as pd

from backtester.cache import DataCache
from backtester.data.dividends import DividendStore
from backtester.data.prices import PriceStore


def test_price_store_refresh_reloads_the_bars(tmp_path):
    calls = []

    def bar_loader(ticker):
        calls.append(ticker)
        return pd.DataFrame({"open": [1.0], "high": [1.0], "low": [1.0], "close": [1.0], "volume": [1.0]},
                            index=pd.to_datetime(["2024-01-02"]))

    store = PriceStore(DataCache(tmp_path), bar_loader, None)
    store.bars("AAA")
    store.bars("AAA")
    assert calls == ["AAA"]
    store.bars("AAA", refresh=True)
    assert calls == ["AAA", "AAA"]


def test_dividend_store_refresh_reloads_the_dividends(tmp_path):
    calls = []

    def loader(ticker):
        calls.append(ticker)
        return pd.Series([0.5], index=pd.to_datetime(["2024-01-02"]))

    store = DividendStore(DataCache(tmp_path), loader)
    store.dividends("AAA")
    store.dividends("AAA")
    assert calls == ["AAA"]
    assert store.dividends("AAA", refresh=True).iloc[0] == 0.5 and calls == ["AAA", "AAA"]
