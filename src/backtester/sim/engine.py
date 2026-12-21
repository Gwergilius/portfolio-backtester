"""Daily portfolio simulation on a multi-currency ledger (spec chapter 3)."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from backtester.sim.config import RunConfig
from backtester.sim.data import FxRates
from backtester.sim.ledger import Fill, Ledger
from backtester.sim.targets import WeightFn, equal_weights

ORDER_COLUMNS = ["date", "ticker", "side", "reason", "shares", "price"]
TRADE_COLUMNS = ["ticker", "entry", "exit", "cost", "proceeds", "open"]


@dataclass(frozen=True)
class RunResult:
    """Outcome of one run. Values are in EUR at the day's ECB rates; trades are in USD."""

    value_eur: pd.Series
    flows_eur: pd.Series
    cash_eur: pd.Series
    costs_eur: dict[str, float]
    dividend_tax_eur: float
    trades: pd.DataFrame
    orders: pd.DataFrame
    warnings: list[str]


@dataclass
class _Position:
    entry: pd.Timestamp
    cost: float = 0.0
    proceeds: float = 0.0
    peak: float = 0.0  # highest close since purchase


@dataclass(frozen=True)
class _Order:
    """An order decided on a day's close and filled at the next day's open."""

    ticker: str
    side: str
    reason: str
    budget_usd: float = 0.0
    shares: float | None = None  # sells only; None sells the whole position


@dataclass
class _Costs:
    commission: float = 0.0
    fx: float = 0.0
    tbsz_fee: float = 0.0
    slippage: float = 0.0


@dataclass
class _State:
    queue: list[_Order] = field(default_factory=list)
    positions: dict[str, _Position] = field(default_factory=dict)
    targets: dict[str, float] = field(default_factory=dict)
    sector_of: dict[str, str] = field(default_factory=dict)
    stopped: set[str] = field(default_factory=set)  # sold by the stop, to be bought back on a decision day


def run_backtest(
    bars: dict[str, pd.DataFrame],
    fx: FxRates,
    universe: dict[pd.Period, pd.Series],
    config: RunConfig,
    weights: WeightFn = equal_weights,
) -> RunResult:
    """Simulate the strategy over ``config.start``..``config.end``.

    ``bars`` holds split-adjusted ``open``, ``close`` and ``dividend`` per ticker; ``universe`` the sector of
    each selected ticker per month. A signal on a day's close is filled at the next trading day's open.
    """
    return _Engine(bars, fx, universe, config, weights).run()


