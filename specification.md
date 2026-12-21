<!-- Hyperlinks -->
[ibkr-tbsz]: https://www.interactivebrokers.ie/hu/accounts/long-term-investment-accounts.php
[ibkr-blog]: https://martincsekzsolt.hu/interactive-brokers-tbsz-szamla/
[ibkr-errors]: https://www.interactivebrokers.com/docs/tws-api/doc/error/codes
[ey-treaty]: https://www.ey.com/hu_hu/insights/workforce/usa-magyar-adoegyezmeny-felmondasa-ii
[alpaca-docs]: https://docs.alpaca.markets/
[edgar-api]: https://www.sec.gov/search-filings/edgar-application-programming-interfaces
[ecb-fx]: https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html
[akk]: https://www.akk.hu/
[fred-tbill]: https://fred.stlouisfed.org/series/DTB3
[spec-hu]: specification.hu.md
[partner-holdings]: data/partner_reference_holdings.csv
[partner-summary]: data/partner_reference_summary.csv

<!-- Image links -->

# Project specification: comparing monthly investment strategies

[Magyar változat][spec-hu]

| | |
|---|---|
| Type | Exam project (trading-robot development with Python), then personal use |
| Date | 2026-12-03 |
| Status | Approved (2026-12-03); broker changed from XTB to IBKR (2026-12-03); refined 2026-12-17: portfolio frame, yearly recalibration, trailing stop; 2026-12-21: monthly deposit optional, default 0 |
| Working title | Portfolio backtester |

## 1. Goal

**Core question:** if I invest HUF 1,000,000 up front in US stocks (optionally topped up monthly, default none), on a TBSZ account at Interactive Brokers (IBKR), does a yearly recalibrated, weighted portfolio protected by a 10% trailing stop beat, after costs and taxes, the one-year Hungarian treasury bill (DKJ), an index ETF and the partner's reference portfolio?

TBSZ is the Hungarian long-term investment account: gains are tax-free after five years.

The project delivers two things:

1. **Research (backtest):** several strategies compared under identical conditions.
2. **Use:** a periodic report on what to buy or sell, followed on Alpaca paper trading and executed by hand at IBKR.

### Non-goals

- Day trading, scalping, intraday data.
- Automated order placement on a live account.
- Short positions, leverage, CFDs, options, crypto.
- Investment advice to others.
- Preparing tax returns.

### The project fails if

- the backtest uses data not yet known at the time of the decision,
- a result looks good without costs but cannot be repeated on the real account,
- the same run gives a different result twice.

It is **not** a failure if no strategy beats the ETF. That is a usable result: buy the ETF.

## 2. Constraints

