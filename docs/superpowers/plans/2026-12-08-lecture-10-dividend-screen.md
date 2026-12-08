# Task plan: lecture 10 dividend screen

[Magyar változat][hu]

<!-- Links -->
[hu]: 2026-12-08-lecture-10-dividend-screen.hu.md
[spec]: ../specs/2026-12-08-lecture-10-dividend-screen-design.md

Based on the [specification][spec]. Work happens on branch `feature/lecture-10-dividend-screen`. The filters are written test-first (pytest).

| # | Task | Files | Done when |
|---|---|---|---|
| 1 | **Configuration and data loading:** tickers, reference date, thresholds; download and cache prices, dividends, cash flow, `^TNX`, S&P yield (multpl, with the SPY estimate as fallback) | `config/lecture10.yaml`, `src/backtester/dividend_data.py` | a second run gives the same data without network |
| 2 | **Annual dividend and DGR:** annual total, exception list, empty year = 0, 1/3/5-year DGR | `src/backtester/dividend_screen.py`, `tests/test_dividend_screen.py` | tests cover a special dividend, a year without payment, a frequency change and the slide example ($1.00 → $1.61 ≈ 10%) |
| 3 | **Seven filters and rating** | same | each filter has a passing, failing and boundary test |
| 4 | **Verification:** MSFT with data of 2026-09-29 against the cheatsheet; spot-check of the three tickers against an independent source (company IR page or 10-K) | – | MSFT's 4/7 is reproduced, every difference is explained |
| 5 | **Sensitivity and own threshold** | `dividend_screen.py` | tables for 8/9/10%, the own threshold and 60/75/90% exist |
| 6 | **Tables, charts, texts** (HU, EN); conclusions are guarded by a check, as in lecture 9 | `src/backtester/dividend_report.py`, `templates/dividend_report.html.j2` | the build fails if the data no longer supports the text |
| 7 | **Build the hand-in** | `homework/lecture-10/` (`build.py`, notebook, PDF, README) | one command produces both languages |
| 8 | **Final check:** full test run, page-by-page PDF review, links | – | `pytest` is green, the PDF reads well |

Reused: `report.write_pdf`, `charts.to_svg`, `market.default_cache_dir`.

**Your part:** approve the specification; read the finished report (the justification of the ratings is your submission), then hand it in.

**Risks:** Yahoo's cash flow history is short, so the trend in filter 6 is weak evidence; Yahoo row names may change (a missing field raises an error rather than being skipped).
