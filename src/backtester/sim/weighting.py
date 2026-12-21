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

from backtester.sim.targets import buy_limit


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
        total = var_left + var_right
        alpha = 0.5 if total <= 0 else 1 - var_left / total  # a cluster without variance is split equally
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


def cap_sectors(weights: pd.Series, sectors: pd.Series | dict, max_weight: float, max_sector_weight: float) -> pd.Series:
    """The allocation the engine's buy limit yields from cash: stocks in ticker order, each cut to the room left.

    It uses the same ``buy_limit`` as the engine. A stock without a sector counts as a sector of its own.
    """
    sectors = dict(sectors)
    used: dict = {}
    result = weights.astype(float).copy()
    for ticker in sorted(weights.index):
        key = sectors.get(ticker, ticker)
        amount = buy_limit(float(weights[ticker]), 0.0, used.get(key, 0.0), 1.0, max_weight, max_sector_weight)
        used[key] = used.get(key, 0.0) + amount
        result[ticker] = amount
    return result


def inner_sharpe(returns: pd.DataFrame, weights: pd.Series, rf: float, extra: pd.Series | None = None) -> float:
    """Annualised Sharpe ratio of the constant-weight daily portfolio; the part not invested earns nothing.

    ``extra`` is the daily return contribution of holdings outside ``returns`` (already weighted).
    """
    portfolio = (returns.fillna(0.0) * weights.reindex(returns.columns).fillna(0.0)).sum(axis=1)
    if extra is not None:
        portfolio = portfolio + extra.reindex(portfolio.index).fillna(0.0)
    excess = portfolio - rf / TRADING_DAYS
    spread = float(excess.std())
    return 0.0 if spread <= 0 or not np.isfinite(spread) else float(excess.mean() / spread * np.sqrt(TRADING_DAYS))


def select_method(returns: pd.DataFrame, max_weight: float, rf: float, methods: dict[str, Method],
                  cfg: WeightingConfig, others: tuple[pd.DataFrame, pd.Series] | None = None,
                  budget: float = 1.0, feasible: Callable[[pd.Series], pd.Series] | None = None
                  ) -> tuple[str, pd.Series]:
    """Choose the method by the inner test: fitted before the last ``inner_test_days``, scored on them.

    A method is used only if its inner Sharpe ratio beats that of 1/N; of those the best wins, else ``"equal"``.
    The returned weights are refitted on the whole window. The methods are fitted on ``returns`` only, but
    scored on the actual allocation: their weights times ``budget`` plus the fixed holdings ``others``
    (returns and weights of the stocks that are not optimised). ``feasible``, if given, maps the whole allocation
    (optimised and fixed stocks together) to the one the engine can actually hold (the sector cap), so every
    candidate and 1/N are scored on that, the fixed holdings' contribution included.
    """
    cutoff = returns.index[-1] - pd.Timedelta(days=cfg.inner_test_days)
    train, test = returns[returns.index <= cutoff], returns[returns.index > cutoff]
    best, best_score = "equal", None
    if len(train) > 1 and len(test) > 1:
        def score_of(method: Method) -> float:
            allocation = method(train, max_weight, rf) * budget
            fixed = None if others is None else others[1]
            if feasible is not None:  # project the whole allocation, fixed holdings included, on what the engine can hold
                whole = feasible(allocation if fixed is None else pd.concat([allocation, fixed]))
                allocation = whole[allocation.index]
                fixed = None if fixed is None else whole[fixed.index]
            extra = None
            if others is not None:
                other_returns = others[0]
                extra = (other_returns.reindex(test.index).fillna(0.0) * fixed.reindex(other_returns.columns).fillna(0.0)).sum(axis=1)
            return inner_sharpe(test, allocation, rf, extra)

        best_score = score_of(methods["equal"])
        for name, method in methods.items():
            if name == "equal":
                continue
            score = score_of(method)
            if score > best_score:
                best, best_score = name, score
    return best, methods[best](returns, max_weight, rf)


class WeightingPolicy:
    """The engine's weight function: a fixed method or the selection rule, from data before the decision day."""

    def __init__(self, close: pd.DataFrame, tbill: pd.Series, cfg: WeightingConfig, mode: str = "auto",
                 universe: dict[pd.Period, pd.Series] | None = None, max_sector_weight: float | None = None) -> None:
        """``close`` holds split-adjusted closes per ticker; ``tbill`` the annual 3-month bill yield as a fraction.

        With ``universe`` (sectors per list month) and ``max_sector_weight`` the selection rule scores the
        allocations the engine can hold under the sector cap, using the list in force on the decision day.
        The weights the policy returns are not reduced: the engine's buy limit does that.
        """
        self.close, self.tbill, self.cfg, self.mode = close, tbill, cfg, mode
        self.universe, self.max_sector_weight = universe, max_sector_weight
        self.methods = make_methods(cfg)
        self.choices: dict[date, str] = {}

    def _risk_free(self, as_of: date) -> float:
        if self.tbill.empty:
            return 0.0
        known = self.tbill[self.tbill.index < pd.Timestamp(as_of)].dropna()
        return float(known.iloc[-1]) if len(known) else 0.0

    def __call__(self, as_of: date, tickers, max_weight: float) -> dict[str, float]:
        """Target weights of ``tickers``; a stock with a short history takes 1/N, the rest share what is left."""
        tickers = list(tickers)
        if not tickers:
            return {}
        count = len(tickers)
        present = [t for t in tickers if t in self.close.columns]
        window = estimation_window(self.close[present], as_of, self.cfg.window_years) if present else pd.DataFrame()
        eligible = [t for t in present if window[t].count() >= self.cfg.min_history_days]
        weights = {t: min(1 / count, max_weight) for t in tickers}
        choice = "equal"
        if eligible:
            returns, rf = window[eligible], self._risk_free(as_of)
            budget = len(eligible) / count
            cap = min(1.0, max_weight / budget)  # the cap of one stock, as a share of the eligible budget
            if self.mode == "auto":
                fixed = [t for t in present if t not in eligible]
                others = (window[fixed], pd.Series(min(1 / count, max_weight), index=fixed)) if fixed else None
                feasible = None
                if self.universe and self.max_sector_weight is not None:
                    known = [p for p in self.universe if p <= pd.Period(as_of, freq="M")]
                    sectors = self.universe[max(known)].to_dict() if known else {}

                    def feasible(allocation: pd.Series) -> pd.Series:
                        return cap_sectors(allocation, sectors, max_weight, self.max_sector_weight)
                choice, fitted = select_method(returns, cap, rf, self.methods, self.cfg, others, budget, feasible)
            else:
                choice, fitted = self.mode, self.methods[self.mode](returns, cap, rf)
            weights.update({t: float(fitted[t] * budget) for t in eligible})
        self.choices[as_of] = choice
        return weights
