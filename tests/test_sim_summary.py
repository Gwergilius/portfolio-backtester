"""Metrics of one simulation run."""
import math

import pandas as pd
import pytest

from backtester.sim.engine import ORDER_COLUMNS, TRADE_COLUMNS, RunResult
from backtester.sim.summary import compare, equity_curve, summarise


def result(values, flows, dates=None, costs=None, trades=None):
    dates = dates or [f"2024-01-{d:02d}" for d in range(2, 2 + len(values))]
    index = pd.to_datetime(dates)
    return RunResult(
        value_eur=pd.Series(values, index=index, dtype=float),
        flows_eur=pd.Series(flows, index=index, dtype=float),
        cash_eur=pd.Series([0.0] * len(values), index=index),
        costs_eur=costs or {"commission": 0.0, "fx": 0.0, "tbsz_fee": 0.0, "slippage": 0.0},
        dividend_tax_eur=0.0,
        trades=trades if trades is not None else pd.DataFrame(columns=TRADE_COLUMNS),
        orders=pd.DataFrame(columns=ORDER_COLUMNS),
        warnings=[],
    )


def test_single_deposit_xirr_equals_total_return_annualised():
    res = result([1000, 1000, 1100], [1000, 0, 0], ["2024-01-02", "2024-07-02", "2025-01-02"])
    s = summarise(res, eurhuf_last=400.0, rf_annual=0.0)
    assert s["xirr"] == pytest.approx(0.10, abs=0.002) and s["total_return"] == pytest.approx(0.10)


def test_monthly_deposits_do_not_count_as_return():
    res = result([1000, 1500, 1500], [1000, 500, 0])  # 500 added, nothing earned
    s = summarise(res, 400.0, 0.0)
    assert s["total_return"] == pytest.approx(0.0) and s["total_deposits_eur"] == 1500


def test_totals_and_huf_value():
    costs = {"commission": 3.0, "fx": 1.0, "tbsz_fee": 5.0, "slippage": 2.0}
    s = summarise(result([1000, 1010], [1000, 0], costs=costs), eurhuf_last=400.0, rf_annual=0.0)
    assert s["final_value_eur"] == 1010 and s["final_value_huf"] == 1010 * 400.0
    assert s["total_fees_eur"] == 9.0 and s["slippage_eur"] == 2.0


def test_average_cash_share_and_trade_statistics():
    trades = pd.DataFrame(
        [["A", None, None, 100.0, 120.0, False], ["B", None, None, 100.0, 90.0, False]], columns=TRADE_COLUMNS
    )
    res = result([1000, 1000], [1000, 0], trades=trades)
    res.cash_eur.iloc[:] = [1000.0, 500.0]
    s = summarise(res, 400.0, 0.0)
    assert s["avg_cash_share"] == pytest.approx(0.75)
    assert s["trades"] == 2 and s["win_rate"] == 0.5 and s["profit_factor"] == pytest.approx(2.0)


def test_no_trades_gives_nan_not_an_error():
    s = summarise(result([1000, 1000], [1000, 0]), 400.0, 0.0)
    assert s["trades"] == 0 and math.isnan(s["win_rate"])


def test_geometric_losses_only_with_a_benchmark():
    res = result([1000, 1100, 1200], [1000, 0, 0])
    assert "geo_raw" not in summarise(res, 400.0, 0.0)
    bench = equity_curve(result([1000, 1000, 1000], [1000, 0, 0]))
    s = summarise(res, 400.0, 0.0, bench_equity=bench)
    assert s["geo_raw"] > 0 and {"geo_binary", "geo_duration"} <= set(s)


def test_equity_curve_starts_at_one_and_follows_twr():
    curve = equity_curve(result([1000, 1100], [1000, 0]))
    assert list(curve) == pytest.approx([1.0, 1.1])


def test_compare_has_a_column_per_run_in_fixed_row_order():
    s1 = summarise(result([1000, 1100], [1000, 0]), 400.0, 0.0)
    s0 = summarise(result([1000, 1050], [1000, 0]), 400.0, 0.0)
    table = compare({"P1": s1, "P0": s0})
    assert list(table.columns) == ["P1", "P0"] and table.index[0] == "final_value_eur"
    assert table.loc["final_value_eur", "P0"] == 1050
