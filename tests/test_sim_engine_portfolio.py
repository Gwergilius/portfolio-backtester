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


def test_a_skipped_sale_is_retried_on_the_next_day_with_a_bar():
    days = ["2024-01-02", "2024-01-03", "2025-01-02", "2025-01-03", "2025-01-06"]
    data = {
        "A": bars([10, 10, 10, 10], [10, 10, 10, 10], ["2024-01-02", "2024-01-03", "2025-01-02", "2025-01-06"]),
        "B": bars([10] * 5, [10] * 5, days),
        "C": bars([10] * 5, [10] * 5, days),
    }
    lists = universe(("2024-01", {"A": "S", "B": "S"}), ("2025-01", {"B": "S", "C": "S"}))
    res = run_backtest(data, fx(), lists, config())
    drop = res.orders.query("reason == 'drop'")
    assert list(drop["ticker"]) == ["A"] and list(drop["date"]) == [pd.Timestamp("2025-01-06")]  # no bar on 01-03
    assert any("A" in w and "2025-01-03" in w for w in res.warnings)


def test_the_deposit_of_the_day_pays_the_monthly_fee_before_any_position_is_sold():
    days = ["2024-01-02", "2024-01-03", "2024-02-01"]
    data = {"A": bars([10] * 3, [10] * 3, days)}
    res = run_backtest(data, fx(), universe(("2024-01", {"A": "S"})),
                       config(costs=COMMISSION_ONLY, monthly_huf=400_000))
    assert res.orders.query("reason == 'fee'").empty
    assert res.costs_eur["tbsz_fee"] == pytest.approx((2000 - 140 + 2000) / 400)  # January's top-up, February's on the last day


def test_commissions_of_a_fee_sale_count_toward_the_month_they_are_paid_in():
    days = ["2024-01-02", "2024-01-03", "2024-02-01", "2024-02-02", "2024-03-01", "2024-03-04"]
    data = {"A": bars([10] * 6, [10] * 6, days)}
    res = run_backtest(data, fx(), universe(("2024-01", {"A": "S"})), config(costs=COMMISSION_ONLY))
    # three fee top-ups, each 2000 HUF minus the USD 0.35 (HUF 140) commission of the month's one order
    assert res.costs_eur["tbsz_fee"] == pytest.approx(3 * (2000 - 140) / 400)


def test_a_sale_of_a_position_already_closed_is_ignored():
    from backtester.sim.engine import _Engine, _Order

    data = {"A": bars([10] * 3, [10] * 3, ["2024-01-02", "2024-01-03", "2024-01-04"])}
    engine = _Engine(data, fx(), universe(("2024-01", {"A": "S"})), config(), lambda d, t, m: {"A": 1.0})
    engine._execute(_Order("A", "sell", "drop"), 1)
    assert engine.orders == [] and engine.trades == [] and engine.state.positions == {}


MONTHLY_DAYS = ["2024-01-02", "2024-01-03", "2024-07-01", "2024-07-02", "2025-01-02", "2025-01-03"]


def dropout_run(months):
    """B leaves the universe in July 2024; A, B and C all have bars."""
    data = {t: bars([10] * 6, [10] * 6, MONTHLY_DAYS) for t in "ABC"}
    lists = universe(("2024-01", {"A": "S", "B": "S"}), ("2024-07", {"A": "S", "C": "S"}))
    return run_backtest(data, fx(), lists, config(recalibration_months=months))


def test_recalibration_every_six_months_realigns_in_july():
    res = dropout_run(6)
    assert list(res.orders.query("reason == 'drop'")["date"]) == [pd.Timestamp("2024-07-02")]
    assert dropout_run(12).orders.query("reason == 'drop'").iloc[0]["date"] == pd.Timestamp("2025-01-03")


def test_recalibration_every_two_years_skips_the_next_january():
    days = ["2024-01-02", "2024-01-03", "2025-01-02", "2025-01-03", "2026-01-02", "2026-01-05"]
    data = {t: bars([10] * 6, [10] * 6, days) for t in "ABC"}
    lists = universe(("2024-01", {"A": "S", "B": "S"}), ("2025-01", {"A": "S", "C": "S"}))
    res = run_backtest(data, fx(), lists, config(recalibration_months=24, start=pd.Timestamp("2024-01-01").date()))
    assert list(res.orders.query("reason == 'drop'")["date"]) == [pd.Timestamp("2026-01-05")]


def test_default_recalibration_is_every_january():
    data = {t: bars([10] * 4, [10] * 4, ["2024-01-02", "2024-01-03", "2025-01-02", "2025-01-03"]) for t in "ABC"}
    lists = universe(("2024-01", {"A": "S", "B": "S"}), ("2025-01", {"A": "S", "C": "S"}))
    res = run_backtest(data, fx(), lists, config())
    assert list(res.orders.query("reason == 'drop'")["date"]) == [pd.Timestamp("2025-01-03")]


