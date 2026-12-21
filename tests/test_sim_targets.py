"""Tests for universe lists and target weights."""
from datetime import date

import pandas as pd
import pytest

from backtester.sim.targets import equal_weights, load_universe_lists


def _write_universe(path, rows):
    frame = pd.DataFrame(
        [{"ticker": t, "sector": sector, "selected": selected} for t, (sector, selected) in rows.items()]
    ).set_index("ticker")
    frame.to_csv(path, lineterminator="\n")


def test_equal_weights_below_cap_leaves_cash():
    w = equal_weights(date(2024, 1, 2), list("ABCD"), 0.15)  # 1/4 > 15%
    assert w == {t: 0.15 for t in "ABCD"} and sum(w.values()) == pytest.approx(0.60)


def test_equal_weights_thirty_stocks():
    weights = equal_weights(date(2024, 1, 2), [f"T{i}" for i in range(30)], 0.15)
    assert len(weights) == 30 and all(w == pytest.approx(1 / 30) for w in weights.values())


def test_equal_weights_empty():
    assert equal_weights(date(2024, 1, 2), [], 0.15) == {}


def test_load_universe_lists_reads_only_selected(tmp_path):
    _write_universe(tmp_path / "universe_2024-01.csv", {"XOM": ("Energy", False), "MSFT": ("Technology", True)})
    _write_universe(tmp_path / "universe_2024-02.csv", {"MSFT": ("Technology", True), "AAPL": ("Technology", True)})
    (tmp_path / "coverage.csv").write_text("month\n", encoding="utf-8")
    lists = load_universe_lists(tmp_path)
    assert list(lists[pd.Period("2024-01")].index) == ["MSFT"]
    assert lists[pd.Period("2024-01")]["MSFT"] == "Technology"
    assert list(lists[pd.Period("2024-02")].index) == ["AAPL", "MSFT"]  # sorted by ticker
