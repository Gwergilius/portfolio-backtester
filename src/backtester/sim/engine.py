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
    missing: dict[str, int] = field(default_factory=dict)  # consecutive days without a bar, per held ticker
    stop_proceeds: dict[str, float] = field(default_factory=dict)  # net USD of a stop sale, the cap of its rebuy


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
        self.lot = {t: (frame["lot"].ffill().fillna(1.0) if "lot" in frame else pd.Series(1.0, index=frame.index)).to_numpy(float)
                    for t, frame in self.bars.items()}
        self.last_close = {t: frame["close"].ffill().to_numpy(float) for t, frame in self.bars.items()}
        self.dividend = {t: frame["dividend"].fillna(0.0).to_numpy(float) for t, frame in self.bars.items()}
        self.eurusd = fx.eurusd.reindex(days, method="ffill").to_numpy(float)
        self.eurhuf = fx.eurhuf.reindex(days, method="ffill").to_numpy(float)
        for rates in (fx.eurusd, fx.eurhuf):  # forward-filling must never hide stale or missing rates
            if rates.index.min() > days[0] or rates.index.max() < days[-1] - pd.Timedelta(days=7):
                raise ValueError("exchange rates do not cover the whole run")
        self.usdhuf = self.eurhuf / self.eurusd
        self.ledger = Ledger(config.costs)
        self.state = _State()
        self.costs = _Costs()
        self.dividend_tax_eur = 0.0
        self.month_commission_huf = 0.0
        self.pending: set[str] = set()  # tickers with a sale queued at the current decision
        self.orders: list[dict] = []
        self.trades: list[dict] = []
        self.warnings: list[str] = []

    # ------------------------------------------------------------------ main loop
    def run(self) -> RunResult:
        count = len(self.days)
        value, flows, cash = np.zeros(count), np.zeros(count), np.zeros(count)
        for i in range(count):
            self._dividends(i)
            flows[i] = self._deposit(i)  # the day's deposit is cash before the fee falls due
            if self._is_month_start(i):
                commissions, self.month_commission_huf = self.month_commission_huf, 0.0
                self._pay_month_fee(i, commissions)  # sale commissions of the fee itself count to the new month
            self._fill(i)
            if i == count - 1:
                self._pay_month_fee(i, self.month_commission_huf)  # the last month's fee, charged on the final day
            self._delistings(i)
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

    def _is_month_start(self, i: int) -> bool:
        return i > 0 and self.months[i] != self.months[i - 1]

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
        ticker, opening = order.ticker, self.open[order.ticker][i]
        if np.isnan(opening):
            self.warnings.append(f"{self.days[i].date()}: {ticker} has no price, {order.reason} order skipped")
            if order.side == "sell":
                self.state.queue.append(order)  # a sale is retried on the next day with a bar
            return
        if order.side == "sell":
            held = self.ledger.shares.get(ticker, 0.0)
            if held <= 0:
                return  # already closed, e.g. a dropped stock that was also stopped
            shares = held if order.shares is None else min(order.shares, held)
            if not self.config.fractional and order.shares is not None:  # a part of a position: whole real shares
                lot = self.lot[ticker][i]
                shares = float(np.floor(shares / lot + 1e-9)) * lot
                if shares <= 0:
                    return
            fill = self.ledger.sell(ticker, shares, opening, lot=self.lot[ticker][i])
        else:
            fill = self.ledger.buy(ticker, order.budget_usd, opening, self.usdhuf[i], self.config.fractional,
                                    self.lot[ticker][i])
            if fill is None:
                return
        self._book(fill, order, i)

    def _book(self, fill: Fill, order: _Order, i: int) -> None:
        day, ticker = self.days[i], fill.ticker
        self.costs.commission += fill.commission_usd / self.eurusd[i]
        self.costs.fx += fill.fx_cost_usd / self.eurusd[i]
        self.costs.slippage += fill.slippage_usd / self.eurusd[i]
        self.month_commission_huf += fill.commission_usd * self.usdhuf[i]
        self.orders.append({"date": day, "ticker": ticker, "side": fill.side, "reason": order.reason,
                            "shares": fill.shares, "price": fill.price})
        if fill.side == "buy":
            position = self.state.positions.setdefault(ticker, _Position(entry=day))
            self.state.stopped.discard(ticker)
            self.state.stop_proceeds.pop(ticker, None)
            position.cost += fill.shares * fill.price + fill.commission_usd + fill.fx_cost_usd
            return
        position = self.state.positions[ticker]
        position.proceeds += fill.shares * fill.price - fill.commission_usd
        if order.reason == "stop":
            self.state.stop_proceeds[ticker] = fill.shares * fill.price - fill.commission_usd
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

    def _pay_month_fee(self, i: int, commissions_huf: float) -> None:
        """Charge the TBSZ fee topped up by the month's commissions; raise cash by selling if none is left."""
        due = max(0.0, self.config.costs.tbsz_monthly_fee_huf - commissions_huf)
        if due <= 0:
            return
        unpaid = self._pay_huf(due, i)
        if unpaid > 1e-9:
            self._raise_cash(unpaid / (self.usdhuf[i] * (1 - self.config.costs.fx_fee)), i)
            unpaid = self._pay_huf(unpaid, i)
        if unpaid > 1e-6:
            self.warnings.append(f"{self.days[i].date()}: TBSZ fee short by HUF {unpaid:.2f}, nothing left to sell")
        self.costs.tbsz_fee += (due - unpaid) / self.eurhuf[i]

    def _pay_huf(self, amount: float, i: int) -> float:
        before = self.ledger.fx_cost_usd
        unpaid = self.ledger.pay_fee_huf(amount, self.usdhuf[i])
        self.costs.fx += (self.ledger.fx_cost_usd - before) / self.eurusd[i]
        return unpaid

    def _raise_cash(self, need_usd: float, i: int) -> None:
        """Sell from the largest positions (fewest orders, so the fewest minimum commissions) to raise ``need_usd``."""
        costs = self.config.costs
        held = [t for t in self.ledger.shares if not np.isnan(self.open[t][i])]
        for ticker in sorted(held, key=lambda t: (-self.ledger.shares[t] * self.open[t][i], t)):
            if need_usd <= 1e-9:
                return
            price = self.open[ticker][i] * (1 - costs.slippage)
            per_share = costs.commission_per_share / self.lot[ticker][i]  # per adjusted share
            wanted = max((need_usd + costs.commission_min_usd) / price,
                         need_usd / max(price - per_share, 1e-12))
            if not self.config.fractional:  # whole real shares, rounded up so that the fee is covered
                lot = self.lot[ticker][i]
                wanted = float(np.ceil(wanted / lot - 1e-9)) * lot
            fill = self.ledger.sell(ticker, min(wanted, self.ledger.shares[ticker]), self.open[ticker][i],
                                    lot=self.lot[ticker][i])
            self._book(fill, _Order(ticker, "sell", "fee"), i)
            need_usd -= fill.shares * fill.price - fill.commission_usd

    def _delistings(self, i: int) -> None:
        """Close a holding with no bar for five consecutive days at its last known close."""
        for ticker in list(self.ledger.shares):
            missing = self.state.missing.get(ticker, 0) + 1 if np.isnan(self.close[ticker][i]) else 0
            self.state.missing[ticker] = missing
            if missing >= 5:
                last = self.last_close[ticker][i]
                fill = self.ledger.sell(ticker, self.ledger.shares[ticker], last, slippage=0.0, lot=self.lot[ticker][i])
                self._book(fill, _Order(ticker, "sell", "delisted"), i)
                self.warnings.append(f"{self.days[i].date()}: {ticker} delisted, closed at its last close {last}")

    # ------------------------------------------------------------------ decisions
    def _decide(self, i: int) -> None:
        month = self.months[i]
        recalibrate = i == 0 or (month.year * 12 + month.month - 1) % self.config.recalibration_months == 0
        if recalibrate:
            self._set_targets(i)
        total, values = self._valuation(i)
        pending = {o.ticker for o in self.state.queue if o.side == "sell"}  # sold tomorrow: not planned today
        values = {t: v for t, v in values.items() if t not in pending}
        self.pending = pending
        if i == 0:
            self.state.queue += self._buy_to_targets(i, total, values, "initial")
        elif recalibrate:
            self.state.queue += self._recalibrate(i, total, values)
        else:
            self.state.queue += self._rebalance_sells(i, total, values)
            self.state.queue += self._monthly_buys(i, total, values)

    def _set_targets(self, i: int) -> None:
        day = self.days[i]
        period = pd.Period(day, freq="M")
        known = [p for p in self.universe if p <= period]
        if not known:
            raise ValueError(f"no universe list on or before {period}")
        chosen = self.universe[max(known)]
        self.state.sector_of.update(chosen.to_dict())
        weights = self.weights(day.date(), list(chosen.index), self.config.max_weight)
        absent = [t for t in chosen.index if t not in self.bars]
        if absent:
            self.warnings.append(f"{day.date()}: no price data for {', '.join(absent)}; their weight stays cash")
        self.state.targets = {t: w for t, w in weights.items() if t in self.bars}
        self.state.stopped &= set(self.state.targets)

    def _recalibrate(self, i: int, total: float, values: dict[str, float]) -> list[_Order]:
        """Align the portfolio to the new targets: sell dropouts and excess first, then buy the shortfalls."""
        orders, after = [], dict(values)
        for ticker in sorted(values):
            if ticker not in self.state.targets:
                orders.append(_Order(ticker, "sell", "drop"))
                del after[ticker]
                continue
            excess = values[ticker] - self.state.targets[ticker] * total
            if excess > 1e-9 * total:
                shares = excess / self.last_close[ticker][i]
                if not self.config.fractional:  # plan the sale the way it will execute: whole real shares
                    lot = self.lot[ticker][i]
                    shares = float(np.floor(shares / lot + 1e-9)) * lot
                if shares > 0:
                    orders.append(_Order(ticker, "sell", "recalibration", shares=shares))
                    after[ticker] = values[ticker] - shares * self.last_close[ticker][i]
        sectors = self._sector_values(after)
        for ticker in sorted(set(self.state.targets) - self.pending):
            wanted = self.state.targets[ticker] * total - after.get(ticker, 0.0)
            amount = self._limit(ticker, wanted, total, after, sectors)
            if amount > 0:
                orders.append(_Order(ticker, "buy", "recalibration", budget_usd=amount))
        return orders

    def _rebalance_sells(self, i: int, total: float, values: dict[str, float]) -> list[_Order]:
        """Sell down to target a stock that exceeds it by more than the band (relative to the target)."""
        band = self.config.band
        if band is None:
            return []
        orders = []
        for ticker in sorted(values):
            target = self.state.targets.get(ticker, 0.0) * total
            if ticker in self.state.targets and values[ticker] > target * (1 + band):
                orders.append(_Order(ticker, "sell", "rebalance", shares=(values[ticker] - target) / self.last_close[ticker][i]))
        return orders

    def _valuation(self, i: int) -> tuple[float, dict[str, float]]:
        """Total value in USD and the USD value of each position at the close of day ``i``."""
        values = {t: s * self.last_close[t][i] for t, s in self.ledger.shares.items()}
        cash = self.ledger.cash["USD"] + self.ledger.cash["HUF"] / self.usdhuf[i]
        return cash + sum(values.values()), values

    def _buy_to_targets(self, i: int, total: float, values: dict[str, float], reason: str) -> list[_Order]:
        sectors = self._sector_values(values)
        orders = []
        for ticker in sorted(set(self.state.targets) - self.pending):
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
            if not np.isnan(self.close[t][i]) and t not in self.pending
        }
        ranked = sorted((t for t, s in shortfalls.items() if s > 0), key=lambda t: (-shortfalls[t], t))
        # A stopped stock is bought back from its own sale proceeds: no limit on the count. Only the buys
        # from the monthly cash are limited to ``max_buys``.
        rebuys = [t for t in ranked if t in self.state.stopped]
        chosen = rebuys + [t for t in ranked if t not in self.state.stopped][: self.config.max_buys]
        sectors = self._sector_values(values)
        orders = []
        for ticker in chosen:
            wanted = min(shortfalls[ticker], cash)
            if ticker in self.state.stopped:
                wanted = min(wanted, self.state.stop_proceeds.get(ticker, wanted))  # a rebuy spends its own proceeds
            amount = self._limit(ticker, wanted, total, values, sectors)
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
