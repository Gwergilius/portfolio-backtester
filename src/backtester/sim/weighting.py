"""Target weights from the returns known before a decision day (specification 5.2)."""
from __future__ import annotations

from collections.abc import Callable
from functools import partial
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import yaml
from scipy.cluster.hierarchy import leaves_list, linkage
from scipy.optimize import minimize
from scipy.spatial.distance import squareform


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


TRADING_DAYS = 252


def shrunk_covariance(returns: pd.DataFrame, shrinkage: float) -> np.ndarray:
    """Annualised covariance shrunk towards its diagonal: ``(1 - s) * Sigma + s * diag(Sigma)``."""
    sigma = np.atleast_2d(np.cov(returns.fillna(0.0).to_numpy(), rowvar=False)) * TRADING_DAYS
    return (1 - shrinkage) * sigma + shrinkage * np.diag(np.diag(sigma))


def _solve(objective: Callable[[np.ndarray], float], count: int, max_weight: float) -> np.ndarray | None:
    """Long-only SLSQP with weights summing to ``min(1, count * max_weight)``; ``None`` when it fails."""
    budget = min(1.0, count * max_weight)
    start = np.full(count, budget / count)
    result = minimize(objective, start, method="SLSQP", bounds=[(0.0, max_weight)] * count,
                      constraints=[{"type": "eq", "fun": lambda w: w.sum() - budget}],
                      options={"maxiter": 300, "ftol": 1e-12})
    return result.x if result.success and np.isfinite(result.x).all() else None


def _finish(weights: np.ndarray | None, columns: pd.Index, max_weight: float) -> pd.Series:
    """Clean an optimiser result (tiny negatives, drift of the sum); fall back to 1/N when it failed."""
    if weights is None:
        return cap_weights(pd.Series(1.0, index=columns), max_weight)
    return cap_weights(pd.Series(np.clip(weights, 0.0, None), index=columns), max_weight)


def min_variance(returns: pd.DataFrame, max_weight: float, rf: float, shrinkage: float = 0.1) -> pd.Series:
    """The long-only portfolio of the lowest variance."""
    sigma = shrunk_covariance(returns, shrinkage)
    if len(returns.columns) == 1:
        return cap_weights(pd.Series(1.0, index=returns.columns), max_weight)
    return _finish(_solve(lambda w: float(w @ sigma @ w), len(returns.columns), max_weight), returns.columns, max_weight)


def _max_sharpe(mean: np.ndarray, sigma: np.ndarray, columns: pd.Index, max_weight: float, rf: float) -> pd.Series:
    if len(columns) == 1:
        return cap_weights(pd.Series(1.0, index=columns), max_weight)
    rf = min(rf, float(mean.min()) - 0.001)  # the ratio is defined only with rf below every estimated return
    weights = _solve(lambda w: -(w @ mean - rf) / np.sqrt(w @ sigma @ w + 1e-12), len(columns), max_weight)
    return _finish(weights, columns, max_weight)


def max_sharpe(returns: pd.DataFrame, max_weight: float, rf: float, shrinkage: float = 0.1) -> pd.Series:
    """The long-only portfolio of the highest Sharpe ratio (mean and covariance from the window)."""
    mean = returns.fillna(0.0).mean().to_numpy() * TRADING_DAYS
    return _max_sharpe(mean, shrunk_covariance(returns, shrinkage), returns.columns, max_weight, rf)


def michaud(returns: pd.DataFrame, max_weight: float, rf: float, samples: int, seed: int,
            shrinkage: float = 0.1) -> pd.Series:
    """Average of the max-Sharpe weights over resamples of the estimated mean and covariance."""
    rng = np.random.default_rng(seed)
    clean = returns.fillna(0.0)
    mean, cov = clean.mean().to_numpy(), np.atleast_2d(np.cov(clean.to_numpy(), rowvar=False))
    total = np.zeros(len(clean.columns))
    for _ in range(samples):
        draw = pd.DataFrame(rng.multivariate_normal(mean, cov, size=len(clean), method="eigh"), columns=clean.columns)
        total += max_sharpe(draw, max_weight, rf, shrinkage).to_numpy()
    return cap_weights(pd.Series(total / samples, index=clean.columns), max_weight)


def _cluster_variance(sigma: np.ndarray, members: list[int]) -> float:
    """Variance of a cluster under inverse-variance weights."""
    block = sigma[np.ix_(members, members)]
    inverse = 1 / np.maximum(np.diag(block), 1e-12)
    inverse /= inverse.sum()
    return float(inverse @ block @ inverse)


def hrp(returns: pd.DataFrame, max_weight: float, rf: float, shrinkage: float = 0.1) -> pd.Series:
    """Hierarchical risk parity (single linkage on correlation distance, recursive bisection)."""
    columns = returns.columns
    if len(columns) == 1:
        return cap_weights(pd.Series(1.0, index=columns), max_weight)
    sigma = shrunk_covariance(returns, shrinkage)
    volatility = np.sqrt(np.maximum(np.diag(sigma), 1e-24))
    corr = np.clip(sigma / np.outer(volatility, volatility), -1.0, 1.0)
    distance = np.sqrt((1 - corr) / 2)
    np.fill_diagonal(distance, 0.0)
    order = [int(i) for i in leaves_list(linkage(squareform((distance + distance.T) / 2, checks=False), "single"))]
    weights = pd.Series(1.0, index=range(len(columns)))
    clusters = [order]
    while clusters:
        members = clusters.pop()
        if len(members) < 2:
            continue
        left, right = members[: len(members) // 2], members[len(members) // 2:]
        var_left, var_right = _cluster_variance(sigma, left), _cluster_variance(sigma, right)
        alpha = 1 - var_left / (var_left + var_right)
        weights[left] *= alpha
        weights[right] *= 1 - alpha
        clusters += [left, right]
    return cap_weights(pd.Series(weights.to_numpy(), index=columns), max_weight)


METHODS: dict[str, Method] = {"equal": equal_weight, "inverse_volatility": inverse_volatility}


def make_methods(cfg: WeightingConfig) -> dict[str, Method]:
    """Every method as a ``Method``, bound to the configured shrinkage, resamples and seed."""
    return {
        **METHODS,
        "min_variance": partial(min_variance, shrinkage=cfg.shrinkage),
        "max_sharpe": partial(max_sharpe, shrinkage=cfg.shrinkage),
        "hrp": partial(hrp, shrinkage=cfg.shrinkage),
        "michaud": partial(michaud, samples=cfg.michaud_samples, seed=cfg.seed, shrinkage=cfg.shrinkage),
    }
