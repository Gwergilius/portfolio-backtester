<!-- Hyperlinks -->
[hu]: project-document.hu.md
[spec]: ../specification.md
[readme]: ../README.md
[plan-m1]: superpowers/plans/2026-12-03-m1-data-and-universe.md
[hw9-report]: ../homework/lecture-09/report.pdf
[hw9-config]: ../config/lecture09.yaml
[hw10-report]: ../homework/lecture-10/report.pdf
[hw10-config]: ../config/lecture10.yaml
[partner]: ../data/partner_reference_holdings.csv
[partner-summary]: ../data/partner_reference_summary.csv

<!-- Image links -->

# Project document: Portfolio backtester

[Magyar verzió][hu]

| | |
|---|---|
| Based on | Lecture 11, "Your own project" (slides 54–57): template, schedule, next step |
| Status as of | 2026-12-22 |
| Detailed description | [Project specification][spec] (approved 2026-12-03) |
| Short status | M1–M3 are done and reported ([report](report.md)); no variant beats the S&P 500 ETF, so the system stays in paper mode. M4–M5 are not pursued (section 11) |

## 1. In one sentence

If I invest a fixed HUF 100,000 a month in US stocks, in a TBSZ account at Interactive Brokers, which rule set gives a better result after costs and taxes than government paper and than an S&P 500 index ETF?

The **benchmark proposal** (following the three-sentence recipe of the lecture):

1. The strategy buys US stocks monthly, so the simplest alternative is the same monthly deposit into an S&P 500 ETF (**B3**). This is the real bar.
2. Two risk-free comparisons next to it: Hungarian government paper bought directly with forints (**B1**) and a short US Treasury bill (**B2**). Their difference shows the currency effect.
3. Rejected candidate: the Nasdaq-100 (QQQ), because its technology tilt is a different risk from the strategy's.

## 2. The six pillars: where we stand

| Pillar | Status | What exists | What is missing |
|---|---|---|---|
| 1. Introduction | partial | draft of the 5 questions below (section 4) | the final short cover page |
| 2. Backtest | prototype done | 2016–2026 (10+ years), with costs, two cost models | the real, monthly rebuilt universe |
| 3. Benchmark | done in the prototype | SPY, 13-week T-bill, Hungarian government paper, with justification | justification in the final text |
| 4. Investment mode | partial | fixed HUF 100,000 monthly, XIRR and time-weighted return | no lump sum vs. monthly comparison |
| 5. Metrics | done | all six metrics, also for the benchmarks | re-run for the final strategies |
| 6. Interpretation | done for the prototype | hand-written conclusions with checked claims | write them for the final strategies |

## 3. The six blocks of the project template (slide 55)

### 3.1 Settings

- **Done (prototype):** [lecture09.yaml][hw9-config] holds the tickers, benchmark, period (2016-01-01 – 2026-11-30), costs, monthly amount and the in-sample / out-of-sample boundary (2022-01-01). Lecture 10 settings: [lecture10.yaml][hw10-config].
- **To do:** the final project YAML gets the strategies, experiments (decision frequency, deposit, share type, tax rate) and risk limits (15% / 30%). Filled-in `.env` keys are not needed for what exists so far.

### 3.2 Data

- **Done (prototype):** Yahoo Finance prices and EUR/USD, MNB/ÁKK reference yields from a manually downloaded file (`data/mnb_benchmark_yields.xls`), local cache outside Google Drive. Dividend and cash flow data for lecture 10.
- **To do (M1):** the production sources: Alpaca prices and corporate actions, SEC EDGAR fundamentals with filing dates, point-in-time S&P 500 membership, ECB exchange rates. Price coverage of delisted stocks is one of the biggest risks and must be measured first in M1.

### 3.3 Strategy

- **Done (prototype):** one signal-function family with four rules: Buy & Hold, EMA 12/26, SMA 50/200, RSI 30/70 (`src/backtester/signals.py`). The signal uses the close, execution is at the next day's open, so there is no look-ahead.
- **To do (M2–M4):** the seven strategies (S1–S7) of the specification, with one interface that backtest and live mode call alike. S2 (SMA 50/200) partly exists; S5–S7 (Monte Carlo, machine learning, genetic optimisation) do not.

### 3.4 Results

Prototype result (10 hand-picked stocks, 2016–2026, monthly HUF 100,000, XTB-like cost model, measured in EUR; [report][hw9-report]):

