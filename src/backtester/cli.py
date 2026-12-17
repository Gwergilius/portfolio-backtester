"""Command line: build the monthly universe files and a coverage report."""
from __future__ import annotations

import argparse
import os
import sys
from datetime import date
from pathlib import Path

import pandas as pd

from backtester.cache import DataCache
from backtester.data.dividends import DividendStore, alpaca_dividend_loader, yfinance_dividend_loader
from backtester.data.edgar import EdgarClient, load_cik_overrides
from backtester.data.membership import download_membership
from backtester.data.prices import PriceStore, alpaca_loaders, load_price_predecessors
from backtester.fundamentals import trim_facts
from backtester.retry import with_retries
from backtester.settings import Settings, load_settings
from backtester.universe import Providers, build_month

REASONS = ["no_cik", "no_price", "stale_price", "missing_data"]
DEFAULT_CONFIG = Path("config/default.yaml")
OVERRIDES = Path("config/cik_overrides.csv")
PREDECESSORS = Path("config/price_predecessors.csv")


def _month(text: str) -> pd.Period:
    try:
        return pd.Period(text, freq="M")
    except Exception as error:
        raise argparse.ArgumentTypeError(f"expected YYYY-MM, got {text!r}") from error


def decision_days(bars: pd.DataFrame, first: str, last: str) -> list[date]:
    """First trading day (per `bars.index`) of each month from `first` to `last` (YYYY-MM), months without bars skipped."""
    days = []
    for month in pd.period_range(first, last, freq="M"):
        in_month = bars.index[(bars.index >= month.start_time) & (bars.index <= month.end_time)]
        if len(in_month):
            days.append(in_month.min().date())
    return days


def real_providers(settings: Settings) -> Providers:
    """Wire the network-backed providers from the environment (`.env` already loaded)."""
    cache = DataCache(settings.data_dir)
    bar_loader, split_loader = alpaca_loaders(
        os.environ["APCA_API_KEY_ID"], os.environ["APCA_API_SECRET_KEY"], settings.start, settings.end
    )
    split_loader = with_retries(split_loader)
    fallback = alpaca_dividend_loader(
        os.environ["APCA_API_KEY_ID"], os.environ["APCA_API_SECRET_KEY"], settings.start, settings.end, split_loader
    )
    return Providers(
        membership=download_membership(cache),
        prices=PriceStore(
            cache, with_retries(bar_loader), split_loader,
            predecessors=load_price_predecessors(PREDECESSORS) if PREDECESSORS.is_file() else {},
        ),
        dividends=DividendStore(cache, with_retries(yfinance_dividend_loader), fallback=with_retries(fallback)),
        edgar=EdgarClient(cache, os.environ["SEC_USER_AGENT"], trim=trim_facts),
        cik_overrides=load_cik_overrides(OVERRIDES) if OVERRIDES.is_file() else {},
    )


def _coverage_row(month: str, candidates: pd.DataFrame) -> dict:
    codes = candidates["reasons"].fillna("").str.split(";")
    row = {"month": month, "members": len(candidates)}
    for reason in REASONS:
        row[reason] = int(sum(reason in c for c in codes))
    row["selected"] = int(candidates["selected"].sum())
    return row


def main(argv: list[str] | None = None, providers: Providers | None = None) -> int:
    """Entry point; `providers` lets tests inject fakes instead of the network-backed ones."""
    parser = argparse.ArgumentParser(prog="backtester")
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("build-universe", help="build the monthly universe files")
    build.add_argument("--from", dest="first", type=_month, required=True, help="first month, YYYY-MM")
    build.add_argument("--to", dest="last", type=_month, required=True, help="last month, YYYY-MM")
    build.add_argument("--out", type=Path, required=True, help="output folder")
    build.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    args = parser.parse_args(argv)
    if args.last < args.first:
        parser.error("--to must not be before --from")

    if providers is None:
        from dotenv import load_dotenv

        load_dotenv()
    settings = load_settings(args.config, os.environ)
    if providers is None:
        providers = real_providers(settings)

    args.out.mkdir(parents=True, exist_ok=True)
    days = decision_days(providers.prices.bars("SPY"), str(args.first), str(args.last))
    previous: set[str] = set()
    coverage = []
    for as_of in days:
        month = as_of.strftime("%Y-%m")
        result = build_month(as_of, previous, providers, settings)
        result.candidates.to_csv(args.out / f"universe_{month}.csv", lineterminator="\n")
        coverage.append(_coverage_row(month, result.candidates))
        for warning in result.warnings:
            print(f"warning: {warning}", file=sys.stderr)
        print(f"{month}: {len(result.selected)} selected of {len(result.candidates)} members", flush=True)
        previous = set(result.selected)
    pd.DataFrame(coverage).to_csv(args.out / "coverage.csv", index=False, lineterminator="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
