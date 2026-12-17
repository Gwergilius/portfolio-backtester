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


def _frame(dates, close):
    return pd.DataFrame(
        {"open": close, "high": close, "low": close, "close": close, "volume": [1] * len(dates)},
        index=pd.to_datetime(dates),
    )


BARS = {
    "NEW": _frame(["2018-06-01", "2018-06-04"], [10.0, 11.0]),
    "OLD": _frame(["2018-05-30", "2018-05-31", "2018-06-01"], [8.0, 9.0, 99.0]),
}


def test_predecessor_bars_fill_the_time_before_the_first_bar_of_the_current_symbol(tmp_path):
    store = PriceStore(DataCache(tmp_path), lambda t: BARS[t], None, predecessors={"NEW": "OLD"})
    bars = store.bars("NEW")
    assert [d.strftime("%Y-%m-%d") for d in bars.index] == ["2018-05-30", "2018-05-31", "2018-06-01", "2018-06-04"]
    assert list(bars["close"]) == [8.0, 9.0, 10.0, 11.0]


def test_symbol_without_bars_of_its_own_uses_the_predecessor_alone(tmp_path):
    store = PriceStore(DataCache(tmp_path), lambda t: BARS.get(t, pd.DataFrame()), None, predecessors={"GONE": "OLD"})
    assert len(store.bars("GONE")) == 3


def test_predecessor_splits_before_the_first_bar_are_merged(tmp_path):
    splits = {
        "NEW": pd.Series([2.0], index=pd.to_datetime(["2019-01-02"])),
        "OLD": pd.Series([3.0, 5.0], index=pd.to_datetime(["2018-05-31", "2018-06-04"])),
    }
    store = PriceStore(DataCache(tmp_path), lambda t: BARS[t], lambda t: splits[t], predecessors={"NEW": "OLD"})
    merged = store.splits("NEW")
    assert list(merged.values) == [3.0, 2.0]


def test_predecessor_file_is_read_as_a_mapping(tmp_path):
    from backtester.data.prices import load_price_predecessors
    path = tmp_path / "p.csv"
    path.write_text("ticker,predecessor,note\nAPTV,DLPH,renamed\nWYND,WYN,\n", encoding="utf-8")
    assert load_price_predecessors(path) == {"APTV": "DLPH", "WYND": "WYN"}


def test_predecessor_without_splits_leaves_the_own_splits_untouched(tmp_path):
    own = pd.Series([2.0], index=pd.to_datetime(["2019-01-02"]))
    loaders = {"NEW": own, "OLD": pd.Series(dtype=float)}
    store = PriceStore(DataCache(tmp_path), lambda t: BARS[t], lambda t: loaders[t], predecessors={"NEW": "OLD"})
    assert list(store.splits("NEW").values) == [2.0]


def test_own_empty_splits_and_predecessor_splits_combine(tmp_path):
    loaders = {"NEW": pd.Series(dtype=float), "OLD": pd.Series([3.0], index=pd.to_datetime(["2018-05-31"]))}
    store = PriceStore(DataCache(tmp_path), lambda t: BARS[t], lambda t: loaders[t], predecessors={"NEW": "OLD"})
    assert list(store.splits("NEW").values) == [3.0]
