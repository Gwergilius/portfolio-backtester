<!-- Hyperlinks -->
[spec]: ../../../specification.md
[plan-hu]: 2026-12-21-m2-simulator-and-benchmarks.hu.md
[plan-m1]: 2026-12-03-m1-data-and-universe.md
[ecb-hist]: https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.csv
[fred-dtb3]: https://fred.stlouisfed.org/graph/fredgraph.csv?id=DTB3

<!-- Image links -->

# M2: Simulator, Benchmarks and Metrics Implementation Plan

[Magyar változat][plan-hu]

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Run the core strategy (P1), its no-stop variant (P0) and its monthly-deposit variant (P1-D) on the M1 universe, next to the benchmarks B1–B3 and the partner reference R1, and compare them with one set of metrics.

**Architecture:** A new package `src/backtester/sim/` holds an event-style daily engine over a multi-currency cash ledger. It consumes plain pandas inputs (adjusted bars, FX series, universe lists), so everything is tested offline with hand-made data. B3 is the same engine fed with SPY; B1 and B2 are small closed-form accruals. The lecture 9 modules (`simulator.py`, `metrics.py`, `government.py`) stay untouched; `metrics.py` and `government.py` are reused.

**Tech Stack:** Python 3.13, pandas, NumPy, PyYAML, requests, pytest (all already in `pyproject.toml`).

**Spec:** [specification.md][spec]. Read sections 3, 5.1, 6, 7 and 11 (M2 row). Milestone M1 is described in [the M1 plan][plan-m1].

## Global Constraints

