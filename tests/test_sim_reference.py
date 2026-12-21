"""Partner reference R1: the statement's actual result and the fixed-portfolio replay."""
import csv
from pathlib import Path

import pytest
from sim_helpers import bars, config, fx

from backtester.sim.reference import actual_return, load_reference_weights, replay_result

DATA = Path(__file__).resolve().parents[1] / "data"
MAPPING = Path(__file__).resolve().parents[1] / "config" / "partner_reference_tickers.csv"


def read_csv(path):
    with open(path, encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path, header, rows):
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def test_actual_return_reads_the_summary():
    assert actual_return(DATA / "partner_reference_summary.csv") == pytest.approx(-0.01052)


def test_weights_are_renormalised_and_exclusions_reported(tmp_path):
    holdings = tmp_path / "holdings.csv"
    write_csv(holdings, ["isin", "name", "value_eur"], [["I1", "One Inc.", "600"], ["I2", "Two Inc.", "200"],
                                                          ["I3", "Universal Music Group N.V.", "200"]])
    mapping = tmp_path / "mapping.csv"
    write_csv(mapping, ["isin", "ticker", "include", "note"], [["I1", "ONE", "yes", ""], ["I2", "TWO", "yes", ""],
                                                                ["I3", "", "no", "no US data"]])
    weights, excluded = load_reference_weights(holdings, mapping)
    assert weights == pytest.approx({"ONE": 0.75, "TWO": 0.25}) and excluded == ["Universal Music Group N.V."]


def test_two_holdings_on_the_same_ticker_are_summed(tmp_path):
    holdings = tmp_path / "holdings.csv"
    write_csv(holdings, ["isin", "name", "value_eur"], [["I1", "One", "300"], ["I2", "One ADR", "100"]])
    mapping = tmp_path / "mapping.csv"
    write_csv(mapping, ["isin", "ticker", "include", "note"], [["I1", "ONE", "yes", ""], ["I2", "ONE", "yes", ""]])
    assert load_reference_weights(holdings, mapping)[0] == {"ONE": 1.0}


def test_replay_is_a_single_purchase_without_stop():
    days = ["2024-01-02", "2024-01-03", "2024-01-04"]
    data = {"A": bars([10, 10, 5], [10, 10, 5], days), "B": bars([10, 10, 10], [10, 10, 10], days)}
    res = replay_result(data, fx(), config(stop=0.10, band=0.25, max_weight=0.15, monthly_huf=100_000),
                        {"A": 0.5, "B": 0.5})
    assert set(res.orders["reason"]) == {"initial"} and len(res.orders) == 2
    assert res.orders["shares"].tolist() == pytest.approx([50.0, 50.0])  # not capped, no stop after A halves


def test_mapping_covers_every_holding():
    mapped = {row["isin"] for row in read_csv(MAPPING)}
    assert mapped == {row["isin"] for row in read_csv(DATA / "partner_reference_holdings.csv")}
    assert {row["include"] for row in read_csv(MAPPING)} <= {"yes", "no"}
