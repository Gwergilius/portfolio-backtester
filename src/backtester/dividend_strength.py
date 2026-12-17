"""The seven dividend-strength rules of lecture 10, scored per decision date (no look-ahead)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

import numpy as np
import pandas as pd

_TOL = 1e-9


@dataclass(frozen=True)
class DividendStrength:
    """Result of the seven rules: `rules[i]` is rule `i + 1`; `score` = passed / 7 * 100."""

    rules: tuple[bool, ...]
    score: float


def regular_dividends(dividends: pd.Series) -> pd.Series:
    """Drop payments larger than 2.5 x the median of up to 8 previous kept payments (one-off specials)."""
    kept_dates, kept_values = [], []
    for ts, value in dividends.sort_index().items():
        previous = kept_values[-8:]
        if previous and value > 2.5 * float(np.median(previous)):
            continue
        kept_dates.append(ts)
        kept_values.append(float(value))
    return pd.Series(kept_values, index=pd.DatetimeIndex(kept_dates), dtype=float)


def _annual(regular: pd.Series, as_of: date) -> list[float]:
    """Annual DPS for complete calendar years before `as_of`; years without payments count as 0."""
    if regular.empty:
        return []
    last_year = as_of.year - 1
    counts = regular.groupby(regular.index.year).size()
    sums = regular.groupby(regular.index.year).sum()
    first = int(sums.index.min())
    # A first year with fewer payments than the next year was only partly covered: skip it.
    if first + 1 in counts.index and counts[first] < counts[first + 1]:
        first += 1
    if first > last_year:
        return []
    return [float(sums.get(y, 0.0)) for y in range(first, last_year + 1)]


def _slope(values: list[float]) -> float:
    return float(np.polyfit(np.arange(len(values)), values, 1)[0])


def _trailing_yield(regular: pd.Series, closes: pd.Series) -> pd.Series:
    """Trailing-365-day dividends divided by the close, for every close date."""
    ex = regular.index.values
    amounts = np.concatenate([[0.0], np.cumsum(regular.values)])
    days = closes.index.values
    hi = np.searchsorted(ex, days, side="right")
    lo = np.searchsorted(ex, days - np.timedelta64(365, "D"), side="right")
    return pd.Series((amounts[hi] - amounts[lo]) / closes.values, index=closes.index)


def _cagr(annual: list[float], years: int) -> float | None:
    if len(annual) <= years or annual[-1] <= 0 or annual[-1 - years] <= 0:
        return None
    return (annual[-1] / annual[-1 - years]) ** (1 / years) - 1


def assess(
    dividends: pd.Series,
    adjusted_close: pd.Series,
    earnings_by_year: dict[int, float],
    paid_by_year: dict[int, float],
    index_yield: float,
    as_of: date,
) -> DividendStrength:
    """Evaluate the seven rules; an uncomputable rule counts as failed.

    `earnings_by_year` is the base of the payout rule: free cash flow, or net income for sectors
    without a usable capex figure (banks, insurers, REITs).
    """
    if dividends.empty:
        return DividendStrength((False,) * 7, 0.0)
    cutoff = pd.Timestamp(as_of)
    regular = regular_dividends(dividends[dividends.index < cutoff])
    closes = adjusted_close[adjusted_close.index < cutoff]
    if regular.empty or closes.empty:
        return DividendStrength((False,) * 7, 0.0)

    annual = _annual(regular, as_of)
    changes = [b - a for a, b in zip(annual, annual[1:])]
    rates = [b / a - 1 for a, b in zip(annual, annual[1:]) if a > 0]
    all_rates_defined = len(rates) == len(changes)

    window_start = cutoff - pd.Timedelta(days=365)
    current_yield = float(regular[regular.index >= window_start].sum() / closes.iloc[-1])

    rule1 = len(annual) >= 6 and all(c > 0 for c in changes[-5:])
    rule2 = len(annual) >= 2 and all_rates_defined and all(r >= -0.005 for r in rates)
    rule3 = len(annual) >= 6 and all_rates_defined and _slope(rates[-5:]) >= -_TOL
    rule4 = 1.5 * index_yield <= current_yield <= 5 * index_yield

    dgr3, dgr5 = _cagr(annual, 3), _cagr(annual, 5)
    rule5 = dgr3 is not None and dgr5 is not None and current_yield + min(dgr3, dgr5) >= 0.09

    common = [y for y in sorted(set(earnings_by_year) & set(paid_by_year)) if y < as_of.year][-5:]
    rule6 = False
    if len(common) >= 3 and current_yield > 0 and all(earnings_by_year[y] > 0 for y in common):
        ratios = [paid_by_year[y] / earnings_by_year[y] for y in common]
        rule6 = ratios[-1] < 0.75 and _slope(ratios) <= _TOL

    rule7 = False
    recent = closes[closes.index >= cutoff - pd.DateOffset(years=5)]
    if len(recent) >= 252:
        rule7 = current_yield > float(_trailing_yield(regular, recent).mean())

    rules = (rule1, rule2, rule3, rule4, rule5, rule6, rule7)
    return DividendStrength(rules, sum(rules) / 7 * 100)
