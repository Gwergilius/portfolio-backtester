"""Yahoo Finance data with a local cache."""

import os
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import yfinance as yf


@dataclass(frozen=True)
class Market:
    """Daily bars per instrument, EUR/USD rate and the annual T-bill rate as a fraction."""

    bars: dict[str, pd.DataFrame]
    eurusd: pd.Series
    tbill: pd.Series


def default_cache_dir() -> Path:
    """``BACKTESTER_DATA_DIR`` or a folder under LOCALAPPDATA (outside Google Drive)."""
    configured = os.environ.get("BACKTESTER_DATA_DIR")
    if configured and not configured.startswith("<"):
        return Path(configured)
    return Path(os.environ.get("LOCALAPPDATA", Path.home())) / "portfolio-backtester" / "data"


def load_market(config: dict, cache_dir: Path | None = None) -> Market:
    """Download (once) and return the market data described by the configuration."""
    cache_dir = cache_dir or default_cache_dir()
    names = [*config["tickers"], config["benchmark"]]
    start, end = str(config["warmup_start"]), str(config["end"])

    def fetch(symbol: str) -> pd.DataFrame:
        path = cache_dir / f"{symbol.strip('^').split('=')[0]}_{start}_{end}.parquet"
        if path.exists():
            return pd.read_parquet(path)
        stop = date.fromisoformat(end) + timedelta(days=1)  # Yahoo excludes the end date
        frame = yf.Ticker(symbol).history(start=start, end=str(stop), auto_adjust=False, actions=True)
        if frame.empty:
            raise RuntimeError(f"no data for {symbol}")
        frame.index = frame.index.tz_localize(None).normalize()
        path.parent.mkdir(parents=True, exist_ok=True)
        frame.to_parquet(path)
        return frame

    bars = {name: fetch(name) for name in names}
    calendar = bars[config["benchmark"]].index
    eurusd = fetch("EURUSD=X")["Close"].reindex(calendar, method="ffill").bfill()
    tbill = fetch("^IRX")["Close"].reindex(calendar, method="ffill").bfill() / 100
    return Market(bars, eurusd, tbill)
