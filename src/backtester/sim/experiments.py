"""One-dimension-at-a-time experiments around the base case (specification 7.4)."""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field, replace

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


def _grid(base: RunConfig | None) -> list[tuple[str, list[tuple[str, str, object]]]]:
    """Per dimension the specified values as (label, config key, value), dropping the one equal to the base."""
    base_costs = None if base is None else base.costs
    current = {
        "stop": 0.10 if base is None else base.stop, "recalibration_months": 12 if base is None else base.recalibration_months,
        "band": 0.25 if base is None else base.band, "monthly_huf": 0.0 if base is None else base.monthly_huf,
        "fractional": True if base is None else base.fractional,
        "dividend_tax": 0.30 if base_costs is None else base_costs.dividend_tax,
    }
    dimensions = [
        ("stop", "stop", [("none", None), ("5%", 0.05), ("10%", 0.10), ("15%", 0.15), ("20%", 0.20)]),
        ("recalibration", "recalibration_months", [("6", 6), ("12", 12), ("24", 24)]),
        ("band", "band", [("none", None), ("10%", 0.10), ("25%", 0.25), ("50%", 0.50)]),
        ("deposit", "monthly_huf", [(str(a), float(a)) for a in (0, 50_000, 100_000, 200_000, 400_000)]),
        ("shares", "fractional", [("fractional", True), ("whole", False)]),
        ("dividend_tax", "dividend_tax", [("30%", 0.30), ("15%", 0.15)]),
    ]
    return [(name, [(label, key, value) for label, value in values if value != current[key]])
            for name, key, values in dimensions]


def config_fingerprint(config: RunConfig, weighting_cfg: WeightingConfig) -> str:
    """A short hash of every setting of a run except its dates, to tie the held-out run to the test-year run."""
    settings = {**asdict(replace(config, start=None, end=None)), "weighting": asdict(weighting_cfg)}
    return hashlib.sha256(json.dumps(settings, sort_keys=True, default=str).encode()).hexdigest()[:16]


def build_variants(base: RunConfig | None = None, heldout: bool = False) -> list[Variant]:
    """The base case followed by one-dimension-at-a-time values around ``base`` (the specified defaults if ``None``).

    The held-out year gets the weighting variants only.
    """
    variants = [BASE] + [Variant("weighting", mode, {}, mode) for mode in WEIGHTING_MODES]
    if heldout:
        return variants
    keys = {"stop": "stop", "recalibration": "recalibration_months", "band": "band", "deposit": "monthly_huf",
            "shares": "fractional", "dividend_tax": "dividend_tax"}
    for dimension, values in _grid(base):
        variants += [Variant(dimension, label, {keys[dimension]: value}) for label, _, value in values]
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
    sectors: dict[str, str] = {}
    for period in sorted(universe):
        sectors.update(universe[period].to_dict())
    for variant in variants:
        cap = _configured(config, variant.changes).max_sector_weight
        policy = WeightingPolicy(close, market.tbill, weighting_cfg, variant.mode, sectors, cap)
        results[variant.name] = run_backtest(bars, market.fx, universe, _configured(config, variant.changes), policy)
        policies[variant.name] = policy
    return results, policies


def benchmark_config(config: RunConfig, changes: dict) -> RunConfig:
    """The configuration of B3 for a variant: its deposit and costs, but fractional shares (specification 6)."""
    return replace(_configured(config, changes), fractional=True)


def summarise_variants(results: dict[str, RunResult], bars: dict[str, pd.DataFrame], market: SimMarket,
                       config: RunConfig, variants: list[Variant]) -> tuple[dict[str, dict], dict[str, dict]]:
    """Metrics of every variant (geometric losses against its own SPY) and the metrics of that SPY run.

    Each variant is compared with a B3 run that has the same deposit schedule and cost parameters.
    """
    summaries, b3s, cache = {}, {}, {}
    for variant in variants:
        bench = benchmark_config(config, variant.changes)
        key = (bench.initial_huf, bench.monthly_huf, bench.costs)
        if key not in cache:
            cache[key] = etf_result(bars, market.fx, bench, "SPY")
        both = summarise_all({variant.name: results[variant.name], "B3": cache[key]}, market, config)
        summaries[variant.name], b3s[variant.name] = both[variant.name], both["B3"]
    return summaries, b3s


def sensitivity_table(summaries: dict[str, dict], variants: list[Variant], b3s: dict[str, dict]) -> pd.DataFrame:
    """One row per variant: the headline metrics and the total return minus that of its own B3."""
    rows = []
    for variant in variants:
        summary = summaries[variant.name]
        rows.append({
            "dimension": variant.dimension, "value": variant.value, "xirr": summary["xirr"],
            "total_return": summary["total_return"], "sharpe": summary["sharpe"],
            "max_drawdown": summary["max_drawdown"], "total_fees_eur": summary["total_fees_eur"],
            "avg_cash_share": summary["avg_cash_share"], "vs_b3": summary["total_return"] - b3s[variant.name]["total_return"],
        })
    return pd.DataFrame(rows)
