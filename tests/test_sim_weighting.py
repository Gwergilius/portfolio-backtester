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
