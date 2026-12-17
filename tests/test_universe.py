"""Tests for universe selection and the monthly build (offline, fake providers)."""
from datetime import date

import pandas as pd
import pytest

from backtester.cache import EmptyDataError
from backtester.universe import Providers, build_month, price_status, select
from backtester.settings import load_settings
from pathlib import Path

RANKED = [(f"T{i:02d}", "A" if i < 5 else "B") for i in range(10)]
AS_OF = date(2020, 10, 1)
S = load_settings(Path("config/default.yaml"), {"BACKTESTER_DATA_DIR": "."})


def test_sector_cap():
    assert select(RANKED, set(), size=4, sector_cap=2, keep_rank=6) == ["T00", "T01", "T05", "T06"]


@pytest.mark.parametrize("incumbent, kept", [("T05", True), ("T06", False)])
def test_incumbent_hysteresis(incumbent, kept):
    ranked = [(f"T{i:02d}", f"S{i}") for i in range(10)]
    assert (incumbent in select(ranked, {incumbent}, size=3, sector_cap=6, keep_rank=6)) is kept


def test_incumbents_also_count_against_the_sector_cap():
    ranked = [("A1", "X"), ("A2", "X"), ("A3", "X"), ("B1", "Y")]
    assert select(ranked, {"A3"}, size=3, sector_cap=2, keep_rank=4) == ["A1", "A3", "B1"]


@pytest.mark.parametrize("last_bar, status", [("2020-09-30", None), ("2020-06-01", "stale_price")])
def test_price_status(last_bar, status):
    bars = pd.DataFrame({"close": [1.0]}, index=pd.DatetimeIndex([last_bar]))
    assert price_status(bars, date(2020, 10, 1)) == status


def test_price_status_without_bars_before_the_date():
    bars = pd.DataFrame({"close": [1.0]}, index=pd.DatetimeIndex(["2020-10-01"]))
    assert price_status(bars, date(2020, 10, 1)) == "no_price"
    assert price_status(pd.DataFrame({"close": []}, index=pd.DatetimeIndex([])), date(2020, 10, 1)) == "no_price"


# ---- fakes -------------------------------------------------------------------------------------

def bars_until(last, start="2018-01-01", price=100.0):
    index = pd.bdate_range(start, last)
    return pd.DataFrame({"open": price, "high": price, "low": price, "close": price, "volume": 1000}, index=index)


def good_facts(extra_filed="2020-02-15"):
    def d(concept, val, taxonomy="us-gaap", unit="USD", inst=False):
        entry = {"end": "2019-12-31", "val": val, "filed": extra_filed}
        if not inst:
            entry["start"] = "2019-01-01"
        return {concept: {"units": {unit: [entry]}}}

    us = {}
    for part in (d("NetIncomeLoss", 150.0), d("Revenues", 1000.0),
                 d("NetCashProvidedByUsedInOperatingActivities", 200.0),
                 d("PaymentsToAcquirePropertyPlantAndEquipment", 50.0),
                 d("StockholdersEquity", 500.0, inst=True), d("LongTermDebtNoncurrent", 100.0, inst=True)):
        us.update(part)
    dei = {"EntityCommonStockSharesOutstanding": {"units": {"shares": [
        {"end": "2020-01-31", "val": 10.0, "filed": extra_filed}]}}}
    return {"facts": {"us-gaap": us, "dei": dei}}


class FakeMembership:
    def members(self, as_of):
        return ["GOOD", "NOCIK", "STALE"]


class FakePrices:
    def __init__(self, extra_bars=False):
        self.extra = extra_bars

    def bars(self, ticker):
        if ticker == "STALE":
            return bars_until("2020-06-01")
        return bars_until("2020-12-31" if self.extra else "2020-09-30")

    def splits(self, ticker):
        return pd.Series(dtype=float, index=pd.DatetimeIndex([]))


class FakeDividends:
    def __init__(self, extra=False):
        self.extra = extra

    def dividends(self, ticker):
        if ticker != "SPY":
            return pd.Series(dtype=float, index=pd.DatetimeIndex([]))
        days = ["2020-03-20", "2020-06-19", "2020-09-18"] + (["2020-12-18"] if self.extra else [])
        return pd.Series([1.0] * len(days), index=pd.to_datetime(days))


class FakeEdgar:
    def __init__(self, extra=False):
        self.extra = extra

    def ticker_map(self):
        return {"GOOD": 1, "STALE": 2}

    def company_facts(self, cik):
        facts = good_facts()
        if self.extra:  # a later filing with a very different value must be invisible
            facts["facts"]["us-gaap"]["NetIncomeLoss"]["units"]["USD"].append(
                {"start": "2020-01-01", "end": "2020-12-31", "val": -999.0, "filed": "2021-02-15"})
        return facts

    def sic(self, cik):
        return 3560


def providers(extra=False, prices=None, edgar=None):
    return Providers(FakeMembership(), prices or FakePrices(extra), FakeDividends(extra), edgar or FakeEdgar(extra), {})


def test_build_month_end_to_end():
    result = build_month(AS_OF, set(), providers(), S)
    assert result.selected == ["GOOD"]
    assert result.candidates.loc["STALE", "reasons"] == "stale_price"
    assert result.candidates.loc["NOCIK", "reasons"] == "no_cik"
    assert result.candidates.loc["GOOD", "reasons"] == ""
    assert bool(result.candidates.loc["GOOD", "selected"])
    assert any("25" in w for w in result.warnings)
    assert list(result.candidates.index) == ["GOOD", "NOCIK", "STALE"]


