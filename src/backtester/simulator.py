"""Daily portfolio simulation with one cash sleeve per instrument."""

from dataclasses import dataclass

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


def simulate(bars: dict[str, pd.DataFrame], wanted: dict[str, pd.Series], deposits: pd.Series, costs: Costs) -> Result:
    """Run the rules over the deposit calendar.

    A position wanted after the close of day t-1 is filled at the open of day t.
    Deposits are split equally between the sleeves. ``bars`` holds Open, Close and
    Dividends per instrument; ``wanted`` may start earlier than ``deposits``.
    """
    days = deposits.index
    names = list(bars)
    fee_rate = costs.fx_fee + costs.commission
    value = pd.Series(0.0, index=days)
    invested = pd.Series(0.0, index=days)
    fees = tax = 0.0
    trades: list[dict] = []

    for name in names:
        frame = bars[name].reindex(days)
        if frame[["Open", "Close"]].isna().any().any():
            raise ValueError(f"missing prices for {name}")
        target = wanted[name].shift(1, fill_value=False).reindex(days, fill_value=False)
        sleeve = _Sleeve()

        for day, opening, close, dividend, hold, deposit in zip(
            days, frame["Open"], frame["Close"], frame["Dividends"].fillna(0.0), target, deposits
        ):
            if dividend and sleeve.shares:
                gross = sleeve.shares * dividend
                tax += gross * costs.dividend_tax
                received = gross * (1 - costs.dividend_tax) * (1 - costs.fx_fee)
                fees += gross * (1 - costs.dividend_tax) - received
                sleeve.cash += received
            sleeve.cash += deposit / len(names)

            if not hold and sleeve.shares:
                price = opening * (1 - costs.slippage)
                proceeds = sleeve.shares * price * (1 - fee_rate)
                fees += sleeve.shares * opening - proceeds
                trades.append(_trade(name, sleeve, day, proceeds, still_open=False))
                sleeve.cash += proceeds
                sleeve.shares, sleeve.cost, sleeve.entry = 0.0, 0.0, None
            elif hold and sleeve.cash > 0:
                bought = sleeve.cash / (opening * (1 + costs.slippage) * (1 + fee_rate))
                fees += sleeve.cash - bought * opening
                sleeve.shares += bought
                sleeve.cost += sleeve.cash
                sleeve.entry = sleeve.entry or day
                sleeve.cash = 0.0

            value[day] += sleeve.cash + sleeve.shares * close
            invested[day] += sleeve.shares * close

        if sleeve.shares:  # mark open positions to market for the trade statistics
            proceeds = sleeve.shares * frame["Close"].iloc[-1] * (1 - costs.slippage) * (1 - fee_rate)
            trades.append(_trade(name, sleeve, days[-1], proceeds, still_open=True))

    columns = ["ticker", "entry", "exit", "cost", "proceeds", "open"]
    return Result(value, deposits.copy(), invested, fees, tax, pd.DataFrame(trades, columns=columns))


def _trade(name: str, sleeve: _Sleeve, day: pd.Timestamp, proceeds: float, still_open: bool) -> dict:
    return {"ticker": name, "entry": sleeve.entry, "exit": day, "cost": sleeve.cost, "proceeds": proceeds, "open": still_open}
