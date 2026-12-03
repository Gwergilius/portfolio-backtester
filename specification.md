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

<!-- Image links -->

# Project specification: comparing monthly investment strategies

[Magyar változat][spec-hu]

| | |
|---|---|
| Type | Exam project (trading-robot development with Python), then personal use |
| Date | 2026-12-03 |
| Status | Approved (2026-12-03); broker changed from XTB to IBKR (2026-12-03) |
| Working title | Portfolio backtester |

## 1. Goal

**Core question:** if I invest a fixed amount every month (base case HUF 100,000) in US stocks, on a TBSZ account at Interactive Brokers (IBKR), which rule set beats government bills and an index ETF after costs and taxes?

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

- **Deposit:** on the first trading day of each month, base case HUF 100,000.
- **Fractional shares:** orders are for an amount, not a share count. A whole-share run is kept for comparison.
- **Fees:** each month I pay the larger of the commissions and the TBSZ monthly fee; the conversion fee comes on top. At HUF 100,000 a month, HUF 2,000 is 2% of the deposit.
- **Few orders:** at most 3 buys per decision.
- **Execution:** the signal is computed from the closing price of the decision day, the fill happens at the **next day's opening price**, with slippage.
- **Cash:** earns no interest (conservative assumption).
- **Currency:** the money is available in forint and is converted to the currency of what is bought (USD or EUR), at a cost. Hungarian government paper has no conversion cost. Computed in EUR; the report also shows the final value in HUF.
- **Exchange rates:** [ECB reference rates][ecb-fx] (EUR/USD, EUR/HUF).

### Risk limits (defaults, configurable)

| Limit | Value |
|---|---|
| Maximum weight of one stock | 15% |
| Maximum weight of one sector | 30% |
| Stop-loss | none by default, experiment parameter |

A limit blocks buys. There is no forced sale merely because a position has grown. Weight limits do not apply in the first 12 months, because a small portfolio cannot satisfy them.

## 4. Universe

### 4.1 Candidate pool

S&P 500 membership **as it was at that point in time**. Later leavers are included in past months, later joiners are not. The historical membership comes from a public source and must be spot-checked.

### 4.2 Monthly selection

On the first trading day of each month, using only data published by then. A figure from a financial report is usable **from the day after its filing date**.

**1. Exclusion filters**

- at least 252 days of price history,
- positive trailing-twelve-month (TTM) EPS and free cash flow,
- ROE > 15%,
- debt/equity < 100% (not applied to the financial sector, where it is not meaningful).

**2. Scoring (0–100)**

| Component | Weight | Content |
|---|---|---|
| Quality | 35% | ROE, FCF margin, indebtedness |
| Valuation | 30% | trailing P/E, trailing PEG, FCF yield |
| Dividend strength | 35% | the seven filters of lecture 10, below |

**3. Dividend strength**

1. At least 5 years of uninterrupted increases.
2. No earlier dividend cut.
3. The trend of the dividend growth rate (DGR) is not deteriorating.
4. The yield is 1.5 to 5 times the S&P 500 yield.
5. Yield + expected growth (the smaller of the 3- and 5-year DGR) is at least 9%.
6. Payout of FCF below 75% and not rising.
7. The yield is above the stock's own 5-year average.

Here the filters award points rather than exclude, so a good company paying no dividend can still be selected. One-off special dividends must be filtered out.

**4. Assembly**

The best 30 stocks, at most 6 per sector. To limit churn, a company already in the universe stays while it ranks within the top 40. If fewer than 25 companies qualify, the universe stays smaller; thresholds are not loosened.

**Deliberate simplification:** historical analyst estimates are not available for free, so trailing metrics replace forward P/E and forward PEG. Results therefore differ from the existing GARP screener.

### 4.3 Stocks that drop out

A held stock that leaves the universe is **not sold automatically**; we only stop buying it. The strategy's rule decides the sale. On acquisition or delisting the position is closed at the last known price.

## 5. Strategies

Every strategy gets the same universe, deposits, cost model and limits.

