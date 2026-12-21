"""One comparison run: the strategies P1, P0 and P1-D, the benchmarks B1-B3 and the reference R1."""
from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path

import pandas as pd

from backtester.sim.benchmarks import deposit_schedule, dkj_result, etf_result, tbill_result
from backtester.sim.config import RunConfig
from backtester.sim.data import FxRates
from backtester.sim.engine import RunResult, run_backtest
from backtester.sim.reference import replay_result
from backtester.sim.summary import compare, equity_curve, summarise
from backtester.sim.targets import WeightFn, equal_weights

PERIODS = {"test": (date(2020, 1, 2), date(2025, 12, 31)), "heldout": (date(2026, 1, 2), date(2026, 12, 15))}
MONTHLY_VARIANT_HUF = 100_000.0
PERCENT_ROWS = {"xirr", "total_return", "cagr", "volatility", "max_drawdown", "win_rate", "avg_cash_share"}


@dataclass(frozen=True)
class SimMarket:
    """Market series besides the bars: ECB rates, the FRED 3-month bill and the MNB yield curves."""

    fx: FxRates
    tbill: pd.Series
    hu_yields: pd.DataFrame


def run_all(bars: dict[str, pd.DataFrame], market: SimMarket, universe: dict[pd.Period, pd.Series],
            config: RunConfig, r1_weights: dict[str, float] | None = None,
            weights: WeightFn = equal_weights) -> dict[str, RunResult]:
    """Run every strategy and benchmark of the comparison; ``-D`` runs carry the monthly deposit.

    ``weights`` is the weighting of the P runs (1/N by default, the M2 behaviour).
    """
    with_deposit = replace(config, monthly_huf=MONTHLY_VARIANT_HUF)
    results = {
        "P1": run_backtest(bars, market.fx, universe, config, weights),
        "P0": run_backtest(bars, market.fx, universe, replace(config, stop=None), weights),
        "P1-D": run_backtest(bars, market.fx, universe, with_deposit, weights),
    }
    days = results["P1"].value_eur.index
    for suffix, cfg in (("", config), ("-D", with_deposit)):
        schedule = deposit_schedule(days, cfg.initial_huf, cfg.monthly_huf)
        results[f"B1{suffix}"] = dkj_result(schedule, market.hu_yields, market.fx)
        results[f"B2{suffix}"] = tbill_result(schedule, market.tbill, market.fx, cfg.costs.fx_fee)
        results[f"B3{suffix}"] = etf_result(bars, market.fx, cfg, "SPY")
    if r1_weights:
        results["R1"] = replay_result(bars, market.fx, config, r1_weights)
    return results


def summarise_all(results: dict[str, RunResult], market: SimMarket, config: RunConfig) -> dict[str, dict]:
    """Metrics of every run with the same function; geometric losses are measured against the matching B3."""
    start, end = pd.Timestamp(config.start), pd.Timestamp(config.end)
    rates = market.tbill[(market.tbill.index >= start) & (market.tbill.index <= end)]
    rf = float(rates.mean()) if len(rates) else 0.0
    last = next(iter(results.values())).value_eur.index[-1]
    eurhuf_last = float(market.fx.eurhuf.reindex([last], method="ffill").iloc[0])
    summaries = {}
    for name, result in results.items():
        bench = None if name in ("B3", "B3-D") else results["B3-D" if name.endswith("-D") else "B3"]
        summaries[name] = summarise(result, eurhuf_last, rf, None if bench is None else equity_curve(bench))
    return summaries


def write_outputs(out: Path, period: str, results: dict[str, RunResult], summaries: dict[str, dict],
                  notes: list[str], warnings: list[str]) -> None:
    """Write the comparison table (CSV and Markdown), the orders of each run and the warnings."""
    out.mkdir(parents=True, exist_ok=True)
    table = compare(summaries)
    table.to_csv(out / f"summary_{period}.csv", lineterminator="\n")
    (out / f"summary_{period}.md").write_text(_markdown(table, period, notes), encoding="utf-8", newline="\n")
    for name, result in results.items():
        if not result.orders.empty:
            result.orders.to_csv(out / f"orders_{name}_{period}.csv", index=False, lineterminator="\n")
    lines = list(warnings) + [f"{name}: {w}" for name, r in results.items() for w in r.warnings]
    (out / f"warnings_{period}.txt").write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8", newline="\n")


def _format(row: str, value: float) -> str:
    if pd.isna(value):
        return "-"
    if row in PERCENT_ROWS:
        return f"{value * 100:.2f}%"
    if row.endswith("_huf"):
        return f"{value:,.0f}"
    if row.endswith("_eur"):
        return f"{value:,.2f}"
    return f"{value:.3f}"


def _markdown(table: pd.DataFrame, period: str, notes: list[str]) -> str:
    lines = [f"# Comparison, period `{period}`", ""]
    lines += [f"- {note}" for note in notes] + [""]
    lines += ["| metric | " + " | ".join(table.columns) + " |", "|---|" + "---:|" * len(table.columns)]
    for row, values in table.iterrows():
        lines.append(f"| {row} | " + " | ".join(_format(row, v) for v in values) + " |")
    return "\n".join(lines) + "\n"
