# Lecture 10 homework: rating dividend stocks

[Magyar változat][hu]

<!-- Links -->
[hu]: 2026-12-08-lecture-10-dividend-screen-design.hu.md
[plan]: ../plans/2026-12-08-lecture-10-dividend-screen.md
[project]: ../../../specification.md
[multpl]: https://www.multpl.com/s-p-500-dividend-yield

Status: **approved, implemented**. Related: [task plan][plan].

## 1. Goal

Assignment: "rate 3 dividend stocks with the filters learned". We apply the seven filters of lecture 10 to three stocks and give each a justified rating. The filter code will also serve the "dividend strength" score of the [main project][project].

The method follows the class material: the `dividend growth analysis.ipynb` notebook and the `MSFT_osztalek_7_szabaly_cheatsheet.pdf` summary.

## 2. What is handed in

In `homework/lecture-10/`, following lecture 9, in Hungarian and English:

- a **PDF report** (5 pages),
- an **executed notebook** with the same numbers and the filter code,
- a README on how to rebuild.

Report structure:

1. **Scoreboard:** 3 tickers × 7 filters (pass / fail), score (x/7), rating.
2. **Method and data sources:** exact filter definitions, data date.
3. **One page per stock, modelled on the class cheatsheet:** header (price, last dividend, forward yield, S&P yield, data date); filter table (measured value, threshold, result); x/7 and interpretation; three charts (annual dividend, FCF payout with the 75% line, yield with its 5-year average, minimum and maximum).
4. **Own threshold for filter 5** (the lecture's second optional task), with reasoning.
5. **Sensitivity:** filter 5 at 8 / 9 / 10% and the own threshold; payout limit 60 / 75 / 90%.
6. **Data pitfalls, limits,** "not investment advice".

## 3. The three stocks (proposal)

| Ticker | Sector | Why it is interesting |
|---|---|---|
| MCD | restaurants | long unbroken record; the probe suggests it may pass |
| KO | consumer staples | Dividend King, but one-off items distort its FCF |
| VZ | telecom | high yield, slow growth: a yield-trap test |

MSFT was the class example, so it is left out. Tickers can be changed in the configuration, but the written justification must then be rewritten. No REITs (they need FFO).

## 4. Exact filter definitions

| # | Passes when | Note |
|---|---|---|
| 1 | the annual dividend rose in each of the last 5 completed years | 2021–2025 |
| 2 | the annual total fell in none of the last 20 completed years (2006–2025) | the notebook's window; older cuts are information only |
| 3 | the slope of a line fitted to the last 5 annual growth rates is ≥ 0 | 1, 3, 5-year DGR shown beside it |
| 4 | **forward** yield ∈ [1.5×; 5×] the S&P 500 yield | the cheatsheet's method, see below |
| 5 | **forward** yield + min(3-year DGR, 5-year DGR) ≥ 9% | the lecture formula |
| 6 | FCF payout < 75% **and** its slope ≤ 0 | multi-year average for volatile FCF (std/mean > 25% or FCF ≤ 0) |
| 7 | today's TTM yield > its 5-year daily average | min, max, percentile shown beside it |

**Annual dividend:** the total paid in the calendar year, as in class. A year without payment counts as 0 (the class notebook skips such a year, which is why 2025 is missing in its INTC output). A special dividend is removed as an exception listed with its reason in the configuration, like MSFT's $3 in 2004.

**Per-payment check:** the notebook runs this too. It is information only, because a change of payment frequency gives a false signal: MCD paid annually until 2007, so 2008 looks like a "cut".

**Filter 4, forward or trailing?** Slide 20 asks for the same method on both sides and multpl publishes a trailing yield. The cheatsheet nevertheless uses the forward yield; we follow it, and the report notes if the trailing yield would change the result.

**Rating** (slide 26):

| Result | Rating |
|---|---|
| all quality (1, 2, 3, 6) and valuation (4, 5, 7) filters pass | **Buy candidate** |
| quality passes, valuation incomplete | **Watchlist** |
| any quality filter fails | **Rejected** (if filter 7 passes: "possible yield trap") |

Filter results follow the rule literally. A borderline failure (e.g. a barely negative slope) is noted in the text, but the result is not changed.

## 5. Own threshold for filter 5 (proposal)

**Threshold = 10-year US Treasury yield + 4.5 percentage points** of risk premium, so it follows the market environment (the open question of slide 23). The 4.5 points are an assumption and are therefore part of the sensitivity check.

## 6. Data

- Prices, dividends, annual cash flow: Yahoo Finance (cash flow covers only about 4–5 years).
- S&P 500 yield: the class source is [multpl.com][multpl], but on 2026-12-08 **its server refuses connections** (tried from three places). If the download fails, an estimate is used: **the trailing yield of the SPY ETF + 0.09 percentage points** of expense ratio. For 2026-09-29 this gives 1.08%, against 1.06% from multpl in the cheatsheet. The report states the source used and which filter 4 result would flip within ±0.05 points.
- 10-year yield: Yahoo `^TNX`.
- Reference date: 2026-12-07 (the last closed trading day). Data is downloaded once and cached, so results are reproducible.
- Check: for MSFT with data of 2026-09-29 and an S&P yield of 1.06%, the code must reproduce the cheatsheet's 4/7.

## 7. Approaches

| | Solution | Trade-off |
|---|---|---|
| A | one self-contained notebook | quick, but untested and not reusable |
| **B (recommended)** | module in `src/backtester` with tests, notebook + PDF | more work, but feeds the main project |
| C | table and text only | least work, but shows no code |

## 8. Out of scope

- G6 bonus (price standard-deviation bands), weighted scoring, screening the whole S&P 500.
- Business model, debt level, competitive advantage (named among the limits).
- Non-quarterly payers and REITs.
