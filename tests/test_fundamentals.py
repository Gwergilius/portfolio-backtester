"""Tests for point-in-time fundamentals built from XBRL company facts."""
from datetime import date

import pytest

from backtester.fundamentals import snapshot


def fact(start, end, val, filed):
    return {"start": start, "end": end, "val": val, "filed": filed}


def inst(end, val, filed):
    return {"end": end, "val": val, "filed": filed}


def facts_with(concept, entries, taxonomy="us-gaap", unit="USD"):
    return {"facts": {taxonomy: {concept: {"units": {unit: entries}}}}}


def merge(*docs):
    out = {"facts": {}}
    for doc in docs:
        for taxonomy, concepts in doc["facts"].items():
            out["facts"].setdefault(taxonomy, {}).update(concepts)
    return out


NI = facts_with("NetIncomeLoss", [
    fact("2019-01-01", "2019-12-31", 100, "2020-02-15"),
    fact("2019-01-01", "2019-06-30", 40, "2019-08-01"),
    fact("2020-01-01", "2020-06-30", 55, "2020-08-01"),
    fact("2019-01-01", "2019-12-31", 90, "2021-02-15"),   # restatement
])


@pytest.mark.parametrize("as_of, ttm", [
    (date(2020, 2, 15), None),    # filed that day: not yet usable
    (date(2020, 3, 1), 100),
    (date(2020, 9, 1), 115),      # 100 + 55 - 40
])
def test_ttm_uses_only_earlier_filings(as_of, ttm):
    assert snapshot(NI, as_of).net_income_ttm == ttm


def test_stale_filing_gives_none():
    assert snapshot(NI, date(2023, 6, 1)).net_income_ttm is None


def test_non_calendar_fiscal_year():
    f = facts_with("NetIncomeLoss", [fact("2019-07-01", "2020-06-30", 80, "2020-08-01")])
    assert snapshot(f, date(2020, 9, 1)).net_income_ttm == 80


def test_empty_facts():
    s = snapshot({"facts": {}}, date(2020, 1, 1))
    assert (s.net_income_ttm, s.fcf_ttm, s.equity, s.shares) == (None, None, None, None)
    assert s.debt == 0.0 and s.debt_assumed_zero


def test_later_concept_fills_a_period_the_earlier_one_lacks():
    f = merge(
        facts_with("NetIncomeLoss", [fact("2020-01-01", "2020-12-31", 10, "2021-02-01")]),
        facts_with("ProfitLoss", [fact("2020-01-01", "2020-12-31", 99, "2021-02-01"),
                                  fact("2019-01-01", "2019-12-31", 7, "2020-02-01")]),
    )
    assert snapshot(f, date(2021, 3, 1)).net_income_ttm == 10


def test_fcf_is_operating_cash_flow_minus_capex_and_needs_capex():
    ocf = facts_with("NetCashProvidedByUsedInOperatingActivities", [fact("2020-01-01", "2020-12-31", 500, "2021-02-01")])
    capex = facts_with("PaymentsToAcquirePropertyPlantAndEquipment", [fact("2020-01-01", "2020-12-31", 120, "2021-02-01")])
    assert snapshot(merge(ocf, capex), date(2021, 3, 1)).fcf_ttm == 380
    assert snapshot(ocf, date(2021, 3, 1)).fcf_ttm is None


def test_fcf_and_dividends_by_year():
    f = merge(
        facts_with("NetCashProvidedByUsedInOperatingActivities", [
            fact("2019-01-01", "2019-12-31", 400, "2020-02-01"), fact("2020-01-01", "2020-12-31", 500, "2021-02-01")]),
        facts_with("PaymentsToAcquirePropertyPlantAndEquipment", [
            fact("2019-01-01", "2019-12-31", 100, "2020-02-01"), fact("2020-01-01", "2020-12-31", 120, "2021-02-01")]),
        facts_with("PaymentsOfDividendsCommonStock", [
            fact("2019-01-01", "2019-12-31", 50, "2020-02-01"), fact("2020-01-01", "2020-06-30", 25, "2020-08-01")]),
    )
    s = snapshot(f, date(2021, 3, 1))
    assert s.fcf_by_year == {2019: 300, 2020: 380}
    assert s.dividends_paid_by_year == {2019: 50}


def test_equity_and_debt_components():
    f = merge(
        facts_with("StockholdersEquity", [inst("2020-12-31", 1000, "2021-02-01"), inst("2019-12-31", 900, "2020-02-01")]),
        facts_with("LongTermDebtNoncurrent", [inst("2020-12-31", 300, "2021-02-01")]),
        facts_with("LongTermDebtCurrent", [inst("2020-12-31", 50, "2021-02-01")]),
        facts_with("ShortTermBorrowings", [inst("2020-12-31", 20, "2021-02-01")]),
    )
    s = snapshot(f, date(2021, 3, 1))
    assert s.equity == 1000
    assert s.debt == 370 and not s.debt_assumed_zero


def test_debt_falls_back_to_long_term_debt():
    f = merge(
        facts_with("LongTermDebt", [inst("2020-12-31", 400, "2021-02-01")]),
        facts_with("ShortTermBorrowings", [inst("2020-12-31", 10, "2021-02-01")]),
    )
    assert snapshot(f, date(2021, 3, 1)).debt == 410


def test_shares_prefer_cover_page_then_weighted_average():
    cover = facts_with("EntityCommonStockSharesOutstanding", [inst("2021-01-31", 1000, "2021-02-01")], "dei", "shares")
    s = snapshot(cover, date(2021, 3, 1))
    assert (s.shares, s.shares_date) == (1000, date(2021, 1, 31))
    weighted = facts_with("WeightedAverageNumberOfDilutedSharesOutstanding",
                          [fact("2020-01-01", "2020-12-31", 900, "2021-02-01")], unit="shares")
    s = snapshot(weighted, date(2021, 3, 1))
    assert (s.shares, s.shares_date) == (900, date(2020, 12, 31))


