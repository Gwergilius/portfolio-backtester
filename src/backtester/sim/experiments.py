"""One-dimension-at-a-time experiments around the base case (specification 7.4)."""
from __future__ import annotations

from dataclasses import dataclass, field, replace

import pandas as pd

from backtester.sim.benchmarks import etf_result
from backtester.sim.config import RunConfig
from backtester.sim.engine import RunResult, run_backtest
from backtester.sim.runner import SimMarket, summarise_all
from backtester.sim.weighting import WeightingConfig, WeightingPolicy

WEIGHTING_MODES = ["equal", "inverse_volatility", "hrp", "min_variance", "max_sharpe", "michaud"]


@dataclass(frozen=True)
class Variant:
    """One run: a dimension, its value, the ``RunConfig`` fields it overrides and the weighting mode.

    ``changes`` holds ``RunConfig`` fields; the key ``dividend_tax`` instead overrides that cost.
    """

    dimension: str
    value: str
    changes: dict = field(default_factory=dict, hash=False)
    mode: str = "auto"

    @property
    def name(self) -> str:
        """``dimension=value``, the key of the variant's result."""
        return "base" if self.dimension == "base" else f"{self.dimension}={self.value}"


BASE = Variant("base", "base", {}, "auto")


def build_variants(heldout: bool = False) -> list[Variant]:
    """The base case followed by one-dimension-at-a-time values; the held-out year gets the weighting ones only."""
    variants = [BASE] + [Variant("weighting", mode, {}, mode) for mode in WEIGHTING_MODES]
    if heldout:
        return variants
    variants += [Variant("stop", label, {"stop": value}) for label, value in
                 [("none", None), ("5%", 0.05), ("15%", 0.15), ("20%", 0.20)]]
    variants += [Variant("recalibration", str(months), {"recalibration_months": months}) for months in (6, 24)]
    variants += [Variant("band", label, {"band": value}) for label, value in
                 [("none", None), ("10%", 0.10), ("50%", 0.50)]]
    variants += [Variant("deposit", str(amount), {"monthly_huf": float(amount)}) for amount in
                 (50_000, 100_000, 200_000, 400_000)]
    variants += [Variant("shares", "whole", {"fractional": False}),
                 Variant("dividend_tax", "15%", {"dividend_tax": 0.15})]
    return variants


def _configured(config: RunConfig, changes: dict) -> RunConfig:
    changes = dict(changes)
    if "dividend_tax" in changes:
        changes["costs"] = replace(config.costs, dividend_tax=changes.pop("dividend_tax"))
    return replace(config, **changes)


def run_variants(bars: dict[str, pd.DataFrame], market: SimMarket, universe: dict[pd.Period, pd.Series],
                 config: RunConfig, variants: list[Variant], weighting_cfg: WeightingConfig
                 ) -> tuple[dict[str, RunResult], dict[str, WeightingPolicy]]:
    """Run every variant on the engine, each with its own weighting policy over the split-adjusted closes."""
    close = pd.DataFrame({ticker: frame["close"] for ticker, frame in bars.items()})
    results, policies = {}, {}
    for variant in variants:
        policy = WeightingPolicy(close, market.tbill, weighting_cfg, variant.mode)
        results[variant.name] = run_backtest(bars, market.fx, universe, _configured(config, variant.changes), policy)
        policies[variant.name] = policy
    return results, policies


def summarise_variants(results: dict[str, RunResult], bars: dict[str, pd.DataFrame], market: SimMarket,
                       config: RunConfig) -> tuple[dict[str, dict], dict]:
    """Metrics of every variant (geometric losses against SPY) and the metrics of SPY itself."""
    everything = {**results, "B3": etf_result(bars, market.fx, config, "SPY")}
    summaries = summarise_all(everything, market, config)
    b3 = summaries.pop("B3")
    return summaries, b3


def sensitivity_table(summaries: dict[str, dict], variants: list[Variant], b3: dict) -> pd.DataFrame:
    """One row per variant: the headline metrics and the total return minus that of B3."""
    rows = []
    for variant in variants:
        summary = summaries[variant.name]
        rows.append({
            "dimension": variant.dimension, "value": variant.value, "xirr": summary["xirr"],
            "total_return": summary["total_return"], "sharpe": summary["sharpe"],
            "max_drawdown": summary["max_drawdown"], "total_fees_eur": summary["total_fees_eur"],
            "avg_cash_share": summary["avg_cash_share"], "vs_b3": summary["total_return"] - b3["total_return"],
        })
    return pd.DataFrame(rows)
