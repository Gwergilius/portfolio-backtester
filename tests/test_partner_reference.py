"""Consistency checks for the partner reference portfolio data (R1)."""

import csv
from pathlib import Path

import pytest

DATA = Path(__file__).resolve().parents[1] / "data"


def _holdings() -> list[dict[str, str]]:
    with open(DATA / "partner_reference_holdings.csv", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _summary() -> dict[str, float | str]:
    with open(DATA / "partner_reference_summary.csv", encoding="utf-8", newline="") as handle:
        return {row["key"]: row["value"] for row in csv.DictReader(handle)}


def test_twenty_unique_positions() -> None:
    rows = _holdings()
    assert len(rows) == 20
    assert len({row["isin"] for row in rows}) == 20


def test_holdings_sum_matches_statement_total() -> None:
    total = sum(float(row["value_eur"]) for row in _holdings())
    assert total == pytest.approx(float(_summary()["securities_total"]), abs=0.02)


def test_total_and_return_are_consistent() -> None:
    summary = _summary()
    total = float(summary["securities_total"]) + float(summary["cash"])
    assert total == pytest.approx(float(summary["total"]), abs=0.01)
    assert float(summary["total_return"]) == pytest.approx(
        float(summary["total"]) / float(summary["year_start_total"]) - 1, abs=1e-6
    )


@pytest.mark.parametrize("column", ["isin", "name", "quantity", "unit_price", "price_currency", "value_eur"])
def test_no_empty_required_fields(column: str) -> None:
    assert all(row[column].strip() for row in _holdings())


def test_no_personal_data_columns() -> None:
    assert set(_holdings()[0]) == {
        "isin", "name", "ticker", "ticker_verified", "instrument",
        "quantity", "unit_price", "price_currency", "value_eur",
    }
