<!-- Hyperlinks -->
[spec]: specification.md
[plan-m1]: docs/superpowers/plans/2026-12-03-m1-data-and-universe.md
[plan-m2]: docs/superpowers/plans/2026-12-21-m2-simulator-and-benchmarks.md
[plan-m3]: docs/superpowers/plans/2026-12-21-m3-weighting-and-report.md
[report]: docs/report.md
[readme-hu]: README.hu.md
[sp500-repo]: https://github.com/fja05680/sp500
[project-doc]: docs/project-document.md

<!-- Image links -->

# Portfolio backtester

[Magyar változat][readme-hu]

Compares monthly-investment strategies on a point-in-time universe of US stocks, against government bills and an index ETF, with the costs and taxes of a Hungarian long-term investment account (TBSZ).

**Status:** the lecture 9 homework backtest is done ([homework](homework/lecture-09/README.md)), and so is the lecture 10 dividend screen ([homework](homework/lecture-10/README.md)); the M1 universe, the M2 simulator, benchmarks and metrics, and the M3 weighting methods, experiments and [report][report] are done (results below).

## Documents

- [Project document (status, schedule)][project-doc]
- [Project specification][spec]
- [M1 implementation plan: data and universe][plan-m1]
- [M2 implementation plan: simulator, benchmarks, metrics][plan-m2]

## Setup

Copy `.env.template` to `.env` and fill in the placeholders:

```powershell
Copy-Item .env.template .env
```

`.env` is git-ignored.

## Data checks

Spot-check of the S&P 500 membership history ([fja05680/sp500][sp500-repo], "Updated" file), 2026-12-17:

- `TSLA` is absent on 2020-12-01 and present on 2021-01-04.
- `FB` (today `META`) is present on 2018-01-02. Tickers are historical, so the renamed ticker appears under its old name.
- Each year-start list has 503-506 tickers (2017-2026).

Alpaca price and split check (paper account, SIP feed, raw bars), 2026-12-17:

- Daily bars start on 2016-01-04 and are unadjusted (`AAPL` close 105.35 on that day).
- Splits: `AAPL` 4.0 on 2020-08-31; `NVDA` 4.0 on 2021-07-20 and 10.0 on 2024-06-10.
- Removed tickers `TWTR`, `ATVI` and `SIVB` return bars that end at their last trading day (2022-10-27, 2023-10-13, 2023-03-09), so a missing recent price is detectable.

Hand check of the universe build, month 2019-01 (decision day 2019-01-02), 2026-12-17:

| Company | TTM net income | Equity | Last close | Compared with |
|---|---|---|---|---|
| `AMAT` (rank 1) | USD 3,313 M | USD 6,839 M | 32.74 | FY2018 10-K, filed 2018-12-13 (income statement and balance sheet); Yahoo close of 2018-12-31 |
| `ROST` (rank 3) | USD 1,596.5 M = FY2017 1,362.8 + 9 months 1,145.8 - prior 9 months 912.0 | USD 3,187.2 M | 83.20 | 10-K for FY2017 and 10-Q filed 2018-12-12; Yahoo close of 2018-12-31 |

All figures agree with the filings and the second price source.

Run `python -m backtester.cli build-universe --from 2017-01 --to 2026-11 --out output/full` (119 months, 60,008 member-months), 2026-12-17. No CIK overrides are added yet (see below).

| Rejection code | Member-months | Share |
|---|---|---|
| `no_cik` | 6,214 | 10.4% |
| `no_price` | 61 | 0.1% |
| `stale_price` | 0 | 0.0% |
| `missing_data` | 7,232 | 12.1% |
| any of the four | 13,507 | **22.5%** |

- Share by year: `no_cik` falls from 19.6% (2017) to 1.7% (2026); `missing_data` rises from 11.1% to 15.5%.
- Months below 25 selected companies: 0. At least 82 candidates pass the hard filters in every month, the universe is always 30.
- **The 5% limit is exceeded, so M2 waits for a decision.** Two causes:
  1. `no_cik` (132 distinct tickers, for example `AES`, `AVB`, `EA`, `EQR`, `BK`, `HOLX`, `MMC`, `K`): the SEC ticker file lists current tickers only. SEC's company search refuses automated requests, so there is no automatic source for the CIK of a delisted, renamed or taken-private company. An override applies to all months, so it fits only renamed tickers whose successor still files.
  2. `missing_data`: 35% of it is `Financials` and 16% `Real Estate`, whose cash flow statements have no capital expenditure tag, so free cash flow cannot be computed and the hard filter (FCF > 0) cannot be applied. The rest is mostly an outdated or absent debt tag.

CIK overrides (`config/cik_overrides.csv`, header `ticker,cik,note`), added 2026-12-17: 130 tickers of delisted, renamed or taken-private index members, each CIK checked against EDGAR (name, SIC and annual net income covering the membership period). A ticker may have several rows: the first is the primary CIK, the others are older or successor legal entities whose facts are merged (latest filing before the decision date wins; on equal dates the primary wins). Used for `WRK`, `PSKY`; `BHGE` stays single because the old Baker Hughes LLC filings report 0 shares on the cover page. Not resolvable: `FRC` and `SBNY` report to the FDIC, not the SEC.

