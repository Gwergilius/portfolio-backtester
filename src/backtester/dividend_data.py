"""Yahoo Finance and multpl data of the dividend screen, downloaded once."""

import json
import re
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import yfinance as yf

from backtester.market import default_cache_dir

MULTPL = "https://www.multpl.com/s-p-500-dividend-yield"
CASHFLOW_ROWS = {"fcf": "Free Cash Flow", "dividends_paid": "Cash Dividends Paid"}


@dataclass(frozen=True)
class StockData:
    """Closes (split-adjusted only), dividends by ex-date and annual cash flow of one stock."""

    ticker: str
    prices: pd.Series
    dividends: pd.Series
    cashflow: pd.DataFrame  # fcf and dividends_paid (positive), by fiscal year end


def _folder(cache_dir: Path | None) -> Path:
    folder = (cache_dir or default_cache_dir()) / "lecture10"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def _naive(series: pd.Series, as_of: pd.Timestamp) -> pd.Series:
    """Drop the time zone and everything after the reference date."""
    index = pd.DatetimeIndex(series.index)
    if index.tz is not None:
        index = index.tz_localize(None)
    series = pd.Series(series.to_numpy(float), index=index.normalize())
    return series[series.index <= as_of]


def _cached(path: Path, build: Callable[[], pd.DataFrame]) -> pd.DataFrame:
    if not path.exists():
        build().to_parquet(path)
    return pd.read_parquet(path)


def load_history(symbol: str, as_of: pd.Timestamp, cache_dir: Path | None = None) -> tuple[pd.Series, pd.Series]:
    """Eleven years of closes and the whole dividend history up to the reference date."""
    stem = f"{symbol.strip('^')}_{as_of:%Y-%m-%d}"
    folder = _folder(cache_dir)
    prices_file, dividends_file = folder / f"{stem}_prices.parquet", folder / f"{stem}_dividends.parquet"
    if not (prices_file.exists() and dividends_file.exists()):
        ticker = yf.Ticker(symbol)
        bars = ticker.history(start=str((as_of - pd.DateOffset(years=11)).date()), end=str((as_of + pd.Timedelta(days=1)).date()), auto_adjust=False)
        if bars.empty:
            raise RuntimeError(f"no price data for {symbol}")
        _naive(bars["Close"], as_of).to_frame("value").to_parquet(prices_file)
        _naive(ticker.dividends, as_of).to_frame("value").to_parquet(dividends_file)
    return pd.read_parquet(prices_file)["value"], pd.read_parquet(dividends_file)["value"]


def _download_cashflow(symbol: str) -> pd.DataFrame:
    table = yf.Ticker(symbol).cashflow
    missing = [row for row in CASHFLOW_ROWS.values() if row not in table.index]
    if missing:
        raise KeyError(f"{symbol}: Yahoo cash flow has no row {missing}")
    frame = table.loc[list(CASHFLOW_ROWS.values())].T.astype(float).dropna().sort_index()
    frame.columns = list(CASHFLOW_ROWS)
    frame["dividends_paid"] = -frame["dividends_paid"]
    return frame


def load_stock(symbol: str, as_of: pd.Timestamp, cache_dir: Path | None = None) -> StockData:
    """Everything the seven filters need for one stock."""
    path = _folder(cache_dir) / f"{symbol}_{as_of:%Y-%m-%d}_cashflow.parquet"
    cashflow = _cached(path, lambda: _download_cashflow(symbol))
    prices, dividends = load_history(symbol, as_of, cache_dir)
    return StockData(symbol, prices, dividends, cashflow[cashflow.index <= as_of])


def parse_multpl(page: str) -> float:
    """The current S&P 500 dividend yield from the multpl page, as a fraction."""
    block = page[page.index('id="current"') :]
    return float(re.search(r"(\d+\.\d+)\s*%", block).group(1)) / 100


def _download_multpl() -> str:
    request = urllib.request.Request(MULTPL, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=20) as response:
        return response.read().decode("utf-8", "replace")


def sp500_yield(
    as_of: pd.Timestamp,
    spy: tuple[pd.Series, pd.Series],
    expense_ratio: float,
    cache_dir: Path | None = None,
    download: Callable[[], str] = _download_multpl,
    today: pd.Timestamp | None = None,
) -> tuple[float, str]:
    """Index yield and its source: ``multpl``, or ``spy`` (SPY trailing yield plus expense ratio)."""
    path = _folder(cache_dir) / f"sp500_{as_of:%Y-%m-%d}.json"
    if not path.exists():
        value, source = None, "multpl"
        # multpl shows only today's value, so it is usable only for a recent reference date
        if abs((today or pd.Timestamp.today()) - as_of) <= pd.Timedelta(days=5):
            try:
                value = parse_multpl(download())
            except (OSError, ValueError, AttributeError):
                pass
        if value is None:
            prices, dividends = spy
            value, source = float(dividends.tail(4).sum() / prices.iloc[-1] + expense_ratio), "spy"
        path.write_text(json.dumps({"value": value, "source": source}), encoding="utf-8")
    stored = json.loads(path.read_text(encoding="utf-8"))
    return stored["value"], stored["source"]
