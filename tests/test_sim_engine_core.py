"""Core behaviour of the simulator: deposits, initial purchase, dividends, monthly buys and limits."""
import pandas as pd
import pytest
from sim_helpers import ZERO_TAX, bars, config, fx, universe

from backtester.sim.engine import run_backtest

JAN = ["2024-01-02", "2024-01-03", "2024-01-04"]
A_B = universe(("2024-01", {"A": "S", "B": "S"}))


def mini_bars(dividends=None):
    return {
        "A": bars([10, 10, 10], [10, 11, 12], JAN, dividends),
        "B": bars([20, 20, 20], [20, 20, 18], JAN),
    }


def test_mini_example_zero_costs():
    res = run_backtest(mini_bars(), fx(), A_B, config())
    assert res.orders[["ticker", "shares", "price"]].values.tolist() == [["A", 50, 10], ["B", 25, 20]]
    assert list(res.orders["date"]) == [pd.Timestamp("2024-01-03")] * 2  # EUR 1000 -> 500 each, filled on day 2
    assert list(res.value_eur) == [1000, 1050, 1050]  # day 2: 50*11 + 25*20; day 3: 50*12 + 25*18
    assert list(res.flows_eur) == [1000, 0, 0]
    assert res.trades["open"].all() and len(res.trades) == 2


def test_dividend_is_paid_on_the_ex_date_net_of_withholding():
    res = run_backtest(mini_bars({"2024-01-04": 1.0}), fx(), A_B, config(costs=ZERO_TAX))
    assert res.value_eur.iloc[2] == pytest.approx(1050 + 50 * 1.0 * 0.7)
    assert res.dividend_tax_eur == pytest.approx(15.0)


def test_monthly_deposit_buys_at_most_three_underweights():
    days = ["2024-01-30", "2024-01-31", "2024-02-01", "2024-02-02", "2024-02-05"]
    closes = {"A": [10] * 5, "B": [10] * 5, "C": [10, 10, 6, 6, 6], "D": [10, 10, 7, 7, 7], "E": [10, 10, 8, 8, 8]}
    data = {t: bars([10] * 5, closes[t], days) for t in closes}
    lists = universe(("2024-01", dict.fromkeys("ABCDE", "S")))
    res = run_backtest(data, fx(), lists, config(monthly_huf=400_000))
    # 20 shares each; on 02-01 values 200 200 120 140 160 + USD 1000 -> target 364: shortfalls C 244 > D 224 > E 204
    deposit = res.orders.query("reason == 'deposit'")
    assert list(deposit["ticker"]) == ["C", "D", "E"]
    assert list(deposit["shares"]) == pytest.approx([244 / 10, 224 / 10, 204 / 10])


def test_deposit_cash_is_filled_next_open_not_same_day():
    days = ["2024-01-30", "2024-01-31", "2024-02-01", "2024-02-02", "2024-02-05"]
    data = {t: bars([10] * 5, [10] * 5, days) for t in "AB"}
    res = run_backtest(data, fx(), A_B, config(monthly_huf=400_000))
    assert res.orders.query("reason == 'deposit'")["date"].min() == pd.Timestamp("2024-02-02")
    assert list(res.flows_eur) == [1000, 0, 1000, 0, 0]


def test_stock_weight_limit_blocks_buys():
    data = {t: bars([10] * 3, [10] * 3, JAN) for t in "ABCD"}
    lists = universe(("2024-01", dict.fromkeys("ABCD", "S")))
    res = run_backtest(data, fx(), lists, config(max_weight=0.15), weights=lambda d, t, m: dict.fromkeys(t, 0.5))
    shares = res.orders.groupby("ticker")["shares"].sum()
    assert (shares * 10 / 1000 <= 0.15 + 1e-9).all()
    assert res.cash_eur.iloc[-1] == pytest.approx(1000 - 4 * 150)


def test_sector_limit_blocks_buys():
    data = {t: bars([10] * 3, [10] * 3, JAN) for t in ["S1", "S2", "S3", "X"]}
    lists = universe(("2024-01", {"S1": "S", "S2": "S", "S3": "S", "X": "T"}))
    res = run_backtest(data, fx(), lists, config(max_sector_weight=0.30))
    shares = res.orders.groupby("ticker")["shares"].sum()
    sector_s = shares.reindex(["S1", "S2", "S3"]).fillna(0.0).sum()
    assert sector_s * 10 / 1000 == pytest.approx(0.30)  # the cap binds, the third stock gets nothing
    assert shares["X"] * 10 / 1000 == pytest.approx(0.25)


def test_exchange_rates_that_end_before_the_run_are_rejected():
    stale = fx(start="2023-12-01", end="2023-12-15")  # the run lasts until 2024-01-04
    with pytest.raises(ValueError, match="exchange rates"):
        run_backtest(mini_bars(), stale, A_B, config())