| Topic | Constraint | Status |
|---|---|---|
| Market | US stocks (Alpaca handles only these) | given |
| Live broker | IBKR, TBSZ ([product page][ibkr-tbsz]) | given; **to verify** |
| Paper broker | Alpaca ([API][alpaca-docs]) | given |
| Fractional shares | available on TBSZ too ([blog][ibkr-blog]) | **to verify** (a single secondary source) |
| Commission (US stocks) | tiered: USD 0.0035 per share, min. USD 0.35; fixed: USD 0.005 per share, min. USD 1 ([blog][ibkr-blog]) | **to verify** |
| TBSZ monthly fee | HUF 2,000, commissions of the month count toward it; once for all TBSZ accounts | **to verify** |
| First transfer to the TBSZ | at least HUF 25,000 | per source |
| Fractional orders by API | rejected by the TWS API ([error 10243][ibkr-errors]), placed by hand | per source |
| Notifying the tax office (NAV) | with a foreign broker it is my task, within 30 days of the first deposit | **to verify** |
| Currency conversion | automatic conversion about 0.03%; manual conversion has a minimum fee | **to verify** (the source's figures conflict) |
| US dividend withholding | 30%, as the tax treaty ended ([EY][ey-treaty]) | **to verify** (some sources say 15%) |
| Hungarian tax on TBSZ | none after 5 years | per source |
| TBSZ collection year | deposits only in the calendar year of opening, so a new account every year | per source |

Every fee and tax rate is a configuration parameter, never hard-coded.

**To do before going live:** get IBKR's confirmation that fractional shares can be bought on a TBSZ, and check the current fees, the TBSZ currency and the actual dividend withholding. Open the TBSZ in January 2027 (a December opening leaves only weeks to deposit).

## 3. Investment model

- **Initial deposit:** HUF 1,000,000 on the first trading day of the run.
- **Monthly deposit (optional):** on the first trading day of each month, a configurable amount. **Default: 0**, so that deposits do not distort the measured returns. The monthly decision day exists even without a deposit: stop proceeds and dividends are invested then. HUF 100,000 a month is an experiment (P1-D, 7.4).
- **Fractional shares:** orders are for an amount, not a share count. A whole-share run is kept for comparison.
- **Fees:** each month I pay the larger of the commissions and the TBSZ monthly fee; the conversion fee comes on top. The fee does not depend on deposits; at HUF 100,000 a month it is 2% of the deposit, with no deposit it is a pure running cost on the account.
- **Few orders:** at most 3 buys per decision from the monthly deposit and the cash on hand. The initial purchase, the yearly recalibration, stop sales and the **rebuy of a stopped stock** are exempt; a rebuy spends at most its own stop-sale proceeds.
- **Execution:** the signal is computed from the closing price of the decision day, the fill happens at the **next day's opening price**, with slippage.
- **Cash:** earns no interest (conservative assumption).
- **Currency:** the money is available in forint and is converted to the currency of what is bought (USD or EUR), at a cost. Hungarian government paper has no conversion cost. Computed in EUR; the report also shows the final value in HUF.
- **Exchange rates:** [ECB reference rates][ecb-fx] (EUR/USD, EUR/HUF).

### Portfolio rules

1. **Yearly recalibration.** On the first trading day of each year (and at the start) the **composition** (4.2) and the **weights** (5.2) are recomputed, using only data known by then. This is the target portfolio for one year.
2. **10% trailing stop.** If a position's close falls 10% below the highest close since purchase, the whole position is sold at the next opening price. The proceeds stay in cash until the next monthly deposit day. There the stock may be bought back to its target weight if it is still in the target portfolio; the peak then starts anew. Prices are split-adjusted closes without dividends.
3. **Keeping the weights.** The monthly cash (deposit, dividends) first buys the underweight stocks (at most 3, by largest shortfall against target); a stopped stock is bought back on the next decision day from its own proceeds, outside that limit. A sale happens only when a stock's weight exceeds its target by more than **25% of the target** (for example a 4% target above 5%). A relative band is used because with 20–30 stocks a fixed 5-percentage-point band would never trigger. At the yearly recalibration the portfolio is fully aligned to the new target weights (including selling stocks that dropped out).
4. **A no-stop variant (P0)** is run alongside for comparison.

### Risk limits (defaults, configurable)

| Limit | Value |
|---|---|
| Maximum weight of one stock | 15% (also a bound of the weighting method) |
| Maximum weight of one sector | 30% |
| Stop loss | 10% trailing; experiment: none, 5%, 15%, 20% |

A limit blocks buys. The weight limit applies to the initial portfolio too, because HUF 1 M across 20–30 stocks means positions of HUF 33–50 thousand.

## 4. Universe

### 4.1 Candidate pool

S&P 500 membership **as it was at that point in time**. Later leavers are included in past months, later joiners are not. The historical membership comes from a public source and must be spot-checked.

### 4.2 Yearly selection

On the first trading day of each year (at the yearly recalibration), using only data published by then. A figure from a financial report is usable **from the day after its filing date**.

**1. Exclusion filters**

- at least 252 days of price history,
- positive trailing-twelve-month (TTM) EPS and free cash flow (for the financial and real estate sectors only net income: their cash flow statements carry no usable capital expenditure figure),
- ROE > 15%,
- debt/equity < 100% (not applied to the financial sector, where it is not meaningful).

**2. Scoring (0–100)**

| Component | Weight | Content |
|---|---|---|
| Quality | 35% | ROE, FCF margin, indebtedness (financial and real estate sectors: no FCF margin) |
| Valuation | 30% | trailing P/E, trailing PEG, FCF yield (financial and real estate sectors: no FCF yield) |
| Dividend strength | 35% | the seven filters of lecture 10, below |

**3. Dividend strength**

1. At least 5 years of uninterrupted increases.
2. No earlier dividend cut.
3. The trend of the dividend growth rate (DGR) is not deteriorating.
4. The yield is 1.5 to 5 times the S&P 500 yield.
5. Yield + expected growth (the smaller of the 3- and 5-year DGR) is at least 9%.
6. Payout of FCF below 75% and not rising (financial and real estate sectors: payout of net income).
7. The yield is above the stock's own 5-year average.

Here the filters award points rather than exclude, so a good company paying no dividend can still be selected. One-off special dividends must be filtered out.

**4. Assembly**

The best 30 stocks, at most 6 per sector. To limit churn, a company already in the universe stays while it ranks within the top 40. If fewer than 25 companies qualify, the universe stays smaller; thresholds are not loosened.

**Deliberate simplification:** historical analyst estimates are not available for free, so trailing metrics replace forward P/E and forward PEG. Results therefore differ from the existing GARP screener.

### 4.3 Stocks that drop out

A held stock that does not make the new list at the yearly recalibration is **sold** at the next opening price (its target weight is 0). If a stock leaves during the year (acquisition, delisting), the position is closed at the last known price.

## 5. Portfolio and strategy

### 5.1 Core strategy (P1)

**Buy and hold with a 10% trailing stop and weight maintenance.** Composition and weights are recomputed yearly (4.2, 5.2), buys come from the initial amount and the monthly cash, and the stop and rebalancing work as in chapter 3. Comparison variants:

| # | Variant | Difference |
|---|---|---|
| P1 | core strategy | 10% trailing stop |
| P0 | no stop | no stop, the rest identical |
| P1-D | with monthly deposit | as P1, plus HUF 100,000 a month; the old base case |

P1 itself has no monthly deposit, so it has the same conditions as the partner statement (R1).

### 5.2 Weighting method (lecture 12)

Computed at every recalibration from the daily returns of the last 3 years, using only data known on the decision day. Candidates:

| Method | Estimated input | Note |
|---|---|---|
| 1/N | – | the **yardstick**: anything more complex must beat it |
| Inverse volatility | σ | simple, stable |
| HRP | Σ | uses no return estimate |
| Minimum variance | Σ | can be concentrated |
| Max Sharpe | μ, Σ | with a 15% weight cap; the risk-free rate is the current 3-month USD bill yield and must be below every estimated return |
| Michaud | μ, Σ + resampling | a more stable max Sharpe |

**Selection rule:** the last year of the 3-year training window is an inner test (2 years training, 1 year test). A more complex method is used only if its Sharpe ratio on this inner test beats that of 1/N; otherwise 1/N. The choice repeats every year and is never made on the test period. Black–Litterman and Kelly are not part of the base package (they need views and leverage respectively).

### 5.3 Extensions (S2–S7)

The original strategies are optional extensions after the core is done. Their frame (yearly list, weights, stop) applies to them too; their decision rule changes the order of buys and sells. P1 replaces the old S1.

| # | Strategy | Buy | Sell |
|---|---|---|---|
| S2 | SMA crossover (50/200) | where the short average is above the long one, by score | when the short average drops below the long one |
| S3 | Momentum (12–1 months) | strongest 12-month return excluding the last month | when it falls into the lower half of the ranking |
| S4 | Dividend focus | highest dividend strength | on a dividend cut |
| S5 | Monte Carlo risk filter | P1, excluding stocks with the worst expected loss (CVaR) | never |
| S6 | Machine learning | highest modelled chance of beating the universe median | when the chance stays below 50% |
| S7 | Genetic optimisation | S2 and score weights with optimised parameters | per the optimised rule |

### Common execution rules

- On a decision day sales happen first, then buys. Sale proceeds can be invested at the next decision.
- Candidates follow in the strategy's own ranking. Each candidate gets one third of the cash, in fractional shares. The whole-share run rounds down; if that buys no share but the whole cash would, one share is bought, and an unaffordable stock is replaced by the next affordable candidate.
- "Underweight" means a weight below 1 / (number of stocks in the universe).
- A sale closes the whole position.
- For S6, "stays" means two consecutive decisions.

### Notes

- **S5:** Monte Carlo does not forecast prices; it estimates the distribution of outcomes. Two variants: GBM and historical bootstrap (the latter assumes no normal distribution). Horizon: 6 months, 10,000 paths, fixed random seed.
- **S6:** target: whether the next month's return is above the universe median. Features: momentum, volatility, RSI, distance from SMA, valuation and dividend scores. Models: logistic regression (baseline), then gradient boosting. Neural networks are outside the base package: with this little data the overfitting risk is high.
- **S7:** optimised values: SMA lengths, score weights, trailing stop. Objective: the *Duration First* geometric loss function from lecture 9, against the ETF benchmark. Runs on training segments only.
- **Genetic programming** (the rules themselves evolve, not only the parameters): optional extension. Overfitting risk is highest here, so only after everything else is done.

## 6. Benchmarks

Each receives the same deposit schedule as the run it is compared with (base case: HUF 1 M initial, no monthly deposit), except R1.

| # | Benchmark | Modelling |
|---|---|---|
| B1 | One-year Hungarian discount treasury bill (DKJ, HUF) | bought directly with forint, no conversion fee; every deposit buys a 12-month DKJ at that day's ÁKK reference yield, rolled for another 12 months at the then yield at maturity; final value back to EUR |
| B2 | Short-term EUR or USD government bill | 3-month yield ([FRED][fred-tbill] for USD) |
| B3 | S&P 500 index ETF, bought on the deposit days | total-return series with the ETF expense ratio and fund-level dividend tax |
| R1 | The partner's reference portfolio | the actual result in the partner's statement (below) |

B3 uses fractional shares and the same cost model as the strategies. B1 carries forint exchange-rate risk, so B2 next to it shows how much of a difference is currency effect. **B3 is the real bar:** beating government bills is not enough.

### R1: partner reference portfolio

- **Source:** the partner's bank securities statement (closing prices of 2026-12-15), transcribed without personal data into CSV: [holdings][partner-holdings] and [summary][partner-summary]. 20 positions with near-equal weights (2.4–8.5%), heavily US and technology.
- **Result:** total value at the start of the year EUR 13,581.96, on the statement date EUR 13,439.08, **-1.05%**, in EUR. There were no deposits during the year; the initial amount "worked" all year.
- **Comparison:** the P1 base run (HUF 1 M initial, no deposits) over the same period, measured in EUR. Runs with monthly deposits (P1-D) are compared by time-weighted return (TWR), which is independent of deposits.
- **Limits:** the statement gives only two points in time, so only total return is comparable, not volatility or drawdown. The partner's costs, taxes and dividends are unknown; the "start of year" day cannot be identified exactly from the statement (assumed: last trading day of 2025), while our run starts on the first trading day of 2026. As an approximation, replaying the statement's 20 stocks at their closing weights as a fixed portfolio (R1 approximation) gives risk metrics; the report must label this.
- **Private data:** the original statement holds a private person's details, so the PDF does not go into the repository. The two CSV files hold only securities, quantities, prices and totals (no name, address or account number); the ticker column is hand-entered, marked `ticker_verified = no`, and must be checked before use. `tests/test_partner_reference.py` checks the data for internal consistency.

## 7. Backtest method

### 7.1 Periods

| Segment | Period | Purpose |
|---|---|---|
| Warm-up | 2016 | build indicators |
| Walk-forward | 2017–2025 | recalibration every January from the previous 3 years; test years 2020–2025, in one continuous run with HUF 1 M initial and no monthly deposit |
| Held-out test | 2026-01-02 – 2026-12-15 | run once, at the very end; the same period as the partner statement (R1) |

Strategies are compared on the **test years** and the held-out test. The held-out test is one year in one market regime, so the report shows it only as an example next to the test years; on its own it proves nothing.

### 7.2 Bias controls

- **Look-ahead:** on a decision day the engine hands the strategy only data available until then. An automated test covers this.
- **Survivorship:** point-in-time membership. The report lists and counts delisted stocks with missing prices.
- **Overfitting:** parameters are chosen on training data only; the report shows sensitivity around the parameter (stable plateau or sharp peak) and the number of variants tried.

### 7.3 Metrics

With deposits (initial or monthly) the textbook CAGR (end value / start value) would be wrong. Therefore:

- **XIRR** (money-weighted return): what the deposited money earned,
- **TWR** (time-weighted return): basis for CAGR, volatility, Sharpe, Sortino, Calmar and maximum drawdown,
- final value, total deposits, total fees, dividend tax withheld,
- number of trades, win rate, profit factor,
- geometric loss functions (Raw Area, Binary Dominance, Duration First) against B3,
- average cash share.

Every strategy and benchmark is computed **with the same function**.

### 7.4 Experiments

| Dimension | Values | Base case |
|---|---|---|
| Weighting method | 1/N, inverse vol, HRP, min. variance, max Sharpe, Michaud | per the 5.2 rule |
| Trailing stop | none, 5%, 10%, 15%, 20% | 10% |
| Recalibration period | 6 months, 1 year, 2 years | 1 year |
| Rebalancing band | none, 10%, 25%, 50% (relative) | 25% |
| Monthly deposit | 0, 50, 100, 200, 400 thousand HUF | 0 |
| Share count | fractional, whole | fractional |
| Dividend tax | 30%, 15% | 30% |

Instead of the full cross-product, one dimension at a time varies from the base case. "Monthly deposit 100 thousand" is P1-D.

## 8. Live use

One command per decision day:

1. refreshes data and the universe,
2. runs the chosen strategy,
3. writes a **report**: what to buy or sell, how many, why, at what expected cost,
4. on request and after a separate confirmation, places the same orders on the **Alpaca paper** account.

I record IBKR trades by hand in a simple CSV. The system tracks the real portfolio from it and shows the difference from the paper account.

**Note:** Alpaca paper trading does not simulate dividends, so our own records compute them.

### When does a strategy go live?

Proposed conditions, all at once:

- beats B1 and B3 after costs on the test years and the held-out test,
- maximum drawdown no more than 5 percentage points worse than B3's,
- at least 3 months of paper trading without a wrong signal.

If none qualifies, the money goes into the ETF and the system keeps running in paper mode.

## 9. Structure

```text
data sources ──> local cache ──> universe ──> strategy ──> portfolio simulator ──> metrics ──> report
                                                  │
                                                  └──> live mode: signal + Alpaca paper
```

| Module | Task |
|---|---|
| `data` | download, cache, uniform format |
| `universe` | point-in-time membership, filtering, scoring |
| `weights` | weighting methods, selection rule, yearly recalibration |
| `strategies` | common interface: data of the day + portfolio → orders |
| `simulator` | deposits, fills, fees, conversion, dividends, splits |
| `metrics` | metrics and loss functions |
| `experiments` | run from configuration, store results |
| `report` | tables, charts, monthly signal |
| `live` | Alpaca paper, IBKR records |

Backtest and live mode call **the same** strategy code.

### Data sources

| Data | Primary | Note |
|---|---|---|
| Daily prices, corporate actions | [Alpaca][alpaca-docs] | from 2016; coverage of delisted stocks to verify |
| Fundamentals | [SEC EDGAR][edgar-api] | with filing dates; historical data exists only here, so the backtests rely on it. A production portfolio build uses Yahoo Finance data where available |
| Long dividend history | Yahoo Finance (yfinance) | for filters 1–2, spot-checked against EDGAR |
| Exchange rates | [ECB][ecb-fx] | |
| Interest rates | [ÁKK][akk], [FRED][fred-tbill] | |

### Technology

- Python 3.13, pandas, NumPy, matplotlib, scikit-learn, DEAP (genetic algorithm), alpaca-py.
- Settings in YAML; secrets (API keys, the contact string EDGAR requires) in `.env`, outside version control, created from `.env.template`.
- GitHub repository with `.gitattributes`. Virtual environment and data cache live **outside** Google Drive.
- Code and comments in English. Documentation in English (`*.md`) and Hungarian (`*.hu.md`).
- Tests: pytest. In particular: no look-ahead, fee and conversion arithmetic, dividends and splits, reproducibility. A hand-computed mini example also checks the simulator.

## 10. Approaches

| Variant | Pros | Cons | Decision |
|---|---|---|---|
| **A) Own simulator in Python** | exact Hungarian cost and tax model, shows understanding, reusable in live mode | the engine must be written; some survivorship bias remains | **chosen** |
| B) .NET engine + Python for data/ML | existing .NET experience | two languages, more work | rejected |
| C) QuantConnect (LEAN) | ready engine, data including delisted stocks | platform learning curve, rigid cost model | rejected |

