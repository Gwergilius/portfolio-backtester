"""The study on a synthetic market."""

from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from backtester.market import Market
from backtester.study import STRATEGIES, run_study

DAYS = pd.bdate_range("2015-01-01", "2023-12-29")
CONFIG = {
    "tickers": ["A", "B"], "benchmark": "SPY", "start": "2016-01-01", "end": "2023-12-29",
    "out_of_sample_start": "2022-01-01", "monthly_huf": 100_000,  # 250 EUR at the synthetic EUR/HUF of 400
   
    "costs": {"fx_fee": 0.005, "commission": 0.0, "slippage": 0.0005, "dividend_tax": 0.30},
    "ibkr": {"fx_fee": 0.0003, "commission": 0.0, "slippage": 0.0005, "dividend_tax": 0.30, "order_fee_usd": 0.35, "monthly_fee_huf": 2000},
    "fx_fee_levels": [0.0, 0.01], "loss_lambda": 1.5, "crosscheck_ticker": "A",
}


def market(close):
    frame = pd.DataFrame({"Open": close, "High": close * 1.01, "Low": close * 0.99, "Close": close, "Volume": 1000.0, "Dividends": 0.0}, index=DAYS)
    yields = pd.DataFrame({1.0: 0.0}, index=pd.date_range("2014-12-31", DAYS[-1], freq="ME"))
    return Market(
        {name: frame for name in ("A", "B", "SPY")},
        pd.Series(1.25, index=DAYS), pd.Series(0.0, index=DAYS), pd.Series(400.0, index=DAYS), yields,
    )


@pytest.fixture(scope="module")
def flat():
    return run_study(market(np.full(len(DAYS), 100.0)), CONFIG)


@pytest.fixture(scope="module")
def waves():
    return run_study(market(100 + 20 * np.sin(np.arange(len(DAYS)) / 40)), CONFIG)


def test_flat_market_loses_exactly_the_costs(flat):
    row = flat.summary.loc["Buy & Hold"]
    assert row.deposits == 250 * 96
    assert row.final_value == pytest.approx(250 * 96 / (1.005 * 1.0005))


def test_tbill_without_interest_loses_only_the_conversion_fee(flat):
    assert flat.summary.loc["T-bill"].final_value == pytest.approx(250 * 96 / 1.005)


def test_every_strategy_and_benchmark_is_reported(waves):
    assert list(waves.summary.index) == [*STRATEGIES, "SPY", "T-bill", "HU gov"]
    assert set(waves.periods.period) == {"in-sample", "out-of-sample"}
    assert list(waves.costs.index) == [0.0, 0.01]
    assert (waves.costs.loc[0.0] >= waves.costs.loc[0.01]).all()
    assert list(waves.crosscheck.index) == ["own simulator", "Backtesting.py"]


def test_crosscheck_agrees_with_backtesting_py(waves):
    own, library = waves.crosscheck.total_return
    assert own == pytest.approx(library, abs=0.03)


def test_idle_cash_is_held_in_eur():
    """A rule that never buys must end with exactly the deposits, whatever EUR/USD does."""
    flat_usd = market(np.full(len(DAYS), 100.0))
    moving = replace(flat_usd, eurusd=pd.Series(np.linspace(1.0, 1.5, len(DAYS)), index=DAYS))
    row = run_study(moving, CONFIG).summary.loc["RSI 30/70"]  # flat prices: RSI never enters
    assert row.final_value == pytest.approx(row.deposits)


def test_government_paper_is_bought_with_forint_without_conversion_fee(flat):
    row = flat.summary.loc["HU gov"]
    assert row.final_value == pytest.approx(250 * 96)
    assert row.fees == 0


def test_a_weaker_forint_lowers_the_euro_value_but_not_the_forint_value():
    base = market(np.full(len(DAYS), 100.0))
    weaker = replace(base, eurhuf=pd.Series(np.linspace(300.0, 450.0, len(DAYS)), index=DAYS))
    study = run_study(weaker, CONFIG)
    row = study.summary.loc["HU gov"]
    assert row.final_value < row.deposits
    assert study.hu_gov["huf_xirr"] == pytest.approx(0, abs=1e-6)
    assert study.hu_gov["huf_final"] == pytest.approx(study.hu_gov["huf_deposits"])


def test_the_monthly_deposit_is_a_fixed_forint_amount():
    base = market(np.full(len(DAYS), 100.0))
    eurhuf = pd.Series(np.linspace(300.0, 450.0, len(DAYS)), index=DAYS)
    study = run_study(replace(base, eurhuf=eurhuf), CONFIG)
    days = eurhuf.loc["2016-01-01":]
    first_of_month = days[~days.index.to_period("M").duplicated()]
    assert study.hu_gov["huf_deposits"] == pytest.approx(100_000 * 96)
    assert study.summary.deposits.iloc[0] == pytest.approx((100_000 / first_of_month).sum())


def test_final_values_are_also_reported_in_forint(flat):
    assert flat.summary.loc["HU gov"].final_value_mhuf == pytest.approx(9.6)
    row = flat.summary.loc["Buy & Hold"]
    assert row.final_value_mhuf == pytest.approx(row.final_value * 400 / 1e6)


def test_both_brokers_are_reported_side_by_side(flat):
    assert list(flat.brokers.index) == list(flat.summary.index)
    pd.testing.assert_series_equal(flat.brokers.final_value_xtb, flat.summary.final_value, check_names=False)


# 2000 HUF a month at 400 EUR/HUF is 5 EUR, for 96 months; the orders stay below it
@pytest.mark.parametrize("name, spread", [("Buy & Hold", 1.0003 * 1.0005), ("SPY", 1.0003 * 1.0005), ("T-bill", 1.0003)])
def test_ibkr_charges_the_monthly_fee_and_its_lower_conversion_fee(flat, name, spread):
    row = flat.brokers.loc[name]
    assert row.final_value_ibkr == pytest.approx(250 * 96 / spread - 5 * 96, rel=2e-4)
    assert row.fees_ibkr > row.fees_xtb


def test_government_paper_does_not_depend_on_the_broker(flat):
    row = flat.brokers.loc["HU gov"]
    assert row.final_value_ibkr == row.final_value_xtb
    assert row.fees_ibkr == 0
