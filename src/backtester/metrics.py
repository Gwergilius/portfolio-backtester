"""The lecture 9 performance metrics."""

import math

import numpy as np
import pandas as pd

TRADING_DAYS = 252


def twr_returns(value: pd.Series, deposit: pd.Series) -> pd.Series:
    """Daily time-weighted returns; a deposit counts as capital added before the day."""
    base = value.shift(1, fill_value=0.0) + deposit
    return (value / base.where(base > 0) - 1).fillna(0.0)


def performance(returns: pd.Series, rf_annual: float) -> dict:
    """Return, risk and risk-adjusted metrics of a daily return series."""
    equity = (1 + returns).cumprod()
    peak = equity.cummax().clip(lower=1.0)
    drawdown = equity / peak - 1
    cagr = equity.iloc[-1] ** (TRADING_DAYS / len(returns)) - 1
    volatility = returns.std() * math.sqrt(TRADING_DAYS)
    downside = math.sqrt((returns.clip(upper=0) ** 2).mean()) * math.sqrt(TRADING_DAYS)
    max_drawdown = drawdown.min()
    return {
        "total_return": equity.iloc[-1] - 1,
        "cagr": cagr,
        "volatility": volatility,
        "sharpe": _ratio(cagr - rf_annual, volatility),
        "sortino": _ratio(cagr - rf_annual, downside),
        "max_drawdown": max_drawdown,
        "max_drawdown_days": _longest_under_water(drawdown),
        "calmar": _ratio(cagr, abs(max_drawdown)),
    }


def _ratio(numerator: float, denominator: float) -> float:
    return numerator / denominator if denominator > 1e-12 else math.nan


def _longest_under_water(drawdown: pd.Series) -> int:
    """Longest stretch in calendar days from the last peak to a day still below it."""
    longest, peak_day = 0, drawdown.index[0]
    for day, value in drawdown.items():
        if value < -1e-12:
            longest = max(longest, (day - peak_day).days)
        else:
            peak_day = day
    return longest


def trade_stats(trades: pd.DataFrame) -> dict:
    """Trade count, win rate and profit factor."""
    profit = trades["proceeds"] - trades["cost"]
    gains = profit[profit > 0].sum()
    losses = -profit[profit < 0].sum()
    if losses > 0:
        profit_factor = gains / losses
    else:
        profit_factor = math.inf if gains > 0 else math.nan
    return {
        "trades": len(trades),
        "win_rate": (profit > 0).mean() if len(trades) else math.nan,
        "profit_factor": profit_factor,
    }


def xirr(flows: pd.Series) -> float:
    """Money-weighted annual return: negative flows are deposits, positive ones payouts."""
    years = np.array([(day - flows.index[0]).days / 365 for day in flows.index])
    amounts = flows.to_numpy(dtype=float)
    low, high = -0.99, 10.0
    for _ in range(200):
        middle = (low + high) / 2
        if np.sum(amounts / (1 + middle) ** years) > 0:
            low = middle
        else:
            high = middle
    return middle


def geometric_losses(equity: pd.Series, bench: pd.Series, lam: float = 1.5) -> dict:
    """Area-based comparison with a benchmark, both rebased to 100, divided by length."""
    delta = equity / equity.iloc[0] * 100 - bench / bench.iloc[0] * 100
    above = delta[delta > 0].sum()
    below = -delta[delta < 0].sum()
    count = len(delta)
    return {
        "geo_raw": delta.sum() / count,
        "geo_binary": (above - lam * below) / count,
        "geo_duration": ((delta > 0).mean() * above - lam * below) / count,
    }
