"""Hungarian government paper bought monthly and held to one common maturity."""

from pathlib import Path

import numpy as np
import pandas as pd

MONTHS = ["január", "február", "március", "április", "május", "június", "július", "augusztus",
          "szeptember", "október", "november", "december"]
TENORS = {"3 hónap": 0.25, "6 hónap": 0.5, "1 év": 1.0, "2 év": 2.0, "3 év": 3.0, "5 év": 5.0,
          "10 év": 10.0, "15 év": 15.0, "20 év": 20.0}


def load_yields(path: Path) -> pd.DataFrame:
    """MNB month-end reference yields as fractions: index month end, columns tenor in years."""
    sheet = pd.read_excel(path, header=None, engine="xlrd")
    header = next(i for i, row in sheet.iterrows() if "3 hónap" in row.values)
    columns = {position: TENORS[label] for position, label in sheet.loc[header].items() if label in TENORS}
    body = sheet.loc[header + 1 :]
    body = body.assign(year=body[0].where(pd.to_numeric(body[0], errors="coerce").notna()).ffill())
    body = body[body[1].isin(MONTHS)]
    dates = [pd.Timestamp(int(y), MONTHS.index(m) + 1, 1) + pd.offsets.MonthEnd(0) for y, m in zip(body["year"], body[1])]
    yields = body[list(columns)].apply(pd.to_numeric, errors="coerce") / 100
    yields.columns = list(columns.values())
    yields.index = pd.DatetimeIndex(dates)
    return yields


def yield_at(curve: pd.Series, years: float) -> float:
    """Linear interpolation over the quoted tenors; flat beyond the shortest and longest."""
    known = curve.dropna()
    return float(np.interp(years, known.index.to_numpy(dtype=float), known.to_numpy(dtype=float)))


def held_to_maturity(deposits: pd.Series, yields: pd.DataFrame, maturity: pd.Timestamp) -> pd.Series:
    """Value of the purchases on each day of ``deposits``.

    Each deposit locks the yield of its remaining term, taken from the last curve published
    before the purchase day. Up to one year the yield is simple (treasury bill), above it
    annually compounded. The gain accrues evenly towards maturity; paper is not repriced.
    """
    days = deposits.index
    value = np.zeros(len(days))
    for day, amount in deposits[deposits > 0].items():
        term = (maturity - day).days
        held = days >= day
        if term <= 0:
            value[held] += amount
            continue
        years = term / 365
        rate = yield_at(yields[yields.index < day].iloc[-1], years)
        factor = 1 + rate * years if years <= 1 else (1 + rate) ** years
        value[held] += amount * factor ** ((days[held] - day).days.to_numpy() / term)
    return pd.Series(value, index=days)
