"""SEC EDGAR client (ticker-to-CIK map, XBRL company facts, SIC code) and sector mapping."""
from __future__ import annotations

import csv
import time
from pathlib import Path

import requests

from backtester.cache import DataCache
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


def resolve_cik(ticker: str, ticker_map: dict[str, int], overrides: dict[str, int]) -> int | None:
    """CIK for a ticker: override first, then the SEC map in either dot or dash notation."""
    if ticker in overrides:
        return overrides[ticker]
    for candidate in (ticker, ticker.replace(".", "-")):
        if candidate in ticker_map:
            return ticker_map[candidate]
    return None


def load_cik_overrides(path: Path) -> dict[str, int]:
    """Read `ticker,cik,note` rows into a ticker-to-CIK mapping."""
    with open(path, encoding="utf-8", newline="") as handle:
        return {row["ticker"]: int(row["cik"]) for row in csv.DictReader(handle)}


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
            return {"sic": int(self._get(SUBMISSIONS_URL.format(cik=cik))["sic"])}

        return int(self._cache.json(f"edgar/sic/{cik}", load)["sic"])