The course's Backtesting.py is built for a single instrument, so it does not suit a monthly changing portfolio.

### Left to the implementer

Score normalisation (for example percentile rank), source of sector classification, cache file format, hyperparameters of the machine-learning and genetic parts, report layout.

## 11. Milestones

| # | Content | Done when |
|---|---|---|
| M1 | Data and yearly universe | the list of any past 1 January can be produced, with reasons |
| M2 | Simulator (initial deposit, stop, weight maintenance), P1/P0/P1-D, benchmarks (B1–B3, R1), metrics | the hand-computed example matches; stop and rebalancing are tested; P1 and the benchmarks are comparable |
| M3 | Weighting methods (5.2), experiments, report | comparison tables and charts, with the 2026 held-out test |
| M4 | Optional extensions (S2–S7) | walk-forward results |
| M5 | Live mode | yearly list, monthly signal and paper orders work |

**Enough for the exam:** M1–M3. The rest can follow afterwards.

### Deliverables

- source code with run instructions,
- summary report: question, method, results, limitations, conclusion.

## 12. Risks

| Risk | Handling |
|---|---|
| No prices for delisted stocks | measure already in M1; if significant, state it in the report or find a paid source |
| EDGAR field names differ between companies | field mapping and gap report in M1; a company with gaps is left out |
| The test period is mostly a rising market | show the 2020 and 2022 declines separately |
| Many variants tried, a random "winner" | held-out test, report the number of variants |
| The TBSZ monthly fee is high relative to a small deposit (2% at HUF 100,000), and a running cost with none | part of the cost model; before going live compare with a fee-free alternative without fractional shares |
| Fractional shares turn out not to be available on TBSZ | confirm before going live; the whole-share run shows the effect |
| ML and genetic parts consume much time | M3 alone is submittable |
| The test period is a single year (2026), one market regime | shown next to the 2020–2025 test years with sensitivity studies; the report states that one year is not proof |
| A 10% stop is tight; frequent exits and re-entries (whipsaw) raise costs | P0 (no stop) and the stop sensitivity experiment; costs are a separate line in the report |
| R1 is uncertain (costs, tax, dividends, start day) | only total return is compared; the report states the limits |

