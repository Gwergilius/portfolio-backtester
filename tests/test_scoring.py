"""Tests for metrics, hard filters and scores (offline)."""
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from backtester.fundamentals import Fundamentals
from backtester.scoring import Metrics, compute_metrics, rejection_reasons, score
from backtester.settings import load_settings

S = load_settings(Path("config/default.yaml"), {"BACKTESTER_DATA_DIR": "."})


def fundamentals(**kw):
    base = dict(net_income_ttm=100.0, revenue_ttm=1000.0, fcf_ttm=80.0, equity=500.0, debt=100.0,
                debt_assumed_zero=False, shares=10.0, shares_date=date(2020, 8, 1),
                earnings_growth=0.1, fcf_by_year={}, dividends_paid_by_year={})
    return Fundamentals(**(base | kw))


def metrics(f, close=200.0, splits=pd.Series(dtype=float), sector="Industrials", bars=600, dividend=0.0, ticker="X"):
    return compute_metrics(ticker, sector, f, close, splits, dividend, bars, date(2020, 10, 1))


def test_split_after_filing_does_not_change_pe():
    split = pd.Series([4.0], index=pd.DatetimeIndex(["2020-08-31"]))
    assert metrics(fundamentals(), 200.0).pe == pytest.approx(20.0)
    assert metrics(fundamentals(), 50.0, split).pe == pytest.approx(20.0)


@pytest.mark.parametrize("equity", [0.0, -50.0])
def test_non_positive_equity_is_rejected(equity):
    m = metrics(fundamentals(equity=equity))
    assert m.roe is None and m.debt_to_equity is None
    assert "low_roe" in rejection_reasons(m, S)


@pytest.mark.parametrize("sector, rejected", [("Industrials", True), ("Financials", False)])
def test_debt_filter_skips_financials(sector, rejected):
    m = metrics(fundamentals(debt=900.0), sector=sector)
    assert ("high_debt" in rejection_reasons(m, S)) is rejected


def test_roe_of_exactly_15_percent_is_rejected():
    f = fundamentals(net_income_ttm=150.0, equity=1000.0)
    assert "low_roe" in rejection_reasons(metrics(f), S)


def test_healthy_company_has_no_rejection():
    assert rejection_reasons(metrics(fundamentals()), S) == []


@pytest.mark.parametrize("kw, bars, reason", [
    ({}, 251, "short_history"),
    ({"net_income_ttm": -1.0}, 600, "no_earnings"),
    ({"fcf_ttm": 0.0}, 600, "no_fcf"),
    ({"debt": 500.0}, 600, "high_debt"),
    ({"net_income_ttm": None}, 600, "missing_data"),
    ({"fcf_ttm": None}, 600, "missing_data"),
    ({"equity": None}, 600, "missing_data"),
    ({"shares": None}, 600, "missing_data"),
])
def test_rejection_reasons(kw, bars, reason):
    assert reason in rejection_reasons(metrics(fundamentals(**kw), bars=bars), S)


def test_peg_only_for_positive_growth():
    assert metrics(fundamentals(earnings_growth=0.1)).peg == pytest.approx(20.0 / 10)
    assert metrics(fundamentals(earnings_growth=-0.1)).peg is None
    assert metrics(fundamentals(earnings_growth=None)).peg is None


def row(ticker, roe, margin, de, pe, peg, fcf_yield, dividend, sector="Industrials"):
    return Metrics(ticker, sector, roe, margin, de, pe, peg, fcf_yield, dividend, 600)