def test_a_whole_share_run_buys_whole_shares_and_leaves_the_remainder_as_cash():
    days = ["2024-01-02", "2024-01-03"]
    res = run_backtest({"A": bars([10, 10], [10, 10], days)}, fx(), universe(("2024-01", {"A": "S"})),
                       config(initial_huf=4200.0, fractional=False))
    assert list(res.orders["shares"]) == [1.0]  # USD 10.5 buys one share at 10
    assert res.cash_eur.iloc[-1] == pytest.approx(0.5)


def test_a_whole_share_run_skips_an_unaffordable_stock():
    days = ["2024-01-02", "2024-01-03"]
    res = run_backtest({"A": bars([500, 500], [500, 500], days), "B": bars([1, 1], [1, 1], days)}, fx(),
                       universe(("2024-01", {"A": "S", "B": "S"})), config(initial_huf=4000.0, fractional=False))
    assert list(res.orders["ticker"]) == ["B"] and list(res.orders["shares"]) == [5.0]


def _is_whole(values):
    return all(float(v).is_integer() for v in values)


def test_a_whole_share_run_also_sells_whole_shares():
    res = two_stock_run(17, 8, initial_huf=400_000.0, fractional=False)  # A above its band: a rebalance sale of 13.2 shares
    sells = res.orders.query("side == 'sell'")
    assert not sells.empty and _is_whole(res.orders["shares"])
    assert _is_whole(res.orders.assign(signed=lambda d: d["shares"].where(d["side"] == "buy", -d["shares"])).groupby("ticker")["signed"].sum())


def test_a_whole_share_fee_sale_sells_whole_shares():
    days = ["2024-01-02", "2024-01-03", "2024-02-01", "2024-02-02", "2024-03-01", "2024-03-04"]
    data = {"A": bars([7] * 6, [7] * 6, days)}
    res = run_backtest(data, fx(), universe(("2024-01", {"A": "S"})),
                       config(costs=COMMISSION_ONLY, fractional=False))
    assert not res.orders.query("reason == 'fee'").empty and _is_whole(res.orders["shares"])


def test_whole_shares_are_counted_in_point_in_time_units_across_a_split():
    days = ["2024-01-02", "2024-01-03", "2024-01-04"]
    frame = bars([25, 25, 25], [25, 25, 25], days)  # a 4:1 split on 2024-01-04: the real price was 100 before it
    frame["lot"] = [4.0, 4.0, 1.0]
    # USD 260 buys two real shares at 100 = eight adjusted shares; flooring adjusted shares would buy 10
    res = run_backtest({"A": frame}, fx(), universe(("2024-01", {"A": "S"})),
                       config(initial_huf=104_000.0, fractional=False))
    assert list(res.orders["shares"]) == [8.0]


def test_whole_share_recalibration_plans_buys_around_the_rounded_sales():
    from backtester.sim.engine import _Engine

    days = ["2024-01-02", "2024-01-03"]
    data = {"A": bars([17] * 2, [17] * 2, days), "B": bars([10] * 2, [10] * 2, days), "C": bars([10] * 2, [10] * 2, days)}
    lists = universe(("2024-01", {"A": "S", "B": "T", "C": "S"}))
    engine = _Engine(data, fx(), lists, config(fractional=False, max_sector_weight=0.5), lambda d, t, m: {})
    engine.state.sector_of = {"A": "S", "B": "T", "C": "S"}
    engine.state.targets = {"A": 0.2, "B": 0.4, "C": 0.4}
    engine.ledger.shares.update({"A": 50.0, "B": 30.0})
    total, values = engine._valuation(0)
    orders = engine._recalibrate(0, total, values)
    sale = next(o for o in orders if o.ticker == "A")
    buy = next(o for o in orders if o.ticker == "C")
    assert sale.shares == 36.0  # 36.47 planned, whole shares
    assert buy.budget_usd <= 0.5 * total - (850 - 36 * 17) + 1e-9  # the sector room after the rounded sale


def test_the_engine_charges_commission_on_real_shares_across_a_split():
    days = ["2024-01-02", "2024-01-03"]
    plain = bars([25, 25], [25, 25], days)
    lot = plain.copy()
    lot["lot"] = 4.0  # the stock splits 4:1 later: a real share cost 100 on these days
    costs = CostModel(0.0035, 0.0, 0.0, 0.0, 0.0, 0.0)
    runs = [run_backtest({"A": frame}, fx(), universe(("2024-01", {"A": "S"})), config(costs=costs, initial_huf=400_000_000.0))
            for frame in (plain, lot)]
    assert runs[1].costs_eur["commission"] == pytest.approx(runs[0].costs_eur["commission"] / 4, rel=1e-3)
