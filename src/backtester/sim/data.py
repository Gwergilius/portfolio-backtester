"""Market data for the simulator: ECB rates, FRED T-bill rates and split-adjusted bars."""
from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date
from io import StringIO

import pandas as pd
import requests

from backtester.cache import DataCache
from backtester.retry import with_retries

ECB_URL = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.csv"
FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DTB3"


@dataclass(frozen=True)
class FxRates:
    """Daily ECB reference rates, in units of the currency per 1 EUR, forward-filled over calendar days."""

    eurusd: pd.Series
    eurhuf: pd.Series


def parse_ecb_history(text: str) -> FxRates:
    """Parse the ECB ``eurofxref-hist.csv`` text into ascending, forward-filled daily series."""
    table = pd.read_csv(StringIO(text), index_col="Date", parse_dates=True).sort_index()

    def column(name: str) -> pd.Series:
        return table[name].dropna().astype(float).asfreq("D").ffill()

    return FxRates(eurusd=column("USD"), eurhuf=column("HUF"))


def parse_fred_series(text: str) -> pd.Series:
    """Parse a FRED CSV of percent rates into fractions; FRED's missing-value marker ``.`` is dropped."""
    table = pd.read_csv(StringIO(text), na_values=["."])
    dates, values = table.columns[0], table.columns[1]
    series = pd.Series(table[values].to_numpy(dtype=float) / 100, index=pd.to_datetime(table[dates]))
    return series.dropna().sort_index()


def _download(url: str) -> str:
    response = requests.get(url, timeout=60)
    response.raise_for_status()
    return response.text


def _fred_once(url: str) -> str:
    """One short attempt: FRED refuses some networks outright, which retrying cannot fix."""
    response = requests.get(url, timeout=20)
    response.raise_for_status()
    return response.text


def _yahoo_irx() -> pd.Series:
    """The 13-week T-bill discount rate (Yahoo ``^IRX``, in percent) by day; the lecture 9 prototype's source."""
    import yfinance as yf

    close = yf.Ticker("^IRX").history(period="max")["Close"].dropna()
    close.index = pd.DatetimeIndex(close.index).tz_localize(None).normalize()
    return close


def fetch_tbill_text(fred: Callable[[str], str], yahoo: Callable[[], pd.Series]) -> str:
    """FRED's DTB3 CSV text, or the same layout built from Yahoo ``^IRX`` when FRED refuses the request."""
    try:
        return fred(FRED_URL)
    except requests.RequestException:
        close = yahoo()
        return "DATE,DTB3\n" + "".join(f"{day:%Y-%m-%d},{value}\n" for day, value in close.items())


def _cached_text(cache: DataCache, key: str, url: str, download: Callable[[str], str] | None) -> str:
    fetch = download or with_retries(_download)
    def load() -> dict:
        text = fetch(url)
        return {"text": text} if text.strip() else {}

    return cache.json(key, load)["text"]


def _yahoo_fx() -> tuple[pd.Series, pd.Series]:
    """Daily EUR/USD and EUR/HUF closes from Yahoo."""
    import yfinance as yf

    def close(symbol: str) -> pd.Series:
        series = yf.Ticker(symbol).history(period="max")["Close"].dropna()
        series.index = pd.DatetimeIndex(series.index).tz_localize(None).normalize()
        return series

    return close("EURUSD=X"), close("EURHUF=X")


def load_fx(
    cache: DataCache,
    download: Callable[[str], str] | None = None,
    yahoo: Callable[[], tuple[pd.Series, pd.Series]] | None = None,
    today: date | None = None,
) -> FxRates:
    """ECB reference rates, downloaded once and cached; an empty download is never cached.

    A file whose latest day is more than 30 days old is stale (a mirror or proxy can serve an old copy);
    the Yahoo EUR/USD and EUR/HUF closes, cached too, are used then.
    """
    fx = parse_ecb_history(_cached_text(cache, "fx/ecb_history", ECB_URL, download))
    if fx.eurhuf.index.max() >= pd.Timestamp(today or date.today()) - pd.Timedelta(days=30):
        return fx
    fetch = yahoo or _yahoo_fx

    def load() -> dict:
        eurusd, eurhuf = fetch()
        return {name: [[day.strftime("%Y-%m-%d"), float(v)] for day, v in series.items()]
                for name, series in (("eurusd", eurusd), ("eurhuf", eurhuf))}

    document = cache.json("fx/yahoo_fx", load)
    series = {
        name: pd.Series([v for _, v in rows], index=pd.to_datetime([d for d, _ in rows])).asfreq("D").ffill()
        for name, rows in document.items()
    }
    return FxRates(eurusd=series["eurusd"], eurhuf=series["eurhuf"])


def load_tbill(cache: DataCache, download: Callable[[str], str] | None = None) -> pd.Series:
    """FRED 3-month T-bill rates as fractions, downloaded once and cached (Yahoo ``^IRX`` if FRED refuses)."""
    fetch = download or (lambda url: fetch_tbill_text(_fred_once, _yahoo_irx))
    return parse_fred_series(_cached_text(cache, "rates/fred_dtb3", FRED_URL, fetch))


def split_adjusted(bars: pd.DataFrame, splits: pd.Series, dividends: pd.Series) -> pd.DataFrame:
    """Open, close and dividend per share on the latest split basis, indexed by trading date.

    Prices before a split are divided by its ratio, so a holding keeps its value across the split.
    ``dividends`` must already be on that basis (``DividendStore`` delivers them so). A dividend dated on a
    non-trading day is paid on the next bar.
    """
    ratios = splits.sort_index()
    prices = bars[["open", "close"]].astype(float).copy()
    lot = pd.Series(1.0, index=prices.index)  # adjusted shares per real share on each date
    for ex_date, ratio in ratios.items():
        prices.loc[prices.index < ex_date] /= ratio
        lot[lot.index < ex_date] *= ratio
    paid = pd.Series(0.0, index=prices.index)
    for day, amount in dividends.items():
        position = prices.index.searchsorted(day)
        if position < len(prices.index):
            paid.iloc[position] += amount
    prices["dividend"] = paid
    prices["lot"] = lot
    return prices


def load_bars(prices, dividends, tickers: Sequence[str]) -> dict[str, pd.DataFrame]:
    """Split-adjusted bars per ticker from a ``PriceStore`` and a ``DividendStore``."""
    return {
        ticker: split_adjusted(prices.bars(ticker), prices.splits(ticker), dividends.dividends(ticker))
        for ticker in tickers
    }
