"""Command line: build the monthly universe files and a coverage report."""
from __future__ import annotations

import argparse
import os
import sys
from datetime import date
from pathlib import Path

import pandas as pd

from backtester.cache import DataCache, EmptyDataError
from backtester.data.dividends import DividendStore, alpaca_dividend_loader, yfinance_dividend_loader
from backtester.data.edgar import EdgarClient, load_cik_overrides
from backtester.data.membership import download_membership
from backtester.data.prices import PriceStore, alpaca_loaders, load_price_predecessors
from backtester.fundamentals import trim_facts
from backtester.government import load_yields
from backtester.retry import with_retries
from backtester.settings import Settings, load_settings
from backtester.sim.benchmarks import etf_result
from backtester.sim.config import load_run_config, recalibration_calendar_months
from backtester.sim.experiments import build_variants, config_fingerprint, run_variants, summarise_variants
from backtester.sim.data import load_fx, load_tbill, split_adjusted
from backtester.sim.reference import actual_return, load_reference_weights
from backtester.sim.report_m3 import write_experiment_outputs, write_report_tables
from backtester.sim.runner import PERIODS, SimMarket, run_all, summarise_all, write_outputs
from backtester.sim.targets import load_universe_lists
from backtester.sim.weighting import load_weighting_config
from backtester.universe import Providers, build_month

REASONS = ["no_cik", "no_price", "stale_price", "missing_data"]
DEFAULT_CONFIG = Path("config/default.yaml")
OVERRIDES = Path("config/cik_overrides.csv")
PREDECESSORS = Path("config/price_predecessors.csv")
PROJECT = Path(__file__).resolve().parents[2]
STALE_DAYS = 45  # cached bars ending this close before the period's end are refreshed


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


def real_market(settings: Settings) -> SimMarket:
    """ECB rates, the FRED 3-month bill and the MNB yield curves (downloaded once, cached)."""
    cache = DataCache(settings.data_dir)
    return SimMarket(load_fx(cache), load_tbill(cache), load_yields(PROJECT / "data" / "mnb_benchmark_yields.xls"))


def _universe_tickers(lists: dict, start: date, end: date, months: tuple[int, ...] = (1,)) -> set[str]:
    """Tickers of the lists of the given calendar ``months`` in the period and of the list in force at its start."""
    first, last = pd.Period(start, freq="M"), pd.Period(end, freq="M")
    governing = [p for p in lists if p <= first]
    chosen = [p for p in lists if first <= p <= last and p.month in months]
    if governing:
        chosen.append(max(governing))
    return {ticker for period in chosen for ticker in lists[period].index}


def _load_bars(providers: Providers, tickers: set[str], end: date) -> tuple[dict[str, pd.DataFrame], list[str]]:
    """Split-adjusted bars per ticker; cached bars that stop shortly before ``end`` are fetched again."""
    bars: dict[str, pd.DataFrame] = {}
    warnings: list[str] = []
    stop = pd.Timestamp(end)
    for ticker in sorted(tickers):
        try:
            raw = providers.prices.bars(ticker)
            dividends = providers.dividends.dividends(ticker)
            last = raw.index.max()
            if stop - pd.Timedelta(days=STALE_DAYS) <= last < stop - pd.Timedelta(days=3):
                print(f"refreshing {ticker}: cached bars end {last.date()}, the period ends {end}", flush=True)
                raw = providers.prices.bars(ticker, refresh=True)
                dividends = providers.dividends.dividends(ticker, refresh=True)
            bars[ticker] = split_adjusted(raw, providers.prices.splits(ticker), dividends)
        except (EmptyDataError, KeyError, ValueError) as error:
            warnings.append(f"no usable data for {ticker}: {error}")
    return bars, warnings


def _backtest(args, providers: Providers | None, market: SimMarket | None) -> int:
    """Run the comparison of strategies and benchmarks for one period and write the files."""
    lists = load_universe_lists(args.universe) if args.universe.is_dir() else {}
    if not lists:
        raise SystemExit(f"no universe_YYYY-MM.csv files in {args.universe}")
    start, end = PERIODS[args.period]
    if providers is None or market is None:
        from dotenv import load_dotenv

        load_dotenv()
        settings = load_settings(args.config, os.environ)
        providers = providers or real_providers(settings)
        market = market or real_market(settings)
    config = load_run_config(args.config, start, end, monthly_huf=args.monthly_huf)

    tickers = _universe_tickers(lists, start, end, recalibration_calendar_months(config.recalibration_months)) | {"SPY"}
    notes = ["Every run starts with HUF 1,000,000; monthly deposit " f"HUF {args.monthly_huf:,.0f} (the -D runs: HUF 100,000)."]
    r1_weights: dict[str, float] = {}
    if args.period == "heldout":
        r1_weights, excluded = load_reference_weights(PROJECT / "data" / "partner_reference_holdings.csv",
                                                      PROJECT / "config" / "partner_reference_tickers.csv")
        tickers |= set(r1_weights)
    bars, warnings = _load_bars(providers, tickers, end)
    if args.period == "heldout":
        usable = {t: w for t, w in r1_weights.items() if t in bars}
        excluded += [t for t in r1_weights if t not in bars]
        r1_weights = {t: w / sum(usable.values()) for t, w in usable.items()}
        actual = actual_return(PROJECT / "data" / "partner_reference_summary.csv")
        notes += [
            f"R1 actual (partner statement): total return {actual * 100:.2f}% in EUR over the same year.",
            "Column R1 replays the statement's holdings at their weights as a fixed portfolio (an approximation, "
            "costs and dividends are ours); only total return is comparable. Left out: " + (", ".join(excluded) or "nothing") + ".",
            "The held-out year is one year in one market regime: an example, not proof.",
        ]
    results = run_all(bars, market, lists, config, r1_weights or None)
    summaries = summarise_all(results, market, config)
    write_outputs(args.out, args.period, results, summaries, notes, warnings)
    for warning in warnings:
        print(f"warning: {warning}", file=sys.stderr)
    print(f"wrote {args.out / ('summary_' + args.period + '.md')}", flush=True)
    return 0


