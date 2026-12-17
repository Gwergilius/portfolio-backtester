"""Tests for the price and split store (offline)."""
from datetime import date

import pandas as pd
import pytest

from backtester.cache import DataCache, EmptyDataError
from backtester.data.prices import PriceStore, split_factor

SPLITS = pd.Series([4.0, 0.5], index=pd.to_datetime(["2020-08-31", "2022-03-01"]))


@pytest.mark.parametrize("after, through, expected", [
    (date(2020, 8, 28), date(2020, 8, 31), 4.0),
    (date(2020, 8, 31), date(2021, 1, 1), 1.0),
    (date(2020, 1, 1), date(2023, 1, 1), 2.0),
])
def test_split_factor(after, through, expected):
    assert split_factor(SPLITS, after, through) == expected


def test_split_factor_of_no_splits_is_one():
    assert split_factor(pd.Series(dtype=float), date(2020, 1, 1), date(2021, 1, 1)) == 1.0


def test_ticker_without_splits_is_not_an_error(tmp_path):
    store = PriceStore(DataCache(tmp_path), bar_loader=None, split_loader=lambda t: pd.Series(dtype=float))
    assert store.splits("KO").empty
    assert isinstance(store.splits("KO").index, pd.DatetimeIndex)


def test_splits_round_trip_through_cache(tmp_path):
    store = PriceStore(DataCache(tmp_path), bar_loader=None, split_loader=lambda t: SPLITS)
    store.splits("AAPL")
    again = PriceStore(DataCache(tmp_path), bar_loader=None, split_loader=None).splits("AAPL")
    assert list(again.values) == [4.0, 0.5]
    assert list(again.index) == list(SPLITS.index)


def test_empty_bars_raise_and_are_not_cached(tmp_path):
    store = PriceStore(DataCache(tmp_path), bar_loader=lambda t: pd.DataFrame(), split_loader=None)
    with pytest.raises(EmptyDataError):
        store.bars("DEAD")
    assert not any(p.is_file() for p in tmp_path.rglob("*"))


def test_bars_round_trip_through_cache(tmp_path):
    bars = pd.DataFrame(
        {"open": [1.0], "high": [2.0], "low": [0.5], "close": [1.5], "volume": [10]},
        index=pd.to_datetime(["2020-01-02"]),
    )
    PriceStore(DataCache(tmp_path), bar_loader=lambda t: bars, split_loader=None).bars("X")
    again = PriceStore(DataCache(tmp_path), bar_loader=None, split_loader=None).bars("X")
    assert again.index[0] == pd.Timestamp("2020-01-02")
    assert again["close"].iloc[0] == 1.5
