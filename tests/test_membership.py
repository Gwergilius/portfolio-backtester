"""Tests for point-in-time S&P 500 membership."""
from datetime import date

import pandas as pd
import pytest

from backtester.data.membership import Membership

FRAME = pd.DataFrame({
    "date": ["2018-01-02", "2018-06-18"],
    "tickers": ["AAA,BRK.B,OLD-201806", "AAA,BRK.B,NEW"],
})


@pytest.mark.parametrize("as_of, expected", [
    (date(2018, 6, 17), ["AAA", "BRK.B", "OLD"]),
    (date(2018, 6, 18), ["AAA", "BRK.B", "NEW"]),
    (date(2030, 1, 1), ["AAA", "BRK.B", "NEW"]),
])
def test_members_as_of(as_of, expected):
    assert Membership.from_frame(FRAME).members(as_of) == expected


def test_members_before_history_raises():
    with pytest.raises(ValueError):
        Membership.from_frame(FRAME).members(date(2017, 12, 31))


def test_only_trailing_six_digit_suffix_is_stripped():
    frame = pd.DataFrame({"date": ["2018-01-02"], "tickers": ["BF.B,X-1234,Y-201806"]})
    assert Membership.from_frame(frame).members(date(2018, 1, 2)) == ["BF.B", "X-1234", "Y"]
