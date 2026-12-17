"""Tests for the dividend store and the seven dividend rules (offline)."""
from datetime import date

import pandas as pd
import pytest

from backtester.cache import DataCache
from backtester.data.dividends import DividendStore
from backtester.dividend_strength import assess, regular_dividends


def quarterly(first_year, annual_dps):
    dates, values = [], []
    for i, dps in enumerate(annual_dps):
        for month in (2, 5, 8, 11):
            dates.append(pd.Timestamp(first_year + i, month, 10))
            values.append(dps / 4)
    return pd.Series(values, index=pd.DatetimeIndex(dates))


def run(divs, as_of=date(2020, 3, 2), close=100.0, paid=50.0, fcf=100.0):
    closes = pd.Series(close, index=pd.bdate_range("2015-01-01", "2020-02-28"))
    years = {y: fcf for y in range(2015, 2020)}
    paid_by_year = {y: paid for y in range(2015, 2020)}
    return assess(divs, closes, years, paid_by_year, index_yield=0.018, as_of=as_of)


def test_steady_grower_passes_quality_rules():
    r = run(quarterly(2014, [2.00, 2.20, 2.42, 2.662, 2.9282, 3.22102, 3.543122]))
    assert r.rules[0] and r.rules[1] and r.rules[5]
    assert len(r.rules) == 7
    assert r.score == pytest.approx(sum(r.rules) / 7 * 100)


def test_special_dividend_and_current_year_are_not_cuts():
    divs = quarterly(2014, [2.0, 2.1, 2.2, 2.3, 2.4, 2.5, 2.6])
    special = pd.Series([6.0], index=pd.DatetimeIndex(["2016-12-01"]))
    r = run(pd.concat([divs, special]).sort_index())
    assert r.rules[0] and r.rules[1]


def test_cut_fails_rules_one_and_two():
    r = run(quarterly(2014, [2.0, 2.2, 2.4, 1.2, 1.4, 1.6, 1.8]))
    assert not r.rules[0] and not r.rules[1]


def test_non_payer_scores_zero():
    assert run(pd.Series(dtype=float, index=pd.DatetimeIndex([]))).score == 0


def test_short_history_fails_rules_that_need_six_years():
    r = run(quarterly(2017, [2.0, 2.1, 2.2, 2.3, 2.4]))
    assert not r.rules[0] and not r.rules[2] and not r.rules[4]


def test_payer_that_stopped_does_not_pass_the_payout_rule():
    r = run(quarterly(2012, [2.0, 2.1, 2.2, 2.3, 2.4, 2.5]), as_of=date(2022, 3, 2))
    assert not r.rules[5]


def test_non_positive_fcf_fails_payout_rule():
    r = run(quarterly(2014, [2.0, 2.1, 2.2, 2.3, 2.4, 2.5, 2.6]), fcf=-10.0)
    assert not r.rules[5]


def test_dividend_on_decision_date_is_not_used():
    divs = quarterly(2014, [2.0, 2.1, 2.2, 2.3, 2.4, 2.5, 2.6])
    on_day = pd.Series([0.65], index=pd.DatetimeIndex(["2020-03-02"]))
    a = run(pd.concat([divs, on_day]).sort_index())
    b = run(divs)
    assert a.rules == b.rules


def test_regular_dividends_drop_large_one_offs_only():
    s = pd.Series([1.0, 1.0, 1.0, 5.0, 1.0, 1.2],
                  index=pd.to_datetime(["2020-01-01", "2020-04-01", "2020-07-01", "2020-08-01", "2020-10-01", "2021-01-01"]))
    assert list(regular_dividends(s)) == [1.0, 1.0, 1.0, 1.0, 1.2]


def test_dividend_store_empty_is_valid_and_cached(tmp_path):
    calls = []

    def loader(ticker):
        calls.append(ticker)
        return pd.Series(dtype=float)

    store = DividendStore(DataCache(tmp_path), loader)
    assert store.dividends("AMZN").empty
    assert store.dividends("AMZN").empty
    assert calls == ["AMZN"]


