<!-- Hyperlinks -->
[spec]: specification.md
[plan-m1]: docs/superpowers/plans/2026-12-03-m1-data-and-universe.md
[readme-hu]: README.hu.md
[sp500-repo]: https://github.com/fja05680/sp500
[project-doc]: docs/project-document.md

<!-- Image links -->

# Portfolio backtester

[Magyar változat][readme-hu]

Compares monthly-investment strategies on a point-in-time universe of US stocks, against government bills and an index ETF, with the costs and taxes of a Hungarian long-term investment account (TBSZ).

**Status:** the lecture 9 homework backtest is done ([homework](homework/lecture-09/README.md)), and so is the lecture 10 dividend screen ([homework](homework/lecture-10/README.md)); the M1 universe is planned.

## Documents

- [Project document (status, schedule)][project-doc]
- [Project specification][spec]
- [M1 implementation plan: data and universe][plan-m1]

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

## Disclaimer

A learning project. Not investment or tax advice.
