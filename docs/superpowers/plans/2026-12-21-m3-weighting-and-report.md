# M3: Weighting Methods, Experiments and Report Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add the six weighting methods and the yearly selection rule of the specification (5.2), run the one-dimension-at-a-time experiments (7.4) on the test years and the held-out year, and write the report with tables and charts.

**Architecture:** A new module `backtester.sim.weighting` produces target weights from the 3-year daily returns known before the decision day and plugs into the existing `weights` parameter of `run_backtest`. Two engine options (recalibration period, whole shares) are added to `RunConfig`. A new `backtester.sim.experiments` module builds the variants, runs them on the M2 engine and tabulates the sensitivity; `backtester.sim.report_m3` draws the charts. Two CLI subcommands (`experiments`, `report`) drive them.

**Tech Stack:** Python 3.13, pandas, NumPy, SciPy (new: SLSQP optimiser, hierarchical clustering), matplotlib, pytest. Everything from M1 and M2 is reused.

**Spec:** [specification.md](../../../specification.md) (5.2, 7.1, 7.2, 7.3, 7.4, 11, Deliverables); M2 plan: [2026-12-21-m2-simulator-and-benchmarks.md](2026-12-21-m2-simulator-and-benchmarks.md).

## Global Constraints

- Weights are computed at every recalibration from the **daily returns of the last 3 years, using only data known on the decision day**; the last year of the window is the inner test (2 years training, 1 year test).
- The 15% cap on one stock and the 30% cap on one sector apply to every method; weights that cannot be placed under the cap stay cash.
- Max Sharpe: 15% weight cap; the risk-free rate is the current 3-month USD bill yield and must be below every estimated return.
- **Selection rule:** a more complex method is used only if its Sharpe ratio on the inner test beats that of 1/N; otherwise 1/N. The choice repeats every year and is never made on the test period.
- Test years 2020-01-02 to 2025-12-31, one continuous run, HUF 1 M initial, no monthly deposit; held-out 2026-01-02 to 2026-12-15, **run once, at the very end**, only for the frozen base case.
- Experiments vary **one dimension at a time** from the base case: weighting (1/N, inverse vol, HRP, min. variance, max Sharpe, Michaud; base: the 5.2 rule), trailing stop (none, 5%, 10%, 15%, 20%; base 10%), recalibration period (6 months, 1 year, 2 years; base 1 year), rebalancing band (none, 10%, 25%, 50%; base 25%), monthly deposit (0, 50, 100, 200, 400 thousand HUF; base 0), share count (fractional, whole; base fractional), dividend tax (30%, 15%; base 30%).
- The report shows the sensitivity around each parameter and the **number of variants tried**; the held-out year is shown only as an example next to the test years.
- Every strategy and benchmark is measured with the same metric functions (`backtester.sim.summary`).
- Chat in Hungarian, documentation in English plus a `*.hu.md` twin, code and comments in English; tests are pytest, parameterised where values vary, with plain `assert`; Markdown uses reference-style links.
- No push and no pull request until the user asks.

## Review Focus

1. **Short history:** a stock with fewer than `min_history_days` returns in the window (new listing) must not break the optimisers; it takes its 1/N share and the rest is optimised over the remaining budget.
2. **Singular covariance:** duplicate share classes (GOOG/GOOGL) or more stocks than days must still give finite weights (shrinkage), never an exception or NaN.
3. **Cap infeasible:** with fewer than 7 stocks the 15% cap cannot reach 100%; weights stay at the cap and the rest is cash, for every method.
4. **Look-ahead:** changing any price on or after the decision day must not change the weights; the window ends on the previous close.
5. **Max Sharpe with a risk-free rate above some estimated return:** the rate is lowered just below the lowest estimated return and the weights stay valid; Michaud with a fixed seed is deterministic.

---

### Task 1: SciPy, weighting configuration, window, cap and the simple methods

**Files:**
- Modify: `pyproject.toml` (add `scipy` to dependencies), `config/default.yaml`, `src/backtester/sim/config.py`
- Create: `src/backtester/sim/weighting.py`
- Test: `tests/test_sim_weighting.py`