def test_dividend_store_round_trip_and_error_propagates(tmp_path):
    s = pd.Series([0.5, 0.6], index=pd.to_datetime(["2020-02-10", "2020-05-11"]))
    DividendStore(DataCache(tmp_path), lambda t: s).dividends("KO")
    again = DividendStore(DataCache(tmp_path), None).dividends("KO")
    assert list(again.values) == [0.5, 0.6]

    def boom(t):
        raise ConnectionError()

    with pytest.raises(ConnectionError):
        DividendStore(DataCache(tmp_path), boom).dividends("PEP")


def test_empty_store_series_has_a_datetime_index_and_can_be_assessed(tmp_path):
    empty = DividendStore(DataCache(tmp_path), lambda t: pd.Series(dtype=float)).dividends("AMZN")
    assert isinstance(empty.index, pd.DatetimeIndex)
    assert run(empty).score == 0


def test_assess_accepts_an_empty_series_with_a_plain_index():
    assert run(pd.Series(dtype=float)).score == 0


def test_yfinance_loader_without_any_history_is_empty_data_not_a_crash(monkeypatch):
    import yfinance

    from backtester.cache import EmptyDataError
    from backtester.data.dividends import yfinance_dividend_loader

    class Ticker:
        def __init__(self, symbol):
            self.symbol = symbol

        def history(self, **kwargs):
            return pd.DataFrame()

    monkeypatch.setattr(yfinance, "Ticker", Ticker)
    with pytest.raises(EmptyDataError):
        yfinance_dividend_loader("TWTR")


def test_adjust_for_splits_moves_dividends_to_todays_basis():
    from backtester.data.dividends import adjust_for_splits

    dividends = pd.Series([0.52, 0.82, 0.20], index=pd.to_datetime(["2019-05-01", "2020-05-01", "2021-05-01"]))
    splits = pd.Series([4.0], index=pd.to_datetime(["2020-08-31"]))
    assert list(adjust_for_splits(dividends, splits)) == [0.13, 0.205, 0.20]
    assert list(adjust_for_splits(dividends, pd.Series(dtype=float))) == [0.52, 0.82, 0.20]


def test_fallback_source_is_used_when_the_primary_has_no_history_and_is_recorded(tmp_path):
    from backtester.cache import EmptyDataError

    def primary(ticker):
        raise EmptyDataError("no yahoo history")

    fallback_series = pd.Series([0.4], index=pd.to_datetime(["2016-02-25"]))
    store = DividendStore(DataCache(tmp_path), primary, fallback=lambda t: fallback_series)
    assert list(store.dividends("TWX")) == [0.4]
    assert store.source("TWX") == "alpaca"
    again = DividendStore(DataCache(tmp_path), None, fallback=None)
    assert list(again.dividends("TWX")) == [0.4] and again.source("TWX") == "alpaca"


def test_primary_dividends_are_labelled_yfinance_and_other_errors_skip_the_fallback(tmp_path):
    s = pd.Series([0.5], index=pd.to_datetime(["2020-02-10"]))
    store = DividendStore(DataCache(tmp_path), lambda t: s, fallback=lambda t: pytest.fail("no fallback expected"))
    store.dividends("KO")
    assert store.source("KO") == "yfinance"

    def boom(t):
        raise ConnectionError()

    with pytest.raises(ConnectionError):
        DividendStore(DataCache(tmp_path), boom, fallback=lambda t: pytest.fail("no fallback")).dividends("PEP")


def test_without_a_fallback_empty_history_still_raises(tmp_path):
    from backtester.cache import EmptyDataError

    def primary(ticker):
        raise EmptyDataError("x")

    with pytest.raises(EmptyDataError):
        DividendStore(DataCache(tmp_path), primary).dividends("TWX")
