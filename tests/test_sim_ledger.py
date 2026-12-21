"""Tests for the multi-currency ledger and its cost arithmetic."""
import pytest

from backtester.sim.config import CostModel
from backtester.sim.ledger import Ledger

COSTS = CostModel(
    commission_per_share=0.0035, commission_min_usd=0.35, fx_fee=0.0003,
    slippage=0.0005, dividend_tax=0.30, tbsz_monthly_fee_huf=2000,
)


def ledger_holding(ticker, shares, usd):
    led = Ledger(COSTS)
    led.shares[ticker] = shares
    led.cash["USD"] = usd
    return led


def test_buy_converts_forint_and_charges_costs():
    led = Ledger(COSTS)
    led.deposit_huf(500_000)
    fill = led.buy("A", budget_usd=1250.0, open_price=100.0, usdhuf=400.0)
    usd = 1250.0 * (1 - 0.0003)  # forint converted to a USD 1250 budget, 0.03% fee
    assert fill.commission_usd == 0.35  # 12.48 shares * 0.0035 = 0.044 < minimum
    assert fill.shares == pytest.approx((usd - 0.35) / 100.05)
    assert fill.fx_cost_usd == pytest.approx(1250.0 * 0.0003)
    assert led.cash["USD"] == pytest.approx(0.0, abs=1e-9)
    assert led.cash["HUF"] == pytest.approx(500_000 - 1250.0 * 400.0)
    assert led.shares["A"] == fill.shares


def test_buy_uses_dollars_before_forint():
    led = Ledger(COSTS)
    led.deposit_huf(500_000)
    led.cash["USD"] = 1000.0
    fill = led.buy("A", budget_usd=1000.0, open_price=100.0, usdhuf=400.0)
    assert fill.fx_cost_usd == 0.0 and led.cash["HUF"] == 500_000 and led.cash["USD"] == 0.0


def test_buy_is_limited_to_the_cash_on_hand():
    led = Ledger(COSTS)
    led.deposit_huf(40_000)  # USD 100 at 400
    fill = led.buy("A", budget_usd=1000.0, open_price=10.0, usdhuf=400.0)
    assert led.cash["HUF"] == pytest.approx(0.0, abs=1e-9) and led.cash["USD"] >= 0.0
    assert fill.shares * 10.005 + fill.commission_usd == pytest.approx(100 * (1 - 0.0003))


def test_buy_below_the_minimum_commission_is_refused():
    led = Ledger(COSTS)
    led.cash["USD"] = 0.30
    assert led.buy("A", budget_usd=0.30, open_price=10.0, usdhuf=400.0) is None
    assert led.cash["USD"] == 0.30 and "A" not in led.shares


def test_buy_commission_per_share_above_the_minimum():
    led = Ledger(COSTS)
    led.cash["USD"] = 1_000_000.0
    fill = led.buy("A", budget_usd=1_000_000.0, open_price=10.0, usdhuf=400.0)
    assert fill.commission_usd == pytest.approx(0.0035 * fill.shares)
    assert led.cash["USD"] == pytest.approx(0.0, abs=1e-6)


def test_sell_applies_slippage_and_commission():
    led = ledger_holding("A", shares=10, usd=0)
    fill = led.sell("A", 10, open_price=100.0)
    assert fill.price == pytest.approx(99.95) and led.cash["USD"] == pytest.approx(10 * 99.95 - 0.35)
    assert fill.slippage_usd == pytest.approx(10 * 100 * 0.0005) and "A" not in led.shares


def test_partial_sell_keeps_the_rest():
    led = ledger_holding("A", shares=10, usd=0)
    led.sell("A", 4, open_price=100.0)
    assert led.shares["A"] == pytest.approx(6)


def test_dividend_withholding():
    led = ledger_holding("A", shares=10, usd=0)
    assert led.dividend("A", 1.0) == pytest.approx(3.0) and led.cash["USD"] == pytest.approx(7.0)


