"""Weight maintenance, yearly recalibration, the TBSZ fee and missing bars."""
import numpy as np
import pandas as pd
import pytest
from sim_helpers import DEFAULT_COSTS, bars, config, fx, universe

from backtester.sim.config import CostModel
from backtester.sim.engine import run_backtest

AB = universe(("2024-01", {"A": "S", "B": "S"}))


def two_stock_run(a_close, b_close, **overrides):
    """A and B bought 50/50 on day 2 at 10; on 2024-02-01 they close at the given prices."""
    days = ["2024-01-02", "2024-01-03", "2024-02-01", "2024-02-02"]
    data = {
        "A": bars([10, 10, a_close, a_close], [10, 10, a_close, a_close], days),
        "B": bars([10, 10, b_close, b_close], [10, 10, b_close, b_close], days),
    }
    return run_backtest(data, fx(), AB, config(**{"band": 0.25, **overrides}))


def test_band_does_not_sell_below_twenty_five_percent_of_target():
    res = two_stock_run(12, 8)  # A 600 / B 400 -> 60% < 62.5%
    assert res.orders.query("reason == 'rebalance'").empty


def test_band_sells_down_to_target_above_the_band():
    res = two_stock_run(14, 8)  # A 700 / B 400 -> 63.6% > 62.5%: back to 50% of 1100 = 550
    sale = res.orders.query("reason == 'rebalance'").iloc[0]
    assert sale["ticker"] == "A" and sale["shares"] == pytest.approx((700 - 550) / 14)


def test_band_none_never_rebalances():
    res = two_stock_run(14, 8, band=None)
    assert res.orders.query("reason == 'rebalance'").empty


def test_recalibration_sells_dropouts_and_buys_new_names():
    days = ["2024-01-02", "2024-01-03", "2025-01-02", "2025-01-03"]
    data = {t: bars([10] * 4, [10] * 4, days) for t in "ABC"}
    lists = universe(("2024-01", {"A": "S", "B": "S"}), ("2025-01", {"A": "S", "C": "S"}))
    res = run_backtest(data, fx(), lists, config())
    year2 = res.orders[res.orders["date"] >= pd.Timestamp("2025-01-03")]
    assert list(year2.query("reason == 'drop'")["ticker"]) == ["B"]
    assert list(year2.query("reason == 'recalibration'")["ticker"]) == ["C"]
    assert res.cash_eur.iloc[-1] == pytest.approx(0.0, abs=1e-9)


def test_recalibration_trims_overweight_names_to_the_new_target():
    days = ["2024-01-02", "2024-01-03", "2025-01-02", "2025-01-03"]
    data = {"A": bars([10, 10, 20, 20], [10, 10, 20, 20], days), "B": bars([10] * 4, [10] * 4, days)}
    res = run_backtest(data, fx(), universe(("2024-01", {"A": "S", "B": "S"}), ("2025-01", {"A": "S", "B": "S"})), config())
    year2 = res.orders[res.orders["date"] >= pd.Timestamp("2025-01-03")]
    assert list(year2["ticker"]) == ["A", "B"] and list(year2["side"]) == ["sell", "buy"]
    assert year2.iloc[0]["shares"] == pytest.approx(12.5)  # A 50 shares at 20 = 1000 of 1500: down to 750


COMMISSION_ONLY = CostModel(0.0035, 0.35, 0.0, 0.0, 0.0, 2000.0)


def test_tbsz_fee_is_topped_up_to_two_thousand_forint():
    days = ["2024-01-02", "2024-01-03", "2024-01-04"]
    data = {"A": bars([10] * 3, [10] * 3, days)}
    res = run_backtest(data, fx(), universe(("2024-01", {"A": "S"})), config(costs=COMMISSION_ONLY),
                       weights=lambda d, t, m: {"A": 0.99})
    # one buy with the USD 0.35 minimum commission = HUF 140 at USDHUF 400; fee due = 2000 - 140
    assert res.costs_eur["commission"] == pytest.approx(0.35)
    assert res.costs_eur["tbsz_fee"] == pytest.approx((2000 - 140) / 400)


def test_fee_with_no_cash_sells_a_position_and_cash_stays_non_negative():
    days = ["2024-01-02", "2024-01-03", "2024-02-01", "2024-02-02", "2024-03-01", "2024-03-04"]
    data = {t: bars([10] * 6, [10] * 6, days) for t in "AB"}
    res = run_backtest(data, fx(), AB, config(costs=DEFAULT_COSTS))
    assert (res.cash_eur >= -1e-9).all()
    assert not res.orders.query("reason == 'fee'").empty
    assert res.costs_eur["tbsz_fee"] > 0


def test_missing_fill_day_bar_skips_the_ticker_with_a_warning():
    days = ["2024-01-02", "2024-01-03", "2024-01-04"]
    data = {"A": bars([10, 10], [10, 10], ["2024-01-02", "2024-01-04"]), "B": bars([10] * 3, [10] * 3, days)}
    res = run_backtest(data, fx(), AB, config())
    assert any("A" in w and "2024-01-03" in w for w in res.warnings)
    assert list(res.orders["ticker"]) == ["B"]


def test_delisted_holding_closes_at_last_close_after_five_missing_days():
    days = [f"2024-01-{d:02d}" for d in range(2, 12)]
    data = {"A": bars([10] * 4, [10, 10, 10, 7.5], days[:4]), "B": bars([10] * 10, [10] * 10, days)}
    res = run_backtest(data, fx(), AB, config())
    sale = res.orders.query("reason == 'delisted'").iloc[0]
    assert sale["price"] == 7.5 and sale["date"] == pd.Timestamp(days[8])  # 5th day without a bar
    assert res.value_eur.iloc[-1] == pytest.approx(500 * 0.75 + 500)


def test_target_without_price_history_stays_cash():
    days = ["2024-01-02", "2024-01-03", "2024-01-04"]
    data = {"A": bars([10] * 3, [10] * 3, days)}
    res = run_backtest(data, fx(), universe(("2024-01", {"A": "S", "NOBARS": "S"})), config())
    assert any("NOBARS" in w for w in res.warnings)
    assert res.cash_eur.iloc[-1] == pytest.approx(500.0)
    assert not np.isnan(res.value_eur).any()
