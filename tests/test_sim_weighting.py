from datetime import date

import numpy as np
import pandas as pd
import pytest

from backtester.sim.weighting import (
    cap_weights,
    equal_weight,
    estimation_window,
    inverse_volatility,
)


def closes(returns: dict[str, list[float]], start="2020-01-01") -> pd.DataFrame:
    index = pd.bdate_range(start, periods=len(next(iter(returns.values()))) + 1)
    return pd.DataFrame({t: 100 * np.cumprod([1.0] + [1 + r for r in rs]) for t, rs in returns.items()}, index=index)


def test_window_excludes_the_decision_day_and_later():
    close = closes({"A": [0.01] * 9})
    as_of = close.index[5].date()
    close.iloc[5:] = 1_000.0  # a spike from the decision day on
    window = estimation_window(close, as_of, 3)
    assert window.index[-1] == close.index[4]
    assert window["A"].abs().max() < 0.05


def test_window_keeps_only_the_last_years():
    index = pd.bdate_range("2015-01-01", "2020-12-31")
    close = pd.DataFrame({"A": np.linspace(100, 200, len(index))}, index=index)
    window = estimation_window(close, date(2020, 12, 31), 3)
    assert window.index[0] >= pd.Timestamp("2017-12-31")
    assert window.index[-1] == pd.Timestamp("2020-12-30")


def test_cap_weights_redistributes_the_excess():
    result = cap_weights(pd.Series({"A": 0.6, "B": 0.2, "C": 0.2}), 0.4)
    assert result.to_dict() == pytest.approx({"A": 0.4, "B": 0.3, "C": 0.3})


@pytest.mark.parametrize("count", [2, 3, 6])
def test_cap_weights_leaves_cash_when_the_cap_cannot_reach_100_percent(count):
    result = cap_weights(pd.Series(1.0, index=list("ABCDEF")[:count]), 0.15)
    assert result.to_numpy() == pytest.approx([0.15] * count)
    assert result.sum() == pytest.approx(count * 0.15)


@pytest.mark.parametrize("count,cap,expected", [(4, 1.0, 0.25), (4, 0.15, 0.15), (10, 0.15, 0.1)])
def test_equal_weight_is_one_over_n_under_the_cap(count, cap, expected):
    returns = pd.DataFrame(np.zeros((5, count)), columns=list("ABCDEFGHIJ")[:count])
    assert equal_weight(returns, cap, 0.0).to_numpy() == pytest.approx([expected] * count)


def test_inverse_volatility_weights_are_proportional_to_one_over_sigma():
    rng = np.random.default_rng(1)
    base = rng.standard_normal(500)
    returns = pd.DataFrame({"A": base * 0.01, "B": base * 0.02})
    weights = inverse_volatility(returns, 1.0, 0.0)
    assert weights["A"] == pytest.approx(2 / 3, abs=1e-6) and weights["B"] == pytest.approx(1 / 3, abs=1e-6)


def test_the_default_yaml_has_the_weighting_section():
    from pathlib import Path

    from backtester.sim.weighting import load_weighting_config

    cfg = load_weighting_config(Path(__file__).parent.parent / "config" / "default.yaml")
    assert (cfg.window_years, cfg.inner_test_days, cfg.min_history_days, cfg.seed) == (3, 365, 500, 42)


# ---------------------------------------------------------------- Task 2: optimisers
from backtester.sim.weighting import WeightingConfig, make_methods, max_sharpe, michaud, min_variance  # noqa: E402

CFG = WeightingConfig(window_years=3, inner_test_days=365, min_history_days=500, shrinkage=0.1,
                      michaud_samples=20, seed=7)


def random_returns(sigmas, means=None, days=750, seed=3) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    means = means or [0.0] * len(sigmas)
    data = {f"S{i}": rng.normal(mu, sd, days) for i, (sd, mu) in enumerate(zip(sigmas, means))}
    return pd.DataFrame(data)


def test_min_variance_prefers_the_less_volatile_uncorrelated_stock():
    weights = min_variance(random_returns([0.01, 0.03]), 1.0, 0.0, shrinkage=0.0)
    assert weights["S0"] > 0.8


@pytest.mark.parametrize("name", ["min_variance", "max_sharpe", "michaud"])
@pytest.mark.parametrize("cap,count", [(0.4, 5), (0.15, 5), (0.15, 10)])
def test_weights_respect_the_cap_for_every_optimiser(name, cap, count):
    returns = random_returns([0.01 + 0.004 * i for i in range(count)], [0.0004 * i for i in range(count)])
    weights = make_methods(CFG)[name](returns, cap, 0.02)
    assert weights.max() <= cap + 1e-9 and weights.min() >= -1e-9
    assert weights.sum() == pytest.approx(min(1.0, count * cap), abs=1e-6)


