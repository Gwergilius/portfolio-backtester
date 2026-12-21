"""One-dimension-at-a-time experiments on a tiny hand-made market."""
from dataclasses import replace
from datetime import date

import numpy as np
import pandas as pd
import pytest
from sim_helpers import DEFAULT_COSTS, config, fx, universe

from backtester.sim.experiments import BASE, Variant, build_variants, run_variants, sensitivity_table, summarise_variants
from backtester.sim.runner import SimMarket
from backtester.sim.weighting import WeightingConfig

WCFG = WeightingConfig(window_years=3, inner_test_days=365, min_history_days=100, shrinkage=0.1,
                       michaud_samples=3, seed=1)


def test_variants_vary_one_dimension_at_a_time():
    for variant in build_variants():
        if variant is BASE or variant.dimension == "base":
            continue
        if variant.dimension == "weighting":
            assert variant.changes == {} and variant.mode != "auto"
        else:
            assert len(variant.changes) == 1 and variant.mode == "auto"


def test_the_base_value_is_not_repeated():
    names = [v.name for v in build_variants()]
    assert len(names) == len(set(names))
    for repeated in ("stop=10%", "band=25%", "recalibration=12", "weighting=auto", "deposit=0", "shares=fractional", "dividend_tax=30%"):
        assert repeated not in names


def test_the_number_of_variants_matches_the_specification():
    variants = build_variants()
    counts = pd.Series([v.dimension for v in variants]).value_counts().to_dict()
    assert len(variants) == 22 and variants[0] is BASE
    assert counts == {"base": 1, "weighting": 6, "stop": 4, "recalibration": 2, "band": 3, "deposit": 4,
                      "shares": 1, "dividend_tax": 1}


def test_heldout_variants_are_the_base_and_the_weighting_methods_only():
    variants = build_variants(heldout=True)
    assert len(variants) == 7 and {v.dimension for v in variants} == {"base", "weighting"}


def tiny_market(days):
    index = pd.date_range("2023-10-01", "2025-12-31", freq="D")
    return SimMarket(fx(start="2023-10-01", end="2025-12-31"), pd.Series(0.03, index=index),
                     pd.DataFrame({1.0: 0.05}, index=pd.date_range("2023-01-31", "2025-12-31", freq="ME")))


def tiny_bars():
    days = pd.bdate_range("2023-03-01", "2024-03-29")
    rng = np.random.default_rng(2)
    out = {}
    for t in ("A", "B"):
        close = 100 * np.cumprod(1 + rng.normal(0.0005, 0.01, len(days)))
        out[t] = pd.DataFrame({"open": close, "close": close, "dividend": 0.0}, index=days)
    return out


def test_run_variants_on_a_tiny_market_returns_a_result_per_variant():
    bars = tiny_bars()
    cfg = config(start=date(2024, 1, 2), end=date(2024, 3, 29), initial_huf=400_000.0)
    variants = [BASE, Variant("weighting", "inverse_volatility", {}, "inverse_volatility"),
                Variant("stop", "5%", {"stop": 0.05}, "auto")]
    lists = universe(("2024-01", {"A": "S", "B": "S"}))
    results, policies = run_variants(bars, tiny_market(None), lists, cfg, variants, WCFG)
    assert set(results) == {v.name for v in variants} == set(policies)
    assert all(r.value_eur.iloc[-1] > 0 for r in results.values())
    assert policies["weighting=inverse_volatility"].choices  # the policy was used by the engine


def test_sensitivity_table_has_one_row_per_variant_and_the_difference_to_b3():
    variants = [BASE, Variant("stop", "5%", {"stop": 0.05}, "auto")]
    summaries = {
        "base": {"xirr": 0.1, "total_return": 0.30, "sharpe": 0.5, "max_drawdown": -0.2, "total_fees_eur": 5.0, "avg_cash_share": 0.1},
        "stop=5%": {"xirr": 0.05, "total_return": 0.10, "sharpe": 0.2, "max_drawdown": -0.1, "total_fees_eur": 9.0, "avg_cash_share": 0.3},
    }
    table = sensitivity_table(summaries, variants, {"base": {"total_return": 0.50}, "stop=5%": {"total_return": 0.50}})
    assert list(table["value"]) == ["base", "5%"]
    assert list(table["vs_b3"]) == pytest.approx([-0.20, -0.40])
    assert list(table.columns) == ["dimension", "value", "xirr", "total_return", "sharpe", "max_drawdown",
                                   "total_fees_eur", "avg_cash_share", "vs_b3"]