## 13. Later ideas (not committed)

- Market regime filter (e.g. index below its 200-day average: fewer buys).
- Volatility-based position sizing.
- Hybrid portfolio: core in an ETF, smaller part in the strategy.
- RSI mean reversion from lecture 9.
- European stocks or UCITS ETFs (needs a data source other than Alpaca).
- Monthly signal by e-mail from a scheduled run.
- **M4 experiment: recalibration every 6 months** instead of every year (selection and optimisation), crossed with the weighting (fixed 1/N and the selection rule) and with the recalibration periods 6, 12 and 24 months, reported as separate variants with the number of variants tried. Background: in M3 the 6-month variant looked worse only because the selection rule picked poor methods; with fixed 1/N the periods were within noise (6 months +28.8%, 1 year +24.6%, 2 years +27.4%). The M3 base case stays at 1 year; a change of the base case would need a new held-out year or a new period.
- **M4 experiment: initial capital** of HUF 1 M, 5 M and 10 M, crossed with fractional and whole shares, each compared with B3 of the **same** capital (the fixed TBSZ fee and the minimum commission weigh less on a larger account, and they weigh on B3 too). Background: in an informal check on the test years (1/N, 10% stop) the total return was +24.6%, +42.9% and +45.0% against SPY +96.2%, +111.7% and +113.7%; with whole shares (1/N) the idle cash went from 85% at HUF 1 M to 24% at HUF 10 M and the return from -12.3% to +35.4%.
- **M4 experiment: a longer test period back to 2012 with EDGAR** (fundamentals from the XBRL data), so that the walk-forward covers more market regimes (2015-16, late 2018, 2020, 2022). It needs prices before 2016 (a source other than Alpaca, with the survivorship problem stated) and a check of how far back the fundamentals filters work. The 2008 crisis is not covered: the fundamentals are not available before about 2009. A simplified strategy back to 2006 (S&P membership and dividends only, no fundamentals) is a separate, clearly labelled variant.

> This document describes a learning project. It is not investment or tax advice.
