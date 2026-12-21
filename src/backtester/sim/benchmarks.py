"""Benchmarks: B1 Hungarian discount treasury bill (DKJ), B2 USD T-bill and B3 an index ETF run."""
from __future__ import annotations

from dataclasses import replace

import numpy as np
import pandas as pd

from backtester.government import yield_at
from backtester.sim.config import RunConfig
from backtester.sim.data import FxRates
from backtester.sim.engine import ORDER_COLUMNS, TRADE_COLUMNS, RunResult, run_backtest


def deposit_schedule(days: pd.DatetimeIndex, initial_huf: float, monthly_huf: float) -> pd.Series:
    """HUF deposit per day: the initial amount on the first day, the monthly one on each later month's first day."""
    months = days.to_period("M")
    amounts = np.zeros(len(days))
    amounts[0] = initial_huf
    amounts[1:] = np.where(months[1:] != months[:-1], monthly_huf, 0.0)
    return pd.Series(amounts, index=days)


def _passive(value_eur: pd.Series, flows_eur: pd.Series) -> RunResult:
    """A result for a buy-and-accrue benchmark: no trades, orders or costs."""
    return RunResult(
        value_eur=value_eur, flows_eur=flows_eur, cash_eur=pd.Series(0.0, index=value_eur.index),
        costs_eur={"commission": 0.0, "fx": 0.0, "tbsz_fee": 0.0, "slippage": 0.0}, dividend_tax_eur=0.0,
        trades=pd.DataFrame(columns=TRADE_COLUMNS), orders=pd.DataFrame(columns=ORDER_COLUMNS), warnings=[],
    )


def dkj_result(deposits_huf: pd.Series, yields: pd.DataFrame, fx: FxRates) -> RunResult:
    """B1: every deposit buys a 12-month discount bill that is rolled at maturity; no fees, no conversion.

    The yield is the 1-year yield of the last curve published before the purchase (or roll) day. The source is
    the MNB benchmark yield file, the same as in the lecture 9 prototype, standing in for the ÁKK reference yield.
    Simple interest over the term, accruing geometrically day by day.
    """
    days = deposits_huf.index
    value_huf = np.zeros(len(days))
    for start, amount in deposits_huf[deposits_huf > 0].items():
        while start <= days[-1]:
            published = yields[yields.index < start]
            if published.empty:
                raise ValueError(f"no yield curve published before {start.date()}")
            factor = 1 + yield_at(published.iloc[-1], 1.0)
            maturity = start + pd.DateOffset(years=1)
            term = (maturity - start).days
            held = (days >= start) & (days < maturity)
            value_huf[held] += amount * factor ** ((days[held] - start).days.to_numpy() / term)
            amount, start = amount * factor, maturity
    eurhuf = fx.eurhuf.reindex(days, method="ffill")
    return _passive(pd.Series(value_huf, index=days) / eurhuf, deposits_huf / eurhuf)


def tbill_result(deposits_huf: pd.Series, tbill: pd.Series, fx: FxRates, fx_fee: float) -> RunResult:
    """B2: deposits converted to USD (with ``fx_fee``) accrue daily at ``1 + rate * days / 360``.

    The rate is the one published the day before, so no future rate is used.
    """
    days = deposits_huf.index
    eurusd = fx.eurusd.reindex(days, method="ffill")
    eurhuf = fx.eurhuf.reindex(days, method="ffill")
    usdhuf = (eurhuf / eurusd).to_numpy()
    rate = tbill.reindex(tbill.index.union(days)).ffill().reindex(days).shift(1).fillna(0.0).to_numpy()
    gap = np.diff(days.to_numpy().astype("datetime64[D]").astype(int), prepend=0)
    balance, usd = 0.0, np.zeros(len(days))
    for i, deposit in enumerate(deposits_huf.to_numpy()):
        balance = balance * (1 + rate[i] * gap[i] / 360) if i else 0.0
        balance += deposit / usdhuf[i] * (1 - fx_fee)
        usd[i] = balance
    return _passive(pd.Series(usd, index=days) / eurusd, deposits_huf / eurhuf)


def etf_result(bars: dict[str, pd.DataFrame], fx: FxRates, config: RunConfig, ticker: str = "SPY") -> RunResult:
    """B3: the engine with a single always-held name, no stop, no band and no weight limits.

    B3 buys fractional shares whatever the run's setting (specification 6). The ETF price already carries the expense ratio; its dividends carry the same withholding as the stocks.
    """
    single = replace(config, stop=None, band=None, max_weight=1.0, max_sector_weight=1.0, fractional=True)
    universe = {pd.Period(config.start, freq="M"): pd.Series({ticker: "ETF"}, dtype=object)}
    return run_backtest({ticker: bars[ticker]}, fx, universe, single)
