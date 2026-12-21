"""Target weights from the returns known before a decision day (specification 5.2)."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import yaml


@dataclass(frozen=True)
class WeightingConfig:
    """Settings of the weighting methods (the ``weighting:`` section of the YAML file)."""

    window_years: int
    inner_test_days: int
    min_history_days: int
    shrinkage: float
    michaud_samples: int
    seed: int


def load_weighting_config(path: Path) -> WeightingConfig:
    """Read the ``weighting:`` section of a YAML file."""
    with open(path, encoding="utf-8") as handle:
        raw = yaml.safe_load(handle)["weighting"]
    return WeightingConfig(
        window_years=int(raw["window_years"]),
        inner_test_days=int(raw["inner_test_days"]),
        min_history_days=int(raw["min_history_days"]),
        shrinkage=float(raw["shrinkage"]),
        michaud_samples=int(raw["michaud_samples"]),
        seed=int(raw["seed"]),
    )


Method = Callable[[pd.DataFrame, float, float], pd.Series]
"""A weighting method: daily returns, maximum weight of one stock, annual risk-free rate -> weights."""


def estimation_window(close: pd.DataFrame, as_of: date, years: int) -> pd.DataFrame:
    """Daily simple returns of the closes dated before ``as_of`` within the last ``years`` calendar years."""
    day = pd.Timestamp(as_of)
    known = close[(close.index < day) & (close.index >= day - pd.DateOffset(years=years))]
    return known.pct_change(fill_method=None).iloc[1:].dropna(how="all")


def cap_weights(raw: pd.Series, max_weight: float) -> pd.Series:
    """Scale ``raw`` to ``min(1, N * max_weight)`` and cap each weight, passing the excess to the uncapped ones."""
    count = len(raw)
    if count == 0:
        return raw.astype(float)
    budget = min(1.0, count * max_weight)
    weights = raw.clip(lower=0.0).astype(float)
    weights = weights * budget / weights.sum() if weights.sum() > 0 else pd.Series(budget / count, index=raw.index)
    for _ in range(count + 1):
        over = weights > max_weight + 1e-12
        if not over.any():
            break
        excess = float((weights[over] - max_weight).sum())
        weights[over] = max_weight
        free = ~over & (weights < max_weight - 1e-12)
        if not free.any():
            break
        share = weights[free] / weights[free].sum() if weights[free].sum() > 0 else pd.Series(1 / free.sum(), index=weights.index[free])
        weights[free] += excess * share
    return weights


def equal_weight(returns: pd.DataFrame, max_weight: float, rf: float) -> pd.Series:
    """1/N, the yardstick."""
    return cap_weights(pd.Series(1.0, index=returns.columns), max_weight)


def inverse_volatility(returns: pd.DataFrame, max_weight: float, rf: float) -> pd.Series:
    """Weights proportional to 1 / sigma."""
    sigma = returns.std().replace(0.0, np.nan)
    inverse = (1 / sigma).fillna(1 / sigma.mean() if sigma.notna().any() else 1.0)
    return cap_weights(inverse, max_weight)


METHODS: dict[str, Method] = {"equal": equal_weight, "inverse_volatility": inverse_volatility}