@pytest.mark.parametrize("name", ["min_variance", "max_sharpe", "michaud"])
def test_duplicate_columns_do_not_break_the_optimisers(name):
    returns = random_returns([0.01, 0.02])
    returns["COPY"] = returns["S0"]
    weights = make_methods(CFG)[name](returns, 1.0, 0.0)
    assert np.isfinite(weights.to_numpy()).all() and weights.sum() == pytest.approx(1.0, abs=1e-6)


def test_max_sharpe_favours_the_higher_return_at_equal_risk():
    returns = random_returns([0.01, 0.01], [0.001, 0.0002])
    weights = max_sharpe(returns, 1.0, 0.0)
    assert weights["S0"] > 0.6


def test_max_sharpe_lowers_a_risk_free_rate_above_the_estimated_returns():
    returns = random_returns([0.01, 0.01, 0.01], [0.0003, 0.0002, 0.0004])
    weights = max_sharpe(returns, 1.0, 0.5)
    assert np.isfinite(weights.to_numpy()).all() and weights.sum() == pytest.approx(1.0, abs=1e-6)


def test_michaud_with_the_same_seed_is_deterministic_and_a_different_seed_differs():
    returns = random_returns([0.01, 0.012, 0.015], [0.0004, 0.0003, 0.0005])
    first = michaud(returns, 1.0, 0.0, samples=20, seed=1)
    assert first.to_numpy() == pytest.approx(michaud(returns, 1.0, 0.0, samples=20, seed=1).to_numpy())
    assert not np.allclose(first.to_numpy(), michaud(returns, 1.0, 0.0, samples=20, seed=2).to_numpy())


# ---------------------------------------------------------------- Task 3: HRP
from backtester.sim.weighting import hrp  # noqa: E402


def test_hrp_weights_sum_to_one_and_are_positive():
    weights = hrp(random_returns([0.01, 0.012, 0.015, 0.02, 0.011, 0.013]), 1.0, 0.0)
    assert weights.sum() == pytest.approx(1.0) and (weights > 0).all()


def test_hrp_gives_a_lone_low_risk_stock_the_largest_weight():
    rng = np.random.default_rng(5)
    common = rng.normal(0, 0.02, 750)
    returns = pd.DataFrame({
        "V1": common + rng.normal(0, 0.002, 750),
        "V2": common + rng.normal(0, 0.002, 750),
        "LOW": rng.normal(0, 0.005, 750),
    })
    weights = hrp(returns, 1.0, 0.0)
    assert weights.idxmax() == "LOW" and weights["LOW"] > 0.45


def test_hrp_handles_a_single_stock_and_two_identical_stocks():
    one = hrp(random_returns([0.01]), 1.0, 0.0)
    assert one.iloc[0] == pytest.approx(1.0)
    returns = random_returns([0.01])
    returns["TWIN"] = returns["S0"]
    twins = hrp(returns, 1.0, 0.0)
    assert twins.to_numpy() == pytest.approx([0.5, 0.5], abs=1e-6)


def test_hrp_respects_the_cap():
    weights = hrp(random_returns([0.005, 0.03, 0.03, 0.03, 0.03, 0.03, 0.03, 0.03]), 0.2, 0.0)
    assert weights.max() <= 0.2 + 1e-9 and weights.sum() == pytest.approx(1.0)


# ---------------------------------------------------------------- Task 4: selection rule and policy
from dataclasses import replace  # noqa: E402

from backtester.sim.weighting import WeightingPolicy, select_method  # noqa: E402


def tilt(returns, max_weight, rf):
    """A stub method that favours stock A."""
    return pd.Series({"A": 0.9, "B": 0.1})


STUBS = {"equal": equal_weight, "tilt": tilt}


def two_stocks(last_year_mean_of_a: float, days=750) -> pd.DataFrame:
    rng = np.random.default_rng(11)
    index = pd.bdate_range("2018-01-01", periods=days)
    a = rng.normal(0.0, 0.01, days)
    a[-250:] += last_year_mean_of_a
    return pd.DataFrame({"A": a, "B": rng.normal(0.0, 0.01, days)}, index=index)


def test_the_rule_keeps_equal_weights_when_no_method_beats_them_on_the_inner_test():
    name, weights = select_method(two_stocks(-0.003), 1.0, 0.0, STUBS, CFG)
    assert name == "equal" and weights.to_numpy() == pytest.approx([0.5, 0.5])


