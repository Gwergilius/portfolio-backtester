"""Tests for the SEC EDGAR client helpers (offline)."""
import pytest

from backtester.cache import DataCache
from backtester.data.edgar import (
    EdgarClient, load_cik_overrides, merge_company_facts, resolve_cik, resolve_ciks, sector_from_sic,
)


@pytest.mark.parametrize("sic, sector", [
    (2834, "Health Care"), (2810, "Materials"), (6798, "Real Estate"),
    (6021, "Financials"), (7372, "Information Technology"), (3560, "Industrials"),
    (1311, "Energy"), (4911, "Utilities"), (5411, "Consumer Staples"), (5961, "Consumer Discretionary"),
])
def test_sector_from_sic(sic, sector):
    assert sector_from_sic(sic) == sector


@pytest.mark.parametrize("ticker, expected", [("BRK.B", 1067983), ("FB", 1326801), ("ZZZZ", None)])
def test_resolve_cik(ticker, expected):
    assert resolve_cik(ticker, {"BRK-B": 1067983}, {"FB": 1326801}) == expected


def test_override_wins_over_ticker_map():
    assert resolve_cik("X", {"X": 1}, {"X": 2}) == 2


def test_load_cik_overrides(tmp_path):
    path = tmp_path / "o.csv"
    path.write_text("ticker,cik,note\nFB,1326801,renamed to META\n", encoding="utf-8")
    assert load_cik_overrides(path) == {"FB": [1326801]}


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        pass

    def json(self):
        return self.payload


class FakeSession:
    def __init__(self, payload):
        self.payload, self.calls = payload, []

    def get(self, url, headers, timeout):
        self.calls.append((url, headers))
        return FakeResponse(self.payload)


def test_client_sends_user_agent_pads_cik_and_caches(tmp_path):
    session = FakeSession({"facts": {"x": 1}})
    client = EdgarClient(DataCache(tmp_path), "Test Agent test@example.com", session=session, min_interval=0)
    assert client.company_facts(320193) == {"facts": {"x": 1}}
    client.company_facts(320193)
    assert len(session.calls) == 1
    url, headers = session.calls[0]
    assert url.endswith("/CIK0000320193.json")
    assert headers["User-Agent"] == "Test Agent test@example.com"


def test_ticker_map_and_sic(tmp_path):
    tickers = {"0": {"cik_str": 1067983, "ticker": "BRK-B", "title": "Berkshire"}}
    client = EdgarClient(DataCache(tmp_path), "ua", session=FakeSession(tickers), min_interval=0)
    assert client.ticker_map() == {"BRK-B": 1067983}
    client = EdgarClient(DataCache(tmp_path), "ua", session=FakeSession({"sic": "6021", "name": "x"}), min_interval=0)
    assert client.sic(1) == 6021


def test_company_facts_can_be_trimmed_before_caching(tmp_path):
    session = FakeSession({"facts": {"x": 1}, "big": "payload"})
    client = EdgarClient(DataCache(tmp_path), "ua", session=session, min_interval=0, trim=lambda d: {"facts": d["facts"]})
    assert client.company_facts(5) == {"facts": {"x": 1}}
    assert EdgarClient(DataCache(tmp_path), "ua", session=FakeSession({}), min_interval=0).company_facts(5) == {"facts": {"x": 1}}


def test_resolve_ciks_returns_every_override_with_the_primary_first():
    overrides = {"WRK": [1732845, 1636023], "FB": 1326801}
    assert resolve_ciks("WRK", {}, overrides) == [1732845, 1636023]
    assert resolve_ciks("FB", {}, overrides) == [1326801]
    assert resolve_ciks("BRK.B", {"BRK-B": 1067983}, overrides) == [1067983]
    assert resolve_ciks("ZZZZ", {}, overrides) == []
    assert resolve_cik("WRK", {}, overrides) == 1732845


def test_load_cik_overrides_groups_several_rows_of_a_ticker_in_file_order(tmp_path):
    path = tmp_path / "o.csv"
    path.write_text("ticker,cik,note\nWRK,1732845,new\nFB,1326801,x\nWRK,1636023,old\n", encoding="utf-8")
    assert load_cik_overrides(path) == {"WRK": [1732845, 1636023], "FB": [1326801]}


def _doc(concept, entries, taxonomy="us-gaap", unit="USD"):
    return {"facts": {taxonomy: {concept: {"units": {unit: entries}}}}}


def _ni(val, filed, start="2019-01-01", end="2019-12-31"):
    return {"start": start, "end": end, "val": val, "filed": filed}


def test_merge_keeps_predecessor_entries_only_from_before_the_successor_started_filing():
    primary = _doc("NetIncomeLoss", [_ni(20, "2020-03-01", "2020-01-01", "2020-12-31")])
    old = _doc("NetIncomeLoss", [_ni(10, "2020-02-01"), _ni(99, "2020-04-01", "2020-01-01", "2020-12-31")])
    entries = merge_company_facts([primary, old])["facts"]["us-gaap"]["NetIncomeLoss"]["units"]["USD"]
    assert sorted((e["val"], e["filed"]) for e in entries) == [(10, "2020-02-01"), (20, "2020-03-01")]


def test_merge_combines_concepts_of_both_documents():
    primary = _doc("Revenues", [_ni(7, "2020-03-01")])
    old = _doc("NetIncomeLoss", [_ni(10, "2020-02-01")])
    assert set(merge_company_facts([primary, old])["facts"]["us-gaap"]) == {"NetIncomeLoss", "Revenues"}


def test_merge_with_an_empty_primary_keeps_every_predecessor_entry():
    old = _doc("NetIncomeLoss", [_ni(10, "2020-02-01"), _ni(11, "2026-02-01", "2025-01-01", "2025-12-31")])
    merged = merge_company_facts([{"facts": {}}, old])["facts"]["us-gaap"]["NetIncomeLoss"]["units"]["USD"]
    assert [e["val"] for e in merged] == [10, 11]


def test_merge_of_a_single_document_is_that_document():
    only = {"facts": {"dei": {"X": {"units": {"shares": [{"end": "2020-01-01", "val": 1, "filed": "2020-02-01"}]}}}}}
    assert merge_company_facts([only]) == only


def test_company_without_a_sic_code_counts_as_empty_data(tmp_path):
    from backtester.cache import EmptyDataError
    client = EdgarClient(DataCache(tmp_path), "ua", session=FakeSession({"sic": "", "name": "Altaba"}), min_interval=0)
    with pytest.raises(EmptyDataError):
        client.sic(1011006)