**Interfaces:**
- Consumes: nothing new.
- Produces:
  - `WeightingConfig` (frozen dataclass: `window_years: int`, `inner_test_days: int`, `min_history_days: int`, `shrinkage: float`, `michaud_samples: int`, `seed: int`) and `load_weighting_config(path: Path) -> WeightingConfig` reading the new `weighting:` YAML section (defaults 3, 365, 500, 0.1, 100, 42).
  - `estimation_window(close: pd.DataFrame, as_of: date, years: int) -> pd.DataFrame`: daily simple returns of the closes dated strictly before `as_of` within the last `years` years (calendar), no row with all NaN.
  - `cap_weights(raw: pd.Series, max_weight: float) -> pd.Series`: non-negative weights summing to `min(1, len(raw) * max_weight)`, none above `max_weight`; the excess of a capped stock goes proportionally to the uncapped ones.
  - `Method = Callable[[pd.DataFrame, float, float], pd.Series]`, i.e. `(returns, max_weight, risk_free_annual) -> weights`.
  - `equal_weight`, `inverse_volatility` as `Method`s; `METHODS: dict[str, Method]` (filled further in Tasks 2-3).

- [ ] **Step 1: Write the failing tests** in `tests/test_sim_weighting.py`:
  - `test_window_excludes_the_decision_day_and_later` (closes with a spike on `as_of`: the last return row is dated the day before `as_of`);
  - `test_window_keeps_only_the_last_years` (rows older than 3 years dropped);
  - `test_cap_weights_redistributes_the_excess` (`[0.6, 0.2, 0.2]`, cap 0.4 -> `[0.4, 0.3, 0.3]`);
  - `test_cap_weights_leaves_cash_when_the_cap_cannot_reach_100_percent` (`3` stocks, cap 0.15 -> each 0.15, sum 0.45), parameterised over 2, 3, 6 stocks;
  - `test_equal_weight_is_one_over_n_under_the_cap`;
  - `test_inverse_volatility_weights_are_proportional_to_one_over_sigma` (columns with sigma 1% and 2% -> 2/3 and 1/3 under a loose cap).
- [ ] **Step 2: Run** `pytest tests/test_sim_weighting.py -q`. Expected: FAIL (module missing).
- [ ] **Step 3: Implement** the items above. Add `scipy` to `pyproject.toml`, install it in the venv (`pip install scipy`), add the `weighting:` section to `config/default.yaml` with the defaults and a comment per value.
- [ ] **Step 4: Run** `pytest tests/test_sim_weighting.py -q`. Expected: PASS.
- [ ] **Step 5: Commit** `feat: weighting window, cap and the simple methods`.

### Task 2: Minimum variance, max Sharpe and Michaud

**Files:**
- Modify: `src/backtester/sim/weighting.py`
- Test: `tests/test_sim_weighting.py`

**Interfaces:**
- Consumes: Task 1 (`cap_weights`, `Method`, `WeightingConfig`).
- Produces: `shrunk_covariance(returns: pd.DataFrame, shrinkage: float) -> np.ndarray` (annualised, `(1 - s) * Sigma + s * diag(Sigma)`); `min_variance`, `max_sharpe` as `Method`s (SLSQP, long-only, weights sum to `min(1, N * max_weight)`, bounds `[0, max_weight]`); `michaud(returns, max_weight, rf, samples: int, seed: int) -> pd.Series` (average of the max-Sharpe weights over `samples` multivariate-normal resamples of the estimated mean and covariance with `np.random.default_rng(seed)`); `METHODS` gains `"min_variance"`, `"max_sharpe"`, `"michaud"` (the last bound to the configured samples and seed by `functools.partial` in `make_methods(cfg: WeightingConfig) -> dict[str, Method]`, which replaces the bare `METHODS`).

- [ ] **Step 1: Write the failing tests:**
  - `test_min_variance_prefers_the_less_volatile_uncorrelated_stock` (two independent columns, sigma 1% vs 3%: weight of the first above 0.8 under a loose cap);
  - `test_weights_respect_the_cap_for_every_optimiser` parameterised over the three methods (max <= cap + 1e-9, sum == `min(1, N*cap)` within 1e-6);
  - `test_duplicate_columns_do_not_break_the_optimisers` (two identical columns plus one other; weights finite);
  - `test_max_sharpe_favours_the_higher_return_at_equal_risk` (same sigma, mean 0.1% vs 0.02% a day);
  - `test_max_sharpe_lowers_a_risk_free_rate_above_the_estimated_returns` (rf 50% a year: weights still valid, no exception);
  - `test_michaud_with_the_same_seed_is_deterministic_and_a_different_seed_differs`.