def test_the_rule_picks_a_method_that_beats_equal_weights_on_the_inner_test():
    name, weights = select_method(two_stocks(0.003), 1.0, 0.0, STUBS, CFG)
    assert name == "tilt" and weights["A"] == pytest.approx(0.9)


def price_panel(days=800, tickers=("A", "B", "C"), seed=4) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    index = pd.bdate_range("2018-01-01", periods=days)
    steps = 1 + rng.normal(0.0004, 0.012, (days, len(tickers)))
    return pd.DataFrame(100 * np.cumprod(steps, axis=0), index=index, columns=list(tickers))


POLICY_CFG = replace(CFG, min_history_days=300, michaud_samples=5)
TBILL = pd.Series(dtype=float)


def test_prices_on_or_after_the_decision_day_do_not_change_the_weights():
    close = price_panel()
    as_of = close.index[700].date()
    changed = close.copy()
    changed.iloc[700:] *= 3.0
    first, second = WeightingPolicy(close, TBILL, POLICY_CFG), WeightingPolicy(changed, TBILL, POLICY_CFG)
    assert first(as_of, ["A", "B", "C"], 0.5) == second(as_of, ["A", "B", "C"], 0.5)
    assert first.choices == second.choices


def test_a_short_history_stock_takes_its_equal_share():
    close = price_panel()
    close.loc[close.index[:650], "C"] = np.nan  # about 50 returns before the decision day
    weights = WeightingPolicy(close, TBILL, POLICY_CFG, mode="inverse_volatility")(close.index[700].date(), ["A", "B", "C"], 1.0)
    assert weights["C"] == pytest.approx(1 / 3)
    assert weights["A"] + weights["B"] == pytest.approx(2 / 3)


def test_a_fixed_mode_uses_that_method_without_the_rule():
    close = price_panel()
    policy = WeightingPolicy(close, TBILL, POLICY_CFG, mode="inverse_volatility")
    weights = policy(close.index[700].date(), ["A", "B", "C"], 1.0)
    assert policy.choices == {close.index[700].date(): "inverse_volatility"}
    assert sum(weights.values()) == pytest.approx(1.0)
    assert len({round(w, 6) for w in weights.values()}) == 3  # not 1/N


def test_the_policy_returns_only_the_requested_tickers_and_records_the_choice_per_date():
    close = price_panel(tickers=("A", "B", "C", "D"))
    policy = WeightingPolicy(close, TBILL, POLICY_CFG)
    first, second = close.index[600].date(), close.index[700].date()
    assert set(policy(first, ["A", "B"], 1.0)) == {"A", "B"}
    policy(second, ["B", "C", "D"], 1.0)
    assert set(policy.choices) == {first, second}


def test_a_ticker_without_prices_takes_its_equal_share_and_the_rest_is_optimised():
    close = price_panel()
    weights = WeightingPolicy(close, TBILL, POLICY_CFG, mode="equal")(close.index[700].date(), ["A", "B", "GHOST"], 1.0)
    assert weights == pytest.approx({"A": 1 / 3, "B": 1 / 3, "GHOST": 1 / 3})


# ---------------------------------------------------------------- review fixes
def test_hrp_splits_a_zero_variance_cluster_equally():
    rng = np.random.default_rng(8)
    returns = pd.DataFrame({"FLAT1": np.zeros(600), "FLAT2": np.zeros(600), "LIVE": rng.normal(0, 0.01, 600)})
    weights = hrp(returns, 1.0, 0.0)
    assert np.isfinite(weights.to_numpy()).all() and weights.sum() == pytest.approx(1.0)


def test_the_cap_applies_to_the_whole_portfolio_not_to_the_eligible_subset():
    rng = np.random.default_rng(9)
    days = 800
    index = pd.bdate_range("2018-01-01", periods=days)
    noise = rng.standard_normal(days)
    close = pd.DataFrame(index=index, dtype=float)
    close["LOW"] = 100 * np.cumprod(1 + 0.005 * noise)  # volatility 0.5%
    close["HIGH"] = 100 * np.cumprod(1 + 0.02 * noise)  # volatility 2%: inverse volatility 4:1
    for i in range(8):
        short = pd.Series(np.nan, index=index)
        short.iloc[-30:] = 100.0
        close[f"NEW{i}"] = short
    tickers = ["LOW", "HIGH"] + [f"NEW{i}" for i in range(8)]
    policy = WeightingPolicy(close, TBILL, POLICY_CFG, mode="inverse_volatility")
    weights = policy(close.index[-5].date(), tickers, 0.15)
    assert weights["LOW"] == pytest.approx(0.15, abs=1e-3) and weights["HIGH"] == pytest.approx(0.05, abs=1e-3)
    assert weights["NEW0"] == pytest.approx(0.1)