def test_summarise_variants_adds_b3_as_the_geometric_yardstick():
    bars = tiny_bars()
    bars["SPY"] = bars["A"]
    cfg = config(start=date(2024, 1, 2), end=date(2024, 3, 29), initial_huf=400_000.0)
    market = tiny_market(None)
    lists = universe(("2024-01", {"A": "S", "B": "S"}))
    results, _ = run_variants(bars, market, lists, cfg, [BASE], WCFG)
    summaries, b3s = summarise_variants(results, bars, market, cfg, [BASE])
    assert set(summaries) == {"base"} and "total_return" in b3s["base"] and "geo_raw" in summaries["base"]


def test_run_all_passes_the_weighting_to_the_p_runs():
    from backtester.sim.runner import run_all

    bars = tiny_bars()
    bars["SPY"] = bars["A"]
    cfg = config(start=date(2024, 1, 2), end=date(2024, 3, 29), initial_huf=400_000.0)
    seen = []

    def only_a(as_of, tickers, max_weight):
        seen.append(as_of)
        return {"A": 1.0, **{t: 0.0 for t in tickers if t != "A"}}

    results = run_all(bars, tiny_market(None), universe(("2024-01", {"A": "S", "B": "S"})), cfg, weights=only_a)
    assert seen and set(results["P1"].orders["ticker"]) == {"A"}


def test_each_variant_is_compared_with_the_benchmark_of_its_own_deposit_and_tax():
    bars = tiny_bars()
    spy = bars["A"].copy()
    spy["dividend"] = 0.0
    spy.iloc[-10, spy.columns.get_loc("dividend")] = 1.0
    bars["SPY"] = spy
    cfg = config(start=date(2024, 1, 2), end=date(2024, 3, 29), initial_huf=400_000.0, costs=replace(DEFAULT_COSTS, tbsz_monthly_fee_huf=0.0))
    variants = [BASE, Variant("deposit", "50000", {"monthly_huf": 50_000.0}), Variant("dividend_tax", "15%", {"dividend_tax": 0.15}),
                Variant("shares", "whole", {"fractional": False})]
    results, _ = run_variants(bars, tiny_market(None), universe(("2024-01", {"A": "S", "B": "S"})), cfg, variants, WCFG)
    summaries, b3s = summarise_variants(results, bars, tiny_market(None), cfg, variants)
    assert set(b3s) == {v.name for v in variants}
    assert b3s["deposit=50000"]["total_deposits_eur"] > b3s["base"]["total_deposits_eur"]
    assert b3s["dividend_tax=15%"]["dividend_tax_eur"] < b3s["base"]["dividend_tax_eur"]
    assert b3s["shares=whole"]["total_return"] == pytest.approx(b3s["base"]["total_return"])  # B3 stays fractional


def test_the_grid_is_built_around_the_configured_base_values():
    cfg = config(stop=0.05, band=None, recalibration_months=24, monthly_huf=100_000.0, fractional=False,
                 costs=replace(DEFAULT_COSTS, dividend_tax=0.15))
    variants = build_variants(base=cfg)
    names = [v.name for v in variants]
    assert len(variants) == 22 and len(names) == len(set(names))
    assert "stop=10%" in names and "stop=5%" not in names
    assert "band=25%" in names and "band=none" not in names
    assert "recalibration=12" in names and "recalibration=24" not in names
    assert "deposit=0" in names and "deposit=100000" not in names
    assert "shares=fractional" in names and "shares=whole" not in names
    assert "dividend_tax=30%" in names and "dividend_tax=15%" not in names