| | Buy & Hold | SPY | SMA 50/200 | RSI 30/70 | EMA 12/26 | T-bill | HU gov. paper |
|---|---|---|---|---|---|---|---|
| Final value (deposited: €37,261) | €102,106 | €88,322 | €67,252 | €52,645 | €44,006 | €45,465 | €43,297 |
| CAGR (time-weighted) | 16.6% | 13.5% | 9.9% | 6.2% | 3.0% | 2.0% | 1.7% |
| Sharpe | 0.79 | 0.59 | 0.54 | 0.35 | 0.07 | -0.04 | -0.08 |
| Max drawdown | -32.1% | -33.2% | -29.8% | -22.6% | -17.0% | -16.3% | -20.6% |

- All three timing rules fell short of SPY. Buy & Hold's lead is **not proof**: the ten stocks were chosen with today's knowledge (survivorship bias). The point-in-time universe of the final project exists to remove exactly this error.
- **In-sample / out-of-sample:** 2016–2021 and 2022–2026. Buy & Hold's lead over SPY is barely visible since 2022 (11.7% vs. 11.0%), and EMA 12/26 has lost money since 2022. The rule parameters are the course defaults, not fitted to the data.
- **Cost sensitivity:** the FX fee from 0% to 1%; the frequently trading EMA 12/26 spent €10,999 on costs over 459 trades.
- **Two cost models:** XTB-like and IBKR (0.03% FX, USD 0.35 per order, at least HUF 2,000 a month). At HUF 100,000 a month the TBSZ monthly fee is 2% of the deposit, which lowered Buy & Hold's final value by about €1,500.
- **Cross-check:** on one stock with a lump sum, the own simulator gives 112.00% and Backtesting.py 111.99%.
- **Lecture 10, dividend screen** ([report][hw10-report]): MCD 7/7 (buy candidate), KO 4/7 and VZ 3/7 (dropped). This is the first working version of the "dividend strength" score (35%) of the final project.

### 3.5 Investment mode

- **Decision:** a fixed monthly deposit, because the money comes from salary. Textbook CAGR misleads with regular deposits, so the **time-weighted return** (CAGR, Sharpe etc.) and the **money-weighted XIRR** are shown separately. The prototype already does this.
- **Missing:** the study of slide 31 (lump sum vs. 12-month instalments for every start month). The mode choice needs a justification; suggestion: a short experiment in the final report, since the deposit schedule is not freely chosen.

### 3.6 Text

- **Done:** bilingual reports and notebooks for both homework assignments. The conclusions are hand-written, and generation stops with an error if the data no longer supports them.
- **To do:** the four questions of slide 53 for the final results: the main message in one sentence; when it works badly (the 2020 and 2022 drops shown separately); what is missing (tax, currency, spread, data); what I would change in the next version.

## 4. The 5 questions (draft of the introduction)

| Question | Draft |
|---|---|
| Who am I, what background? | An IT professional managing their own savings (as in the reports); rewrite the final text for your own background. |
| Motivation | A rule set I actually use monthly: in a TBSZ account, at IBKR, with fractional shares, with Hungarian costs and taxes. |
| Key results | Test years 2020–2025: base case +23.9% against SPY +96.2%; 2026 (run once): +8.4% against SPY +8.3%. The 10% trailing stop costs the most return; no weighting method clearly beats 1/N. Details in the [report](report.md). |
| Benchmark and why | S&P 500 ETF with monthly buying (the real bar), next to Hungarian government paper and a US Treasury bill; QQQ rejected for its technology tilt. |
| Expected results | A range, not a promise: per the specification, it is also a usable result if no strategy beats the ETF. |

## 5. The suggested schedule (slide 56) and our position

| Step | What should be done | Status |
|---|---|---|
| 1 | Idea in one sentence + benchmark proposal | **done** (section 1) |
| 2 | Rules written down, data downloaded | **partial**: the rules are in the [specification][spec]; data is downloaded only for the prototype's ten stocks and the benchmarks |
| 3 | First backtest + the six metrics | **done for the prototype**; for the final universe in M2 |
| 4 | Benchmark comparison, in-sample / out-of-sample | **done for the prototype**; walk-forward (2017–2025) and a locked test (2026) in the final project |
| 5 | Text, limitations, final checklist | **to do** |

### Milestones (from the specification)

