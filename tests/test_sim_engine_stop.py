"""Trailing stop, rebuy on the next decision day and the no-stop variant (P0)."""
import pandas as pd
import pytest
from sim_helpers import bars, config, fx, universe

from backtester.sim.engine import run_backtest

ONE = universe(("2024-01", {"A": "S"}))
FEB_DAYS = ["2024-01-02", "2024-01-03", "2024-01-04", "2024-01-05", "2024-01-25", "2024-02-01", "2024-02-02", "2024-02-05"]


def run_a(closes, opens=None, days=None, **overrides):
    days = days or [f"2024-01-{d:02d}" for d in range(2, 2 + len(closes))]
    opens = opens or [10] * len(closes)
    return run_backtest({"A": bars(opens, closes, days)}, fx(), ONE, config(**overrides))


def test_stop_triggers_below_ten_percent_from_peak():
    res = run_a([10, 12, 12, 10.7, 10.7], opens=[10, 10, 10, 10, 10.5], stop=0.10)
    sale = res.orders.query("reason == 'stop'").iloc[0]
    assert sale["date"] == pd.Timestamp("2024-01-06")
    assert sale["price"] == 10.5  # signal on day 4's close, fill at day 5's open


def test_exactly_ten_percent_triggers_and_nine_does_not():
    def stops(close):
        return not run_a([10, 12, close, close], stop=0.10).orders.query("reason == 'stop'").empty

    assert stops(10.8) and not stops(10.81)


def test_p0_never_sells_on_a_drop():
    res = run_a([10, 12, 6, 6], stop=None)
    assert res.orders.query("side == 'sell'").empty


def test_proceeds_wait_for_the_next_decision_day_then_rebuy():
    closes = [10, 12, 12, 10.7, 10.7, 10.7, 10.7, 10.7]
    opens = [10, 10, 10, 10.5, 10, 10, 10, 10]
    res = run_a(closes, opens, FEB_DAYS, stop=0.10)
    rebuy = res.orders.query("reason == 'rebuy'").iloc[0]
    assert rebuy["date"] == pd.Timestamp("2024-02-02")
    assert res.cash_eur.loc["2024-01-25"] > 0  # idle between the stop sale and the next decision day


def test_peak_restarts_after_rebuy():
    # after the rebuy at 9, a close of 8.5 is below the old peak 12 by 29% but only 5.6% below the new peak 9
    closes = [10, 12, 12, 10.7, 10.7, 10.7, 9, 8.5]
    opens = [10, 10, 10, 10.5, 10, 10, 9, 9]
    res = run_a(closes, opens, FEB_DAYS, stop=0.10)
    assert len(res.orders.query("reason == 'stop'")) == 1 and len(res.orders.query("reason == 'rebuy'")) == 1


def test_rebuys_after_stops_are_not_limited_to_three_buys():
    # four stocks are stopped together; each is bought back from its own sale proceeds, so all four return
    days = ["2024-01-02", "2024-01-03", "2024-01-04", "2024-01-05", "2024-02-01", "2024-02-02"]
    data = {t: bars([10, 10, 10, 8, 8, 8], [10, 10, 8, 8, 8, 8], days) for t in "ABCD"}
    lists = universe(("2024-01", dict.fromkeys("ABCD", "S")))
    res = run_backtest(data, fx(), lists, config(stop=0.10, max_buys=3))
    assert len(res.orders.query("reason == 'stop'")) == 4
    assert sorted(res.orders.query("reason == 'rebuy'")["ticker"]) == ["A", "B", "C", "D"]
    assert res.cash_eur.iloc[-1] == pytest.approx(0.0, abs=1e-9)


def test_deposit_buys_stay_limited_to_three_next_to_rebuys():
    days = ["2024-01-02", "2024-01-03", "2024-01-04", "2024-01-05", "2024-02-01", "2024-02-02"]
    data = {t: bars([10, 10, 10, 10, 10, 10], [10, 10, 10, 10, 10, 10], days) for t in "ABCDE"}
    data["A"] = bars([10, 10, 10, 8, 8, 8], [10, 10, 8, 8, 8, 8], days)  # only A is stopped
    lists = universe(("2024-01", dict.fromkeys("ABCDE", "S")))
    res = run_backtest(data, fx(), lists, config(stop=0.10, max_buys=3, monthly_huf=400_000))
    assert list(res.orders.query("reason == 'rebuy'")["ticker"]) == ["A"]
    assert len(res.orders.query("reason == 'deposit'")) <= 3


def test_stop_on_a_decision_day_close_is_not_followed_by_a_stub_rebuy():
    days = ["2024-01-02", "2024-01-03", "2024-02-01", "2024-02-02", "2024-03-01", "2024-03-04"]
    data = {"A": bars([10, 10, 10, 8, 8, 8], [10, 10, 8, 8, 8, 8], days), "B": bars([10] * 6, [10] * 6, days)}
    res = run_backtest(data, fx(), universe(("2024-01", {"A": "S", "B": "S"})), config(stop=0.10, monthly_huf=40_000))
    feb = res.orders[res.orders["date"] == pd.Timestamp("2024-02-02")]
    assert list(feb.query("ticker == 'A'")["reason"]) == ["stop"]  # sold in full, nothing bought back the same morning
    rebuy = res.orders.query("reason == 'rebuy'")
    assert list(rebuy["date"]) == [pd.Timestamp("2024-03-04")]  # the next decision day, full amount


def test_a_rebuy_is_limited_to_its_own_stop_proceeds():
    days = ["2024-01-02", "2024-01-03", "2024-01-04", "2024-01-05", "2024-02-01", "2024-02-02"]
    data = {
        "A": bars([10, 10, 10, 8, 8, 8], [10, 10, 8, 8, 8, 8], days),
        "B": bars([10] * 6, [10] * 6, days),
        "C": bars([10] * 6, [10] * 6, days),
    }
    lists = universe(("2024-01", {"A": "S", "B": "S", "C": "S"}))
    res = run_backtest(data, fx(), lists, config(stop=0.10, monthly_huf=400_000))
    proceeds = res.orders.query("reason == 'stop'")
    rebuy = res.orders.query("reason == 'rebuy'").iloc[0]
    assert rebuy["shares"] * rebuy["price"] == pytest.approx(proceeds["shares"].iloc[0] * proceeds["price"].iloc[0])
    assert sorted(res.orders.query("reason == 'deposit'")["ticker"]) == ["B", "C"]  # the deposit still buys the others