- [ ] **Step 2: Run** the new tests. Expected: FAIL (names missing).
- [ ] **Step 3: Implement.** Max Sharpe maximises `(w.mu - rf) / sqrt(w' Sigma w)` with `rf = min(rf, min(mu) - 0.001)` (annual) so the ratio is defined; start from the equal weights.
- [ ] **Step 4: Run** `pytest tests/test_sim_weighting.py -q`. Expected: PASS.
- [ ] **Step 5: Commit** `feat: minimum variance, max Sharpe and Michaud weights`.

### Task 3: Hierarchical risk parity

**Files:**
- Modify: `src/backtester/sim/weighting.py`
- Test: `tests/test_sim_weighting.py`

**Interfaces:**
- Consumes: Tasks 1-2.
- Produces: `hrp` as `Method` (correlation distance `sqrt((1 - rho) / 2)`, single-linkage via `scipy.cluster.hierarchy`, quasi-diagonal order, recursive bisection with inverse-variance cluster weights, then `cap_weights`); `make_methods` gains `"hrp"`.

- [ ] **Step 1: Write the failing tests:** `test_hrp_weights_sum_to_one_and_are_positive` (6 random columns, loose cap); `test_hrp_gives_a_lone_low_risk_stock_the_largest_weight` (two highly correlated volatile stocks and one independent low-volatility stock: the latter has the largest weight); `test_hrp_handles_a_single_stock_and_two_identical_stocks`; `test_hrp_respects_the_cap`.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement** `hrp`.
- [ ] **Step 4: Run** `pytest tests/test_sim_weighting.py -q`. Expected: PASS.
- [ ] **Step 5: Commit** `feat: hierarchical risk parity weights`.

### Task 4: The selection rule and the weight function for the engine

**Files:**
- Modify: `src/backtester/sim/weighting.py`
- Test: `tests/test_sim_weighting.py`

**Interfaces:**
- Consumes: Tasks 1-3; `WeightFn = Callable[[date, Sequence[str], float], dict[str, float]]` from `backtester.sim.targets`.
- Produces:
  - `inner_sharpe(returns: pd.DataFrame, weights: pd.Series, rf: float) -> float` (annualised Sharpe of the constant-weight daily portfolio, cash earns 0).
  - `select_method(returns: pd.DataFrame, max_weight: float, rf: float, methods: dict[str, Method], cfg: WeightingConfig) -> tuple[str, pd.Series]`: weights of every method are fitted on the window **before** the last `inner_test_days`, scored on those last days; the method with the highest inner Sharpe **that beats 1/N** is chosen, else `"equal"`; the returned weights are refitted on the whole window.
  - `class WeightingPolicy` with `__init__(self, close: pd.DataFrame, tbill: pd.Series, cfg: WeightingConfig, mode: str = "auto")`, `__call__(as_of, tickers, max_weight) -> dict[str, float]` and `choices: dict[date, str]`. `mode` is `"auto"` (the rule) or a method name (fixed method). Stocks with fewer than `min_history_days` returns, or absent from `close`, take `1/N` and the others share the rest `1 - k/N` (capped by `max_weight`); `rf` is the last `tbill` value before `as_of` (annual fraction, 0.0 when none).

- [ ] **Step 1: Write the failing tests:**
  - `test_the_rule_keeps_equal_weights_when_no_method_beats_them_on_the_inner_test` (iid identical stocks);
  - `test_the_rule_picks_a_method_that_beats_equal_weights_on_the_inner_test` (one stock clearly better in the last year only of the window: the chosen method is not `"equal"`; use a stub `methods` dict with a method that favours it);
  - `test_the_choice_is_made_without_data_after_the_inner_test_window` (spike in prices after `as_of` does not change `choices`);
  - `test_prices_on_or_after_the_decision_day_do_not_change_the_weights` (look-ahead, Review Focus 4);
  - `test_a_short_history_stock_takes_its_equal_share` (Review Focus 1: stock with 100 returns gets `1/N`, the weights of the others sum to `1 - 1/N`);
  - `test_a_fixed_mode_uses_that_method_without_the_rule`;
  - `test_the_policy_returns_only_the_requested_tickers_and_records_the_choice_per_date`.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement** the three items. Log nothing from the policy; the choices are read by the report.
