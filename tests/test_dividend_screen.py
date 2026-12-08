"""The seven dividend filters of lecture 10."""

import numpy as np
import pandas as pd
import pytest

from backtester import dividend_screen as ds

AS_OF = pd.Timestamp("2026-12-07")


def payments(*pairs):
    """Dividend series from (ex-date, amount) pairs."""
    return pd.Series([amount for _, amount in pairs], index=pd.to_datetime([day for day, _ in pairs]), dtype=float)


def years(*values, last=2025):
    """Annual series ending in ``last``."""
    return pd.Series(values, index=range(last - len(values) + 1, last + 1), dtype=float)


def growing(*rates, base=1.0, last=2025):
    """Annual series built from yearly growth rates."""
    return years(*(base * np.cumprod([1.0, *(1 + r for r in rates)])), last=last)


def cashflow(fcf, paid):
    """Cash flow table by fiscal year end."""
    index = pd.to_datetime([f"{2025 - len(fcf) + 1 + i}-12-31" for i in range(len(fcf))])
    return pd.DataFrame({"fcf": fcf, "dividends_paid": paid}, index=index, dtype=float)


def test_annual_total_leaves_out_the_running_year_and_listed_specials():
    series = payments(("2024-03-01", 1), ("2024-11-15", 3), ("2025-03-01", 1), ("2026-03-01", 9))
    annual = ds.annual_dividends(series, AS_OF, exclude=["2024-11-15"])
    assert annual.to_dict() == {2024: 1.0, 2025: 1.0}


def test_year_without_payment_counts_as_zero():
    annual = ds.annual_dividends(payments(("2022-03-01", 1), ("2024-03-01", 1)), AS_OF)
    assert annual.to_dict() == {2022: 1.0, 2023: 0.0, 2024: 1.0, 2025: 0.0}


def test_change_of_payment_frequency_is_not_a_cut():
    series = payments(("2007-11-15", 1.5), *((f"2008-{m:02}-01", 0.4) for m in (3, 6, 9, 12)))
    assert ds.annual_dividends(series, pd.Timestamp("2009-01-31")).to_dict() == pytest.approx({2007: 1.5, 2008: 1.6})


@pytest.mark.parametrize(("end", "n", "expected"), [(1.61, 5, 0.10), (1.21, 2, 0.10), (1.0, 1, 0.0)])
def test_dgr_is_the_compound_rate(end, n, expected):
    annual = years(1.0, *([1.0] * (n - 1)), end)
    assert ds.dgr(annual, n) == pytest.approx(expected, abs=5e-4)


@pytest.mark.parametrize("annual", [years(0.0, 1.0), years(1.0)])
def test_dgr_without_a_usable_base_is_nan(annual):
    assert np.isnan(ds.dgr(annual, 1))


@pytest.mark.parametrize(
    ("annual", "passed"),
    [
        (growing(0.1, 0.1, 0.1, 0.1, 0.1), True),
        (growing(0.1, 0.1, 0.0, 0.1, 0.1), False),  # unchanged year breaks the streak
        (growing(-0.5, 0.1, 0.1, 0.1, 0.1, 0.1), True),  # older than five years
        (growing(0.1, 0.1, 0.1, 0.1), False),  # too short
    ],
)
def test_rule1_every_one_of_the_last_five_years_rose(annual, passed):
    assert ds.rule1(annual).passed is passed


@pytest.mark.parametrize(
    ("annual", "passed", "older"),
    [
        (growing(*[0.05] * 22), True, []),
        (growing(*[0.05] * 5, 0.0, *[0.05] * 16), True, []),  # unchanged is not a cut
        (growing(*[0.05] * 5, -0.1, *[0.05] * 16), False, []),
        (growing(-0.1, *[0.05] * 21), True, [2004]),  # before the 20-year window
    ],
)
def test_rule2_no_cut_in_the_last_twenty_years(annual, passed, older):
    result = ds.rule2(annual)
    assert result.passed is passed
    assert result.values["older_cuts"] == older