| # | Content | Status |
|---|---|---|
| M1 | Data and point-in-time universe | **done** (merged, PR #1); results in the README |
| M2 | Simulator, S1, benchmarks, metrics | **done** (PR #3): P1, P0, P1-D, B1–B3 and R1 on the M1 universe; results in the README |
| M3 | Weighting methods, experiments, report | **done** on branch `feature/m3-weighting-and-report` (not yet merged): six methods and the selection rule, 22+7 variants, [report](report.md) |
| M4 | S5, S6, S7; ideas: recalibration every 6 months crossed with the weighting, initial capital 1/5/10 M HUF, test period back to 2012 (specification, section 13) | not pursued (section 11) |
| M5 | Live mode (signal, Alpaca paper) | not pursued (section 11) |

For the exam, the specification calls M1–M3 plus at least one M4 strategy sufficient.

## 6. Checklist (slide 7)

| Criterion | Status |
|---|---|
| The idea fits in one sentence | yes |
| Rules are precise, others can rebuild it | yes (specification) |
| At least 5, preferably 10+ years of data | yes (2016–2026) |
| Justified benchmark, same period | yes in the prototype; still to be written in the final text |
| Costs are inside the result | yes (two cost models, sensitivity study) |
| All six metrics, also for the benchmark | yes |
| Out-of-sample or sensitivity check | yes (2022 boundary, cost sensitivity); no walk-forward yet |
| "When does it work badly?" section | partial (prototype); to do for the final results |

## 7. Five pitfalls in the final project

| Pitfall | Defence in the plan | Status |
|---|---|---|
| Look-ahead bias | the engine passes only data up to the day; execution at next open; fundamentals from the day after filing | present in the prototype; an automatic test comes in M2 |
| Survivorship bias | point-in-time S&P 500 membership, number of delisted stocks reported | **the biggest open point (M1)**; the prototype still violates it, and the report says so |
| Overfitting | parameters only on training data, locked test, number of variants reported | planned (M4) |
| Missing costs | IBKR-like and XTB-like model, TBSZ monthly fee, FX, dividend tax | in place |
| Short sample, single regime | 10+ years, the 2020 and 2022 drops shown separately | the period exists, the separate presentation is to do |

## 8. Technical status

- **Code:** `src/backtester/`, about 2,000 lines of Python (data, signals, simulator, metrics, tables, charts, report, dividend screen).
- **Tests:** 472 tests, all passing (pytest run on 2026-12-22).
- **Repository:** private GitHub repository; lectures 9 and 10, M1 and M2 are merged into `main`; M3 is on the branch `feature/m3-weighting-and-report`, not yet merged.
- **Documentation:** every document exists in English and Hungarian ([README][readme]).
- **Open questions in the specification:** whether fractional shares can be bought in an IBKR TBSZ, the current fees and the real dividend withholding. These must be confirmed with IBKR before going live. Opening the TBSZ in January 2027 is recommended.

## 9. Next steps

1. **Merge the M3 branch** into `main` and submit the final presentation ([slides and notes](presentation/final-2026-12-22.md)).
2. **Open questions before any real money:** fractional shares in an IBKR TBSZ, current fees and the real dividend withholding (section 8). The plan is the S&P 500 ETF, not the stock portfolio.
3. M4 and M5 are not pursued (section 11).

## 10. Refinements (2026-12-17)

Based on the client's refinements and the partner statement ([holdings][partner], [summary][partner-summary]). The specification was rewritten on the decisions in 10.6 (2026-12-17); 10.3 shows the original conflicts.

### 10.1 The refinements (numbering as given: there is no point 3, and 6 comes before 5)

| # | Refinement | Consequence |
|---|---|---|
| 1 | The partner's portfolio is a reference: how much stronger or weaker than ours and than a one-year Hungarian T-bill (DKJ) | new benchmark (R1); B1 maturity changes from 3 months to 1 year |
| 2 | Weights of our own stocks follow the methods of lecture 12 | a weighting step before the strategy |
| 4 | Strategy: Buy & Hold with a trailing stop loss | the specification has no stop loss by default |
| 4.a | Extra buys and sells when needed to keep the share ratios | rebalancing; the specification forbade forced sales |
| 6 | Start with HUF 1 million | a lump-sum initial deposit |
| 5 | Add HUF 100,000 each month | unchanged from the specification |

### 10.2 What the partner statement contains

- **A snapshot, not a one-year run:** 20 positions at closing prices of 2026-12-15 (including a Nasdaq-100 ETF and an S&P tech ETF), securities EUR 13,430.88, cash EUR 8.20, total EUR 13,439.08. Total at the start of the year was EUR 13,581.96, a difference of -1.05%.
- **This is not a return**, because the contract is a regular savings plan (started 2025-11-06): deposits made during the year are not visible. The return cannot be computed from the statement.
- **Weights are near equal:** from 2.4% (Netflix) to 8.5% (the ETF), roughly 1/N-like, heavily US and technology.
- **Personal data:** the original PDF contains a private person's name and address. Only personal-data-free CSV files went into the repository (`data/partner_reference_*.csv`), not the PDF.

**Proposed method for the approximate comparison (R1):** replay the statement's 20 holdings at their current weights as a fixed portfolio over the same period, with the same HUF 1 M + HUF 100,000 monthly schedule and cost model. This compares the three portfolios and the T-bill under identical conditions. The partner's actual return may differ, and this must be stated. If the real transaction list (purchase dates and amounts) is available, R1 can be made exact.

### 10.3 Conflicts with the approved specification

| Topic | Specification | Refinement |
|---|---|---|
| Stop loss | none by default, experimental parameter | part of the strategy |
| Selling | only by the strategy's rule; no forced sale because of appreciation | sales allowed to keep the ratios |
| Weighting | a third of the cash per candidate | the methods of lecture 12 |
| Initial capital | none, monthly deposit only | HUF 1 M initial deposit |
| Universe | rebuilt monthly, point in time | one fixed, named portfolio (?) |
| Benchmark B1 | 3-month T-bill | 1-year T-bill |

### 10.4 Questions to decide

1. **The stock list:** a fixed list (for example the prototype's ten stocks, or a list picked at the start date with the specification's screen), or does the monthly universe stay? Suggestion: build the list from data before the start date with the specification's screen, so there is no look-ahead. A list picked with today's knowledge is biased.
2. **The period:** let "the last year" be the locked test (2026), with weights built only from earlier (training) data. This matches the specification's locked 2026 test. Short-history names in the partner's list (for example Kaspi, Coupang, Universal Music) may shorten the common period.
3. **The weighting method:** per lecture 12, 1/N is the yardstick, and anything more complex must beat it out-of-sample. Candidates: 1/N, inverse volatility, HRP, minimum variance, max Sharpe with a 25% weight cap, Michaud, Black–Litterman. The choice should be made on the training period, not in advance. Are weights built once, or re-optimised yearly?
4. **The trailing stop:** what percentage (suggestion: compare 15%, 20%, 25% on the training period), measured from the peak or from the purchase price, and what happens afterwards: cash until the next monthly deposit, or immediate re-entry? A Buy & Hold without a stop is needed for comparison.
5. **The rebalancing rule:** suggestion: first buy underweight names with the monthly deposit, and sell only when a weight drifts from target by more than a band (for example ±5 percentage points). Sales are then rare and cheaper, and tax-free in a TBSZ. A name sold by the stop is replaced by buying to the target weight.
6. **Cost:** the IBKR TBSZ model stays. The HUF 1 M initial purchase is burdened less by the monthly fee than the HUF 100,000 monthly deposit.

### 10.5 Effect on the schedule

The refined question is narrower and quicker to answer than seven strategies (S1–S7). Suggestion: make it the first slice carried through end to end, built on the prototype's simulator (initial deposit, trailing stop, target-weight rebalancing, R1 and the 1-year T-bill benchmark). S2–S7 and M5 (live mode) can build on it. The suggestions were accepted and the specification is rewritten.

### 10.6 Decisions (2026-12-17)

- The suggestions in 10.4 are accepted, except for the clarifications below.
- **R1:** the partner statement had no deposits during the year; the initial amount worked all year. So -1.05% is a true total return (EUR), comparable with the P1-A run (HUF 1 M, no deposits).
- **Recalibration:** composition and weights are recomputed **yearly** (not monthly, not quarterly).
- **Trailing stop:** **10%** (long-term, stable stocks); 5/15/20% only as a sensitivity experiment.
- **Rebalancing band:** instead of the suggested ±5 percentage points, ±25% of the target weight (relative), because with 20–30 stocks 5 points would never trigger.
- **Enough for the exam:** M1–M3 (M4 is now an optional extension).

## 11. Outcome and decision after M3 (2026-12-22)

- **Result:** on the test years the base case returned +23.9% against +96.2% for the S&P 500 ETF (B3); in the held-out year 2026 +8.4% against +8.3%. By the go-live conditions of the specification no variant qualifies ([report](report.md)).
- **Why this is not surprising:** optimising a stock portfolio (selection, weighting, stop) is in effect an attempt to rebuild an index, which the index providers do better and at lower cost. The weighting methods did not help, and the stop sold on dips and left money idle.
- **Decision:** M4 (extra strategies, experiments) and M5 (live mode) are **not pursued**. The money goes into the ETF. The ideas listed in specification chapter 13 stay documented but unscheduled.
- **What remains valuable:** the point-in-time universe, the cost-aware simulator and one metric code. They can measure any other portfolio, for example a fund manager's, with the same yardstick (the second motivation of the project).

> This document describes the state of a learning project. It is not investment or tax advice.
