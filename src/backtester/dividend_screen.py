"""The seven dividend filters of lecture 10, as pure functions."""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from backtester.dividend_data import StockData

QUALITY, VALUATION = (1, 2, 3, 6), (4, 5, 7)
EPSILON = 1e-9  # rounding noise of split-adjusted amounts and fitted slopes


@dataclass(frozen=True)
class Rule:
    """Outcome of one filter with the measured values behind it."""

    number: int
    passed: bool
    values: dict


def annual_dividends(dividends: pd.Series, as_of: pd.Timestamp, exclude=()) -> pd.Series:
    """Calendar-year totals of the completed years; a year without payment is 0."""
    regular = dividends.drop(pd.to_datetime(list(exclude)), errors="ignore")
    regular = regular[regular.index.year < as_of.year]
    totals = regular.groupby(regular.index.year).sum()
    return totals.reindex(range(totals.index.min(), as_of.year), fill_value=0.0)


def growth(annual: pd.Series) -> pd.Series:
    """Yearly growth rates; undefined after a year without payment."""
    return (annual / annual.shift().where(lambda s: s > 0) - 1).iloc[1:]


def dgr(annual: pd.Series, n: int) -> float:
    """Compound annual dividend growth over the last ``n`` years."""
    if len(annual) <= n or annual.iloc[-1 - n] <= 0:
        return np.nan
    return float((annual.iloc[-1] / annual.iloc[-1 - n]) ** (1 / n) - 1)


def _slope(values: pd.Series) -> float:
    """Slope of a straight line fitted to equally spaced values."""
    if len(values) < 2 or not np.isfinite(values).all():
        return np.nan
    return float(np.polyfit(np.arange(len(values)), values.to_numpy(float), 1)[0])


def rule1(annual: pd.Series, n: int = 5) -> Rule:
    """The dividend rose in each of the last ``n`` completed years."""
    last = growth(annual).tail(n)
    increases = int((last > EPSILON).sum())
    return Rule(1, increases == n, {"growth": last, "increases": increases})


def rule2(annual: pd.Series, window: int = 20) -> Rule:
    """No cut in the last ``window`` years; older cuts are only reported."""
    changes = growth(annual)
    recent, older = changes.tail(window), changes.iloc[:-window]
    cuts = [int(year) for year in recent.index[recent < -EPSILON]]
    values = {
        "cuts": cuts,
        "older_cuts": [int(year) for year in older.index[older < -EPSILON]],
        "lowest": float(recent.min()),
        "first_year": int(recent.index[0]),
    }
    return Rule(2, not cuts, values)


def rule3(annual: pd.Series, n: int = 5) -> Rule:
    """The trend of the last ``n`` growth rates is not falling."""
    last = growth(annual).tail(n)
    slope = _slope(last) if len(last) == n else np.nan
    values = {"slope": slope, "dgr1": dgr(annual, 1), "dgr3": dgr(annual, 3), "dgr5": dgr(annual, 5)}
    return Rule(3, bool(slope >= -EPSILON), values)


def rule4(stock_yield: float, sp500_yield: float, band: tuple[float, float] = (1.5, 5.0)) -> Rule:
    """The yield is within the band of multiples of the index yield."""
    low, high = band[0] * sp500_yield, band[1] * sp500_yield
    passed = low - EPSILON <= stock_yield <= high + EPSILON
    return Rule(4, passed, {"yield": stock_yield, "ratio": stock_yield / sp500_yield, "low": low, "high": high})


def rule5(stock_yield: float, dgr3: float, dgr5: float, threshold: float = 0.09) -> Rule:
    """Starting yield plus the smaller growth rate reaches the threshold."""
    growth_estimate = np.nan if np.isnan(dgr3) or np.isnan(dgr5) else min(dgr3, dgr5)
    expected = stock_yield + growth_estimate
    return Rule(5, bool(expected >= threshold - EPSILON), {"expected": expected, "growth": growth_estimate, "threshold": threshold})


def rule6(cashflow: pd.DataFrame, limit: float = 0.75) -> Rule:
    """Payout of free cash flow is below the limit and not trending up."""
    fcf, paid = cashflow["fcf"], cashflow["dividends_paid"]
    yearly = paid / fcf.where(fcf > 0)
    pooled = bool((fcf <= 0).any() or fcf.std() / fcf.mean() > 0.25)
    if pooled:
        level = float(paid.sum() / fcf.sum()) if fcf.sum() > 0 else np.inf
    else:
        level = float(yearly.iloc[-1])
    slope = _slope(yearly)
    values = {"level": level, "latest": float(yearly.iloc[-1]), "pooled": pooled, "slope": slope, "yearly": yearly, "limit": limit}
    return Rule(6, bool(level < limit and slope <= EPSILON), values)