def test_build_month_ignores_future_data():
    base = build_month(AS_OF, set(), providers(extra=False), S).candidates
    later = build_month(AS_OF, set(), providers(extra=True), S).candidates
    pd.testing.assert_frame_equal(base, later)


def test_outage_aborts():
    class Down(FakePrices):
        def bars(self, ticker):
            raise ConnectionError("down")

    with pytest.raises(ConnectionError):
        build_month(AS_OF, set(), providers(prices=Down()), S)


def test_empty_price_data_is_no_price_not_an_abort():
    class Empty(FakePrices):
        def bars(self, ticker):
            if ticker == "GOOD":
                raise EmptyDataError("x")
            return super().bars(ticker)

    result = build_month(AS_OF, set(), providers(prices=Empty()), S)
    assert result.candidates.loc["GOOD", "reasons"] == "no_price"


def test_missing_facts_is_missing_data():
    class NoFacts(FakeEdgar):
        def company_facts(self, cik):
            raise EmptyDataError("x")

    result = build_month(AS_OF, set(), providers(edgar=NoFacts()), S)
    assert result.candidates.loc["GOOD", "reasons"] == "missing_data"


def test_candidates_have_proper_dtypes():
    c = build_month(AS_OF, set(), providers(), S).candidates
    assert c["selected"].dtype == bool
    assert c["total"].dtype == float and c["rank"].dtype == float


def test_company_with_two_ciks_is_evaluated_from_the_merged_facts():
    full = good_facts()
    equity = {"StockholdersEquity": full["facts"]["us-gaap"].pop("StockholdersEquity")}
    for entry in equity["StockholdersEquity"]["units"]["USD"]:
        entry["filed"] = "2020-01-15"  # the predecessor filed before the successor's first filing (2020-02-15)
    old, new = {"facts": {"us-gaap": equity}}, full

    class SplitFacts(FakeEdgar):
        def company_facts(self, cik):
            return {10: new, 11: old}[cik]

        def ticker_map(self):
            return {}

    class OneMember(FakeMembership):
        def members(self, as_of):
            return ["SPLIT"]

    both = Providers(OneMember(), FakePrices(), FakeDividends(), SplitFacts(), {"SPLIT": [10, 11]})
    only_primary = Providers(OneMember(), FakePrices(), FakeDividends(), SplitFacts(), {"SPLIT": [10]})
    assert build_month(AS_OF, set(), both, S).candidates.loc["SPLIT", "reasons"] == ""
    assert build_month(AS_OF, set(), only_primary, S).candidates.loc["SPLIT", "reasons"] == "missing_data"


def test_one_failing_cik_does_not_hide_the_other():
    class Half(FakeEdgar):
        def company_facts(self, cik):
            if cik == 11:
                raise EmptyDataError("gone")
            return good_facts()

        def ticker_map(self):
            return {}

    class OneMember(FakeMembership):
        def members(self, as_of):
            return ["SPLIT"]

    result = build_month(AS_OF, set(), Providers(OneMember(), FakePrices(), FakeDividends(), Half(), {"SPLIT": [10, 11]}), S)
    assert result.candidates.loc["SPLIT", "reasons"] == ""


def test_candidates_record_where_the_dividends_came_from():
    class Sourced(FakeDividends):
        def source(self, ticker):
            return "alpaca"

    p = Providers(FakeMembership(), FakePrices(), Sourced(), FakeEdgar(), {})
    c = build_month(AS_OF, set(), p, S).candidates
    assert c.loc["GOOD", "dividend_source"] == "alpaca"
    assert c.loc["NOCIK", "dividend_source"] == ""
    plain = build_month(AS_OF, set(), providers(), S).candidates
    assert (plain["dividend_source"] == "").all()


def _real_estate_providers(captured=None):
    facts = good_facts()
    for gone in ("NetCashProvidedByUsedInOperatingActivities", "PaymentsToAcquirePropertyPlantAndEquipment"):
        facts["facts"]["us-gaap"].pop(gone)

    class ReitEdgar(FakeEdgar):
        def company_facts(self, cik):
            return facts

        def sic(self, cik):
            return 6798

    class OneMember(FakeMembership):
        def members(self, as_of):
            return ["REIT"]

    class ReitEdgar2(ReitEdgar):
        def ticker_map(self):
            return {"REIT": 7}

    return Providers(OneMember(), FakePrices(), FakeDividends(), ReitEdgar2(), {})


def test_real_estate_without_fcf_data_is_a_valid_candidate():
    c = build_month(AS_OF, set(), _real_estate_providers(), S).candidates
    assert c.loc["REIT", "reasons"] == ""
    assert c.loc["REIT", "sector"] == "Real Estate"


def test_exempt_sectors_use_net_income_for_the_payout_rule(monkeypatch):
    import backtester.universe as universe

    seen = {}
    real = universe.assess

    def spy(dividends, closes, earnings_by_year, paid_by_year, index_yield, as_of):
        seen["earnings"] = earnings_by_year
        return real(dividends, closes, earnings_by_year, paid_by_year, index_yield, as_of)

    monkeypatch.setattr(universe, "assess", spy)
    build_month(AS_OF, set(), _real_estate_providers(), S)
    assert seen["earnings"] == {2019: 150.0}