class _Engine:
    def __init__(self, bars, fx, universe, config, weights) -> None:
        self.config, self.universe, self.weights = config, universe, weights
        index = pd.DatetimeIndex(sorted(set().union(*(frame.index for frame in bars.values()))))
        days = index[(index >= pd.Timestamp(config.start)) & (index <= pd.Timestamp(config.end))]
        if days.empty:
            raise ValueError("no trading days between start and end")
        self.days, self.months = days, days.to_period("M")
        self.bars = {t: frame.reindex(days) for t, frame in bars.items()}
        self.open = {t: frame["open"].to_numpy(float) for t, frame in self.bars.items()}
        self.close = {t: frame["close"].to_numpy(float) for t, frame in self.bars.items()}
        self.last_close = {t: frame["close"].ffill().to_numpy(float) for t, frame in self.bars.items()}
        self.dividend = {t: frame["dividend"].fillna(0.0).to_numpy(float) for t, frame in self.bars.items()}
        self.eurusd = fx.eurusd.reindex(days, method="ffill").to_numpy(float)
        self.eurhuf = fx.eurhuf.reindex(days, method="ffill").to_numpy(float)
        if np.isnan(self.eurusd).any() or np.isnan(self.eurhuf).any():
            raise ValueError("exchange rates do not cover the whole run")
        self.usdhuf = self.eurhuf / self.eurusd
        self.ledger = Ledger(config.costs)
        self.state = _State()
        self.costs = _Costs()
        self.dividend_tax_eur = 0.0
        self.orders: list[dict] = []
        self.trades: list[dict] = []
        self.warnings: list[str] = []

    # ------------------------------------------------------------------ main loop
    def run(self) -> RunResult:
        count = len(self.days)
        value, flows, cash = np.zeros(count), np.zeros(count), np.zeros(count)
        for i in range(count):
            self._dividends(i)
            self._fill(i)
            flows[i] = self._deposit(i)
            value[i], cash[i] = self._mark(i)
            self._stops(i)
            if self._is_decision_day(i):
                self._decide(i)
        self._close_books(count - 1)
        index = self.days
        return RunResult(
            value_eur=pd.Series(value, index=index),
            flows_eur=pd.Series(flows, index=index),
            cash_eur=pd.Series(cash, index=index),
            costs_eur={"commission": self.costs.commission, "fx": self.costs.fx,
                       "tbsz_fee": self.costs.tbsz_fee, "slippage": self.costs.slippage},
            dividend_tax_eur=self.dividend_tax_eur,
            trades=pd.DataFrame(self.trades, columns=TRADE_COLUMNS),
            orders=pd.DataFrame(self.orders, columns=ORDER_COLUMNS),
            warnings=self.warnings,
        )

    def _is_decision_day(self, i: int) -> bool:
        return i == 0 or self.months[i] != self.months[i - 1]

    # ------------------------------------------------------------------ daily steps
    def _dividends(self, i: int) -> None:
        for ticker in list(self.ledger.shares):
            per_share = self.dividend[ticker][i]
            if per_share:
                self.dividend_tax_eur += self.ledger.dividend(ticker, per_share) / self.eurusd[i]

    def _deposit(self, i: int) -> float:
        huf = self.config.initial_huf if i == 0 else (self.config.monthly_huf if self._is_decision_day(i) else 0.0)
        self.ledger.deposit_huf(huf)
        return huf / self.eurhuf[i]

    def _mark(self, i: int) -> tuple[float, float]:
        """Total value and cash in EUR at the close of day ``i``."""
        cash = self.ledger.cash["HUF"] / self.eurhuf[i] + self.ledger.cash["USD"] / self.eurusd[i]
        held = sum(shares * self.last_close[t][i] for t, shares in self.ledger.shares.items())
        return cash + held / self.eurusd[i], cash

    def _stops(self, i: int) -> None:
        """Track each position's peak close and queue the sale of one that fell by the stop fraction."""
        stop = self.config.stop
        queued = {o.ticker for o in self.state.queue if o.side == "sell"}
        for ticker, position in self.state.positions.items():
            close = self.close[ticker][i]
            if np.isnan(close):
                continue
            position.peak = max(position.peak, close)
            if stop is not None and ticker not in queued and close <= position.peak * (1 - stop) + 1e-12:
                self.state.queue.append(_Order(ticker, "sell", "stop"))
                self.state.stopped.add(ticker)

    def _fill(self, i: int) -> None:
        queue, self.state.queue = self.state.queue, []
        for order in sorted(queue, key=lambda o: o.side != "sell"):  # sales first, stable otherwise
            self._execute(order, i)

    def _execute(self, order: _Order, i: int) -> None:
        ticker, day, opening = order.ticker, self.days[i], self.open[order.ticker][i]
        if order.side == "sell":
            shares = self.ledger.shares.get(ticker, 0.0) if order.shares is None else order.shares
            fill = self.ledger.sell(ticker, shares, opening)
        else:
            fill = self.ledger.buy(ticker, order.budget_usd, opening, self.usdhuf[i])
            if fill is None:
                return
        self._book(fill, order, i)

    def _book(self, fill: Fill, order: _Order, i: int) -> None:
        day, ticker = self.days[i], fill.ticker
        self.costs.commission += fill.commission_usd / self.eurusd[i]
        self.costs.fx += fill.fx_cost_usd / self.eurusd[i]
        self.costs.slippage += fill.slippage_usd / self.eurusd[i]
        self.orders.append({"date": day, "ticker": ticker, "side": fill.side, "reason": order.reason,
                            "shares": fill.shares, "price": fill.price})
        position = self.state.positions.setdefault(ticker, _Position(entry=day))
        if fill.side == "buy":
            self.state.stopped.discard(ticker)
            position.cost += fill.shares * fill.price + fill.commission_usd + fill.fx_cost_usd
            return
        position.proceeds += fill.shares * fill.price - fill.commission_usd
        if ticker not in self.ledger.shares:
            self.trades.append({"ticker": ticker, "entry": position.entry, "exit": day, "cost": position.cost,
                                "proceeds": position.proceeds, "open": False})
            del self.state.positions[ticker]

    def _close_books(self, last: int) -> None:
        """Mark the positions still open to the last close for the trade statistics."""
        for ticker, position in self.state.positions.items():
            mark = self.ledger.shares[ticker] * self.last_close[ticker][last]
            self.trades.append({"ticker": ticker, "entry": position.entry, "exit": self.days[last],
                                "cost": position.cost, "proceeds": position.proceeds + mark, "open": True})

    # ------------------------------------------------------------------ decisions
    def _decide(self, i: int) -> None:
        if i == 0:
            self._set_targets(i)
        total, values = self._valuation(i)
        if i == 0:
            self.state.queue += self._buy_to_targets(i, total, values, "initial")
        else:
            self.state.queue += self._monthly_buys(i, total, values)

    def _set_targets(self, i: int) -> None:
        day = self.days[i]
        period = pd.Period(day, freq="M")
        known = [p for p in self.universe if p <= period]
        if not known:
            raise ValueError(f"no universe list on or before {period}")
        chosen = self.universe[max(known)]
        self.state.sector_of.update(chosen.to_dict())
        tickers = [t for t in chosen.index if t in self.bars]
        self.state.targets = self.weights(day.date(), tickers, self.config.max_weight)

    def _valuation(self, i: int) -> tuple[float, dict[str, float]]:
        """Total value in USD and the USD value of each position at the close of day ``i``."""
        values = {t: s * self.last_close[t][i] for t, s in self.ledger.shares.items()}
        cash = self.ledger.cash["USD"] + self.ledger.cash["HUF"] / self.usdhuf[i]
        return cash + sum(values.values()), values

    def _buy_to_targets(self, i: int, total: float, values: dict[str, float], reason: str) -> list[_Order]:
        sectors = self._sector_values(values)
        orders = []
        for ticker in sorted(self.state.targets):
            wanted = self.state.targets[ticker] * total - values.get(ticker, 0.0)
            amount = self._limit(ticker, wanted, total, values, sectors)
            if amount > 0:
                orders.append(_Order(ticker, "buy", reason, budget_usd=amount))
        return orders

    def _monthly_buys(self, i: int, total: float, values: dict[str, float]) -> list[_Order]:
        cash = self.ledger.cash["USD"] + self.ledger.cash["HUF"] / self.usdhuf[i]
        shortfalls = {
            t: w * total - values.get(t, 0.0)
            for t, w in self.state.targets.items()
            if not np.isnan(self.last_close[t][i])
        }
        ranked = sorted((t for t, s in shortfalls.items() if s > 0), key=lambda t: (-shortfalls[t], t))
        sectors = self._sector_values(values)
        orders = []
        for ticker in ranked[: self.config.max_buys]:
            amount = self._limit(ticker, min(shortfalls[ticker], cash), total, values, sectors)
            if amount > 0:
                reason = "rebuy" if ticker in self.state.stopped else "deposit"
                orders.append(_Order(ticker, "buy", reason, budget_usd=amount))
                cash -= amount
        return orders

    def _sector_values(self, values: dict[str, float]) -> dict[str, float]:
        sectors: dict[str, float] = {}
        for ticker, value in values.items():
            key = self.state.sector_of.get(ticker, ticker)
            sectors[key] = sectors.get(key, 0.0) + value
        return sectors

    def _limit(self, ticker: str, wanted: float, total: float, values: dict[str, float],
               sectors: dict[str, float]) -> float:
        """Reduce a buy so that neither the stock nor its sector exceeds its weight limit."""
        key = self.state.sector_of.get(ticker, ticker)
        room_stock = self.config.max_weight * total - values.get(ticker, 0.0)
        room_sector = self.config.max_sector_weight * total - sectors.get(key, 0.0)
        amount = max(0.0, min(wanted, room_stock, room_sector))
        values[ticker] = values.get(ticker, 0.0) + amount
        sectors[key] = sectors.get(key, 0.0) + amount
        return amount