def rule7(history: pd.Series, days: int = 5 * 252) -> Rule:
    """Today's yield is above its five-year daily average."""
    window = history.tail(days)
    current = float(window.iloc[-1])
    values = {
        "current": current,
        "mean": float(window.mean()),
        "min": float(window.min()),
        "max": float(window.max()),
        "percentile": float((window <= current).mean()),
        "history": window,
    }
    return Rule(7, current > values["mean"], values)


def rate(rules: list[Rule]) -> tuple[str, bool]:
    """``buy``, ``watch`` or ``reject``, and whether a rejected stock looks like a yield trap."""
    passed = {rule.number: rule.passed for rule in rules}
    if not all(passed[number] for number in QUALITY):
        return "reject", passed[7]
    return ("buy" if all(passed[number] for number in VALUATION) else "watch"), False


def forward_yield(dividends: pd.Series, price: float, as_of: pd.Timestamp) -> float:
    """Last quarterly payment times four over the price; zero once payments stop."""
    recent = dividends[(dividends.index <= as_of) & (dividends.index > as_of - pd.Timedelta(days=200))]
    return float(recent.iloc[-1] * 4 / price) if len(recent) else 0.0


def yield_history(dividends: pd.Series, prices: pd.Series) -> pd.Series:
    """Daily trailing yield: the sum of the last four payments over the close."""
    trailing = dividends.rolling(4).sum().dropna().reindex(prices.index, method="ffill")
    return (trailing / prices).dropna()


@dataclass(frozen=True)
class Screen:
    """All seven filters of one stock with the numbers shown in its report header."""

    ticker: str
    price: float
    price_date: pd.Timestamp
    last_dividend: float
    forward_yield: float
    trailing_yield: float
    sp500_yield: float
    rules: list[Rule]
    rating: str
    trap: bool
    annual: pd.Series
    payment_cuts: pd.Series
    trailing_rule4: Rule  # filter 4 recomputed with the trailing yield
    flips: bool  # filter 4 would change within the margin of the index yield
    excluded: list[str]

    @property
    def score(self) -> int:
        """Number of filters passed."""
        return sum(rule.passed for rule in self.rules)


def screen(stock: StockData, as_of: pd.Timestamp, sp500_yield: float, thresholds: dict, exclude=()) -> Screen:
    """Apply the seven filters to one stock on the reference date."""
    prices = stock.prices[stock.prices.index <= as_of]
    dividends = stock.dividends[stock.dividends.index <= as_of].drop(pd.to_datetime(list(exclude)), errors="ignore")
    price = float(prices.iloc[-1])
    annual = annual_dividends(dividends, as_of)
    forward = forward_yield(dividends, price, as_of)
    history = yield_history(dividends, prices)
    trailing = float(history.iloc[-1])
    band, margin = tuple(thresholds["band"]), thresholds["flip_margin"]
    trend = rule3(annual)
    fourth = rule4(forward, sp500_yield, band)
    rules = [
        rule1(annual),
        rule2(annual),
        trend,
        fourth,
        rule5(forward, trend.values["dgr3"], trend.values["dgr5"], thresholds["total_return"]),
        rule6(stock.cashflow[stock.cashflow.index <= as_of], thresholds["payout_limit"]),
        rule7(history),
    ]
    rating, trap = rate(rules)
    recent = dividends[dividends.index.year >= as_of.year - 20]
    return Screen(
        ticker=stock.ticker,
        price=price,
        price_date=prices.index[-1],
        last_dividend=float(dividends.iloc[-1]),
        forward_yield=forward,
        trailing_yield=trailing,
        sp500_yield=sp500_yield,
        rules=rules,
        rating=rating,
        trap=trap,
        annual=annual,
        payment_cuts=recent[recent.diff() < -EPSILON],
        trailing_rule4=rule4(trailing, sp500_yield, band),
        flips=any(rule4(forward, sp500_yield + shift, band).passed != fourth.passed for shift in (-margin, margin)),
        excluded=[str(day) for day in exclude],
    )


def adjust_fcf(cashflow: pd.DataFrame, one_offs: dict[int, float]) -> pd.DataFrame:
    """Free cash flow with one-off payments added back, by fiscal year."""
    adjusted = cashflow.copy()
    adjusted["fcf"] += [one_offs.get(day.year, 0.0) for day in adjusted.index]
    return adjusted


def sensitivity(screens: list[Screen], totals: list[float], limits: list[float]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Pass or fail of filters 5 and 6 at other thresholds (rows) for each stock (columns)."""
    total = {s.ticker: [bool(s.rules[4].values["expected"] >= t - EPSILON) for t in totals] for s in screens}
    payout = {}
    for s in screens:
        values = s.rules[5].values
        payout[s.ticker] = [bool(values["level"] < limit and values["slope"] <= EPSILON) for limit in limits]
    return pd.DataFrame(total, index=totals), pd.DataFrame(payout, index=limits)
