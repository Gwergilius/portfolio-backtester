"""Daily portfolio simulation with one cash sleeve per instrument."""

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class Costs:
    """Trading costs and dividend withholding, all as fractions."""

    fx_fee: float
    commission: float
    slippage: float
    dividend_tax: float


@dataclass(frozen=True)
class Result:
    """Outcome of a simulation, in the currency of the prices."""

    value: pd.Series
    deposit: pd.Series
    invested: pd.Series
    fees: float
    dividend_tax: float
    trades: pd.DataFrame


@dataclass
class _Sleeve:
    cash: float = 0.0
    shares: float = 0.0
    cost: float = 0.0
    entry: pd.Timestamp | None = None


def simulate(
    bars: dict[str, pd.DataFrame],
    wanted: dict[str, pd.Series],
    deposits: pd.Series,
    costs: Costs,
    order_fee: pd.Series | None = None,
    monthly_fee: pd.Series | None = None,
) -> Result:
    """Run the rules over the deposit calendar.

    A position wanted after the close of day t-1 is filled at the open of day t.
    Deposits are split equally between the sleeves. ``bars`` holds Open, Close and
    Dividends per instrument; ``wanted`` may start earlier than ``deposits``.

    ``order_fee`` is a fixed amount per order and ``monthly_fee`` a monthly account
    fee, both daily series in the currency of the prices. The month's order fees count
    toward the monthly fee; the shortfall is taken equally from the sleeves on the
    first day of the next month, and on the last day for the last month.
    """
    days = deposits.index
    names = list(bars)
    fee_rate = costs.fx_fee + costs.commission
    order_fees = _daily(order_fee, days)
    monthly_fees = _daily(monthly_fee, days)
    value = np.zeros(len(days))
    invested = np.zeros(len(days))
    paid = deposits.to_numpy(dtype=float)
    fees = tax = month_orders = 0.0
    trades: list[dict] = []

    frames, targets = {}, {}
    for name in names:
        frame = bars[name].reindex(days)
        if frame[["Open", "Close"]].isna().any().any():
            raise ValueError(f"missing prices for {name}")
        frames[name] = (frame["Open"].to_numpy(), frame["Close"].to_numpy(), frame["Dividends"].fillna(0.0).to_numpy())
        targets[name] = wanted[name].shift(1, fill_value=False).reindex(days, fill_value=False).to_numpy()
    sleeves = {name: _Sleeve() for name in names}
    months = days.to_period("M")

    for i, day in enumerate(days):
        shortfall = 0.0
        if i and months[i] != months[i - 1]:
            shortfall = max(0.0, monthly_fees[i - 1] - month_orders)
            fees += shortfall
            month_orders = 0.0

        for name in names:
            opening, close, dividend = (column[i] for column in frames[name])
            hold, sleeve = targets[name][i], sleeves[name]
            if dividend and sleeve.shares:
                gross = sleeve.shares * dividend
                tax += gross * costs.dividend_tax
                received = gross * (1 - costs.dividend_tax) * (1 - costs.fx_fee)
                fees += gross * (1 - costs.dividend_tax) - received
                sleeve.cash += received
            sleeve.cash += paid[i] / len(names) - shortfall / len(names)

            if not hold and sleeve.shares:
                price = opening * (1 - costs.slippage)
                proceeds = sleeve.shares * price * (1 - fee_rate) - order_fees[i]
                fees += sleeve.shares * opening - proceeds
                month_orders += order_fees[i]
                trades.append(_trade(name, sleeve, day, proceeds, still_open=False))
                sleeve.cash += proceeds
                sleeve.shares, sleeve.cost, sleeve.entry = 0.0, 0.0, None
            elif hold and sleeve.cash > order_fees[i]:
                bought = (sleeve.cash - order_fees[i]) / (opening * (1 + costs.slippage) * (1 + fee_rate))
                fees += sleeve.cash - bought * opening
                month_orders += order_fees[i]
                sleeve.shares += bought
                sleeve.cost += sleeve.cash
                sleeve.entry = sleeve.entry or day
                sleeve.cash = 0.0

            value[i] += sleeve.cash + sleeve.shares * close
            invested[i] += sleeve.shares * close

    shortfall = max(0.0, monthly_fees[-1] - month_orders)
    fees += shortfall
    value[-1] -= shortfall

    for name in names:
        sleeve = sleeves[name]
        if sleeve.shares:  # mark open positions to market for the trade statistics
            proceeds = sleeve.shares * frames[name][1][-1] * (1 - costs.slippage) * (1 - fee_rate) - order_fees[-1]
            trades.append(_trade(name, sleeve, days[-1], proceeds, still_open=True))

    columns = ["ticker", "entry", "exit", "cost", "proceeds", "open"]
    return Result(pd.Series(value, index=days), deposits.copy(), pd.Series(invested, index=days), fees, tax, pd.DataFrame(trades, columns=columns))


def _daily(series: pd.Series | None, days: pd.DatetimeIndex):
    return (pd.Series(0.0, index=days) if series is None else series.reindex(days)).to_numpy(dtype=float)


def _trade(name: str, sleeve: _Sleeve, day: pd.Timestamp, proceeds: float, still_open: bool) -> dict:
    return {"ticker": name, "entry": sleeve.entry, "exit": day, "cost": sleeve.cost, "proceeds": proceeds, "open": still_open}
