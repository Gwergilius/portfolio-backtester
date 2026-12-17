<!-- Hyperlinks -->
[spec]: specification.md
[plan-m1]: docs/superpowers/plans/2026-12-03-m1-data-and-universe.md
[readme-hu]: README.hu.md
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

## Disclaimer

A learning project. Not investment or tax advice.
