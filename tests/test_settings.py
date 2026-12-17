"""Tests for the settings loader."""
from pathlib import Path

import pytest

from backtester.settings import load_settings


def test_load_settings_reads_yaml_and_env(tmp_path):
    s = load_settings(Path("config/default.yaml"), {"BACKTESTER_DATA_DIR": str(tmp_path)})
    assert (s.universe_size, s.sector_cap, s.keep_rank, s.min_universe) == (30, 6, 40, 25)
    assert s.data_dir == tmp_path
    assert s.weight_quality + s.weight_valuation + s.weight_dividend == pytest.approx(1.0)


def test_load_settings_requires_data_dir():
    with pytest.raises(ValueError, match="BACKTESTER_DATA_DIR"):
        load_settings(Path("config/default.yaml"), {})