| # | Strategy | Buy | Sell |
|---|---|---|---|
| S1 | Buy and hold | best-scoring stock that is still underweight | never (only on delisting) |
| S2 | SMA crossover (50/200) | where the short average is above the long one, by score | when the short average drops below the long one |
| S3 | Momentum (12–1 months) | strongest 12-month return excluding the last month | when it falls into the lower half of the ranking |
| S4 | Dividend focus | highest dividend strength | on a dividend cut |
| S5 | Monte Carlo risk filter | S1, excluding stocks with the worst expected loss (CVaR) | never |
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

Each receives the same deposit schedule.

| # | Benchmark | Modelling |
|---|---|---|
| B1 | Hungarian discount treasury bill, DKJ (HUF) | bought directly with forint, no conversion fee; 3-month DKJ yield ([ÁKK][akk]), rolled over, final value back to EUR |
| B2 | Short-term EUR or USD government bill | 3-month yield ([FRED][fred-tbill] for USD) |
| B3 | S&P 500 index ETF, bought monthly | total-return series with the ETF expense ratio and fund-level dividend tax |

B3 uses fractional shares and the same cost model as the strategies.

B1 carries forint exchange-rate risk, so B2 next to it shows how much of a difference is currency effect. **B3 is the real bar:** beating government bills is not enough.

## 7. Backtest method

### 7.1 Periods

| Segment | Period | Purpose |
|---|---|---|
| Warm-up | 2016 | build indicators |
| Walk-forward | 2017–2025 | 3 years training, 1 year test, rolled yearly (test years: 2020–2025) |
| Held-out test | 2026 | run once, at the very end |

Strategies are compared on the **test years** and the held-out test; the non-learning strategies (S1–S5) on the same years.

### 7.2 Bias controls

- **Look-ahead:** on a decision day the engine hands the strategy only data available until then. An automated test covers this.
- **Survivorship:** point-in-time membership. The report lists and counts delisted stocks with missing prices.
- **Overfitting:** parameters are chosen on training data only; the report shows sensitivity around the parameter (stable plateau or sharp peak) and the number of variants tried.

### 7.3 Metrics

With regular deposits the textbook CAGR (end value / start value) would be wrong. Therefore:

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
| Decision frequency | weekly, monthly, quarterly | monthly |
| Monthly deposit | HUF 50, 100, 200, 400 thousand | 100 thousand |
| Share count | fractional, whole | fractional |
| Dividend tax | 30%, 15% | 30% |

Deposits are always monthly; decision frequency changes only the pace of buying and selling. The universe is always rebuilt monthly. Instead of the full cross-product, one dimension at a time varies from the base case.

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

If none qualifies, the monthly money goes into the ETF and the system keeps running in paper mode.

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
| Fundamentals | [SEC EDGAR][edgar-api] | with filing dates |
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
| M1 | Data and universe | the universe of any past month can be produced, with reasons |
| M2 | Simulator, S1, benchmarks, metrics | the hand-computed example matches; S1 and B1–B3 are comparable |
| M3 | S2–S4, experiments, report | comparison tables and charts |
| M4 | S5, S6, S7 | walk-forward results |
| M5 | Live mode | monthly signal and paper orders work |

**Enough for the exam:** M1–M3 and at least one strategy from M4. The rest may follow later.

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
| The TBSZ monthly fee is 2% of a small deposit | part of the cost model; before going live compare with a fee-free alternative without fractional shares |
| Fractional shares turn out not to be available on TBSZ | confirm before going live; the whole-share run shows the effect |
| ML and genetic parts consume much time | M3 alone is submittable |

## 13. Later ideas (not committed)

- Market regime filter (e.g. index below its 200-day average: fewer buys).
- Volatility-based position sizing.
- Hybrid portfolio: core in an ETF, smaller part in the strategy.
- RSI mean reversion from lecture 9.
- European stocks or UCITS ETFs (needs a data source other than Alpaca).
- Monthly signal by e-mail from a scheduled run.

> This document describes a learning project. It is not investment or tax advice.