@pytest.mark.parametrize(
    ("rates", "passed"),
    [([0.08, 0.11, 0.07, 0.10, 0.09], True), ([0.12, 0.09, 0.06, 0.03, 0.01], False), ([0.05] * 5, True)],
)
def test_rule3_growth_trend_is_not_falling(rates, passed):
    assert ds.rule3(growing(*rates)).passed is passed


@pytest.mark.parametrize(
    ("stock_yield", "passed"),
    [(0.0194, False), (0.0195, True), (0.065, True), (0.0651, False)],
)
def test_rule4_yield_band_against_the_index(stock_yield, passed):
    assert ds.rule4(stock_yield, 0.013).passed is passed


@pytest.mark.parametrize(
    ("stock_yield", "dgr3", "dgr5", "passed"),
    [(0.03, 0.07, 0.08, True), (0.02, 0.05, 0.09, False), (0.03, 0.09, 0.06, True), (0.03, np.nan, 0.09, False)],
)
def test_rule5_uses_the_smaller_growth_rate(stock_yield, dgr3, dgr5, passed):
    assert ds.rule5(stock_yield, dgr3, dgr5).passed is passed


@pytest.mark.parametrize(
    ("fcf", "paid", "passed", "level", "pooled"),
    [
        ([100, 100, 100, 100], [60, 55, 50, 45], True, 0.45, False),
        ([1000, 1040, 1080, 1120], [450, 500, 560, 690], False, 690 / 1120, False),  # rising trend
        ([100, 100, 100, 100], [80, 79, 78, 76], False, 0.76, False),  # above the limit
        ([100, 40, 100, 100], [50, 50, 50, 50], True, 200 / 340, True),  # volatile: multi-year average
    ],
)
def test_rule6_payout_level_and_trend(fcf, paid, passed, level, pooled):
    result = ds.rule6(cashflow(fcf, paid))
    assert result.passed is passed
    assert result.values["level"] == pytest.approx(level)
    assert result.values["pooled"] is pooled


def test_rule6_fails_when_free_cash_flow_is_negative():
    assert ds.rule6(cashflow([100, -10, 100, 100], [10, 10, 10, 10])).passed is False


@pytest.mark.parametrize(("last", "passed"), [(0.037, True), (0.021, False)])
def test_rule7_today_against_the_five_year_average(last, passed):
    history = pd.Series([0.028] * 100 + [last])
    result = ds.rule7(history)
    assert result.passed is passed
    assert result.values["max"] == pytest.approx(max(0.028, last))


@pytest.mark.parametrize(
    ("failed", "rating", "trap"),
    [
        ((), "buy", False),
        ((4,), "watch", False),
        ((7,), "watch", False),
        ((6,), "reject", True),
        ((3, 7), "reject", False),
    ],
)
def test_rating_follows_quality_then_valuation(failed, rating, trap):
    results = [ds.Rule(number, number not in failed, {}) for number in range(1, 8)]
    assert ds.rate(results) == (rating, trap)


@pytest.mark.parametrize(
    ("last_day", "expected"),
    [("2026-09-01", 0.04), ("2025-01-01", 0.0)],  # a stopped dividend yields nothing
)
def test_forward_yield_annualises_the_last_quarterly_payment(last_day, expected):
    assert ds.forward_yield(payments((last_day, 1.0)), 100.0, AS_OF) == pytest.approx(expected)


def test_yield_history_sums_the_last_four_payments():
    series = payments(*((f"2025-{m:02}-01", 1.0) for m in (1, 4, 7, 10)), ("2026-01-01", 2.0))
    prices = pd.Series(100.0, index=pd.to_datetime(["2025-09-30", "2025-10-01", "2026-01-02"]))
    history = ds.yield_history(series, prices)
    assert history.tolist() == pytest.approx([0.04, 0.05])  # the first day has only three payments