- [ ] **Step 4: Run** `pytest tests/test_sim_weighting.py -q` and the whole suite. Expected: PASS.
- [ ] **Step 5: Commit** `feat: yearly method selection and the engine weight function`.

### Task 5: Engine options: recalibration period and whole shares

**Files:**
- Modify: `src/backtester/sim/config.py` (`RunConfig` gains `recalibration_months: int = 12`, `fractional: bool = True` after `costs`; `load_run_config` reads them from the YAML with these defaults), `config/default.yaml`, `src/backtester/sim/engine.py`, `src/backtester/sim/ledger.py`
- Test: `tests/test_sim_engine_portfolio.py`, `tests/test_sim_ledger.py`, `tests/test_sim_config.py`

**Interfaces:**
- Consumes: M2 `_Engine._decide` (recalibration is `i == 0 or months[i].month == 1`), `Ledger.buy(ticker, budget_usd, open_price, usdhuf)`.
- Produces: recalibration on a decision day when `(year * 12 + month - 1) % recalibration_months == 0` (so 6 months = January and July, 24 months = every second January starting 2020); `Ledger.buy(..., fractional: bool = True)`: with `False` the share count is rounded down and the order returns `None` if it rounds to zero; the engine passes `config.fractional`.

- [ ] **Step 1: Write the failing tests:** `test_recalibration_every_six_months_realigns_in_july` (universe changes in July: dropout sold on the first July decision day, nothing sold with 12); `test_recalibration_every_two_years_skips_the_next_january`; `test_default_recalibration_is_every_january` (unchanged M2 behaviour); `test_whole_shares_round_down_and_leave_the_remainder_as_cash` (budget 105 at price 10 -> 10 shares, cash 5); `test_a_whole_share_run_skips_an_unaffordable_stock`; config test: `test_run_config_reads_recalibration_and_fractional_with_defaults`.
- [ ] **Step 2: Run** the three files. Expected: FAIL.
- [ ] **Step 3: Implement.** Existing M2 tests must stay green unchanged.
- [ ] **Step 4: Run** the whole suite. Expected: PASS.
- [ ] **Step 5: Commit** `feat: recalibration period and whole-share option`.

### Task 6: Experiments

**Files:**
- Create: `src/backtester/sim/experiments.py`
- Modify: `src/backtester/sim/runner.py` (`run_all` gains `weights: WeightFn = equal_weights` for P1, P1-D and P0; default keeps M2 behaviour)
- Test: `tests/test_sim_experiments.py`

