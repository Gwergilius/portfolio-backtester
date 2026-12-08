"""Loading the data of the dividend screen, and screening one stock."""

import numpy as np
import pandas as pd
import pytest

from backtester import dividend_data as data
from backtester import dividend_screen as ds

AS_OF = pd.Timestamp("2026-12-07")
THRESHOLDS = {"band": [1.5, 5.0], "total_return": 0.09, "payout_limit": 0.75, "flip_margin": 0.0005}
PAGE = '<div id="current"><b>Current <span>S&amp;P 500 Dividend Yield</span>:</b> 1.13% <span>-0.01 bps</span></div>'


def stock(yearly_growth=0.08, price=100.0, special=None):
    """Synthetic quarterly payer whose dividend grows by a constant yearly rate."""
    days = pd.date_range("2002-02-01", AS_OF, freq="QS-FEB")
    amounts = [0.2 * (1 + yearly_growth) ** (day.year - 2002) for day in days]
    dividends = pd.Series(amounts, index=days)
    if special:
        dividends = pd.concat([dividends, pd.Series([5.0], index=pd.to_datetime([special]))]).sort_index()
    prices = pd.Series(price, index=pd.bdate_range("2020-01-01", AS_OF))
    cashflow = pd.DataFrame(
        {"fcf": [100.0] * 4, "dividends_paid": [50.0] * 4},
        index=pd.to_datetime([f"{year}-12-31" for year in range(2022, 2026)]),
    )
    return data.StockData("TEST", prices, dividends, cashflow)


def test_screen_rates_a_cheap_steady_grower_as_buy():
    # Price chosen so the yield sits inside the index band and above its own average.
    candidate = stock()
    candidate.prices.iloc[-1] = 90.0  # 5.6%, inside 1.8-6.0%
    result = ds.screen(candidate, AS_OF, 0.012, THRESHOLDS)
    assert [rule.passed for rule in result.rules] == [True] * 7
    assert (result.rating, result.score) == ("buy", 7)


def test_listed_special_dividend_does_not_become_a_cut():
    with_special = stock(special="2015-06-15")
    assert ds.screen(with_special, AS_OF, 0.012, THRESHOLDS).rules[1].passed is False
    assert ds.screen(with_special, AS_OF, 0.012, THRESHOLDS, exclude=["2015-06-15"]).rules[1].passed is True


@pytest.mark.parametrize(("distance", "flips"), [(0.0001, True), (0.003, False)])
def test_filter_four_close_to_the_band_is_flagged(distance, flips):
    upper_edge = ds.screen(stock(), AS_OF, 0.012, THRESHOLDS).forward_yield / 5
    assert ds.screen(stock(), AS_OF, upper_edge + distance, THRESHOLDS).flips is flips


def test_multpl_page_is_parsed():
    assert data.parse_multpl(PAGE) == pytest.approx(0.0113)


def spy():
    """SPY history with four quarterly payments of 2 at a price of 800."""
    days = pd.to_datetime(["2025-12-19", "2026-03-20", "2026-06-18", "2026-09-18"])
    return pd.Series(800.0, index=[AS_OF]), pd.Series(2.0, index=days)


@pytest.mark.parametrize(
    ("today", "page", "expected", "source"),
    [
        (AS_OF, PAGE, 0.0113, "multpl"),
        (AS_OF, None, 0.0109, "spy"),  # 8 / 800 plus the expense ratio
        (AS_OF + pd.Timedelta(days=30), PAGE, 0.0109, "spy"),  # multpl only shows today's value
    ],
)
def test_index_yield_falls_back_to_the_spy_estimate(tmp_path, today, page, expected, source):
    def download():
        if page is None:
            raise OSError("connection refused")
        return page

    value, used = data.sp500_yield(AS_OF, spy(), 0.0009, tmp_path, download=download, today=today)
    assert value == pytest.approx(expected)
    assert used == source


class FakeTicker:
    """Yahoo stand-in that counts how often it is asked."""

    calls = 0

    def __init__(self, symbol):
        type(self).calls += 1

    def history(self, **_):
        index = pd.date_range("2026-12-04", periods=3, freq="D", tz="America/New_York")
        return pd.DataFrame({"Close": [1.0, 2.0, 3.0]}, index=index)

    @property
    def dividends(self):
        index = pd.to_datetime(["2026-11-01", "2026-12-20"]).tz_localize("America/New_York")
        return pd.Series([0.5, 0.6], index=index)

    @property
    def cashflow(self):
        columns = pd.to_datetime(["2025-12-31", "2024-12-31"])
        return pd.DataFrame([[10.0, 8.0], [-4.0, -3.0]], index=["Free Cash Flow", "Cash Dividends Paid"], columns=columns)


def test_data_is_cut_at_the_reference_date_and_downloaded_once(tmp_path, monkeypatch):
    monkeypatch.setattr(data.yf, "Ticker", FakeTicker)
    FakeTicker.calls = 0
    first = data.load_stock("KO", AS_OF, tmp_path)
    downloads = FakeTicker.calls
    second = data.load_stock("KO", AS_OF, tmp_path)
    assert FakeTicker.calls == downloads  # the second load comes from the cache
    assert first.prices.index.max() == pd.Timestamp("2026-12-06")  # three bars: the 4th to the 6th
    assert second.dividends.tolist() == [0.5]
    assert second.cashflow.dividends_paid.tolist() == [3.0, 4.0]  # oldest first, as positive amounts
    assert np.array_equal(first.prices.to_numpy(), second.prices.to_numpy())


def test_missing_cash_flow_row_is_an_error(tmp_path, monkeypatch):
    class Incomplete(FakeTicker):
        cashflow = pd.DataFrame([[1.0]], index=["Free Cash Flow"], columns=pd.to_datetime(["2025-12-31"]))

    monkeypatch.setattr(data.yf, "Ticker", Incomplete)
    with pytest.raises(KeyError, match="Cash Dividends Paid"):
        data.load_stock("KO", AS_OF, tmp_path)


def test_one_off_items_are_added_back_to_their_fiscal_year():
    adjusted = ds.adjust_fcf(stock().cashflow, {2024: 30.0})
    assert adjusted.fcf.tolist() == [100.0, 100.0, 130.0, 100.0]
    assert stock().cashflow.fcf.tolist() == [100.0] * 4


def test_sensitivity_moves_only_the_thresholds():
    result = ds.screen(stock(), AS_OF, 0.012, THRESHOLDS)  # about 13% expected, 50% payout
    total, payout = ds.sensitivity([result], totals=[0.09, 0.20], limits=[0.40, 0.75])
    assert total["TEST"].tolist() == [True, False]
    assert payout["TEST"].tolist() == [False, True]