Coverage re-measured after the overrides and an Alpaca dividend fallback (2026-12-17, same 60,008 member-months). Delisted tickers have no Yahoo history, so when yfinance has none the dividends come from Alpaca (history from 2016 only, split-adjusted; column `dividend_source`: yfinance 54,900, alpaca 4,937 member-months). Those companies stay candidates but score low on the history-hungry dividend rules in early months.

| Rejection code | Member-months | Share | Before |
|---|---|---|---|
| `no_cik` | 68 | 0.1% | 10.4% |
| `no_price` | 101 | 0.2% | 0.1% |
| `stale_price` | 2 | 0.0% | 0.0% |
| `missing_data` | 8,282 | 13.8% | 12.1% |
| any of the four | 8,453 | **14.1%** | 22.5% |

- By year: 14.7% (2017), 13.8%, 13.1%, 12.0%, 13.0%, 13.8%, 13.9%, 14.3%, 16.3%, 16.2% (2026). Months below 25 selected: 0; at least 90 candidates pass the hard filters in every month (median 128).
- **Still above the 5% limit.** `missing_data` is now the whole gap and is flat over time, so it is structural:
  - `Financials` and `Real Estate` (4,029 member-months, 6.7% of all): no capital expenditure tag, so FCF cannot be computed. Even a perfect fix elsewhere leaves this above 5%, so it needs a decision on the FCF filter for these sectors.
  - Other sectors (4,253 member-months, 7.1%): an outdated debt tag (1,302, e.g. `VRTX`, `ANET`; unsafe to read as zero debt because `F` looks the same), custom or missing capex tags (979, e.g. `NEE`, `DTE`), share counts only by class (238, `V`, `STZ`), and companies whose current CIK is a new holding company without history (about 450, e.g. `XOM`; fixable with more CIK overrides) or that are genuinely new (`GEV`, `SOLV`).


Coverage after switching `Financials` and `Real Estate` to net income instead of free cash flow (spec 4.2; 2026-12-17, same 60,008 member-months): `missing_data` 8.5% (was 13.8%), any of the four codes **8.8%** (was 14.1%; 22.5% at the first measurement). By year: 10.1% (2017), 9.1%, 8.8%, 7.8%, 7.7%, 8.1%, 8.4%, 8.8%, 9.8%, 9.7% (2026). Candidates passing the hard filters: at least 91 per month (median 134); selected below 25: none. Remaining `missing_data` (5,119): other sectors 4,253 (stale debt tag 1,302, custom or missing capex tags 979, class-only share counts 238, new holding-company CIKs about 450, genuinely new companies), `Real Estate` 504, `Financials` 362. **Still above the 5% limit**; note that 91% of `Real Estate` and 67% of `Financials` member-months fail the ROE > 15% filter anyway.

Predecessor symbols (`config/price_predecessors.csv`: APTV←DLPH, WYND←WYN, ANDV←TSO, AABA←YHOO, BHGE←BHI) fill the price history before a ticker rename; `no_price` fell from 0.17% to 0.09%, the total stays **7.8%**. Decision (2026-12-17): the 7.8% is accepted as the M1 coverage and no estimated debt tags are introduced, so the input data stay free of estimates. Not covered: IR and STI (ticker reuse by a different company), genuinely new spin-offs (CTVA, VLTO, SOLV, Q, FDXF, SATS).

