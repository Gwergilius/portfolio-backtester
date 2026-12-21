"""Look-ahead, determinism and sector-limit checks of the simulator."""
import numpy as np
import pandas as pd
import pytest
from sim_helpers import DEFAULT_COSTS, bars, config, fx, universe

from backtester.sim.engine import run_backtest

DAYS = pd.bdate_range("2024-01-02", "2024-09-30")
DAY_D = pd.Timestamp("2024-05-15")
LISTS = universe(("2024-01", {"A": "S", "B": "S", "C": "T", "D": "T"}))


def random_bars(seed=7):
    rng = np.random.default_rng(seed)
    data = {}
    for ticker in "ABCD":
        close = 100 * np.exp(np.cumsum(rng.normal(0, 0.02, len(DAYS))))
        opening = np.concatenate([[100.0], close[:-1]]) * (1 + rng.normal(0, 0.003, len(DAYS)))
        data[ticker] = bars(opening, close, DAYS, dividends={DAYS[40]: 0.5, DAYS[100]: 0.5})
    return data


def full_config(**overrides):
    return config(monthly_huf=100_000, stop=0.10, band=0.25, costs=DEFAULT_COSTS, **overrides)


def test_no_look_ahead_truncating_the_future_changes_nothing():
    data = random_bars()
    full = run_backtest(data, fx(), LISTS, full_config())
    cut = run_backtest({t: f[f.index <= DAY_D] for t, f in data.items()}, fx(), LISTS, full_config(end=DAY_D.date()))
    before = full.value_eur.index < DAY_D  # the cut run's last day also carries its month-end fee by design
    assert full.value_eur[before].equals(cut.value_eur[cut.value_eur.index < DAY_D])
    assert len(full.value_eur[before]) > 60


def test_no_look_ahead_changing_prices_after_D_changes_nothing_up_to_D():
    data = random_bars()
    scrambled = random_bars(seed=99)
    mixed = {t: pd.concat([data[t][data[t].index <= DAY_D], scrambled[t][scrambled[t].index > DAY_D]]) for t in data}
    a = run_backtest(data, fx(), LISTS, full_config()).orders.query("date <= @DAY_D").reset_index(drop=True)
    b = run_backtest(mixed, fx(), LISTS, full_config()).orders.query("date <= @DAY_D").reset_index(drop=True)
    assert len(a) > 4 and a.equals(b)


def test_two_runs_are_identical():
    data = random_bars()
    a, b = (run_backtest(data, fx(), LISTS, full_config()) for _ in range(2))
    assert a.value_eur.equals(b.value_eur) and a.orders.equals(b.orders) and a.costs_eur == b.costs_eur


def test_sector_limit_keeps_binding_with_monthly_deposits():
    days = ["2024-01-02", "2024-01-03", "2024-02-01", "2024-02-02", "2024-03-01", "2024-03-04"]
    data = {t: bars([10] * 6, [10] * 6, days) for t in ["S1", "S2", "S3", "X"]}
    lists = universe(("2024-01", {"S1": "S", "S2": "S", "S3": "S", "X": "T"}))
    res = run_backtest(data, fx(), lists, config(monthly_huf=400_000, max_sector_weight=0.30))
    orders = res.orders[res.orders["ticker"].str.startswith("S")]
    for day in pd.to_datetime(days[1:]):
        held = orders[orders["date"] <= day]["shares"].sum()
        assert held * 10 / res.value_eur.loc[day] <= 0.30 + 1e-9
