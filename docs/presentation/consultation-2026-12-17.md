# Portfolio backtester: consultation presentation (2026-12-17)

[Magyar változat][hu] · [Slides (PDF, Hungarian)][pdf] · About 5–6 minutes, 8 slides. The slide text is below; the notes in italics are the speaker notes.

[hu]: consultation-2026-12-17.hu.md
[pdf]: consultation-2026-12-17.hu.pdf
[repo]: https://github.com/Gwergilius/portfolio-backtester

## 1. Title

**Portfolio backtester.** Comparing monthly investment strategies without look-ahead, with realistic costs.

*About 20 s. One tool to try and measure how to invest in US stocks, and to judge other people's portfolios fairly. Three points: why it exists, how it works, where it stands.*

## 2. Motivation: two reasons to build it

1. **A personal, long-term alternative.** Next to government securities: US stocks, HUF 100,000 a month, on a TBSZ account, bought by hand.
2. **Evaluating fund managers.** The managers of my own, relatives' and acquaintances' investments: how good is the portfolio construction, and how good is its management?

*About 45 s. The second reason needs one yardstick, the same for every portfolio examined.*

## 3. The core question

Does a yearly rebalanced stock portfolio protected by a 10% trailing stop, after costs and taxes, beat:

- **DKJ**, the one-year Hungarian treasury bill,
- **an index ETF**, the market average,
- **the partner portfolio**, a real reference statement?

HUF 1 million up front, **HUF 100,000 a month**, Interactive Brokers, TBSZ.

*About 50 s. The output is research (the backtest) and use (a monthly signal, executed by hand).*

## 4. Method: why the result is believable

- **No look-ahead.** On the decision day only the data known then is visible; an automated test guards this.
- **No survivorship bias.** The index membership of the time counts, including the companies that dropped out.
- **No overfitting.** Walk-forward 2017–2025; the 2026 test runs once, at the very end.

Every strategy and benchmark is measured by **the same function**: XIRR, TWR, drawdown, Sharpe.

*About 50 s. The usual backtest mistakes are future data, survivors only, and fitted parameters. All three have a defence.*

## 5. Current state: M1 is done

- **119** monthly measuring points, 2017–2026
- **60,008** S&P 500 member-months processed
- **30** companies selected per list
- **282** automated tests, all green

Data: Alpaca (prices, dividends), SEC EDGAR (financial statements), the membership list of the time. **Coverage gap 7.8%** (plan: 5%), accepted on purpose: missing data is better than estimated data.

*About 60 s. The portfolio is rebalanced yearly, but the list can be produced for any past date, so the process was also measured monthly. Estimates would contaminate the input.*

## 6. What next

**Production-ready needs M1–M3.**

| Milestone | Content | State |
|---|---|---|
| M1 | Data and universe | done |
| M2 | Simulator, stop, weight maintenance, benchmarks, metrics | next |
| M3 | Weighting methods, experiments, report | after |
| M4–5 | Extra strategies, live mode | later |

Project deadline: **next Tuesday, 22 December.**

## 7. Further plans

1. **Testing a custom portfolio.** Measure any own or managed portfolio with the same yardstick.
2. **Cloud and web UI.** Azure deployment, web UI (Angular or Blazor, still open).
3. **Live run with e-mail notification.** A mail at the transaction points: buy, sell, rebalancing.

## 8. Questions for the instructor

1. **Data gap.** 7.8% of the 60,008 member-months lack data (plan: 5%). Is that acceptable, or should I estimate, and how?
2. **Held-out test.** The 2026 test is a single one-year period. Is it enough as the final check, or is more needed?

Project: [github.com/Gwergilius/portfolio-backtester][repo]
