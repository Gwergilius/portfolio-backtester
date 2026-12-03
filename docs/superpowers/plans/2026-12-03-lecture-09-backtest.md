# Lecture 9 Backtest Implementation Plan

[Magyar változat](2026-12-03-lecture-09-backtest.hu.md)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans. Steps use checkbox syntax.

**Goal:** notebook and PDF report for the lecture 9 homework.

**Architecture:** pure modules (signals, simulator, metrics) tested offline; one `study` module runs all experiments; notebook and report only present its result.

**Tech Stack:** Python 3.13, pandas, NumPy, matplotlib, yfinance, Jinja2, nbformat, nbclient, Backtesting.py, pytest, headless Edge.

**Spec:** [design](../specs/2026-12-03-lecture-09-backtest-design.md)

## Global Constraints

- All values in the design's Decisions list apply verbatim.
- Code in English; docstrings on public items. Documents in English and Hungarian.
- Tests offline. No look-ahead: a fill at day t uses signals from t-1 or earlier.
- Cache outside Google Drive (`BACKTESTER_DATA_DIR`, default `%LOCALAPPDATA%/portfolio-backtester/data`).

## Review Focus

1. Deposits must not count as returns (TWR) - test in Task 2.
2. A signal must never fill on its own day - test in Task 1.
3. Dividend only on shares held before the ex-date - test in Task 1.
4. A strategy with no trades or no losses must not crash the metrics - test in Task 2.
5. Splits must not be applied twice (Yahoo prices are split-adjusted) - the simulator has no split logic.

---

### Task 1: signals and simulator

**Files:** `pyproject.toml`, `src/backtester/{__init__,signals,simulator}.py`, `tests/test_simulator.py`

**Interfaces:** `signals.buy_and_hold|ema_cross|sma_cross|rsi_reversion(close: Series) -> Series[bool]` (position wanted after that close);
`simulate(bars: dict[str, DataFrame[Open, Close, Dividends]], wanted: dict[str, Series], deposits: Series, costs: Costs) -> Result(value, deposit, invested, fees, dividend_tax, trades)`; values in USD.

- [ ] Failing tests: next-open fill; no dividend when bought on the ex-date; costs reduce value; sleeves split deposits equally; truncating the future leaves the past unchanged.
- [ ] Implement; tests pass; commit.

### Task 2: metrics

**Files:** `src/backtester/metrics.py`, `tests/test_metrics.py`

**Interfaces:** `twr_returns(value, deposit) -> Series`; `performance(returns, rf_annual) -> dict`; `trade_stats(trades) -> dict`; `xirr(flows: Series) -> float`; `geometric_losses(equity, bench, lam=1.5) -> dict`.

- [ ] Failing tests with hand-computed values; implement; tests pass; commit.

### Task 3: data and study

**Files:** `src/backtester/{market,study}.py`, `config/lecture09.yaml`, `tests/test_study.py`

**Interfaces:** `load_market(config, cache_dir) -> Market(bars, eurusd, tbill)`; `run_study(market, config) -> Study(equity, summary, periods, costs, crosscheck, ...)`, reported in EUR.

- [ ] Failing test on synthetic market (flat prices lose exactly the costs); implement; run on real data; commit.

### Task 4: charts, notebooks, PDF

**Files:** `src/backtester/{charts,texts,report}.py`, `templates/report.html.j2`, `homework/lecture-09/{build.py,README.md,README.hu.md}` and generated `.ipynb` / `.pdf`

- [ ] Build both notebooks (executed) and both PDFs with one command; look at every PDF page; write conclusions from the actual numbers; commit.
