"""The `backtest` command with fake providers (offline)."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from backtester.cli import main
from backtester.sim.runner import SimMarket
from sim_helpers import fx as constant_fx

DAYS = pd.bdate_range("2019-12-02", "2026-12-15")


class FakePrices:
    """Raw bars for any ticker: a slow deterministic uptrend with a ticker-dependent wobble."""

    def __init__(self, last_bar="2026-12-15"):
        self.last_bar = pd.Timestamp(last_bar)
        self.refreshed = []

    def bars(self, ticker, refresh=False):
        if refresh:
            self.refreshed.append(ticker)
        days = DAYS[DAYS <= (self.last_bar if not refresh else DAYS[-1])]
        shift = sum(map(ord, ticker)) % 7
        close = 100 + 0.02 * np.arange(len(days)) + shift * np.sin(np.arange(len(days)) / 20)
        return pd.DataFrame({"open": close * 0.999, "high": close, "low": close, "close": close, "volume": 1.0}, index=days)

    def splits(self, ticker):
        return pd.Series(dtype=float, index=pd.DatetimeIndex([]))


class FakeDividends:
    def dividends(self, ticker, refresh=False):
        return pd.Series([0.1], index=pd.to_datetime(["2022-03-15"]))


class FakeProviders:
    def __init__(self, **kwargs):
        self.prices, self.dividends = FakePrices(**kwargs), FakeDividends()


def fake_market():
    months = pd.date_range("2019-01-31", "2026-12-31", freq="ME")
    yields = pd.DataFrame({t: 0.06 for t in [0.25, 0.5, 1.0, 2.0]}, index=months)
    tbill = pd.Series(0.04, index=pd.date_range("2019-12-01", "2026-12-31", freq="D"))
    return SimMarket(constant_fx(start="2019-01-01", eurusd=1.1, eurhuf=400.0), tbill, yields)


@pytest.fixture
def universe_folder(tmp_path):
    folder = tmp_path / "universe"
    folder.mkdir()
    for month in ("2020-01", "2026-01"):
        rows = ["ticker,sector,selected"] + [f"{t},{s},True" for t, s in [("AAA", "Tech"), ("BBB", "Health"), ("CCC", "Energy")]]
        (folder / f"universe_{month}.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    return folder


def run(tmp_path, universe_folder, period, providers=None):
    argv = ["backtest", "--universe", str(universe_folder), "--period", period, "--out", str(tmp_path / "out")]
    return main(argv, providers=providers or FakeProviders(), market=fake_market())


def test_backtest_writes_summary_and_orders(tmp_path, universe_folder, monkeypatch):
    monkeypatch.setenv("BACKTESTER_DATA_DIR", str(tmp_path / "data"))
    assert run(tmp_path, universe_folder, "test") == 0
    out = tmp_path / "out"
    table = pd.read_csv(out / "summary_test.csv", index_col=0)
    assert {"P1", "P0", "P1-D", "B1", "B2", "B3", "B1-D", "B2-D", "B3-D"} <= set(table.columns)
    assert "R1" not in table.columns
    assert (out / "orders_P1_test.csv").is_file() and (out / "warnings_test.txt").is_file()
    assert (out / "summary_test.md").read_text(encoding="utf-8").startswith("# Comparison")
    assert table.loc["total_deposits_eur", "P1"] == pytest.approx(1_000_000 / 400)
    assert table.loc["total_deposits_eur", "P1-D"] > table.loc["total_deposits_eur", "P1"]


def test_heldout_adds_the_reference_column(tmp_path, universe_folder, monkeypatch):
    monkeypatch.setenv("BACKTESTER_DATA_DIR", str(tmp_path / "data"))
    assert run(tmp_path, universe_folder, "heldout") == 0
    table = pd.read_csv(tmp_path / "out" / "summary_heldout.csv", index_col=0)
    assert "R1" in table.columns
    text = (tmp_path / "out" / "summary_heldout.md").read_text(encoding="utf-8")
    assert "-1.05%" in text and "not proof" in text


def test_a_missing_universe_folder_is_an_error(tmp_path, monkeypatch):
    monkeypatch.setenv("BACKTESTER_DATA_DIR", str(tmp_path / "data"))
    with pytest.raises(SystemExit):
        main(["backtest", "--universe", str(tmp_path / "nope"), "--period", "test", "--out", str(tmp_path / "o")],
             providers=FakeProviders(), market=fake_market())


def test_stale_cached_bars_are_refreshed(tmp_path, universe_folder, monkeypatch, capsys):
    monkeypatch.setenv("BACKTESTER_DATA_DIR", str(tmp_path / "data"))
    providers = FakeProviders(last_bar="2026-11-30")  # the cache ends before the held-out period does
    assert run(tmp_path, universe_folder, "heldout", providers) == 0
    assert {"AAA", "BBB", "CCC", "SPY"} <= set(providers.prices.refreshed)
    assert "refreshing" in capsys.readouterr().out


def run_experiments(tmp_path, universe_folder, period):
    argv = ["experiments", "--universe", str(universe_folder), "--period", period, "--out", str(tmp_path / "out")]
    return main(argv, providers=FakeProviders(), market=fake_market())


def test_cli_experiments_runs_on_injected_providers(tmp_path, universe_folder, monkeypatch):
    monkeypatch.setenv("BACKTESTER_DATA_DIR", str(tmp_path / "data"))
    assert run_experiments(tmp_path, universe_folder, "test") == 0
    table = pd.read_csv(tmp_path / "out" / "variants_test.csv")
    assert len(table) == 22 and table["total_return"].notna().all()
    assert (tmp_path / "out" / "equity_test.png").is_file()


def test_cli_experiments_heldout_requires_the_test_run_first(tmp_path, universe_folder, monkeypatch):
    monkeypatch.setenv("BACKTESTER_DATA_DIR", str(tmp_path / "data"))
    with pytest.raises(SystemExit):
        run_experiments(tmp_path, universe_folder, "heldout")
    assert run_experiments(tmp_path, universe_folder, "test") == 0
    assert run_experiments(tmp_path, universe_folder, "heldout") == 0
    assert len(pd.read_csv(tmp_path / "out" / "variants_heldout.csv")) == 7


def test_cli_report_writes_the_tables_of_both_periods(tmp_path, universe_folder, monkeypatch):
    monkeypatch.setenv("BACKTESTER_DATA_DIR", str(tmp_path / "data"))
    run_experiments(tmp_path, universe_folder, "test")
    assert main(["report", "--folder", str(tmp_path / "out")], providers=FakeProviders(), market=fake_market()) == 0
    assert "Variants tried: 22" in (tmp_path / "out" / "report_tables.md").read_text(encoding="utf-8")


def test_universe_tickers_include_the_july_lists_when_asked():
    from datetime import date

    from backtester.cli import _universe_tickers

    lists = {pd.Period("2020-01", "M"): pd.Series({"A": "S"}), pd.Period("2020-07", "M"): pd.Series({"B": "S"}),
             pd.Period("2021-01", "M"): pd.Series({"C": "S"})}
    assert _universe_tickers(lists, date(2020, 1, 2), date(2021, 12, 31)) == {"A", "C"}
    assert _universe_tickers(lists, date(2020, 1, 2), date(2021, 12, 31), months=(1, 7)) == {"A", "B", "C"}


def test_cli_experiments_heldout_requires_the_same_configuration_as_the_test_run(tmp_path, universe_folder, monkeypatch):
    monkeypatch.setenv("BACKTESTER_DATA_DIR", str(tmp_path / "data"))
    assert run_experiments(tmp_path, universe_folder, "test") == 0
    other = tmp_path / "other.yaml"
    other.write_text(Path("config/default.yaml").read_text(encoding="utf-8").replace("stop: 0.10", "stop: 0.15"), encoding="utf-8")
    argv = ["experiments", "--universe", str(universe_folder), "--period", "heldout", "--out", str(tmp_path / "out"),
            "--config", str(other)]
    with pytest.raises(SystemExit, match="configuration"):
        main(argv, providers=FakeProviders(), market=fake_market())
