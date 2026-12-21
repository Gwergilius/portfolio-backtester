"""Tests for the simulator's market data helpers."""
from datetime import date

import pandas as pd
import pytest
import requests

from backtester.cache import DataCache, EmptyDataError
from backtester.sim.data import fetch_tbill_text, load_bars, load_fx, load_tbill, parse_ecb_history, parse_fred_series, split_adjusted


def _bars(open_, close, dates):
    return pd.DataFrame({"open": open_, "close": close}, index=pd.to_datetime(dates))


DATES = ["2024-01-02", "2024-01-03", "2024-01-04"]
SPLIT = pd.Series([4.0], index=[pd.Timestamp("2024-01-04")])
NO_DIVIDENDS = pd.Series(dtype=float, index=pd.DatetimeIndex([]))


def test_split_does_not_change_value():
    out = split_adjusted(_bars([100, 100, 25], [100, 100, 26], DATES), SPLIT, NO_DIVIDENDS)
    assert list(out["close"]) == [25, 25, 26]  # 100 shares before the split are 400 after it
    assert list(out["open"]) == [25, 25, 25]


def test_dividend_is_taken_as_given_because_the_store_is_already_on_the_latest_basis():
    dividends = pd.Series([0.5], index=[pd.Timestamp("2024-01-03")])  # 2.00 before the 4:1 split on 2024-01-04
    out = split_adjusted(_bars([100, 100, 25], [100, 100, 26], DATES), SPLIT, dividends)
    assert out.loc["2024-01-03", "dividend"] == 0.5 and out["dividend"].sum() == 0.5


def test_dividend_on_a_non_trading_day_moves_to_the_next_bar():
    dividends = pd.Series([1.0], index=[pd.Timestamp("2024-01-06")])
    bars = _bars([10, 10, 10, 10], [10, 10, 10, 10], ["2024-01-04", "2024-01-05", "2024-01-08", "2024-01-09"])
    out = split_adjusted(bars, pd.Series(dtype=float, index=pd.DatetimeIndex([])), dividends)
    assert out.loc["2024-01-08", "dividend"] == 1.0 and out["dividend"].sum() == 1.0


def test_parse_ecb_history():
    text = "Date,USD,JPY,HUF,\n2024-01-03,1.10,150.0,390.0,\n2024-01-02,1.09,149.0,388.0,\n"
    fx = parse_ecb_history(text)
    assert fx.eurusd["2024-01-02"] == 1.09 and fx.eurhuf["2024-01-03"] == 390.0  # sorted ascending
    assert fx.eurusd.index.is_monotonic_increasing


def test_parse_ecb_history_fills_weekends_forward():
    text = "Date,USD,HUF,\n2024-01-08,1.12,392.0,\n2024-01-05,1.10,390.0,\n"
    assert parse_ecb_history(text).eurhuf["2024-01-07"] == 390.0


def test_parse_fred_drops_missing_and_scales():
    s = parse_fred_series("DATE,DTB3\n2024-01-01,.\n2024-01-02,5.25\n")
    assert list(s) == [0.0525] and s.index[0] == pd.Timestamp("2024-01-02")


def test_load_fx_downloads_once_and_caches(tmp_path):
    calls = []

    def download(url):
        calls.append(url)
        return "Date,USD,HUF,\n2024-01-02,1.09,388.0,\n"

    cache = DataCache(tmp_path)
    load_fx(cache, download, today=date(2024, 1, 10))
    assert load_fx(cache, download, today=date(2024, 1, 10)).eurhuf.iloc[0] == 388.0
    assert len(calls) == 1


def test_empty_download_is_not_cached(tmp_path):
    cache = DataCache(tmp_path)
    with pytest.raises(EmptyDataError):
        load_tbill(cache, lambda url: "")
    assert load_tbill(cache, lambda url: "DATE,DTB3\n2024-01-02,5.0\n").iloc[0] == 0.05


class _Prices:
    def bars(self, ticker):
        return _bars([100, 100, 25], [100, 100, 26], DATES)

    def splits(self, ticker):
        return SPLIT


class _Dividends:
    def dividends(self, ticker):
        return pd.Series([0.5], index=[pd.Timestamp("2024-01-03")])  # DividendStore: latest split basis


def test_load_bars_combines_prices_splits_and_dividends():
    out = load_bars(_Prices(), _Dividends(), ["AAA"])
    assert list(out) == ["AAA"] and list(out["AAA"].columns) == ["open", "close", "dividend", "lot"]
    assert out["AAA"]["dividend"].sum() == 0.5


def test_tbill_text_falls_back_to_yahoo_when_fred_is_refused():
    def fred(url):
        raise requests.HTTPError("403 Forbidden")

    yahoo = lambda: pd.Series([4.28, 4.30], index=pd.to_datetime(["2024-01-02", "2024-01-03"]))  # noqa: E731
    series = parse_fred_series(fetch_tbill_text(fred, yahoo))
    assert list(series) == pytest.approx([0.0428, 0.0430]) and series.index[0] == pd.Timestamp("2024-01-02")


def test_tbill_text_prefers_fred_when_it_answers():
    def yahoo():
        raise AssertionError("must not be called")

    assert fetch_tbill_text(lambda url: "DATE,DTB3\n2024-01-02,5.0\n", yahoo) == "DATE,DTB3\n2024-01-02,5.0\n"


STALE_ECB = "Date,USD,HUF,\n2010-02-12,1.36,270.0,\n2010-02-11,1.37,271.0,\n"
CURRENT_ECB = "Date,USD,HUF,\n2026-12-18,1.07,366.0,\n2026-12-17,1.07,365.0,\n"
TODAY = date(2026, 12, 21)


def yahoo_rates():
    index = pd.to_datetime(["2020-01-02", "2026-12-18"])
    return pd.Series([1.12, 1.07], index=index), pd.Series([330.0, 366.5], index=index)


def test_load_fx_uses_yahoo_when_the_ecb_file_is_stale(tmp_path):
    fx = load_fx(DataCache(tmp_path), lambda url: STALE_ECB, yahoo_rates, TODAY)
    assert fx.eurhuf.index.min() == pd.Timestamp("2020-01-02") and fx.eurhuf.iloc[-1] == 366.5
    assert fx.eurusd["2020-01-05"] == 1.12  # forward-filled over the weekend


def test_load_fx_prefers_a_current_ecb_file(tmp_path):
    def yahoo():
        raise AssertionError("must not be called")

    assert load_fx(DataCache(tmp_path), lambda url: CURRENT_ECB, yahoo, TODAY).eurhuf.iloc[-1] == 366.0


def test_split_adjusted_marks_the_adjusted_units_per_real_share():
    out = split_adjusted(_bars([100, 100, 25], [100, 100, 26], DATES), SPLIT, NO_DIVIDENDS)
    assert list(out["lot"]) == [4.0, 4.0, 1.0]
