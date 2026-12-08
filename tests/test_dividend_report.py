"""Tables, wording guard and study assembly of the lecture 10 report."""

import pandas as pd
import pytest
from test_dividend_data import AS_OF, THRESHOLDS, stock

from backtester import dividend_report as report
from backtester import dividend_screen as ds
from backtester.dividend_data import StockData


def study(*tickers):
    """Study of synthetic stocks that pass or fail according to their growth."""
    screens = []
    for name, rate in tickers:
        source = stock(yearly_growth=rate)
        source.prices.iloc[-1] = 90.0
        data = StockData(name, source.prices, source.dividends, source.cashflow)
        screens.append(ds.screen(data, AS_OF, 0.012, THRESHOLDS))
    return report.Study(AS_OF, screens, 0.012, "spy", 0.05, 0.095, None, None)


@pytest.mark.parametrize(
    ("lang", "rating", "mark"),
    [("hu", "Vételi jelölt", "✓"), ("en", "Buy candidate", "✓")],
)
def test_scoreboard_lists_every_filter_the_score_and_the_rating(lang, rating, mark):
    table = report.scoreboard(study(("MCD", 0.08)), lang)
    assert list(table.index) == ["MCD"]
    assert table.iloc[0, :7].tolist() == [mark] * 7
    assert table.iloc[0, 7:].tolist() == ["7/7", rating]


@pytest.mark.parametrize("lang", ["hu", "en"])
def test_filter_table_has_a_row_per_filter_with_measured_value_and_result(lang):
    table = report.filter_table(study(("MCD", 0.0)).screens[0], lang)
    assert len(table) == 7
    assert table.iloc[0].tolist()[1].startswith("0/5")


def test_written_conclusions_are_rejected_when_the_data_disagrees():
    with pytest.raises(AssertionError, match="conclusions are outdated"):
        report.check_claims(study(("MCD", 0.0), ("KO", 0.08), ("VZ", 0.08)))
