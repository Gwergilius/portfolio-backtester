"""Monthly universe: point-in-time candidates, hard filters, scores and sector-capped selection."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

import pandas as pd

from backtester.cache import EmptyDataError
from backtester.data.edgar import merge_company_facts, resolve_ciks, sector_from_sic
from backtester.data.prices import split_factor
from backtester.dividend_strength import assess, regular_dividends
from backtester.fundamentals import snapshot
from backtester.scoring import Metrics, compute_metrics, rejection_reasons, score, uses_fcf
from backtester.settings import Settings

_STALE_DAYS = 7
_COLUMNS = [
    "sector", "roe", "fcf_margin", "debt_to_equity", "pe", "peg", "fcf_yield", "dividend_score", "bar_count",
    "quality", "valuation", "dividend", "total", "rank", "selected", "dividend_source", "reasons",
]
_NUMERIC = _COLUMNS[1:-3]


@dataclass(frozen=True)
class Providers:
    """The data sources a build reads from (real stores or test fakes)."""

    membership: object
    prices: object
    dividends: object
    edgar: object
    cik_overrides: dict


@dataclass(frozen=True)
class MonthResult:
    """Outcome of one monthly build."""

    selected: list[str]
    candidates: pd.DataFrame
    warnings: list[str]


def select(ranked: list[tuple[str, str]], previous: set[str], size: int, sector_cap: int, keep_rank: int) -> list[str]:
    """Pick up to `size` tickers: incumbents ranked `<= keep_rank` first, then the best of the rest, under the sector cap."""
    chosen: dict[str, str] = {}
    per_sector: dict[str, int] = {}

    def take(ticker: str, sector: str) -> None:
        if len(chosen) < size and per_sector.get(sector, 0) < sector_cap:
            chosen[ticker] = sector
            per_sector[sector] = per_sector.get(sector, 0) + 1

    for position, (ticker, sector) in enumerate(ranked, start=1):
        if ticker in previous and position <= keep_rank:
            take(ticker, sector)
    for ticker, sector in ranked:
        if ticker not in chosen:
            take(ticker, sector)
    return [ticker for ticker, _ in ranked if ticker in chosen]


def price_status(bars: pd.DataFrame, as_of: date) -> str | None:
    """`no_price` without a bar before `as_of`, `stale_price` if the last one is over 7 days old, else `None`."""
    earlier = bars[bars.index < pd.Timestamp(as_of)]
    if earlier.empty:
        return "no_price"
    if (as_of - earlier.index[-1].date()).days > _STALE_DAYS:
        return "stale_price"
    return None


def _not_found(error: Exception) -> bool:
    """True for an HTTP 404 from `requests`-style or SDK errors."""
    response = getattr(error, "response", None)
    return getattr(error, "status_code", None) == 404 or getattr(response, "status_code", None) == 404


def _today_basis(close: pd.Series, splits: pd.Series) -> pd.Series:
    """Raw closes on today's split basis: divide by every split with an ex-date after the bar."""
    adjusted = close.astype(float).copy()
    for ex_date, ratio in splits.items():
        adjusted[adjusted.index < ex_date] /= ratio
    return adjusted


def _index_yield(providers: Providers, as_of: date) -> float:
    """Trailing-365-day SPY regular dividends over its last close, both on today's split basis."""
    cutoff = pd.Timestamp(as_of)
    bars = providers.prices.bars("SPY")
    bars = bars[bars.index < cutoff]
    close = _today_basis(bars["close"], providers.prices.splits("SPY"))
    dividends = providers.dividends.dividends("SPY")
    regular = regular_dividends(dividends[dividends.index < cutoff])
    paid = regular[regular.index >= cutoff - timedelta(days=365)].sum()
    return float(paid / close.iloc[-1])