- Project root `Projects/Portfolio backtester/`; all paths are relative to it. Work on branch `feature/m2-simulator`.
- Documentation exists in English (`*.md`) and Hungarian (`*.hu.md`); a change to one is made to the other in the same commit.
- Python 3.13; code, identifiers and comments in English; docstrings on every non-private module, class and function. Tests are offline pytest tests named `tests/test_sim_*.py`.
- Initial deposit HUF 1,000,000 on the first trading day of the run. **Monthly deposit is optional, default 0** (HUF 100,000 only in the variant P1-D).
- Decision day: first trading day of each month (and of the run). The signal uses that day's close; the fill is at the **next trading day's open**, with slippage.
- Costs, all configuration values: commission USD 0.0035 per share, minimum USD 0.35 per order; currency conversion 0.03%; TBSZ monthly fee HUF 2,000 (the month's commissions count toward it; the shortfall is charged); dividend withholding 30%; cash earns no interest. **Slippage 0.05% is an assumption of this plan (the spec gives no number): the user confirms it at review.**
- Limits: max weight of one stock 15%, of one sector 30%, a limit blocks buys. Trailing stop 10%, rebalancing band 25% of the target, at most 3 buys per monthly decision (initial purchase, yearly recalibration, stop and fee sales are exempt).
- Computed in EUR with [ECB reference rates][ecb-hist]; the report also shows the final value in HUF.
- Stop and prices: split-adjusted closes without dividends. Dividends are credited on the ex-date to the shares held at the previous close.
- **No look-ahead** and **deterministic**: the same inputs give byte-identical output.
- Weighting in M2 is 1/N with the 15% cap. The weighting methods and their selection rule are M3; the engine takes the weighting as a function (Task 3).
- Out of scope (M3): whole-share runs, experiments over parameters, charts, S2–S7.

## Review Focus

1. **No monthly deposit (the default):** the run must work with a single deposit; XIRR and TWR must not divide by zero and must agree on total return. (Task 9)
2. **TBSZ fee with no cash left:** the fee must never push cash below zero; the shortfall is raised by a pro-rata sale. (Task 7)
3. **Missing bars:** a target ticker without a bar on the fill day, a halted holding, a delisted holding. No crash, no invented price; delisted positions close at the last known price. (Task 7)
4. **Split during the holding period:** value and shares must not jump by the split ratio. (Task 2)
5. **Target ticker with no price history at recalibration:** skipped with a warning; its weight stays in cash. (Task 7)

## File Structure

```text
config/default.yaml                 new section `simulation:`
config/partner_reference_tickers.csv  isin -> ticker mapping for R1
src/backtester/sim/
  config.py                         CostModel, RunConfig, load_run_config
  data.py                           ECB and FRED parsing, split-adjusted bars
  targets.py                        universe lists, 1/N weights
  ledger.py                         multi-currency cash, positions, cost arithmetic
  engine.py                         run_backtest and RunResult
  summary.py                        metrics of one run
  benchmarks.py                     B1 (DKJ), B2 (T-bill), B3 (SPY run), R1
src/backtester/cli.py               new command `backtest`
tests/test_sim_*.py                 one module per source module, plus test_sim_engine_*.py
```

---

### Task 1: Branch, run configuration and cost model

**Files:**
- Create: `src/backtester/sim/__init__.py`, `src/backtester/sim/config.py`
- Modify: `config/default.yaml` (add the `simulation:` section)
- Test: `tests/test_sim_config.py`

**Interfaces:**
- Produces: `CostModel` (frozen dataclass): `commission_per_share: float`, `commission_min_usd: float`, `fx_fee: float`, `slippage: float`, `dividend_tax: float`, `tbsz_monthly_fee_huf: float`.
- Produces: `RunConfig` (frozen dataclass): `start: date`, `end: date`, `initial_huf: float`, `monthly_huf: float`, `stop: float | None`, `band: float | None`, `max_buys: int`, `max_weight: float`, `max_sector_weight: float`, `costs: CostModel`.
- Produces: `load_run_config(path: Path, start: date, end: date, **overrides) -> RunConfig`: reads `simulation:` and replaces any field given in `overrides` (for example `monthly_huf=100_000`, `stop=None`).

- [ ] **Step 1: Commit the pending spec change on a branch.** `git switch -c feature/m2-simulator`, then commit `specification.md` and `specification.hu.md` as `docs: monthly deposit optional, default 0`.
- [ ] **Step 2: Write the failing tests**

```python
def test_defaults_from_yaml():
    cfg = load_run_config(Path("config/default.yaml"), date(2020, 1, 2), date(2025, 12, 31))
    assert (cfg.initial_huf, cfg.monthly_huf, cfg.stop, cfg.band) == (1_000_000, 0, 0.10, 0.25)
    assert (cfg.max_buys, cfg.max_weight, cfg.max_sector_weight) == (3, 0.15, 0.30)
    assert (cfg.costs.commission_per_share, cfg.costs.commission_min_usd) == (0.0035, 0.35)
    assert (cfg.costs.fx_fee, cfg.costs.dividend_tax, cfg.costs.tbsz_monthly_fee_huf) == (0.0003, 0.30, 2000)

def test_overrides_replace_fields():
    cfg = load_run_config(Path("config/default.yaml"), date(2020, 1, 2), date(2020, 12, 31), monthly_huf=100_000, stop=None)
    assert cfg.monthly_huf == 100_000 and cfg.stop is None
```

- [ ] **Step 3: Run** `pytest tests/test_sim_config.py -v`. Expected: FAIL (import error).
- [ ] **Step 4: Implement** the dataclasses and `load_run_config` in `sim/config.py`; add the `simulation:` keys to `config/default.yaml` with the Global Constraints values (`slippage: 0.0005` with a comment that it is an assumption).
- [ ] **Step 5: Run** the tests. Expected: PASS.
- [ ] **Step 6: Commit** `feat: simulation configuration and cost model`.

---

### Task 2: FX, T-bill and split-adjusted market data

**Files:**
- Create: `src/backtester/sim/data.py`
- Test: `tests/test_sim_data.py`

**Interfaces:**
- Consumes: `DataCache.json/frame` (cache.py), `PriceStore.bars/splits`, `DividendStore.dividends`, `adjust_for_splits` (see their docstrings).
- Produces: `FxRates` (frozen dataclass): `eurusd: pd.Series`, `eurhuf: pd.Series`, both daily (units per 1 EUR), forward-filled.
- Produces: `parse_ecb_history(text: str) -> FxRates` and `parse_fred_series(text: str) -> pd.Series` (fractions, e.g. 0.0525; FRED's missing-value marker `.` is dropped).
- Produces: `load_fx(cache: DataCache) -> FxRates` and `load_tbill(cache: DataCache) -> pd.Series`; they download [ECB history][ecb-hist] and [FRED DTB3][fred-dtb3] through `with_retries` and cache the text; nothing is cached when the download is empty.
- Produces: `split_adjusted(bars: pd.DataFrame, splits: pd.Series, dividends: pd.Series) -> pd.DataFrame` with columns `open`, `close`, `dividend`, index = trading dates, on the **latest split basis** (prices before a split divided by its ratio; dividends on the same basis).
- Produces: `load_bars(prices, dividends, tickers: Sequence[str]) -> dict[str, pd.DataFrame]`.

- [ ] **Step 1: Write the failing tests**

```python
def test_split_does_not_change_value():  # Review Focus 4
    bars = frame(open=[100, 100, 25], close=[100, 100, 26], dates=["2024-01-02", "2024-01-03", "2024-01-04"])
    out = split_adjusted(bars, pd.Series([4.0], index=[pd.Timestamp("2024-01-04")]), pd.Series(dtype=float))
    assert list(out["close"]) == [25, 25, 26]          # 100 shares before the split == 400 after
    assert list(out["open"]) == [25, 25, 25]

def test_dividend_is_on_the_adjusted_basis():
    out = split_adjusted(bars_with_split, splits, pd.Series([2.0], index=[pd.Timestamp("2024-01-03")]))
    assert out.loc["2024-01-03", "dividend"] == 0.5     # 4:1 split on 2024-01-04

def test_parse_ecb_history():
    text = "Date,USD,HUF,\n2024-01-03,1.10,390.0,\n2024-01-02,1.09,388.0,\n"
    fx = parse_ecb_history(text)
    assert fx.eurusd["2024-01-02"] == 1.09 and fx.eurhuf["2024-01-03"] == 390.0   # sorted ascending

def test_parse_fred_drops_missing_and_scales():
    s = parse_fred_series("DATE,DTB3\n2024-01-01,.\n2024-01-02,5.25\n")
    assert list(s) == [0.0525]
```

- [ ] **Step 2: Run** `pytest tests/test_sim_data.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement** the functions in `sim/data.py`. Check how `adjust_for_splits` already shifts dividends and reuse it if its basis matches; otherwise divide by the cumulative ratio of later splits.
- [ ] **Step 4: Run** the tests. Expected: PASS.
- [ ] **Step 5: Commit** `feat: FX, T-bill and split-adjusted data for the simulator`.

---

### Task 3: Universe lists and target weights

**Files:**
- Create: `src/backtester/sim/targets.py`
- Test: `tests/test_sim_targets.py`

**Interfaces:**
- Produces: `load_universe_lists(folder: Path) -> dict[pd.Period, pd.Series]`: for each `universe_YYYY-MM.csv` of the M1 output, the `sector` of every row with `selected == True`, indexed by ticker, sorted by ticker.
- Produces: `WeightFn = Callable[[date, Sequence[str], float], dict[str, float]]` (arguments: decision date, tickers, max weight of one stock).
- Produces: `equal_weights(as_of: date, tickers: Sequence[str], max_weight: float) -> dict[str, float]`: `min(1/N, max_weight)` each; the remainder is not allocated (it stays cash). Empty input gives `{}`.

- [ ] **Step 1: Write the failing tests**

```python
def test_equal_weights_below_cap_leaves_cash():
    w = equal_weights(date(2024, 1, 2), list("ABCD"), 0.15)       # 1/4 > 15%
    assert w == {t: 0.15 for t in "ABCD"} and sum(w.values()) == pytest.approx(0.60)

def test_equal_weights_thirty_stocks():
    assert set(equal_weights(date(2024, 1, 2), [f"T{i}" for i in range(30)], 0.15).values()) == {pytest.approx(1 / 30)}

def test_load_universe_lists_reads_only_selected(tmp_path):
    write_csv(tmp_path / "universe_2024-01.csv", {"MSFT": ("Technology", True), "XOM": ("Energy", False)})
    lists = load_universe_lists(tmp_path)
    assert list(lists[pd.Period("2024-01")].index) == ["MSFT"]
    assert lists[pd.Period("2024-01")]["MSFT"] == "Technology"
```

- [ ] **Step 2: Run** `pytest tests/test_sim_targets.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement** `load_universe_lists`, `equal_weights` and the `WeightFn` alias.
- [ ] **Step 4: Run** the tests. Expected: PASS.
- [ ] **Step 5: Commit** `feat: universe lists and equal target weights`.

---

### Task 4: Ledger and cost arithmetic

**Files:**
- Create: `src/backtester/sim/ledger.py`
- Test: `tests/test_sim_ledger.py`

**Interfaces:**
- Consumes: `CostModel` (Task 1).
- Produces: `class Ledger(costs: CostModel)` with `cash: dict[str, float]` (keys `"HUF"`, `"USD"`) and `shares: dict[str, float]`; one instance per run.
- Produces: `Ledger.deposit_huf(amount: float) -> None`.
- Produces: `Ledger.buy(ticker: str, budget_usd: float, open_price: float, usdhuf: float) -> Fill | None`: spends at most `budget_usd`. USD cash is used first, the rest is converted from HUF at `usdhuf` with the FX fee on the converted amount. The order costs the commission `max(0.35, 0.0035 * shares)` in USD and pays `open_price * (1 + slippage)`. Returns `None` when the budget does not cover the minimum commission plus a positive amount.
- Produces: `Ledger.sell(ticker: str, shares: float, open_price: float) -> Fill`: the price is `open_price * (1 - slippage)`; proceeds minus the commission go to USD cash.
- Produces: `Fill` (frozen dataclass): `ticker`, `side` (`"buy"|"sell"`), `shares`, `price`, `commission_usd`, `fx_cost_usd`, `slippage_usd`.
- Produces: `Ledger.dividend(ticker: str, per_share: float) -> float`: credits `shares * per_share * (1 - dividend_tax)` to USD cash and returns the tax withheld in USD.
- Produces: `Ledger.pay_fee_huf(amount_huf: float, usdhuf: float) -> float`: pays from HUF cash, then from USD cash (with the FX fee), and returns the HUF amount it could **not** pay.

- [ ] **Step 1: Write the failing tests** (hand-computed; values from the Global Constraints)

```python
def test_buy_converts_forint_and_charges_costs():
    led = Ledger(COSTS)                      # fx 0.0003, slippage 0.0005, commission 0.0035 / min 0.35
    led.deposit_huf(500_000)
    fill = led.buy("A", budget_usd=1250.0, open_price=100.0, usdhuf=400.0)
    usd = 1250.0 * (1 - 0.0003)              # forint converted to a USD 1250 budget, 0.03% fee
    assert fill.commission_usd == 0.35       # 12.48 shares * 0.0035 = 0.044 < minimum
    assert fill.shares == pytest.approx((usd - 0.35) / 100.05)
    assert led.cash["USD"] == pytest.approx(0.0, abs=1e-9)
    assert led.cash["HUF"] == pytest.approx(500_000 - 1250.0 * 400.0)

def test_sell_applies_slippage_and_commission():
    led = ledger_holding("A", shares=10, usd=0)
    fill = led.sell("A", 10, open_price=100.0)
    assert fill.price == pytest.approx(99.95) and led.cash["USD"] == pytest.approx(10 * 99.95 - 0.35)

def test_dividend_withholding():
    led = ledger_holding("A", shares=10, usd=0)
    assert led.dividend("A", 1.0) == pytest.approx(3.0) and led.cash["USD"] == pytest.approx(7.0)

def test_fee_uses_forint_then_dollars_and_reports_shortfall():
    led = Ledger(COSTS); led.deposit_huf(1000); led.cash["USD"] = 1.0
    # 1,000 HUF cash + USD 1.00 (= 400 * (1 - 0.0003) = 399.88 HUF) pays 1,399.88 of 2,000
    assert led.pay_fee_huf(2000, usdhuf=400.0) == pytest.approx(600.12)
    assert led.cash == {"HUF": 0.0, "USD": 0.0}
```

- [ ] **Step 2: Run** `pytest tests/test_sim_ledger.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement** `Ledger` and `Fill`. Cash balances never go negative; every method that cannot be paid in full does less, never more.
- [ ] **Step 4: Run** the tests. Expected: PASS.
- [ ] **Step 5: Commit** `feat: multi-currency ledger with the IBKR TBSZ cost arithmetic`.

---

### Task 5: Engine core: calendar, deposits, initial purchase, dividends, monthly buys

**Files:**
- Create: `src/backtester/sim/engine.py`
- Test: `tests/test_sim_engine_core.py`

**Interfaces:**
- Consumes: `Ledger`, `RunConfig`, `FxRates`, `WeightFn`/`equal_weights`, bars from `split_adjusted`, universe lists from `load_universe_lists`.
- Produces: `run_backtest(bars: dict[str, pd.DataFrame], fx: FxRates, universe: dict[pd.Period, pd.Series], config: RunConfig, weights: WeightFn = equal_weights) -> RunResult`.
- Produces: `RunResult` (frozen dataclass): `value_eur: pd.Series` (daily total value incl. cash, at the close), `flows_eur: pd.Series` (external deposits per day, EUR), `cash_eur: pd.Series`, `costs_eur: dict[str, float]` (keys `commission`, `fx`, `tbsz_fee`, `slippage`), `dividend_tax_eur: float`, `trades: pd.DataFrame` (columns `ticker, entry, exit, cost, proceeds, open`, as `metrics.trade_stats` expects, in USD), `orders: pd.DataFrame` (columns `date, ticker, side, reason, shares, price`), `warnings: list[str]`.
- Order `reason` values: `initial`, `deposit`, `rebuy`, `rebalance`, `recalibration`, `stop`, `drop`, `fee`, `delisted`.

Day loop (each trading day of the calendar, which is the union of bar dates inside `[start, end]`): (1) credit ex-date dividends; (2) execute the orders queued the previous day at today's open, sales first; (3) mark to market at the close; (4) on a decision day credit the deposit (initial on the first day, `monthly_huf` on later ones), then queue next-open orders. Value in EUR is `HUF/eurhuf + USD/eurusd + positions` at the day's rates.

Buy rules on a decision day (rules 1–3 of spec chapter 3): the target is `weights(...)` of the current list; underweight stocks are ranked by value shortfall against target; at most `max_buys` are bought, each for `min(shortfall, remaining cash)` in fractional shares; a buy that would take a stock above `max_weight` or a sector above `max_sector_weight` is reduced or skipped. The initial purchase and recalibration buy all targets and are exempt from `max_buys`.

- [ ] **Step 1: Write the failing tests** (the hand-computed mini example of the spec's M2 criterion; all costs 0, EURUSD 1.0, EURHUF 400, `max_weight` 1.0, `stop=None`, `band=None`, two stocks A and B in the January list, trading days 2024-01-02..04)

```python
# A: open 10,10,10  close 10,11,12     B: open 20,20,20  close 20,20,18
def test_mini_example_zero_costs():
    res = run_backtest(BARS, FX, UNIVERSE, config(initial_huf=400_000, costs=ZERO))
    assert res.orders[["ticker", "shares", "price"]].values.tolist() == [["A", 50, 10], ["B", 25, 20]]   # EUR 1000 -> 500 each, filled on day 2
    assert list(res.value_eur) == [1000, 1050, 1050]     # day 2: 50*11 + 25*20; day 3: 50*12 + 25*18
    assert list(res.flows_eur) == [1000, 0, 0]
    assert res.trades.empty or res.trades["open"].all()

def test_dividend_is_paid_on_the_ex_date_net_of_withholding():
    res = run_backtest(bars_with_dividend(A_day3=1.0), FX, UNIVERSE, config(costs=ZERO_WITH_TAX_30))
    assert res.value_eur.iloc[2] == pytest.approx(1050 + 50 * 1.0 * 0.7) and res.dividend_tax_eur == pytest.approx(15.0)

def test_monthly_deposit_buys_at_most_three_underweights():
    # five targets; deposit HUF 400,000 on 2024-02-01; shortfalls rank C > D > E > A > B
    res = run_backtest(FIVE_STOCKS, FX, UNIVERSE5, config(monthly_huf=400_000, costs=ZERO))
    assert list(res.orders.query("reason == 'deposit'")["ticker"]) == ["C", "D", "E"]

def test_deposit_cash_is_filled_next_open_not_same_day():
    res = run_backtest(BARS_TWO_MONTHS, FX, UNIVERSE, config(monthly_huf=400_000, costs=ZERO))
    assert res.orders.query("reason == 'deposit'")["date"].min() == pd.Timestamp("2024-02-02")  # decision 2024-02-01
```

- [ ] **Step 2: Run** `pytest tests/test_sim_engine_core.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement** `run_backtest` and `RunResult`. Keep the day loop in one function and the order-building rules in small private functions (`_decide_buys`, `_apply_limits`) so Tasks 6 and 7 add rules without rewriting the loop. `run_backtest` raises `ValueError` when a held ticker has no `bars` entry at all.
- [ ] **Step 4: Run** the tests. Expected: PASS.
- [ ] **Step 5: Commit** `feat: simulator core with deposits, dividends and monthly buys`.

---

### Task 6: Trailing stop, rebuy and the no-stop variant

**Files:**
- Modify: `src/backtester/sim/engine.py`
- Test: `tests/test_sim_engine_stop.py`

**Interfaces:**
- Consumes: Task 5 engine. Produces no new public names: `config.stop` is `0.10` for P1 and `None` for P0.

Rule (spec chapter 3, rule 2): the peak is the highest close since purchase (the buy day's close counts). When `close <= peak * (1 - stop)` the whole position is queued for sale at the next open (`reason="stop"`). The proceeds stay cash until the next decision day, where the stock is bought back to its target weight if it is still in the list (`reason="rebuy"`, counts toward `max_buys`); the peak restarts at the new purchase.

- [ ] **Step 1: Write the failing tests** (single stock A, zero costs, open 10 on all days; closes as listed)

```python
def test_stop_triggers_below_ten_percent_from_peak():
    # closes 10, 12, 12, 10.7, 10.7  -> 10.7 <= 12 * 0.9 = 10.8
    res = run_backtest(bars(closes=[10, 12, 12, 10.7, 10.7], opens=[10, 10, 10, 10, 10.5]), FX, U, config(stop=0.10, costs=ZERO))
    sale = res.orders.query("reason == 'stop'").iloc[0]
    assert sale["date"] == DAY5 and sale["price"] == 10.5          # signal day 4 close, fill day 5 open

def test_exactly_ten_percent_triggers_and_nine_does_not():
    assert stops(closes=[10, 12, 10.8]) and not stops(closes=[10, 12, 10.81])

def test_p0_never_sells_on_a_drop():
    res = run_backtest(bars(closes=[10, 12, 6, 6]), FX, U, config(stop=None, costs=ZERO))
    assert res.orders.query("side == 'sell'").empty

def test_proceeds_wait_for_the_next_decision_day_then_rebuy():
    res = run_backtest(TWO_MONTHS_AFTER_STOP, FX, U, config(stop=0.10, costs=ZERO))
    rebuy = res.orders.query("reason == 'rebuy'").iloc[0]
    assert rebuy["date"] == pd.Timestamp("2024-02-02") and res.cash_eur.loc["2024-01-25"] > 0   # idle in between

def test_peak_restarts_after_rebuy():
    # after the rebuy at 9, a close of 8.5 (-5.6% from the old peak 12 but < 10% from 9) must not trigger
    assert not stops_again(closes_after_rebuy=[9, 8.5])
```

- [ ] **Step 2: Run** `pytest tests/test_sim_engine_stop.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement** peak tracking per position and the stop and rebuy rules in the engine. Compare with a tolerance of `1e-12` so the exact-10% case triggers.
- [ ] **Step 4: Run** the tests. Expected: PASS.
- [ ] **Step 5: Commit** `feat: trailing stop with rebuy on the next decision day`.

---

### Task 7: Weight maintenance, yearly recalibration, TBSZ fee and missing bars

**Files:**
- Modify: `src/backtester/sim/engine.py`
- Test: `tests/test_sim_engine_portfolio.py`

**Interfaces:**
- Consumes: Task 5 and 6 engine. No new public names.

Rules:
- **Band** (rule 3): on a monthly decision day, a stock whose weight (of total portfolio value) exceeds `target * (1 + band)` is sold down to its target (`reason="rebalance"`; sales are not counted toward `max_buys`). `band=None` disables it.
- **Recalibration** (rule 1): on the first trading day of January the list of that month replaces the targets. Stocks no longer listed are sold in full (`drop`); all others are aligned to the new target (`recalibration`), sales first, so the proceeds fund the buys.
- **TBSZ fee:** on the first trading day of each month the fee of the previous month is `max(0, tbsz_monthly_fee_huf - commissions of that month in HUF)`, charged at that day's open through `Ledger.pay_fee_huf`; the last month is charged on the final day. A shortfall is raised by selling every position pro rata at the open (`reason="fee"`), enough to cover the shortfall plus the commissions of those sales; cash never goes negative.
- **Missing bars:** a target ticker with no bar on the fill day is skipped that day (retried at the next decision) and a warning is added; a ticker with no bars at all at recalibration is skipped with a warning and its weight stays cash. A held ticker with no bar for **5 consecutive calendar-trading days** is closed at its last known close on the fifth day (`reason="delisted"`, no slippage, commission applies); the position keeps its last close as its value until then.

- [ ] **Step 1: Write the failing tests** (zero costs unless stated)

```python
def test_band_sells_only_above_twenty_five_percent_of_target():
    # A, B target 50% each; A worth 600 / B 400 -> 60% < 62.5%: no sale; A 700 / B 400 -> 63.6%: sell down to 50%
    assert sells("rebalance", a_value=600, b_value=400) == 0
    assert sells("rebalance", a_value=700, b_value=400) == pytest.approx((700 - 550) / A_PRICE)

def test_recalibration_sells_dropouts_and_buys_new_names():
    res = run_backtest(TWO_YEARS, FX, {Jan1: [A, B], Jan2: [A, C]}, config(costs=ZERO))
    yr2 = res.orders[res.orders["date"] >= JAN_YEAR2_FILL]
    assert set(yr2.query("reason == 'drop'")["ticker"]) == {"B"} and "C" in set(yr2.query("reason == 'recalibration'")["ticker"])

def test_tbsz_fee_is_topped_up_to_two_thousand_forint():
    # one buy of USD 0.35 commission = HUF 140 at USDHUF 400; fee due = 2000 - 140
    res = run_backtest(ONE_MONTH, FX_400, U, config(costs=COSTS_ONLY_TBSZ_AND_COMMISSION))
    assert res.costs_eur["tbsz_fee"] == pytest.approx((2000 - 140) / EURHUF)

def test_fee_with_no_cash_sells_pro_rata_and_cash_stays_non_negative():   # Review Focus 2
    res = run_backtest(FULLY_INVESTED_THREE_MONTHS, FX, U, config(monthly_huf=0, costs=DEFAULT_COSTS))
    assert (res.cash_eur >= -1e-9).all() and not res.orders.query("reason == 'fee'").empty

def test_missing_fill_day_bar_skips_the_ticker_with_a_warning():           # Review Focus 3
    res = run_backtest(A_HAS_NO_BAR_ON_FILL_DAY, FX, U, config(costs=ZERO))
    assert any("A" in w for w in res.warnings) and "A" not in set(res.orders["ticker"].iloc[:1])

def test_delisted_holding_closes_at_last_close_after_five_missing_days():
    res = run_backtest(A_STOPS_TRADING, FX, U, config(costs=ZERO))
    sale = res.orders.query("reason == 'delisted'").iloc[0]
    assert sale["price"] == LAST_CLOSE_OF_A and sale["date"] == FIFTH_MISSING_DAY

def test_target_without_price_history_stays_cash():                         # Review Focus 5
    res = run_backtest(LIST_HAS_TICKER_WITHOUT_BARS, FX, U, config(costs=ZERO))
    assert any("NOBARS" in w for w in res.warnings)
    assert res.cash_eur.iloc[-1] == pytest.approx(NOBARS_TARGET_SHARE * INITIAL_EUR)
```

- [ ] **Step 2: Run** `pytest tests/test_sim_engine_portfolio.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement** the four rules in the engine, each in its own private function.
- [ ] **Step 4: Run** the new tests and then `pytest tests/test_sim_engine_core.py tests/test_sim_engine_stop.py -v`. Expected: all PASS.
- [ ] **Step 5: Commit** `feat: rebalancing band, yearly recalibration, TBSZ fee and missing-bar handling`.

---

### Task 8: Look-ahead, determinism and sector-limit tests

**Files:**
- Test: `tests/test_sim_engine_integrity.py`
- Modify: `src/backtester/sim/engine.py` only if a test exposes a defect.

**Interfaces:**
- Consumes: `run_backtest`. Produces: nothing new.

- [ ] **Step 1: Write the tests** (they should pass if Tasks 5–7 are right; a failure is a bug to fix in the engine)

```python
def test_no_look_ahead_truncating_the_future_changes_nothing():
    full = run_backtest(BARS_YEAR, FX, U, config(monthly_huf=100_000))
    cut = run_backtest(truncate(BARS_YEAR, DAY_D), FX_to(DAY_D), U, config(monthly_huf=100_000, end=DAY_D))
    assert full.value_eur[:DAY_D].equals(cut.value_eur[:DAY_D])

def test_no_look_ahead_changing_prices_after_D_changes_nothing_up_to_D():
    scrambled = scramble_prices_after(BARS_YEAR, DAY_D)
    assert run_backtest(scrambled, FX, U, config()).orders.query("date <= @DAY_D").equals(
        run_backtest(BARS_YEAR, FX, U, config()).orders.query("date <= @DAY_D"))

def test_two_runs_are_identical():
    a, b = (run_backtest(BARS_YEAR, FX, U, config()) for _ in range(2))
    assert a.value_eur.equals(b.value_eur) and a.orders.equals(b.orders)

def test_sector_limit_blocks_buys():
    # four targets, three in sector S: S may hold at most 30% of the portfolio
    res = run_backtest(THREE_IN_ONE_SECTOR, FX, U_WITH_SECTORS, config(max_weight=0.5, costs=ZERO))
    assert sector_weight(res, "S") <= 0.30 + 1e-9
```

- [ ] **Step 2: Run** `pytest tests/test_sim_engine_integrity.py -v`. Expected: PASS (fix the engine if not).
- [ ] **Step 3: Commit** `test: look-ahead, determinism and sector limit of the simulator`.

---

### Task 9: Metrics of a run

**Files:**
- Create: `src/backtester/sim/summary.py`
- Test: `tests/test_sim_summary.py`

**Interfaces:**
- Consumes: `RunResult`; `metrics.twr_returns(value, deposit)`, `metrics.performance(returns, rf_annual)`, `metrics.trade_stats(trades)`, `metrics.xirr(flows)`, `metrics.geometric_losses(equity, bench)`.
- Produces: `summarise(result: RunResult, eurhuf_last: float, rf_annual: float, bench_equity: pd.Series | None = None) -> dict` with keys: `final_value_eur`, `final_value_huf`, `total_deposits_eur`, `total_fees_eur` (commission + fx + tbsz_fee), `slippage_eur`, `dividend_tax_eur`, `xirr`, `avg_cash_share`, everything `performance` returns (computed on TWR returns), `trades`, `win_rate`, `profit_factor`, and, when `bench_equity` is given, the three `geo_*` losses.
- Produces: `equity_curve(result: RunResult) -> pd.Series`: `(1 + twr_returns).cumprod()`, the series the geometric losses compare.
- Produces: `compare(summaries: dict[str, dict]) -> pd.DataFrame`: one column per run name, one row per metric, in a fixed row order.

- [ ] **Step 1: Write the failing tests**

```python
def test_single_deposit_xirr_equals_total_return_annualised():             # Review Focus 1
    res = result(values=[1000, 1000, 1100], flows=[1000, 0, 0], dates=["2024-01-02", "2024-07-02", "2025-01-02"])
    s = summarise(res, eurhuf_last=400.0, rf_annual=0.0)
    assert s["xirr"] == pytest.approx(0.10, abs=0.002) and s["total_return"] == pytest.approx(0.10)

def test_monthly_deposits_do_not_count_as_return():
    res = result(values=[1000, 1500, 1500], flows=[1000, 500, 0])           # 500 added, nothing earned
    assert summarise(res, 400.0, 0.0)["total_return"] == pytest.approx(0.0)

def test_totals_and_huf_value():
    s = summarise(RESULT_WITH_COSTS, eurhuf_last=400.0, rf_annual=0.0)
    assert s["final_value_huf"] == s["final_value_eur"] * 400.0
    assert s["total_fees_eur"] == pytest.approx(RESULT_WITH_COSTS.costs_eur["commission"] + RESULT_WITH_COSTS.costs_eur["fx"] + RESULT_WITH_COSTS.costs_eur["tbsz_fee"])

def test_compare_has_a_column_per_run_in_fixed_row_order():
    table = compare({"P1": s1, "P0": s0})
    assert list(table.columns) == ["P1", "P0"] and table.index[0] == "final_value_eur"
```

- [ ] **Step 2: Run** `pytest tests/test_sim_summary.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement** `summarise`, `equity_curve`, `compare`. XIRR flows: each day's deposit as a negative amount, the final value as a positive amount on the last day; days are summed per date. `avg_cash_share` is the mean of `cash_eur / value_eur`.
- [ ] **Step 4: Run** the tests. Expected: PASS.
- [ ] **Step 5: Commit** `feat: metrics of a simulation run`.

---

### Task 10: Benchmarks B1, B2 and B3

**Files:**
- Create: `src/backtester/sim/benchmarks.py`
- Test: `tests/test_sim_benchmarks.py`

**Interfaces:**
- Consumes: `government.yield_at`, `government.load_yields` (yields as fractions, index month end, columns tenor in years), `FxRates`, `run_backtest`, `RunResult`.
- Produces: `dkj_result(deposits_huf: pd.Series, yields: pd.DataFrame, fx: FxRates) -> RunResult`: B1. Each deposit buys a 12-month bill at the 1-year yield of the last curve published **before** the purchase day, simple interest over the term, accruing geometrically day by day; at maturity the value is rolled for another 12 months at the then curve. No fees, no conversion. `value_eur` is the HUF value divided by the day's `eurhuf`; `flows_eur` the deposits likewise.
- Produces: `tbill_result(deposits_huf: pd.Series, tbill: pd.Series, fx: FxRates, fx_fee: float) -> RunResult`: B2. Each deposit is converted to USD (with `fx_fee`) and the balance accrues daily at `1 + rate * days / 360` with the last published DTB3 rate; `value_eur` is the USD balance divided by `eurusd`.
- Produces: `etf_result(bars: dict[str, pd.DataFrame], fx: FxRates, config: RunConfig, ticker: str = "SPY") -> RunResult`: B3, `run_backtest` with the single-name list `{ticker}` for every month, `stop=None`, `band=None`, `max_weight=1.0`, `max_sector_weight=1.0`, other settings unchanged. SPY's price already carries the expense ratio; the dividends carry the same withholding as the stocks.
- Produces: `deposit_schedule(days: pd.DatetimeIndex, initial_huf: float, monthly_huf: float) -> pd.Series`: HUF deposit per day (initial on the first day, monthly on the first trading day of each later month); used by B1 and B2 so all runs share one schedule rule.

- [ ] **Step 1: Write the failing tests**

```python
def test_dkj_one_deposit_over_a_year_with_flat_curve():
    res = dkj_result(deposit_schedule(YEAR_DAYS, 400_000, 0), flat_yields(0.06), FX_400)
    assert res.value_eur.iloc[0] == pytest.approx(1000.0)                    # day 0: nothing accrued yet
    assert res.value_eur.iloc[-1] == pytest.approx(1000.0 * 1.06, rel=1e-3)  # 12 months, simple 6%

def test_dkj_rolls_at_maturity_at_the_then_yield():
    res = dkj_result(deposit_schedule(TWO_YEAR_DAYS, 400_000, 0), yields_6_then_3(), FX_400)
    assert res.value_eur.iloc[-1] == pytest.approx(1000.0 * 1.06 * 1.03, rel=2e-3)

def test_dkj_uses_the_curve_before_the_purchase_day():
    # curve published on the purchase day itself must not be used (no look-ahead)
    assert dkj_rate_used(purchase=date(2024, 2, 1), curves={"2024-01-31": 0.05, "2024-02-29": 0.09}) == 0.05

def test_tbill_converts_with_fee_and_accrues():
    res = tbill_result(deposit_schedule(DAYS_91, 400_000, 0), flat_tbill(0.05), FX_400_110, fx_fee=0.0003)
    assert res.value_eur.iloc[0] == pytest.approx(1000.0 * (1 - 0.0003))
    assert res.value_eur.iloc[-1] == pytest.approx(1000.0 * (1 - 0.0003) * (1 + 0.05 * 90 / 360), rel=1e-6)

def test_etf_result_is_one_name_without_stop():
    res = etf_result(SPY_BARS, FX, config(monthly_huf=0), "SPY")
    assert set(res.orders["ticker"]) == {"SPY"} and res.orders.query("reason == 'stop'").empty
```

- [ ] **Step 2: Run** `pytest tests/test_sim_benchmarks.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement** the four functions. B1 uses the MNB yield file `data/mnb_benchmark_yields.xls` as the stand-in for the ÁKK reference yield (the same source as the lecture 9 prototype; say so in the docstring).
- [ ] **Step 4: Run** the tests. Expected: PASS.
- [ ] **Step 5: Commit** `feat: benchmarks B1 (DKJ), B2 (T-bill) and B3 (SPY)`.

---

### Task 11: Partner reference R1

**Files:**
- Create: `config/partner_reference_tickers.csv`, `src/backtester/sim/reference.py`
- Test: `tests/test_sim_reference.py`

**Interfaces:**
- Consumes: `data/partner_reference_holdings.csv`, `data/partner_reference_summary.csv`, `run_backtest`.
- Produces: `actual_return(summary_path: Path) -> float`: the statement's `total_return` (`-0.010520`).
- Produces: `load_reference_weights(holdings_path: Path, mapping_path: Path) -> tuple[dict[str, float], list[str]]`: weights by mapped ticker from `value_eur`, **renormalised over the included rows**, and the list of excluded names (for the report).
- Produces: `replay_result(bars, fx, config: RunConfig, weights: dict[str, float]) -> RunResult`: a fixed portfolio: one list for every month, `weights` returned by a `WeightFn` that ignores the cap, `stop=None`, `band=None`, `monthly_huf=0`, `max_weight=1.0`, `max_sector_weight=1.0`.
- `config/partner_reference_tickers.csv` columns: `isin,ticker,include,note`. Draft it from the holdings: US-listed names map to their tickers; the two ETFs map to proxies (`QQQ` for the Nasdaq-100 ETF, `IXN` for the iShares S&P Global IT ETF), marked `note=proxy`; `UMG` (EUR listing, no US data) gets `include=no`; `FI`/`FISV` and `SAP` (ADR) get `note=verify`. **The user verifies the file before the real run** (the holdings file marks every ticker `ticker_verified = no`).

- [ ] **Step 1: Write the failing tests**

```python
def test_actual_return_reads_the_summary():
    assert actual_return(DATA / "partner_reference_summary.csv") == pytest.approx(-0.01052)

def test_weights_are_renormalised_and_exclusions_reported():
    weights, excluded = load_reference_weights(HOLDINGS_3_ROWS, MAPPING_ONE_EXCLUDED)
    assert sum(weights.values()) == pytest.approx(1.0) and excluded == ["Universal Music Group N.V."]

def test_replay_is_a_single_purchase_without_stop():
    res = replay_result(BARS, FX, config(), {"A": 0.5, "B": 0.5})
    assert set(res.orders["reason"]) <= {"initial", "fee"}

def test_mapping_covers_every_holding():
    mapped = {r["isin"] for r in read_csv(Path("config/partner_reference_tickers.csv"))}
    assert mapped == {r["isin"] for r in read_csv(DATA / "partner_reference_holdings.csv")}
```

- [ ] **Step 2: Run** `pytest tests/test_sim_reference.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement** the module and the mapping file.
- [ ] **Step 4: Run** the tests. Expected: PASS.
- [ ] **Step 5: Commit** `feat: partner reference R1 (actual result and fixed-portfolio replay)`.

---

### Task 12: The `backtest` command and the M2 acceptance run

**Files:**
- Modify: `src/backtester/cli.py`, `config/default.yaml` (`end: 2026-12-15`), `README.md`, `README.hu.md`, `docs/project-document.md`, `docs/project-document.hu.md`
- Test: `tests/test_cli_backtest.py`

**Interfaces:**
- Consumes: Tasks 1–11; `real_providers` and the `main(argv, providers=None)` pattern of `cli.py`.
- Produces: command `python -m backtester.cli backtest --universe <folder> --period test|heldout --out <folder> [--monthly-huf N] [--config path]`. `test` covers 2020-01-02 to 2025-12-31, `heldout` 2026-01-02 to 2026-12-15 (one year, run once at the very end; the report text says it is an example, not proof). Every run starts with HUF 1,000,000.
- Produces: `run_all(providers, market, universe_lists, config) -> dict[str, RunResult]` with keys `P1`, `P0`, `P1-D`, `B1`, `B2`, `B3` and, for `heldout`, `R1`. `P1-D` uses `monthly_huf=100_000`; `B1`–`B3` are computed for both schedules: `B1`, `B2`, `B3` (no monthly deposit) and `B1-D`, `B2-D`, `B3-D` (HUF 100,000 a month), so every strategy column has a benchmark with the same deposits.
- Output files in `--out`: `summary_<period>.csv` and `summary_<period>.md` (the `compare` table, EUR and HUF final values, the R1 actual `-1.05%` beside the replay's TWR for `heldout`), `orders_<run>_<period>.csv`, `warnings_<period>.txt`.
- The risk-free rate for Sharpe and Sortino is the mean of DTB3 over the period.
- Data check at the start of the run: if the cached bars of any needed ticker end before the period's last day, print which tickers and re-fetch them (extend `PriceStore.bars` with `refresh: bool = False` passed to `DataCache.frame`).

- [ ] **Step 1: Write the failing test** with fake providers (the CLI test pattern of `tests/test_cli.py`)

```python
def test_backtest_writes_summary_and_orders(tmp_path):
    code = main(["backtest", "--universe", str(UNIVERSE_FIXTURE), "--period", "test", "--out", str(tmp_path)], providers=FAKES, market=FAKE_MARKET)
    assert code == 0
    table = pd.read_csv(tmp_path / "summary_test.csv", index_col=0)
    assert {"P1", "P0", "P1-D", "B1", "B2", "B3"} <= set(table.columns)
    assert (tmp_path / "orders_P1_test.csv").is_file() and (tmp_path / "warnings_test.txt").is_file()

def test_heldout_adds_the_reference_column(tmp_path):
    main(["backtest", "--universe", str(UNIVERSE_FIXTURE), "--period", "heldout", "--out", str(tmp_path)], providers=FAKES, market=FAKE_MARKET)
    assert "R1" in pd.read_csv(tmp_path / "summary_heldout.csv", index_col=0).columns
```

- [ ] **Step 2: Run** `pytest tests/test_cli_backtest.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement** `run_all` and the `backtest` subcommand; output CSV and Markdown with `\n` line endings.
- [ ] **Step 4: Run the whole suite** `pytest -q`. Expected: all PASS, no network.
- [ ] **Step 5: Real-data run (needs the user's `.env`).** Ask the user to verify `config/partner_reference_tickers.csv`. Set `end: 2026-12-15` in `config/default.yaml`, then run `python -m backtester.cli backtest --universe output/full --period test --out output/m2` and the same with `--period heldout`. Read `warnings_*.txt`; list every warning class in the README instead of hiding it. Expected: the `P1`, `P0`, `P1-D`, `B1`–`B3` columns for `test`, the same plus `R1` for `heldout`.
- [ ] **Step 6: Check the M2 acceptance criteria** and tick them in the README: the hand-computed example matches (Task 5), stop and rebalancing are tested (Tasks 6–7), P1 and the benchmarks appear in one table with the same metrics (this run).
- [ ] **Step 7: Update the documents** (English and Hungarian): README status line and results tables for both periods, the M2 row in both `project-document` files, and a short note that the monthly deposit defaults to 0 and P1-D is the HUF 100,000 variant.
- [ ] **Step 8: Commit** `feat: backtest command and M2 results`. Do not push; open the pull request only when the user asks.

---

## Self-review

- **Spec coverage:** chapter 3 (deposits, fractional shares, fees, 3-buy limit, execution, cash, currency, FX: Tasks 4–7), rules 1–4 (Tasks 6–7, P0 in Task 6), risk limits (Tasks 5, 8), 4.3 dropouts and delisting (Task 7), 5.1 variants P1/P0/P1-D (Tasks 6, 12), chapter 6 B1–B3 and R1 (Tasks 10–11), 7.3 metrics (Task 9), 7.2 look-ahead test (Task 8), M2 criteria (Tasks 5, 8, 12). Not in M2 by design: 5.2 weighting methods, 7.4 experiments, whole-share run, charts.
- **Open points for the review:** slippage 0.05% (assumption); fee shortfall raised by pro-rata sale (spec silent); B1 uses the MNB yield file instead of the ÁKK reference yield (same source as the prototype); the R1 ticker mapping and its ETF proxies need the user's check; the held-out period reads prices to 2026-12-15, while the M1 universe files end in 2026-11 (the January 2026 list is all the held-out run needs).