def test_the_rule_scores_the_actual_allocation_including_the_fixed_holdings():
    returns = two_stocks(-0.003)
    hedge = pd.DataFrame({"E": -1.4 * returns["A"]})  # a fixed holding that hedges stock A
    name_plain, _ = select_method(returns, 1.0, 0.0, STUBS, CFG)
    name_actual, _ = select_method(returns, 1.0, 0.0, STUBS, CFG, others=(hedge, pd.Series({"E": 1.0})))
    assert name_plain == "equal" and name_actual == "tilt"  # the hedge reverses the ranking


# ---------------------------------------------------------------- sector caps
from backtester.sim.weighting import cap_sectors  # noqa: E402


def test_cap_sectors_fills_in_ticker_order_like_the_engine():
    weights = pd.Series({"B": 0.25, "A": 0.25, "C": 0.2})
    result = cap_sectors(weights, {"A": "X", "B": "X", "C": "Y"}, 0.5, 0.4)
    assert result.to_dict() == pytest.approx({"A": 0.25, "B": 0.15, "C": 0.2})


def test_cap_sectors_treats_a_stock_without_a_sector_as_its_own_sector():
    result = cap_sectors(pd.Series({"A": 0.5, "B": 0.5}), {"A": "X"}, 0.5, 0.3)
    assert result.to_dict() == pytest.approx({"A": 0.3, "B": 0.3})


def test_cap_sectors_matches_the_engines_buy_limit_on_random_targets():
    from types import SimpleNamespace
    from backtester.sim.engine import _Engine
    rng = np.random.default_rng(5)
    for _ in range(50):
        tickers = [f"T{i}" for i in range(8)]
        weights = pd.Series(rng.uniform(0, 0.4, 8), index=tickers)
        sectors = {t: f"S{rng.integers(0, 3)}" for t in tickers}
        stub = SimpleNamespace(state=SimpleNamespace(sector_of=sectors),
                               config=SimpleNamespace(max_weight=0.2, max_sector_weight=0.45))
        values: dict[str, float] = {}
        used: dict[str, float] = {}
        expected = {t: _Engine._limit(stub, t, float(weights[t]), 1.0, values, used) for t in sorted(tickers)}
        assert cap_sectors(weights, sectors, 0.2, 0.45).to_dict() == pytest.approx(expected)


def test_the_policy_scores_with_the_sectors_of_the_list_in_force_on_the_decision_day():
    close = price_panel(tickers=("A", "B", "C", "D", "E", "F"))
    day = close.index[700].date()
    tickers = list("ABCDEF")
    early = pd.Series({t: "X" for t in tickers})   # all in one sector until the list of the decision month
    future = pd.Series({t: t for t in tickers})    # a later list would put every stock in its own sector
    seen = []
    import backtester.sim.weighting as module
    original = module.cap_sectors
    module.cap_sectors = lambda w, s, *a: (seen.append(dict(s)), original(w, s, *a))[1]
    try:
        policy = WeightingPolicy(close, TBILL, POLICY_CFG, universe={pd.Period(day, "M"): early,
                                 pd.Period(day, "M") + 12: future}, max_sector_weight=0.3)
        policy(day, tickers, 0.2)
    finally:
        module.cap_sectors = original
    assert seen and all(set(s.values()) == {"X"} for s in seen)


def test_the_rule_scores_candidates_and_the_yardstick_on_feasible_allocations():
    returns = two_stocks(0.003)
    name_plain, _ = select_method(returns, 1.0, 0.0, STUBS, CFG)
    no_a = lambda w: w.where(w <= 0.6, 0.0)  # noqa: E731 - a constraint that cannot hold a 90% position
    name_feasible, _ = select_method(returns, 1.0, 0.0, STUBS, CFG, feasible=no_a)
    assert name_plain == "tilt" and name_feasible == "equal"


def test_the_projection_of_the_fixed_holdings_enters_the_score():
    returns = two_stocks(0.003)
    rng = np.random.default_rng(2)
    fixed_returns = pd.DataFrame({"F": rng.normal(0.004, 0.001, len(returns))}, index=returns.index)
    fixed = (fixed_returns, pd.Series({"F": 0.5}))
    squeeze_f = lambda w: w.where(~((w.index == "F") & (w["A"] > 0.6)), 0.0)  # noqa: E731 - F cannot be held beside a big A
    name_old, _ = select_method(returns, 1.0, 0.0, STUBS, CFG, others=fixed)
    name_new, _ = select_method(returns, 1.0, 0.0, STUBS, CFG, others=fixed, feasible=squeeze_f)
    assert name_old == "tilt" and name_new == "equal"