def _evaluate(ticker: str, as_of: date, providers: Providers, settings: Settings, index_yield: float, ticker_map: dict):
    """Return `(Metrics | None, sector, reasons, dividend_source)` for one index member."""
    ciks = resolve_ciks(ticker, ticker_map, providers.cik_overrides)
    if not ciks:
        return None, "", ["no_cik"], ""
    try:
        bars = providers.prices.bars(ticker)
    except EmptyDataError:
        return None, "", ["no_price"], ""
    except Exception as error:
        if _not_found(error):
            return None, "", ["no_price"], ""
        raise
    status = price_status(bars, as_of)
    if status:
        return None, "", [status], ""
    bars = bars[bars.index < pd.Timestamp(as_of)]
    documents, sic = [], None
    for cik in ciks:
        try:
            documents.append(providers.edgar.company_facts(cik))
            if sic is None:
                sic = providers.edgar.sic(cik)
        except EmptyDataError:
            continue
        except Exception as error:
            if _not_found(error):
                continue
            raise
    if not documents or sic is None:
        return None, "", ["missing_data"], ""
    facts, sector = merge_company_facts(documents), sector_from_sic(sic)
    try:
        dividends = providers.dividends.dividends(ticker)
    except EmptyDataError:
        return None, "", ["missing_data"], ""
    except Exception as error:
        if _not_found(error):
            return None, "", ["missing_data"], ""
        raise
    splits = providers.prices.splits(ticker)
    f = snapshot(facts, as_of)
    earnings = f.fcf_by_year if uses_fcf(sector) else f.net_income_by_year
    strength = assess(dividends, _today_basis(bars["close"], splits), earnings, f.dividends_paid_by_year,
                      index_yield, as_of)
    metrics = compute_metrics(ticker, sector, f, float(bars["close"].iloc[-1]), splits, strength.score, len(bars), as_of)
    source = getattr(providers.dividends, "source", None)
    return metrics, sector, rejection_reasons(metrics, settings), source(ticker) if callable(source) else ""


def build_month(as_of: date, previous: set[str], providers: Providers, settings: Settings) -> MonthResult:
    """Build the universe for `as_of` from data known before that date.

    A missing CIK, price or filing rejects the single candidate with a reason; any other error
    (for example an outage) aborts the build instead of silently shrinking the universe.
    """
    members = providers.membership.members(as_of)
    ticker_map = providers.edgar.ticker_map()
    index_yield = _index_yield(providers, as_of)

    rows: dict[str, dict] = {}
    passing: list[Metrics] = []
    for ticker in members:
        metrics, sector, reasons, dividend_source = _evaluate(ticker, as_of, providers, settings, index_yield, ticker_map)
        row = dict.fromkeys(_COLUMNS)
        row.update(sector=sector, selected=False, dividend_source=dividend_source, reasons=";".join(reasons))
        if metrics is not None:
            row.update(sector=metrics.sector, roe=metrics.roe, fcf_margin=metrics.fcf_margin,
                       debt_to_equity=metrics.debt_to_equity, pe=metrics.pe, peg=metrics.peg,
                       fcf_yield=metrics.fcf_yield, dividend_score=metrics.dividend_score,
                       bar_count=metrics.bar_count)
            if not reasons:
                passing.append(metrics)
        rows[ticker] = row

    candidates = pd.DataFrame.from_dict(rows, orient="index", columns=_COLUMNS)
    candidates.index.name = "ticker"
    warnings: list[str] = []
    selected: list[str] = []
    if passing:
        table = score(passing, settings)
        for column in ("quality", "valuation", "dividend", "total"):
            candidates.loc[table.index, column] = table[column]
        candidates.loc[table.index, "rank"] = range(1, len(table) + 1)
        sectors = {m.ticker: m.sector for m in passing}
        selected = select([(t, sectors[t]) for t in table.index], previous, settings.universe_size,
                          settings.sector_cap, settings.keep_rank)
    candidates.loc[selected, "selected"] = True
    candidates["selected"] = candidates["selected"].astype(bool)
    for column in _NUMERIC:
        candidates[column] = pd.to_numeric(candidates[column]).astype(float)
    if len(passing) < settings.min_universe:
        warnings.append(
            f"{as_of}: only {len(passing)} candidates passed the filters, below the minimum of "
            f"{settings.min_universe}; the universe stays small (thresholds are never loosened)"
        )
    return MonthResult(selected, candidates, warnings)
