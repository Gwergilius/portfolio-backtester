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

## Disclaimer

A learning project. Not investment or tax advice.
