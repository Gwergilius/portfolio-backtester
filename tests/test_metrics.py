"""Performance metrics with hand-computed expectations."""

import math

import pandas as pd
import pytest

from backtester import metrics

DAYS = pd.bdate_range("2020-01-06", periods=3)


def series(*values):
    return pd.Series(values, index=DAYS[: len(values)], dtype=float)


def test_deposits_are_not_returns():
    returns = metrics.twr_returns(series(100, 210, 231), series(100, 100, 0))
    assert list(returns) == pytest.approx([0.0, 0.05, 0.10])


def test_performance():
    result = metrics.performance(series(0.1, -0.5, 0.2), rf_annual=0.0)
    cagr = 0.66 ** (252 / 3) - 1
    volatility = series(0.1, -0.5, 0.2).std() * math.sqrt(252)
    assert result["total_return"] == pytest.approx(-0.34)
    assert result["cagr"] == pytest.approx(cagr)
    assert result["volatility"] == pytest.approx(volatility)
    assert result["sharpe"] == pytest.approx(cagr / volatility)
    assert result["sortino"] == pytest.approx(cagr / (math.sqrt(0.25 / 3) * math.sqrt(252)))
    assert result["max_drawdown"] == pytest.approx(-0.5)
    assert result["max_drawdown_days"] == 2  # under water on Jan 7 and 8, peak on Jan 6
    assert result["calmar"] == pytest.approx(cagr / 0.5)


def test_drawdown_counts_a_loss_on_the_first_day():
    assert metrics.performance(series(-0.2, 0.0), 0.0)["max_drawdown"] == pytest.approx(-0.2)


def test_no_losses_does_not_crash():
    result = metrics.performance(series(0.0, 0.0, 0.0), 0.0)
    assert all(math.isnan(result[key]) for key in ("sharpe", "sortino", "calmar"))


@pytest.mark.parametrize("proceeds, count, win_rate, profit_factor", [
    ([110, 95], 2, 0.5, 2.0),
    ([110, 120], 2, 1.0, math.inf),
    ([], 0, math.nan, math.nan),
])
def test_trade_stats(proceeds, count, win_rate, profit_factor):
    trades = pd.DataFrame({"cost": [100.0] * len(proceeds), "proceeds": pd.Series(proceeds, dtype=float)})
    result = metrics.trade_stats(trades)
    assert result["trades"] == count
    assert result["win_rate"] == pytest.approx(win_rate, nan_ok=True)
    assert result["profit_factor"] == pytest.approx(profit_factor, nan_ok=True)


@pytest.mark.parametrize("final, rate", [(110.0, 0.10), (90.0, -0.10)])
def test_xirr(final, rate):
    flows = pd.Series([-100.0, final], index=pd.to_datetime(["2021-01-01", "2022-01-01"]))
    assert metrics.xirr(flows) == pytest.approx(rate, abs=1e-6)


def test_geometric_losses_are_divided_by_length():
    result = metrics.geometric_losses(series(1.0, 1.1, 0.9), series(1.0, 1.0, 1.0), lam=1.5)
    assert result["geo_raw"] == pytest.approx(0.0, abs=1e-9)
    assert result["geo_binary"] == pytest.approx((10 - 15) / 3)
    assert result["geo_duration"] == pytest.approx((10 / 3 - 15) / 3)