def test_score_ranks_and_orders_deterministically():
    best = row("BBB", 0.30, 0.20, 0.1, 10.0, 1.0, 0.08, 100.0)
    worst = row("AAA", 0.16, 0.05, 0.9, 30.0, 3.0, 0.02, 0.0)
    middle = row("CCC", 0.23, 0.12, 0.5, 20.0, 2.0, 0.05, 50.0)
    table = score([worst, middle, best], S)
    assert list(table.index) == ["BBB", "CCC", "AAA"]
    assert list(table.columns) == ["quality", "valuation", "dividend", "total"]
    assert table.loc["BBB", "quality"] == pytest.approx(100.0)
    assert table.loc["AAA", "valuation"] == pytest.approx(0.0)
    assert table.loc["BBB", "total"] == pytest.approx(0.35 * 100 + 0.30 * 100 + 0.35 * 100)


def test_ties_break_by_ticker():
    a = row("ZZZ", 0.2, 0.1, 0.5, 15.0, 1.5, 0.05, 40.0)
    b = row("AAA", 0.2, 0.1, 0.5, 15.0, 1.5, 0.05, 40.0)
    assert list(score([a, b], S).index) == ["AAA", "ZZZ"]


def test_missing_value_ranks_zero_and_financials_skip_debt():
    with_peg = row("AAA", 0.2, 0.1, 0.5, 15.0, 1.5, 0.05, 0.0)
    no_peg = row("BBB", 0.2, 0.1, 0.5, 15.0, None, 0.05, 0.0)
    table = score([with_peg, no_peg], S)
    assert table.loc["BBB", "valuation"] < table.loc["AAA", "valuation"]
    bank = row("BNK", 0.2, 0.1, None, 15.0, 1.5, 0.05, 0.0, sector="Financials")
    other = row("OTH", 0.2, 0.1, 0.5, 15.0, 1.5, 0.05, 0.0)
    table = score([bank, other], S)
    assert table.loc["BNK", "quality"] == pytest.approx(50.0)  # tied ROE/margin: mean of 50 and 50


def test_missing_net_income_is_missing_data_not_low_roe():
    reasons = rejection_reasons(metrics(fundamentals(net_income_ttm=None)), S)
    assert "missing_data" in reasons and "low_roe" not in reasons and "no_earnings" not in reasons


@pytest.mark.parametrize("sector", ["Financials", "Real Estate"])
@pytest.mark.parametrize("fcf", [None, -50.0])
def test_fcf_is_not_required_for_financials_and_real_estate(sector, fcf):
    m = metrics(fundamentals(fcf_ttm=fcf), sector=sector)
    reasons = rejection_reasons(m, S)
    assert "no_fcf" not in reasons and "missing_data" not in reasons


@pytest.mark.parametrize("sector", ["Financials", "Real Estate"])
def test_net_income_is_still_required_for_the_exempt_sectors(sector):
    assert "no_earnings" in rejection_reasons(metrics(fundamentals(net_income_ttm=-1.0), sector=sector), S)
    assert "missing_data" in rejection_reasons(metrics(fundamentals(net_income_ttm=None), sector=sector), S)


def test_real_estate_still_faces_the_debt_filter_but_financials_do_not():
    assert "high_debt" in rejection_reasons(metrics(fundamentals(debt=900.0), sector="Real Estate"), S)


def test_exempt_sectors_are_scored_without_fcf_components():
    bank = row("BNK", 0.30, None, None, 10.0, 1.0, None, 0.0, sector="Financials")
    reit = row("RET", 0.20, None, 0.2, 20.0, 2.0, None, 0.0, sector="Real Estate")
    other = row("OTH", 0.25, 0.10, 0.5, 15.0, 1.5, 0.05, 0.0)
    table = score([bank, reit, other], S)
    assert table.loc["BNK", "quality"] == pytest.approx(100.0)       # ROE only, best of three
    assert table.loc["BNK", "valuation"] == pytest.approx(100.0)     # P/E and PEG only, best of three
    assert table.loc["RET", "valuation"] == pytest.approx(0.0)       # worst P/E and PEG
    assert table.loc["OTH", "valuation"] == pytest.approx((50.0 + 50.0 + 100.0) / 3)  # FCF yield ranked among non-exempt only
