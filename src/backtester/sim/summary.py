"""Metrics of one simulation run, computed with the same functions for every strategy and benchmark."""
from __future__ import annotations

import math

import pandas as pd

from backtester.metrics import geometric_losses, performance, trade_stats, twr_returns, xirr
from backtester.sim.engine import RunResult

ROWS = [
    "final_value_eur", "final_value_huf", "total_deposits_eur", "total_fees_eur", "slippage_eur", "dividend_tax_eur",
    "xirr", "total_return", "cagr", "volatility", "sharpe", "sortino", "max_drawdown", "max_drawdown_days", "calmar",
    "trades", "win_rate", "profit_factor", "avg_cash_share", "geo_raw", "geo_binary", "geo_duration",
]


def equity_curve(result: RunResult) -> pd.Series:
    """Growth of one unit under the time-weighted return, independent of deposits."""
    return (1 + twr_returns(result.value_eur, result.flows_eur)).cumprod()


def summarise(result: RunResult, eurhuf_last: float, rf_annual: float, bench_equity: pd.Series | None = None) -> dict:
    """Value, cost, return, risk and trade metrics of a run; ``geo_*`` losses when a benchmark curve is given."""
    final = float(result.value_eur.iloc[-1])
    returns = twr_returns(result.value_eur, result.flows_eur)
    summary = {
        "final_value_eur": final,
        "final_value_huf": final * eurhuf_last,
        "total_deposits_eur": float(result.flows_eur.sum()),
        "total_fees_eur": result.costs_eur["commission"] + result.costs_eur["fx"] + result.costs_eur["tbsz_fee"],
        "slippage_eur": result.costs_eur["slippage"],
        "dividend_tax_eur": result.dividend_tax_eur,
        "xirr": _xirr(result),
        **performance(returns, rf_annual),
        **trade_stats(result.trades),
        "avg_cash_share": float((result.cash_eur / result.value_eur).mean()),
    }
    if bench_equity is not None:
        curve = equity_curve(result)
        summary.update(geometric_losses(curve, bench_equity.reindex(curve.index, method="ffill")))
    return summary


def _xirr(result: RunResult) -> float:
    deposits = -result.flows_eur[result.flows_eur > 0]
    flows = pd.concat([deposits, pd.Series([result.value_eur.iloc[-1]], index=result.value_eur.index[-1:])])
    flows = flows.groupby(level=0).sum().sort_index()
    if deposits.empty or len(flows) < 2:
        return math.nan
    return xirr(flows)


def compare(summaries: dict[str, dict]) -> pd.DataFrame:
    """One column per run, one row per metric, in a fixed order."""
    return pd.DataFrame({name: pd.Series(values) for name, values in summaries.items()}).reindex(ROWS)