def _experiments(args, providers: Providers | None, market: SimMarket | None) -> int:
    """Run the one-dimension-at-a-time variants for one period and write the tables and charts."""
    lists = load_universe_lists(args.universe) if args.universe.is_dir() else {}
    if not lists:
        raise SystemExit(f"no universe_YYYY-MM.csv files in {args.universe}")
    if args.period == "heldout" and not (args.out / "fingerprint_test.txt").is_file():
        raise SystemExit("run the experiments on the test years first: the base case is frozen there")
    start, end = PERIODS[args.period]
    if providers is None or market is None:
        from dotenv import load_dotenv

        load_dotenv()
        settings = load_settings(args.config, os.environ)
        providers = providers or real_providers(settings)
        market = market or real_market(settings)
    config = load_run_config(args.config, start, end)
    weighting_cfg = load_weighting_config(args.config)
    fingerprint = config_fingerprint(config, weighting_cfg)
    frozen = args.out / "fingerprint_test.txt"
    if args.period == "heldout" and frozen.read_text(encoding="utf-8").strip() != fingerprint:
        raise SystemExit("the configuration differs from the one of the test-year run: the base case is frozen there")
    months = tuple(sorted({*recalibration_calendar_months(config.recalibration_months), 1, 7}))  # the 6-month variant
    bars, warnings = _load_bars(providers, _universe_tickers(lists, start, end, months=months) | {"SPY"}, end)
    variants = build_variants(config, heldout=args.period == "heldout")
    results, policies = run_variants(bars, market, lists, config, variants, weighting_cfg)
    summaries, b3s = summarise_variants(results, bars, market, config, variants)
    notes = [f"Variants tried: {len(variants)}.", "Every run starts with HUF 1,000,000; the deposit variants add to it."]
    write_experiment_outputs(args.out, args.period, results, summaries, b3s, etf_result(bars, market.fx, config, "SPY"),
                             variants, policies, notes, warnings)
    (args.out / f"fingerprint_{args.period}.txt").write_text(fingerprint + "\n", encoding="utf-8", newline="\n")
    for warning in warnings:
        print(f"warning: {warning}", file=sys.stderr)
    print(f"wrote {args.out / ('variants_' + args.period + '.csv')}", flush=True)
    return 0


def main(argv: list[str] | None = None, providers: Providers | None = None, market: SimMarket | None = None) -> int:
    """Entry point; `providers` and `market` let tests inject fakes instead of the network-backed ones."""
    parser = argparse.ArgumentParser(prog="backtester")
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("build-universe", help="build the monthly universe files")
    build.add_argument("--from", dest="first", type=_month, required=True, help="first month, YYYY-MM")
    build.add_argument("--to", dest="last", type=_month, required=True, help="last month, YYYY-MM")
    build.add_argument("--out", type=Path, required=True, help="output folder")
    build.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    run = commands.add_parser("backtest", help="compare the strategies and benchmarks for one period")
    run.add_argument("--universe", type=Path, required=True, help="folder with the universe_YYYY-MM.csv files")
    run.add_argument("--period", choices=sorted(PERIODS), required=True, help="test (2020-2025) or heldout (2026)")
    run.add_argument("--out", type=Path, required=True, help="output folder")
    run.add_argument("--monthly-huf", type=float, default=0.0, help="monthly deposit of the base runs (default 0)")
    run.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    experiments = commands.add_parser("experiments", help="run the one-dimension-at-a-time variants for one period")
    experiments.add_argument("--universe", type=Path, required=True, help="folder with the universe_YYYY-MM.csv files")
    experiments.add_argument("--period", choices=sorted(PERIODS), required=True, help="test (2020-2025) or heldout (2026)")
    experiments.add_argument("--out", type=Path, required=True, help="output folder")
    experiments.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    report = commands.add_parser("report", help="write the report tables from the experiment outputs")
    report.add_argument("--folder", type=Path, required=True, help="the experiments output folder")
    args = parser.parse_args(argv)
    if args.command == "backtest":
        return _backtest(args, providers, market)
    if args.command == "experiments":
        return _experiments(args, providers, market)
    if args.command == "report":
        write_report_tables(args.folder)
        print(f"wrote {args.folder / 'report_tables.md'}", flush=True)
        return 0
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