def test_dividend_without_shares_is_nothing():
    led = Ledger(COSTS)
    assert led.dividend("A", 1.0) == 0.0 and led.cash["USD"] == 0.0


def test_fee_uses_forint_then_dollars_and_reports_shortfall():
    led = Ledger(COSTS)
    led.deposit_huf(1000)
    led.cash["USD"] = 1.0
    # 1,000 HUF cash + USD 1.00 (= 400 * (1 - 0.0003) = 399.88 HUF) pays 1,399.88 of 2,000
    assert led.pay_fee_huf(2000, usdhuf=400.0) == pytest.approx(600.12)
    assert led.cash == {"HUF": 0.0, "USD": 0.0}


def test_fee_fully_paid_from_forint_leaves_dollars():
    led = Ledger(COSTS)
    led.deposit_huf(5000)
    led.cash["USD"] = 3.0
    assert led.pay_fee_huf(2000, usdhuf=400.0) == 0.0
    assert led.cash == {"HUF": 3000.0, "USD": 3.0}


def test_sell_without_slippage_fills_at_the_given_price():
    led = ledger_holding("A", shares=10, usd=0)
    fill = led.sell("A", 10, open_price=100.0, slippage=0.0)
    assert fill.price == 100.0 and fill.slippage_usd == 0.0


def test_a_whole_share_buy_rounds_down_and_returns_none_below_one_share():
    led = Ledger(COSTS)
    led.cash["USD"] = 1050.0
    fill = led.buy("A", 1050.0, 100.0, 400.0, fractional=False)
    assert fill.shares == 10.0 and led.cash["USD"] > 0
    assert Ledger(COSTS).buy("A", 50.0, 100.0, 400.0, fractional=False) is None


def test_a_whole_share_buy_counts_real_shares_by_the_lot():
    led = Ledger(COSTS)
    led.cash["USD"] = 60.0
    assert led.buy("A", 60.0, 25.0, 400.0, fractional=False, lot=4.0) is None  # a real share costs 100
    led.cash["USD"] = 260.0
    fill = led.buy("A", 260.0, 25.0, 400.0, fractional=False, lot=4.0)
    assert fill.shares == 8.0


def test_commission_is_charged_per_real_share_across_a_split():
    led = ledger_holding("A", shares=4000.0, usd=0.0)  # 1000 real shares at a lot of 4
    fill = led.sell("A", 4000.0, open_price=25.0, slippage=0.0, lot=4.0)
    assert fill.commission_usd == pytest.approx(3.5)  # 1000 real shares * 0.0035, not 4000 * 0.0035
    led = Ledger(COSTS)
    led.cash["USD"] = 100_000.0
    bought = led.buy("A", 100_000.0, 25.0, 400.0, lot=4.0)
    assert bought.commission_usd == pytest.approx(bought.shares / 4 * 0.0035)


@pytest.mark.parametrize("lot,real_price,budget", [(20.0, 100.0, 600.35), (20.0, 100.0, 600.34), (4.0, 100.0, 1_000.0),
                                                  (1.0, 33.3, 5_000.0), (2.0, 640.0, 12_345.0), (20.0, 5.0, 100_000.0)])
@pytest.mark.parametrize("slippage", [0.0, 0.0005])
def test_whole_share_affordability_matches_the_exact_real_share_count(lot, real_price, budget, slippage):
    costs = CostModel(0.0035, 0.35, 0.0, slippage, 0.0, 0.0)
    led = Ledger(costs)
    led.cash["USD"] = budget
    fill = led.buy("A", budget, real_price / lot, 400.0, fractional=False, lot=lot)
    unit = real_price * (1 + slippage)
    exact = max(n for n in range(int(budget // unit) + 2) if n == 0 or n * unit + max(0.35, 0.0035 * n) <= budget + 1e-9)
    assert (0 if fill is None else round(fill.shares / lot)) == exact
