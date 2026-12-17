"""Tests for the command line (offline, fake providers)."""
from datetime import date

import pandas as pd
import pytest

from backtester.cli import decision_days, main
from backtester.universe import Providers
from test_universe import FakeDividends, FakeEdgar, FakeMembership, FakePrices


def test_decision_days_are_first_trading_days():
    bars = pd.DataFrame(index=pd.DatetimeIndex(["2018-12-31", "2019-01-02", "2019-01-03", "2019-02-01"]))
    assert decision_days(bars, "2019-01", "2019-02") == [date(2019, 1, 2), date(2019, 2, 1)]


def test_decision_days_skip_months_without_bars():
    bars = pd.DataFrame(index=pd.DatetimeIndex(["2019-01-02", "2019-03-01"]))
    assert decision_days(bars, "2019-01", "2019-03") == [date(2019, 1, 2), date(2019, 3, 1)]


def fake_providers():
    return Providers(FakeMembership(), FakePrices(), FakeDividends(), FakeEdgar(), {})


def test_cli_writes_universe_and_coverage_files(tmp_path, monkeypatch):
    monkeypatch.setenv("BACKTESTER_DATA_DIR", str(tmp_path / "data"))
    out = tmp_path / "out"
    assert main(["build-universe", "--from", "2020-08", "--to", "2020-09", "--out", str(out)], fake_providers()) == 0
    assert sorted(p.name for p in out.iterdir()) == ["coverage.csv", "universe_2020-08.csv", "universe_2020-09.csv"]
    coverage = pd.read_csv(out / "coverage.csv")
    assert list(coverage.columns) == ["month", "members", "no_cik", "no_price", "stale_price", "missing_data", "selected"]
    assert coverage.loc[0, "members"] == 3 and coverage.loc[0, "no_cik"] == 1 and coverage.loc[0, "stale_price"] == 1
    assert coverage.loc[0, "selected"] == 1


def test_cli_is_deterministic(tmp_path, monkeypatch):
    monkeypatch.setenv("BACKTESTER_DATA_DIR", str(tmp_path / "data"))
    for name in ("a", "b"):
        assert main(["build-universe", "--from", "2020-08", "--to", "2020-09", "--out", str(tmp_path / name)],
                    fake_providers()) == 0
    files = sorted(p.name for p in (tmp_path / "a").iterdir())
    assert files
    for file in files:
        assert (tmp_path / "a" / file).read_bytes() == (tmp_path / "b" / file).read_bytes()


def test_cli_rejects_an_inverted_range(tmp_path, monkeypatch):
    monkeypatch.setenv("BACKTESTER_DATA_DIR", str(tmp_path))
    with pytest.raises(SystemExit):
        main(["build-universe", "--from", "2020-09", "--to", "2020-08", "--out", str(tmp_path / "o")], fake_providers())
