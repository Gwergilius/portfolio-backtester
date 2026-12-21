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