**Interfaces:**
- Consumes: Tasks 1-5; `run_backtest`, `summarise`, `equity_curve`, `compare`, `etf_result`.
- Produces:
  - `Variant` (frozen dataclass: `dimension: str`, `value: str`, `changes: dict` of `RunConfig` field overrides, `mode: str` the weighting mode, `name` property `f"{dimension}={value}"`).
  - `BASE = Variant("base", "base", {}, "auto")`.
  - `build_variants(heldout: bool = False) -> list[Variant]`: base first, then one-at-a-time values per the Global Constraints (the base value of a dimension is not repeated); with `heldout=True` only the base and the weighting variants.
  - `run_variants(bars, market, universe, config, variants, weighting_cfg) -> tuple[dict[str, RunResult], dict[str, WeightingPolicy]]`; every variant builds its own `WeightingPolicy` on the split-adjusted closes.
  - `sensitivity_table(summaries: dict[str, dict], variants: list[Variant], b3: dict) -> pd.DataFrame` with columns `dimension, value, xirr, total_return, sharpe, max_drawdown, total_fees_eur, avg_cash_share, vs_b3` (total return minus B3's) and a final row count available as `len(variants)`.

- [ ] **Step 1: Write the failing tests:** `test_variants_vary_one_dimension_at_a_time` (every non-base variant differs from the base config in exactly one field or in the mode); `test_the_base_value_is_not_repeated` (e.g. no `stop=10%` extra variant); `test_the_number_of_variants_matches_the_specification` (1 base + 6 weighting + 4 stop + 2 recalibration + 3 band + 4 deposit + 1 share count + 1 dividend tax = 22); `test_heldout_variants_are_the_base_and_the_weighting_methods_only` (7); `test_run_variants_on_a_tiny_market_returns_a_result_per_variant` (hand-made two-stock bars from `tests/sim_helpers.py`, three variants); `test_sensitivity_table_has_one_row_per_variant_and_the_difference_to_b3`.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement.** Deposit variants use the TWR-based metrics, which are already independent of deposits (`xirr` shown beside).
- [ ] **Step 4: Run** the whole suite. Expected: PASS.
- [ ] **Step 5: Commit** `feat: one-dimension-at-a-time experiments`.

### Task 7: Charts and the CLI subcommands

**Files:**
- Create: `src/backtester/sim/report_m3.py`
- Modify: `src/backtester/cli.py` (subcommands `experiments` and `report`), `src/backtester/sim/runner.py` if shared helpers are needed
- Test: `tests/test_sim_report_m3.py`, `tests/test_cli_experiments.py`

**Interfaces:**
- Consumes: Task 6; `charts._axes`-style styling (spines, grid, constrained layout) from `backtester.charts`.
- Produces:
  - `equity_chart(curves: dict[str, pd.Series], title: str) -> plt.Figure` (cumulative TWR curves, B3 dashed grey);
  - `drawdown_chart(curves, title)`; `sensitivity_chart(table: pd.DataFrame, dimension: str, title: str)` (bars of total return per value, B3 level as a line, base value highlighted);
  - `write_experiment_outputs(out: Path, period: str, results, summaries, variants, policies, notes)` writing `variants_<period>.csv` (the sensitivity table), `methods_<period>.csv` (chosen method per recalibration date), the PNG charts and `warnings_<period>.txt`;
  - CLI: `python -m backtester.cli experiments --universe output/full --period test|heldout --out output/m3 [--config]` (heldout runs `build_variants(heldout=True)` and refuses to run when `output/m3/variants_test.csv` is missing: the base case must be frozen on the test years first); `report` writes the tables of both periods as Markdown fragments `output/m3/report_tables.md` and `.hu.md`.

- [ ] **Step 1: Write the failing tests:** `test_charts_return_figures_with_one_line_per_curve` (headless backend from `tests/conftest.py`); `test_sensitivity_chart_marks_the_base_value`; `test_write_experiment_outputs_writes_the_files` (tmp dir, tiny inputs); `test_cli_experiments_runs_on_injected_providers` (reuse the injected `providers`/`market` of `tests/test_cli_backtest.py`); `test_cli_experiments_heldout_requires_the_test_run_first`; `test_report_tables_list_the_number_of_variants_tried`.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** the whole suite. Expected: PASS.
- [ ] **Step 5: Commit** `feat: experiment charts and the experiments and report commands`.

### Task 8: Real runs, report and documents

**Files:**
- Create: `docs/report.md`, `docs/report.hu.md`, `docs/figures/` (the PNGs the report references)
- Modify: `README.md`, `README.hu.md`, `docs/project-document.md`, `docs/project-document.hu.md` (M3 row), `specification.md`/`.hu.md` only if a ruling of this plan changes a stated rule (log it)

**Interfaces:**
- Consumes: Tasks 1-7 and the cached data (`.env`, `BACKTESTER_DATA_DIR`, `output/full`).
- Produces: `output/m3/` results (git-ignored), the report and the refreshed README.

- [ ] **Step 1: Run the test years:** `python -m backtester.cli experiments --universe output/full --period test --out output/m3`. Expected: `variants_test.csv` with 22 rows, no crash; read the warnings file.
- [ ] **Step 2: Sanity checks before any text:** the method chosen per January is listed in `methods_test.csv`; 1/N variant equals the M2 P1 base within rounding when the stop and costs are the same; no NaN in the tables; the weights of each method at one date sum to at most 1 and obey the caps (spot check by script).
- [ ] **Step 3: Run the held-out year once:** `... --period heldout --out output/m3`. Do not change any setting afterwards because of its result.
- [ ] **Step 4: Write the report** (`docs/report.md` and the Hungarian twin; reference-style links; sections: question, method, results with the tables and charts of both periods, limitations, conclusion, and the checklist of the specification's Deliverables). State plainly what the numbers support and what they do not: the held-out year is one regime, the variants tried are counted, the sensitivity shows plateau or peak.
- [ ] **Step 5: Update** the README results section (EN+HU) and the milestone rows of the project document; run the whole suite.
- [ ] **Step 6: Commit** `docs: M3 report and results`.