def test_earnings_growth_is_three_year_cagr():
    entries = [fact(f"{y}-01-01", f"{y}-12-31", v, f"{y + 1}-02-01")
               for y, v in [(2017, 100), (2018, 110), (2019, 121), (2020, 800)]]
    g = snapshot(facts_with("NetIncomeLoss", entries), date(2021, 3, 1)).earnings_growth
    assert g == pytest.approx((800 / 100) ** (1 / 3) - 1)


def test_earnings_growth_none_when_an_end_is_not_positive():
    entries = [fact("2017-01-01", "2017-12-31", -5, "2018-02-01"), fact("2020-01-01", "2020-12-31", 80, "2021-02-01")]
    assert snapshot(facts_with("NetIncomeLoss", entries), date(2021, 3, 1)).earnings_growth is None


def test_trim_facts_keeps_only_used_concepts_and_fields():
    from backtester.fundamentals import trim_facts

    raw = {"cik": 1, "facts": {
        "us-gaap": {
            "NetIncomeLoss": {"label": "x", "units": {"USD": [{"start": "2019-01-01", "end": "2019-12-31", "val": 1,
                                                                  "filed": "2020-02-01", "form": "10-K", "accn": "a"}]}},
            "Goodwill": {"units": {"USD": [{"end": "2019-12-31", "val": 5, "filed": "2020-02-01"}]}},
        },
        "dei": {"EntityCommonStockSharesOutstanding": {"units": {"shares": [{"end": "2020-01-31", "val": 9, "filed": "2020-02-01"}]}}},
    }}
    trimmed = trim_facts(raw)
    assert set(trimmed["facts"]["us-gaap"]) == {"NetIncomeLoss"}
    assert trimmed["facts"]["us-gaap"]["NetIncomeLoss"]["units"]["USD"] == [
        {"start": "2019-01-01", "end": "2019-12-31", "val": 1, "filed": "2020-02-01"}]
    assert snapshot(trimmed, date(2020, 3, 1)).net_income_ttm == 1
    assert snapshot(trimmed, date(2020, 3, 1)).shares == 9


def test_net_income_falls_back_to_income_available_to_common():
    f = facts_with("NetIncomeLossAvailableToCommonStockholdersBasic", [fact("2020-01-01", "2020-12-31", 70, "2021-02-01")])
    assert snapshot(f, date(2021, 3, 1)).net_income_ttm == 70


def test_capex_falls_back_to_capital_improvements():
    f = merge(
        facts_with("NetCashProvidedByUsedInOperatingActivities", [fact("2020-01-01", "2020-12-31", 500, "2021-02-01")]),
        facts_with("PaymentsForCapitalImprovements", [fact("2020-01-01", "2020-12-31", 90, "2021-02-01")]),
    )
    assert snapshot(f, date(2021, 3, 1)).fcf_ttm == 410


def test_debt_prefers_the_fresher_tag_over_a_stale_noncurrent_one():
    f = merge(
        facts_with("LongTermDebtNoncurrent", [inst("2015-05-29", 1904, "2015-06-24")]),
        facts_with("LongTermDebt", [inst("2020-12-31", 1874, "2021-02-01")]),
    )
    s = snapshot(f, date(2021, 3, 1))
    assert s.debt == 1874 and not s.debt_assumed_zero


def test_debt_with_capital_lease_obligations():
    f = merge(
        facts_with("LongTermDebtAndCapitalLeaseObligations", [inst("2020-12-31", 800, "2021-02-01")]),
        facts_with("LongTermDebtAndCapitalLeaseObligationsCurrent", [inst("2020-12-31", 60, "2021-02-01")]),
        facts_with("ShortTermBorrowings", [inst("2020-12-31", 40, "2021-02-01")]),
    )
    assert snapshot(f, date(2021, 3, 1)).debt == 900


def test_shares_fall_back_to_balance_sheet_count_when_cover_page_is_stale():
    cover = facts_with("EntityCommonStockSharesOutstanding", [inst("2009-11-13", 470, "2009-11-20")], "dei", "shares")
    balance = facts_with("CommonStockSharesOutstanding", [inst("2020-12-31", 2000, "2021-02-01")], unit="shares")
    s = snapshot(merge(cover, balance), date(2021, 3, 1))
    assert (s.shares, s.shares_date) == (2000, date(2020, 12, 31))


def test_a_zero_cover_page_share_count_is_ignored():
    cover = facts_with("EntityCommonStockSharesOutstanding", [inst("2020-12-31", 0, "2021-02-01")], "dei", "shares")
    balance = facts_with("CommonStockSharesOutstanding", [inst("2020-11-30", 500, "2021-01-15")], unit="shares")
    s = snapshot(merge(cover, balance), date(2021, 3, 1))
    assert (s.shares, s.shares_date) == (500, date(2020, 11, 30))
    assert snapshot(cover, date(2021, 3, 1)).shares is None


def test_net_income_by_year_lists_full_years_only():
    f = facts_with("NetIncomeLoss", [
        fact("2019-01-01", "2019-12-31", 100, "2020-02-01"),
        fact("2020-01-01", "2020-12-31", 120, "2021-02-01"),
        fact("2021-01-01", "2021-06-30", 70, "2021-08-01"),
    ])
    assert snapshot(f, date(2021, 9, 1)).net_income_by_year == {2019: 100, 2020: 120}
