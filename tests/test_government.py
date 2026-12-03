"""Hungarian government paper held to a common maturity."""

from pathlib import Path

import pandas as pd
import pytest

from backtester import government

FILE = Path(__file__).parents[1] / "data" / "mnb_benchmark_yields.xls"


def curve(**by_tenor):
    return pd.Series({float(k.lstrip("y").replace("_", ".")): v for k, v in by_tenor.items()})


def test_reads_the_mnb_file():
    yields = government.load_yields(FILE)
    assert yields.index.is_monotonic_increasing and yields.index.is_unique
    assert yields.index[0] == pd.Timestamp("1997-02-28")
    assert yields.index[-1] == pd.Timestamp("2026-10-31")
    assert yields.loc["1997-02-28", 0.25] == pytest.approx(0.21175)
    assert yields.loc["2026-10-31", 20.0] == pytest.approx(0.0546)
    assert yields.loc["2015-12-31":].drop(columns=2.0).drop(columns=20.0).notna().all().all()


@pytest.mark.parametrize("years, expected", [(2.0, 0.03), (0.1, 0.01), (30.0, 0.06)])
def test_yield_is_interpolated_and_flat_beyond_the_ends(years, expected):
    values = curve(y0_25=0.01, y1=0.02, y2=float("nan"), y3=0.04, y10=0.06)
    assert government.yield_at(values, years) == pytest.approx(expected)


@pytest.mark.parametrize("maturity, factor", [("2022-01-01", 1.10 ** (731 / 365)), ("2020-07-02", 1 + 0.10 * 183 / 365)])
def test_value_at_maturity(maturity, factor):
    """Compound above one year, simple up to one year."""
    days = pd.DatetimeIndex(["2020-01-01", maturity])
    yields = pd.DataFrame({1.0: [0.10]}, index=pd.DatetimeIndex(["2019-12-31"]))
    value = government.held_to_maturity(pd.Series([100.0, 0.0], index=days), yields, days[-1])
    assert value.iloc[0] == pytest.approx(100)
    assert value.iloc[-1] == pytest.approx(100 * factor)


def test_purchase_uses_the_previous_month_end_curve():
    days = pd.DatetimeIndex(["2020-01-31", "2021-01-30"])
    yields = pd.DataFrame({1.0: [0.10, 0.50]}, index=pd.DatetimeIndex(["2019-12-31", "2020-01-31"]))
    value = government.held_to_maturity(pd.Series([100.0, 0.0], index=days), yields, days[-1])
    assert value.iloc[-1] == pytest.approx(110)
