"""Metrics, hard filters and scores of the monthly universe candidates."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import pandas as pd

from backtester.data.prices import split_factor
from backtester.fundamentals import Fundamentals
from backtester.settings import Settings


FCF_EXEMPT_SECTORS = frozenset({"Financials", "Real Estate"})


def uses_fcf(sector: str) -> bool:
    """False for sectors whose cash flow statements carry no usable capex (banks, insurers, REITs).

    For them net income replaces free cash flow in the hard filter, the scores and the payout rule.
    """
    return sector not in FCF_EXEMPT_SECTORS


@dataclass(frozen=True)
class Metrics:
    """Ratios of one candidate on one decision date; `None` where they cannot be computed.

    `net_income`, `fcf`, `equity` and `market_cap` are the raw inputs the hard filters need to
    tell a missing value from a bad one.
    """

    ticker: str
    sector: str
    roe: float | None
    fcf_margin: float | None
    debt_to_equity: float | None
    pe: float | None
    peg: float | None
    fcf_yield: float | None
    dividend_score: float
    bar_count: int
    net_income: float | None = None
    fcf: float | None = None
    equity: float | None = None
    market_cap: float | None = None


def _ratio(numerator: float | None, denominator: float | None) -> float | None:
    if numerator is None or denominator is None or denominator == 0:
        return None
    return numerator / denominator


def compute_metrics(
    ticker: str,
    sector: str,
    f: Fundamentals,
    last_close: float,
    splits: pd.Series,
    dividend_score: float,
    bar_count: int,
    as_of: date,
) -> Metrics:
    """Build `Metrics`; share count is moved to today's split basis so P/E ignores later splits."""
    market_cap = None
    if f.shares is not None and f.shares_date is not None:
        shares_now = f.shares * split_factor(splits, f.shares_date, as_of)
        market_cap = last_close * shares_now
    equity_ok = f.equity is not None and f.equity > 0
    pe = _ratio(market_cap, f.net_income_ttm) if f.net_income_ttm is not None and f.net_income_ttm > 0 else None
    growth = f.earnings_growth
    peg = pe / (growth * 100) if pe is not None and growth is not None and growth > 0 else None
    return Metrics(
        ticker=ticker,
        sector=sector,
        roe=_ratio(f.net_income_ttm, f.equity) if equity_ok else None,
        fcf_margin=_ratio(f.fcf_ttm, f.revenue_ttm),
        debt_to_equity=_ratio(f.debt, f.equity) if equity_ok else None,
        pe=pe,
        peg=peg,
        fcf_yield=_ratio(f.fcf_ttm, market_cap),
        dividend_score=dividend_score,
        bar_count=bar_count,
        net_income=f.net_income_ttm,
        fcf=f.fcf_ttm,
        equity=f.equity,
        market_cap=market_cap,
    )


def rejection_reasons(m: Metrics, settings: Settings) -> list[str]:
    """Hard-filter reasons for rejecting a candidate; an empty list means it passes."""
    reasons = []
    financial = m.sector == "Financials"
    if m.bar_count < settings.min_bars:
        reasons.append("short_history")
    if m.net_income is not None and m.net_income <= 0:
        reasons.append("no_earnings")
    if uses_fcf(m.sector) and m.fcf is not None and m.fcf <= 0:
        reasons.append("no_fcf")
    if m.equity is not None and m.net_income is not None and (m.roe is None or m.roe <= settings.min_roe):
        reasons.append("low_roe")
    if not financial and m.debt_to_equity is not None and m.debt_to_equity >= settings.max_debt_to_equity:
        reasons.append("high_debt")
    needed = [m.net_income, m.equity, m.market_cap] + ([m.fcf] if uses_fcf(m.sector) else [])
    if any(v is None for v in needed) or (not financial and m.equity is not None and m.equity > 0 and m.debt_to_equity is None):
        reasons.append("missing_data")
    return reasons


def _percentile(values: dict[str, float | None], higher_is_better: bool) -> dict[str, float]:
    """Percentile rank 0-100 among the present values (ties share the average rank); missing ranks 0."""
    present = {k: v for k, v in values.items() if v is not None}
    result = {k: 0.0 for k in values}
    if not present:
        return result
    ranks = pd.Series(present).rank(method="average", ascending=higher_is_better)
    if len(present) == 1:
        result[next(iter(present))] = 100.0
        return result
    for key, rank in ranks.items():
        result[key] = float((rank - 1) / (len(present) - 1) * 100)
    return result


def score(candidates: list[Metrics], settings: Settings) -> pd.DataFrame:
    """Quality, valuation, dividend and total scores (0-100) of the passing candidates."""
    tickers = [m.ticker for m in candidates]
    def rank(attr: str, higher: bool, only: list[Metrics] | None = None) -> dict[str, float]:
        pool = candidates if only is None else only
        part = _percentile({m.ticker: getattr(m, attr) for m in pool}, higher)
        return {t: part.get(t, 0.0) for t in tickers}

    cash = [m for m in candidates if uses_fcf(m.sector)]
    roe = rank("roe", True)
    margin, fcf_yield = rank("fcf_margin", True, cash), rank("fcf_yield", True, cash)
    debt = rank("debt_to_equity", False, [m for m in candidates if m.sector != "Financials"])
    pe, peg = rank("pe", False), rank("peg", False)

    rows = []
    for m in candidates:
        parts = [roe[m.ticker]] + ([margin[m.ticker]] if uses_fcf(m.sector) else [])
        parts += [] if m.sector == "Financials" else [debt[m.ticker]]
        quality = sum(parts) / len(parts)
        cheap = [pe[m.ticker], peg[m.ticker]] + ([fcf_yield[m.ticker]] if uses_fcf(m.sector) else [])
        valuation = sum(cheap) / len(cheap)
        total = (
            settings.weight_quality * quality
            + settings.weight_valuation * valuation
            + settings.weight_dividend * m.dividend_score
        )
        rows.append({"ticker": m.ticker, "quality": quality, "valuation": valuation,
                     "dividend": m.dividend_score, "total": total})
    frame = pd.DataFrame(rows, columns=["ticker", "quality", "valuation", "dividend", "total"])
    frame = frame.sort_values(["total", "ticker"], ascending=[False, True]).set_index("ticker")
    return frame
