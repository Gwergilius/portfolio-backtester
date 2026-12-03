# Lecture 9 homework: portfolio backtest (short design)

[Magyar változat](2026-12-03-lecture-09-backtest-design.hu.md) · Approved 2026-12-03 · Due 2026-12-10

**Intent:** backtest a self-chosen portfolio, compute the lecture 9 metrics, hand in a notebook and a templated PDF report. A thin slice of the [project](../../../specification.md); the simulator and metrics are reused in M2.

**Non-goals:** point-in-time universe (M1), whole shares, TBSZ rules, parameter optimisation, live trading.

## Decisions

- Portfolio: MSFT, AAPL, JNJ, PG, KO, JPM, V, HD, XOM, NEE. Data: Yahoo Finance, 2015 warm-up, evaluation 2016-01-01 to 2026-11-30.
- A fixed HUF 100,000 on the first trading day of each month, split into 10 equal per-stock sleeves; fractional shares; no rebalancing; a sleeve out of the market holds cash.
- Strategies: buy and hold, EMA 12/26, SMA 50/200, RSI 14 (enter < 30, exit > 70). Signal at the close, fill at the next open.
- Costs: conversion 0.5% on every buy, sale and dividend, slippage 0.05%, commission 0, dividend withholding 30%. The account is simulated in EUR; idle cash is EUR and earns nothing.
- Added 2026-12-03, second cost model shown side by side (IBKR): conversion 0.03%, USD 0.35 per order, at least HUF 2,000 a month with order fees counting toward it; applies to the stock strategies, SPY and T-bill, not to HU gov. Charts and the other tables keep the XTB-like model.
- Benchmarks: SPY bought monthly with the same costs; 13-week US T-bill (^IRX).
- Added 2026-12-03, `HU gov`: the money is already in HUF, so each deposit is held without conversion fee in government paper maturing on the last day; yield locked from the previous month-end MNB/ÁKK reference curve (`data/mnb_benchmark_yields.xls`), interpolated; simple up to one year, compounded above; valued in EUR at EURHUF=X, not repriced.
- Reporting currency EUR (EURUSD=X). In-sample 2016-2021, out-of-sample 2022-2026 (no parameter is fitted; lecture defaults).
- Metrics on time-weighted returns: CAGR, volatility, Sharpe, Sortino, max drawdown and duration, Calmar, win rate, profit factor, trades, exposure, XIRR, three geometric losses (lambda 1.5, divided by N).
- Extras: cost sensitivity; cross-check of one stock against Backtesting.py.
- Output: Hungarian and English notebooks with stored results; Hungarian and English PDF from one HTML template, printed by headless Edge.

## Approaches

| Approach | Trade-off | Decision |
|---|---|---|
| Own thin simulator | real portfolio with deposits, reusable; must be tested | chosen |
| Backtesting.py per stock | course tool, fast; no shared cash or deposits | cross-check only |
| M1 and M2 first | complete; too risky within a week | rejected |

**Limitation to state in the report:** the ten stocks were picked with today's knowledge (survivorship bias).
