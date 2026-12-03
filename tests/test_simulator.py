"""Signals and simulator."""

import pandas as pd
import pytest

from backtester import signals
from backtester.simulator import Costs, simulate

DAYS = pd.bdate_range("2020-01-06", periods=5)
FREE = Costs(fx_fee=0.0, commission=0.0, slippage=0.0, dividend_tax=0.30)


def bars(opens, closes=None, dividends=None):
    return pd.DataFrame(
        {"Open": opens, "Close": closes or opens, "Dividends": dividends or [0.0] * len(opens)},
        index=DAYS[: len(opens)],
    )


def wanted(*values):
    return pd.Series(values, index=DAYS[: len(values)])


def deposits(amount):
    series = pd.Series(0.0, index=DAYS)
    series.iloc[0] = amount
    return series


def test_signal_fills_at_the_next_open():
    result = simulate({"A": bars([10, 20, 40, 40, 40])}, {"A": wanted(True, True, True, True, True)}, deposits(100), FREE)
    assert result.value.iloc[0] == 100  # day 0 has no earlier signal: still cash
    assert result.value.iloc[-1] == pytest.approx(100 / 20 * 40)


def test_exit_sells_at_next_open_and_records_the_trade():
    result = simulate({"A": bars([10, 10, 10, 15, 99])}, {"A": wanted(True, True, False, False, False)}, deposits(100), FREE)
    assert result.value.iloc[-1] == pytest.approx(150)
    trade = result.trades.iloc[0]
    assert (trade.cost, trade.proceeds, trade.open) == (pytest.approx(100), pytest.approx(150), False)


@pytest.mark.parametrize("ex_day, received", [(1, 0.0), (2, 7.0)])
def test_dividend_only_on_shares_held_before_the_ex_date(ex_day, received):
    dividends = [0.0] * 5
    dividends[ex_day] = 1.0
    result = simulate({"A": bars([10] * 5, dividends=dividends)}, {"A": wanted(*[True] * 5)}, deposits(100), FREE)
    assert result.value.iloc[-1] == pytest.approx(100 + received)
    assert result.dividend_tax == pytest.approx(received / 0.7 * 0.3)


def test_costs_reduce_value():
    costs = Costs(fx_fee=0.01, commission=0.0, slippage=0.01, dividend_tax=0.0)
    result = simulate({"A": bars([10] * 5)}, {"A": wanted(*[True] * 5)}, deposits(100), costs)
    assert result.value.iloc[-1] == pytest.approx(100 / (1.01 * 1.01))
    assert result.fees == pytest.approx(100 - 100 / (1.01 * 1.01))


def test_deposit_is_split_into_equal_sleeves():
    result = simulate(
        {"A": bars([10] * 5), "B": bars([10] * 5)},
        {"A": wanted(*[True] * 5), "B": wanted(*[False] * 5)},
        deposits(100),
        FREE,
    )
    assert result.invested.iloc[-1] == pytest.approx(50)
    assert result.value.iloc[-1] == pytest.approx(100)


@pytest.mark.parametrize("rule", [signals.buy_and_hold, signals.ema_cross, signals.sma_cross, signals.rsi_reversion])
def test_signals_do_not_depend_on_the_future(rule):
    close = pd.Series([100 + (i % 17) * (-1) ** (i // 23) for i in range(400)], index=pd.bdate_range("2018-01-01", periods=400), dtype=float)
    pd.testing.assert_series_equal(rule(close).iloc[:300], rule(close.iloc[:300]))


def test_rsi_enters_below_30_and_leaves_above_70():
    close = pd.Series([100.0] + [100 - i for i in range(1, 30)] + [71 + 3 * i for i in range(1, 30)])
    held = signals.rsi_reversion(close)
    assert not held.iloc[0] and held.iloc[29] and not held.iloc[-1]


def test_dividends_pay_the_conversion_fee():
    costs = Costs(fx_fee=0.01, commission=0.0, slippage=0.0, dividend_tax=0.30)
    result = simulate({"A": bars([10] * 5, dividends=[0, 0, 0, 0, 1.0])}, {"A": wanted(*[True] * 5)}, deposits(101), costs)
    # converted once when credited, once more when reinvested the same day
    assert result.value.iloc[-1] == pytest.approx(100 + 10 * 0.70 * 0.99 / 1.01)
