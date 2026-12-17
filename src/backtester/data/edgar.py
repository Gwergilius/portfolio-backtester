"""SEC EDGAR client (ticker-to-CIK map, XBRL company facts, SIC code) and sector mapping."""
from __future__ import annotations

import csv
import time
from pathlib import Path

import requests

from backtester.cache import DataCache, EmptyDataError
from backtester.retry import with_retries

TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
FACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"
SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik:010d}.json"

# First match wins; (low, high) are inclusive SIC ranges.
_SECTORS: list[tuple[str, list[tuple[int, int]]]] = [
    ("Energy", [(1300, 1399), (2900, 2999)]),
    ("Health Care", [(2830, 2836), (3840, 3851), (8000, 8099)]),
    ("Information Technology", [(3570, 3579), (3670, 3679), (7370, 7379)]),
    ("Communication Services", [(4800, 4899), (7810, 7849)]),
    ("Utilities", [(4900, 4999)]),
    ("Real Estate", [(6798, 6798), (6500, 6599)]),
    ("Financials", [(6000, 6799)]),
    ("Consumer Staples", [(2000, 2199), (5400, 5499)]),
    ("Consumer Discretionary", [(2300, 2399), (3710, 3719), (5200, 5999), (7000, 7099)]),
    ("Materials", [(1000, 1499), (2600, 2699), (2800, 2899), (3300, 3399)]),
]


def sector_from_sic(sic: int) -> str:
    """Map a SIC code to a sector name; `Industrials` when no range matches."""
    for sector, ranges in _SECTORS:
        if any(low <= sic <= high for low, high in ranges):
            return sector
    return "Industrials"


def resolve_ciks(ticker: str, ticker_map: dict[str, int], overrides: dict) -> list[int]:
    """All CIKs of a ticker, primary first.

    Overrides win; a value is one CIK or a list of CIKs (a company that filed under a new
    legal entity after a reorganisation). Otherwise the SEC map is used in dot or dash notation.
    """
    if ticker in overrides:
        value = overrides[ticker]
        return [int(c) for c in value] if isinstance(value, (list, tuple)) else [int(value)]
    for candidate in (ticker, ticker.replace(".", "-")):
        if candidate in ticker_map:
            return [ticker_map[candidate]]
    return []


def resolve_cik(ticker: str, ticker_map: dict[str, int], overrides: dict) -> int | None:
    """Primary CIK for a ticker (see `resolve_ciks`), or `None`."""
    ciks = resolve_ciks(ticker, ticker_map, overrides)
    return ciks[0] if ciks else None


def load_cik_overrides(path: Path) -> dict[str, list[int]]:
    """Read `ticker,cik,note` rows; several rows of a ticker become its CIK list in file order (first = primary)."""
    result: dict[str, list[int]] = {}
    with open(path, encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            result.setdefault(row["ticker"], []).append(int(row["cik"]))
    return result


def _first_filed(document: dict) -> str | None:
    """Earliest `filed` date of any entry in a company-facts document, or None if it has none."""
    dates = [
        entry["filed"]
        for concepts in document.get("facts", {}).values()
        for node in concepts.values()
        for entries in node.get("units", {}).values()
        for entry in entries
        if "filed" in entry
    ]
    return min(dates) if dates else None


def merge_company_facts(documents: list[dict]) -> dict:
    """Combine the company facts of several CIKs of one company into one document.

    The first document is the primary (current) CIK. Each later document is a predecessor: only
    its entries filed before the primary's first filing are kept, because an old CIK often keeps
    filing as a subsidiary (tiny share counts, unrelated figures). If the primary has no entries,
    every predecessor entry is kept. Concatenated entries of the primary come last, so it wins
    ties on equal filing dates.
    """
    if len(documents) == 1:
        return documents[0]
    cutoff = _first_filed(documents[0])
    merged: dict = {"facts": {}}
    for index in range(len(documents) - 1, -1, -1):
        document = documents[index]
        for taxonomy, concepts in document.get("facts", {}).items():
            target = merged["facts"].setdefault(taxonomy, {})
            for concept, node in concepts.items():
                units = target.setdefault(concept, {"units": {}})["units"]
                for unit, entries in node.get("units", {}).items():
                    kept = [
                        e for e in entries
                        if index == 0 or cutoff is None or e.get("filed", "") < cutoff
                    ]
                    units.setdefault(unit, []).extend(kept)
    return merged


class EdgarClient:
    """Cached, rate-limited access to the SEC EDGAR JSON endpoints."""

    def __init__(
        self, cache: DataCache, user_agent: str, session=None, min_interval: float = 0.125, trim=None,
        retry_delay: float = 2.0,
    ) -> None:
        """Create a client; `min_interval` seconds between requests keeps it below 8 per second.

        `trim`, if given, shrinks each company-facts document before it is cached.
        """
        self._trim = trim
        self._retry_delay = retry_delay
        self._cache = cache
        self._headers = {"User-Agent": user_agent}
        self._session = session or requests.Session()
        self._min_interval = min_interval
        self._last = 0.0

    def _get(self, url: str):
        """GET a JSON document, honouring the request rate limit."""
        def fetch():
            wait = self._last + self._min_interval - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            self._last = time.monotonic()
            response = self._session.get(url, headers=self._headers, timeout=60)
            response.raise_for_status()
            return response.json()

        return with_retries(fetch, base_delay=self._retry_delay)()

    def ticker_map(self) -> dict[str, int]:
        """Current SEC ticker-to-CIK mapping (SEC notation, e.g. `BRK-B`)."""
        def load() -> dict[str, int]:
            raw = self._get(TICKERS_URL)
            return {entry["ticker"].upper(): int(entry["cik_str"]) for entry in raw.values()}

        return self._cache.json("edgar/company_tickers", load)

    def company_facts(self, cik: int) -> dict:
        """All XBRL facts of a company (trimmed if the client was given `trim`)."""
        def load() -> dict:
            facts = self._get(FACTS_URL.format(cik=cik))
            return self._trim(facts) if self._trim else facts

        return self._cache.json(f"edgar/facts/{cik}", load)

    def sic(self, cik: int) -> int:
        """SIC code of a company, from its submissions document."""
        def load() -> dict:
            code = self._get(SUBMISSIONS_URL.format(cik=cik)).get("sic")
            if code in (None, ""):
                raise EmptyDataError(f"CIK {cik} has no SIC code")
            return {"sic": int(code)}

        return int(self._cache.json(f"edgar/sic/{cik}", load)["sic"])
