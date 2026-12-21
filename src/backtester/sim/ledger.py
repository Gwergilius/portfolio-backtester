"""Multi-currency cash and positions with the IBKR TBSZ cost arithmetic."""
from __future__ import annotations

import math
from dataclasses import dataclass

from backtester.sim.config import CostModel


@dataclass(frozen=True)
class Fill:
    """One executed order, costs in USD."""

    ticker: str
    side: str
    shares: float
    price: float
    commission_usd: float
    fx_cost_usd: float
    slippage_usd: float


class Ledger:
    """Cash in HUF and USD plus fractional share positions; one instance per run.

    Balances never go negative: an operation that cannot be paid in full does less.
    """

    def __init__(self, costs: CostModel) -> None:
        """Create an empty ledger with the given cost model."""
        self.costs = costs
        self.cash: dict[str, float] = {"HUF": 0.0, "USD": 0.0}
        self.shares: dict[str, float] = {}
        self.fx_cost_usd = 0.0

    def deposit_huf(self, amount: float) -> None:
        """Add forint cash."""
        self.cash["HUF"] += amount

    def _commission(self, shares: float, lot: float = 1.0) -> float:
        """Commission of an order of ``shares`` adjusted shares; the per-share fee counts real shares (``shares / lot``)."""
        return max(self.costs.commission_min_usd, self.costs.commission_per_share * shares / lot)

    def buy(self, ticker: str, budget_usd: float, open_price: float, usdhuf: float,
            fractional: bool = True, lot: float = 1.0) -> Fill | None:
        """Spend at most ``budget_usd`` (USD-equivalent) on ``ticker`` at the open price plus slippage.

        USD cash is used first; the rest is converted from HUF with the conversion fee. Returns
        ``None`` when the budget does not cover the minimum commission plus a positive amount.
        """
        fee = self.costs.fx_fee
        budget = min(budget_usd, self.cash["USD"] + self.cash["HUF"] / usdhuf)
        if budget <= 0:
            return None
        from_usd = min(self.cash["USD"], budget)
        converted = budget - from_usd
        spend = from_usd + converted * (1 - fee)
        price = open_price * (1 + self.costs.slippage)
        shares = (spend - self.costs.commission_min_usd) / price
        per_share = self.costs.commission_per_share / lot  # per adjusted share
        if shares * per_share > self.costs.commission_min_usd:
            shares = spend / (price + per_share)
        if not fractional:  # whole shares: pay only for what is bought, the remainder stays cash
            shares = float(math.floor(shares / lot + 1e-9)) * lot  # whole real shares at the purchase date
            if shares <= 0:
                return None
            commission = self._commission(shares, lot)
            needed = shares * price + commission
            from_usd = min(self.cash["USD"], needed)
            converted = (needed - from_usd) / (1 - fee)
            self.cash["USD"] -= from_usd
            self.cash["HUF"] = max(0.0, self.cash["HUF"] - converted * usdhuf)
            self.fx_cost_usd += converted * fee
            self.shares[ticker] = self.shares.get(ticker, 0.0) + shares
            return Fill(ticker, "buy", shares, price, commission, converted * fee, shares * open_price * self.costs.slippage)
        if shares <= 0:
            return None
        commission = self._commission(shares, lot)
        self.cash["USD"] -= from_usd
        self.cash["HUF"] = max(0.0, self.cash["HUF"] - converted * usdhuf)
        self.fx_cost_usd += converted * fee
        self.shares[ticker] = self.shares.get(ticker, 0.0) + shares
        return Fill(ticker, "buy", shares, price, commission, converted * fee, shares * open_price * self.costs.slippage)

    def sell(self, ticker: str, shares: float, open_price: float, slippage: float | None = None,
             lot: float = 1.0) -> Fill:
        """Sell ``shares`` (at most the position) at the open price minus slippage; proceeds go to USD cash.

        ``slippage`` overrides the cost model's fraction, e.g. 0.0 for a delisting closed at its last close;
        ``lot`` is the adjusted shares per real share, for the per-share commission.
        """
        slip = self.costs.slippage if slippage is None else slippage
        shares = min(shares, self.shares.get(ticker, 0.0))
        price = open_price * (1 - slip)
        gross = shares * price
        commission = min(self._commission(shares, lot), gross)
        self.cash["USD"] += gross - commission
        remaining = self.shares.get(ticker, 0.0) - shares
        if remaining > 1e-12:
            self.shares[ticker] = remaining
        else:
            self.shares.pop(ticker, None)
        return Fill(ticker, "sell", shares, price, commission, 0.0, shares * open_price * slip)

    def dividend(self, ticker: str, per_share: float) -> float:
        """Credit the dividend net of withholding to USD cash; return the tax withheld in USD."""
        gross = self.shares.get(ticker, 0.0) * per_share
        tax = gross * self.costs.dividend_tax
        self.cash["USD"] += gross - tax
        return tax

    def pay_fee_huf(self, amount_huf: float, usdhuf: float) -> float:
        """Pay a forint fee from HUF cash, then from USD cash (with the conversion fee).

        Returns the HUF amount that could not be paid.
        """
        paid = min(self.cash["HUF"], amount_huf)
        self.cash["HUF"] -= paid
        remaining = amount_huf - paid
        if remaining > 0 and self.cash["USD"] > 0:
            per_usd = usdhuf * (1 - self.costs.fx_fee)
            used = min(self.cash["USD"], remaining / per_usd)
            self.cash["USD"] -= used
            self.fx_cost_usd += used * self.costs.fx_fee
            remaining -= used * per_usd
        return max(0.0, remaining)
