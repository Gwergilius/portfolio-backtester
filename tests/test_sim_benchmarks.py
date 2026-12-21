"""Benchmarks B1 (DKJ), B2 (T-bill) and B3 (SPY run)."""
import pandas as pd
import pytest
from sim_helpers import bars, config, fx, universe

from backtester.sim.benchmarks import deposit_schedule, dkj_result, etf_result, tbill_result

TENORS = [0.25, 0.5, 1.0, 2.0]


def curves(points):
    """``{month_end_text: one_year_yield}`` -> yields frame as ``government.load_yields`` returns it."""
    index = pd.to_datetime(list(points))
    return pd.DataFrame({t: list(points.values()) for t in TENORS}, index=index)


def month_ends(start, end, rate):
    return {d.strftime("%Y-%m-%d"): rate for d in pd.date_range(start, end, freq="ME")}


def test_deposit_schedule_initial_then_monthly():
    days = pd.DatetimeIndex(["2024-01-02", "2024-01-03", "2024-02-01", "2024-02-02", "2024-03-01"])
    assert list(deposit_schedule(days, 1_000_000, 100_000)) == [1_000_000, 0, 100_000, 0, 100_000]
    assert list(deposit_schedule(days, 1_000_000, 0)) == [1_000_000, 0, 0, 0, 0]


def test_dkj_one_deposit_over_a_year_with_flat_curve():
    days = pd.date_range("2024-01-02", "2025-01-02", freq="D")
    res = dkj_result(deposit_schedule(days, 400_000, 0), curves(month_ends("2023-12-01", "2025-01-31", 0.06)), fx())
    assert res.value_eur.iloc[0] == pytest.approx(1000.0)  # day 0: nothing accrued yet
    assert res.value_eur.iloc[-1] == pytest.approx(1000.0 * 1.06, rel=1e-9)  # 12 months, simple 6%
    assert res.flows_eur.sum() == pytest.approx(1000.0)
    assert (res.value_eur.diff().dropna() > 0).all()


def test_dkj_rolls_at_maturity_at_the_then_yield():
    days = pd.date_range("2024-01-02", "2026-01-02", freq="D")
    points = {**month_ends("2023-12-01", "2024-11-30", 0.06), **month_ends("2024-12-01", "2026-01-31", 0.03)}
    res = dkj_result(deposit_schedule(days, 400_000, 0), curves(points), fx())
    assert res.value_eur.iloc[-1] == pytest.approx(1000.0 * 1.06 * 1.03, rel=1e-9)


def test_dkj_uses_the_curve_before_the_purchase_day():
    days = pd.date_range("2024-02-01", "2025-02-01", freq="D")
    points = {"2024-01-31": 0.05, "2024-02-29": 0.09, "2025-01-31": 0.09}
    res = dkj_result(deposit_schedule(days, 400_000, 0), curves(points), fx())
    assert res.value_eur.iloc[-1] == pytest.approx(1000.0 * 1.05, rel=1e-9)  # the 9% curve came later


def test_dkj_each_monthly_deposit_is_its_own_bill():
    days = pd.date_range("2024-01-02", "2024-03-01", freq="D")
    res = dkj_result(deposit_schedule(days, 400_000, 400_000), curves(month_ends("2023-12-01", "2024-03-31", 0.06)), fx())
    assert res.flows_eur.sum() == pytest.approx(2000.0 + 1000.0)  # Jan 2, Feb 1 and Mar 1
    assert res.value_eur.iloc[-1] > 3000.0


def test_tbill_converts_with_fee_and_accrues_daily():
    days = pd.date_range("2024-01-02", periods=91, freq="D")
    tbill = pd.Series(0.05, index=pd.date_range("2023-12-01", "2024-06-30", freq="D"))
    res = tbill_result(deposit_schedule(days, 400_000, 0), tbill, fx(eurusd=1.10), fx_fee=0.0003)
    start = 1000.0 * (1 - 0.0003)
    assert res.value_eur.iloc[0] == pytest.approx(start)
    assert res.value_eur.iloc[-1] == pytest.approx(start * (1 + 0.05 / 360) ** 90, rel=1e-9)


def test_tbill_uses_the_rate_published_before_the_day():
    days = pd.date_range("2024-01-02", periods=3, freq="D")
    tbill = pd.Series([0.05, 0.50, 0.50], index=pd.to_datetime(["2024-01-01", "2024-01-03", "2024-01-04"]))
    res = tbill_result(deposit_schedule(days, 400_000, 0), tbill, fx(), fx_fee=0.0)
    assert res.value_eur.iloc[1] == pytest.approx(1000.0 * (1 + 0.05 / 360))  # day 2 accrues at the 01-01 rate


def test_etf_result_is_one_name_without_stop():
    days = ["2024-01-02", "2024-01-03", "2024-02-01", "2024-02-02"]
    spy = {"SPY": bars([100, 100, 50, 50], [100, 100, 50, 50], days)}
    res = etf_result(spy, fx(), config(stop=0.10, band=0.25, max_weight=0.15, monthly_huf=400_000), "SPY")
    assert set(res.orders["ticker"]) == {"SPY"} and res.orders.query("reason == 'stop'").empty
    assert res.orders.query("reason == 'rebalance'").empty
    assert res.orders["shares"].iloc[0] == pytest.approx(10.0)  # the whole USD 1000 despite max_weight 0.15


def test_the_etf_benchmark_always_buys_fractional_shares():
    from dataclasses import replace

    from sim_helpers import bars, config, fx
    from backtester.sim.benchmarks import etf_result

    days = ["2024-01-02", "2024-01-03"]
    res = etf_result({"SPY": bars([7, 7], [7, 7], days)}, fx(), replace(config(), fractional=False), "SPY")
    assert not float(res.orders["shares"].iloc[0]).is_integer()
