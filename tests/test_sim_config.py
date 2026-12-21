"""Tests for the simulation configuration."""
from datetime import date
from pathlib import Path

from backtester.sim.config import load_run_config


def test_defaults_from_yaml():
    cfg = load_run_config(Path("config/default.yaml"), date(2020, 1, 2), date(2025, 12, 31))
    assert (cfg.initial_huf, cfg.monthly_huf, cfg.stop, cfg.band) == (1_000_000, 0, 0.10, 0.25)
    assert (cfg.max_buys, cfg.max_weight, cfg.max_sector_weight) == (3, 0.15, 0.30)
    assert (cfg.costs.commission_per_share, cfg.costs.commission_min_usd) == (0.0035, 0.35)
    assert (cfg.costs.fx_fee, cfg.costs.dividend_tax, cfg.costs.tbsz_monthly_fee_huf) == (0.0003, 0.30, 2000)
    assert cfg.costs.slippage == 0.0005


def test_overrides_replace_fields():
    cfg = load_run_config(Path("config/default.yaml"), date(2020, 1, 2), date(2020, 12, 31), monthly_huf=100_000, stop=None)
    assert cfg.monthly_huf == 100_000 and cfg.stop is None


def test_run_config_reads_recalibration_and_fractional_with_defaults():
    cfg = load_run_config(Path("config/default.yaml"), date(2020, 1, 2), date(2020, 12, 31))
    assert cfg.recalibration_months == 12 and cfg.fractional is True


import pytest  # noqa: E402

from backtester.sim.config import recalibration_calendar_months  # noqa: E402


@pytest.mark.parametrize("period,months", [(6, (1, 7)), (12, (1,)), (24, (1,)), (3, (1, 4, 7, 10))])
def test_recalibration_calendar_months_follow_the_period(period, months):
    assert recalibration_calendar_months(period) == months
