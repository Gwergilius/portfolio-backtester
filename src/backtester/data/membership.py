"""Point-in-time S&P 500 membership from the fja05680/sp500 history file."""
from __future__ import annotations

import io
import re
from bisect import bisect_right
from datetime import date

import pandas as pd
import requests

from backtester.cache import DataCache

SOURCE_URL = (
    "https://raw.githubusercontent.com/fja05680/sp500/master/"
    "S%26P%20500%20Historical%20Components%20%26%20Changes%20(Updated).csv"
)
_REMOVAL_SUFFIX = re.compile(r"-\d{6}$")


class Membership:
    """Index composition per change date; look up the members valid on any day."""

    def __init__(self, dates: list[date], lists: list[list[str]]) -> None:
        """Create from parallel, date-ascending lists of change dates and member lists."""
        self._dates = dates
        self._lists = lists

    @classmethod
    def from_frame(cls, frame: pd.DataFrame) -> "Membership":
        """Build from a frame with `date` and comma-separated `tickers` columns."""
        rows = sorted(
            (date.fromisoformat(str(d)[:10]), _parse(t)) for d, t in zip(frame["date"], frame["tickers"])
        )
        return cls([r[0] for r in rows], [r[1] for r in rows])

    def members(self, as_of: date) -> list[str]:
        """Sorted tickers in the index on `as_of` (changes effective `<= as_of`)."""
        i = bisect_right(self._dates, as_of)
        if i == 0:
            raise ValueError(f"{as_of} is before the first membership record {self._dates[0]}")
        return self._lists[i - 1]


def _parse(text: str) -> list[str]:
    """Split a ticker list, dropping a trailing `-YYYYMM` removal marker."""
    return sorted({_REMOVAL_SUFFIX.sub("", t.strip()) for t in text.split(",") if t.strip()})


def download_membership(cache: DataCache, refresh: bool = False) -> Membership:
    """Download (or read from cache) the membership history."""
    def load() -> pd.DataFrame:
        response = requests.get(SOURCE_URL, timeout=60)
        response.raise_for_status()
        return pd.read_csv(io.StringIO(response.text), dtype=str)

    return Membership.from_frame(cache.frame("membership/sp500", load, refresh))