After the CIK overrides for reorganized holding companies (multi-CIK merge keeps predecessor filings only from before the successor's first filing; 2026-12-17): `missing_data` 7.6%, any of the four codes **7.8%** (was 8.8%). Still above the 5% limit; the remaining gap is mostly stale debt tags and missing capex tags.

## M2 results: simulator, benchmarks, metrics

Command (needs `.env`, the M1 universe files in `output/full` and the cached data):

```powershell
python -m backtester.cli backtest --universe output/full --period test --out output/m2
python -m backtester.cli backtest --universe output/full --period heldout --out output/m2
```

Run on 2026-12-21. Every run starts with HUF 1,000,000 and **no monthly deposit** (the specification's default, so deposits do not distort the returns); the `-D` columns add HUF 100,000 a month. Weights are 1/N with the 15% cap (the M3 weighting methods follow below). Full tables, the orders of every run and the warnings are written to `output/m2` (git-ignored). Money is computed in EUR; the table shows HUF.

**Test years 2020-01-02 to 2025-12-31** (return = time-weighted, XIRR = money-weighted, per year):

| | P1 (10% stop) | P0 (no stop) | B1 DKJ | B2 USD bill | B3 SPY |
|---|---:|---:|---:|---:|---:|
| Final value, HUF | 1,452,026 | 2,000,327 | 1,325,668 | 1,314,496 | 2,286,807 |
| XIRR | 3.73% | 9.42% | 2.17% | 2.02% | 11.88% |
| Total return | 24.56% | 71.59% | 13.72% | 12.76% | 96.16% |
| Maximum drawdown | -27.39% | -33.07% | -21.46% | -13.58% | -33.40% |
| Average cash share | 16.78% | 0.87% | 0% | 0% | 0.11% |
| Fees, EUR (commission, conversion, TBSZ) | 587.31 | 425.81 | 0 | 0 | 381.75 |

With HUF 100,000 a month (total deposits HUF 8.1 M): P1-D 9,588,443, B1-D 10,001,240, B2-D 9,028,713, B3-D 13,495,386 (final HUF); XIRR 3.80%, 5.01%, 2.07%, 13.65%.

**Held-out year 2026-01-02 to 2026-12-15** (one year in one market regime: an example, not proof):

| | P1 | P0 | B1 | B2 | B3 | R1 replay |
|---|---:|---:|---:|---:|---:|---:|
| Final value, HUF | 1,039,823 | 1,007,962 | 1,057,073 | 1,083,373 | 1,038,919 | 999,133 |
| XIRR | 8.86% | 5.34% | 10.77% | 13.67% | 8.76% | 4.37% |
| Total return | 8.38% | 5.06% | 10.18% | 12.92% | 8.29% | 4.14% |
| Maximum drawdown | -5.15% | -7.21% | -5.10% | -3.29% | -9.96% | -18.86% |

The partner statement's actual result is -1.05% (EUR, same year). The R1 column replays the statement's holdings as a fixed portfolio with our costs and dividends, so only the total return is comparable and the gap to the actual figure is expected.

What the first numbers say, and what they do not:

- The 10% trailing stop cost return in the test years (P1 +24.6% against P0 +71.6%): 751 trades against 91, and 17% of the money idle on average. It cut the drawdown only from -33% to -27%. Neither beat SPY.
- The TBSZ monthly fee (HUF 2,000) is large next to a HUF 1 M account: about EUR 382 in six years for B3 alone (B1 and B2 carry no fee).
- Provisional until reviewed: the slippage of 0.05% is an assumption of the plan; the R1 ticker mapping (`config/partner_reference_tickers.csv`, with ETF proxies) is a draft that the user must verify; the M2 table uses 1/N weights (the M3 methods are below); the M1 universe has known coverage gaps (see the data checks above).
- Data sources that differ from the specification: the ECB file served here ended in 2010, so EUR/USD and EUR/HUF come from Yahoo; FRED refused the download, so the 3-month bill rate comes from Yahoo `^IRX`; B1 uses the MNB yield file instead of the ÁKK reference yield. Cached prices and dividends were refreshed to 2026-12-15 for the held-out run (41 tickers); splits were not.
- A stopped stock is bought back on the next decision day from its own sale proceeds; these rebuys are not counted in the limit of 3 buys a month (decided by the user and written into the specification).
- B2 accrues the 3-month bill's discount rate on a 360-day basis, which slightly understates its yield.
- Warnings: the runs produced no warnings (`warnings_*.txt` are empty).

M2 acceptance (specification chapter 11): the hand-computed example matches (`tests/test_sim_engine_core.py`), stop and rebalancing are tested (`tests/test_sim_engine_stop.py`, `tests/test_sim_engine_portfolio.py`), and P1 and the benchmarks are in one table with the same metrics.

## M3 results: weighting methods, experiments, report

Plan: [M3][plan-m3]. Full text with tables and charts: the [report][report].

```powershell
python -m backtester.cli experiments --universe output/full --period test --out output/m3
python -m backtester.cli experiments --universe output/full --period heldout --out output/m3   # once, after the test years
python -m backtester.cli report --folder output/m3
```

Six weighting methods (1/N, inverse volatility, HRP, minimum variance, max Sharpe, Michaud) from the last 3 years of returns, and a selection rule: a method is used only if it beats 1/N on the last year of the window. 22 variants on the test years (one dimension at a time) and 7 on the held-out year.

| Total return | Test years 2020-2025 | Held-out year 2026 |
|---|---:|---:|
| Base (selection rule, 10% stop) | 23.90% | 8.38% |
| 1/N | 24.56% | 8.38% |
| Minimum variance | 26.43% | 21.11% |
| HRP | 14.75% | 13.10% |
| B3 SPY | 96.16% | 8.29% |

- No weighting method clearly beat 1/N; the ranking of the methods reversed between the test years and the held-out year.
- The trailing stop matters most: 5% +0.2%, 10% +23.9%, 20% +56.1%, none +60.0% (test years). Whole shares only: -5.3% (71% idle cash at this account size).
- No variant beats B3 on the test years, so by the specification's go-live conditions the money goes into the ETF and the system stays in paper mode.

## Disclaimer

A learning project. Not investment or tax advice.
