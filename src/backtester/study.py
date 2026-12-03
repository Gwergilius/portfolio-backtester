"""All experiments of the lecture 9 homework."""

from dataclasses import dataclass, replace

import pandas as pd
from backtesting import Backtest, Strategy

from backtester import government, metrics, signals
from backtester.market import Market
from backtester.simulator import Costs, simulate

STRATEGIES = {
    "Buy & Hold": signals.buy_and_hold,
    "EMA 12/26": signals.ema_cross,
    "SMA 50/200": signals.sma_cross,
    "RSI 30/70": signals.rsi_reversion,
}


@dataclass(frozen=True)
class Study:
    """Results in EUR. ``equity`` is the time-weighted index starting at 1."""

    equity: pd.DataFrame
    value: pd.DataFrame
    deposited: pd.Series
    summary: pd.DataFrame
    periods: pd.DataFrame
    costs: pd.DataFrame
    crosscheck: pd.DataFrame
    rf_annual: float
    hu_gov: dict
    brokers: pd.DataFrame


@dataclass(frozen=True)
class _Run:
    value: pd.Series
    returns: pd.Series
    extra: dict


def run_study(market: Market, config: dict) -> Study:
    """Run every strategy, benchmark and robustness check."""
    calendar = market.bars[config["benchmark"]].loc[str(config["start"]) : str(config["end"])].index
    first_of_month = ~calendar.to_period("M").duplicated()
    deposits_huf = pd.Series(first_of_month * float(config["monthly_huf"]), index=calendar)
    eurhuf = market.eurhuf.reindex(calendar)
    deposits_eur = deposits_huf / eurhuf  # mid rate; conversion fees are charged where something is bought
    eurusd = market.eurusd.reindex(calendar)
    rf = float(market.tbill.reindex(calendar).mean())
    costs = Costs(**config["costs"])

    runs = {name: _simulate(market, config["tickers"], rule, deposits_eur, costs) for name, rule in STRATEGIES.items()}
    runs["SPY"] = _simulate(market, [config["benchmark"]], signals.buy_and_hold, deposits_eur, costs)
    runs["T-bill"] = _tbill(market, deposits_eur, eurusd, costs.fx_fee)
    runs["HU gov"], hu_gov = _government(market, deposits_huf)

    brokers = _brokers(market, config, deposits_eur, eurusd, eurhuf, runs)

    equity = pd.DataFrame({name: (1 + run.returns).cumprod() for name, run in runs.items()})
    summary, periods = [], []
    split = pd.Timestamp(str(config["out_of_sample_start"]))
    for name, run in runs.items():
        summary.append({
            "name": name,
            "final_value": run.value.iloc[-1],
            "final_value_mhuf": run.value.iloc[-1] * eurhuf.iloc[-1] / 1e6,
            "deposits": deposits_eur.sum(),
            "xirr": _xirr(deposits_eur, run.value),
            **metrics.performance(run.returns, rf),
            **run.extra,
            **metrics.geometric_losses(equity[name], equity["SPY"], config["loss_lambda"]),
        })
        for period, part in (("in-sample", run.returns[run.returns.index < split]), ("out-of-sample", run.returns[run.returns.index >= split])):
            period_rf = float(market.tbill.reindex(part.index).mean())
            periods.append({"name": name, "period": period, **metrics.performance(part, period_rf)})

    sensitivity = pd.DataFrame(
        {
            name: [
                _simulate(market, config["tickers"], rule, deposits_eur, replace(costs, fx_fee=fee)).value.iloc[-1]
                for fee in config["fx_fee_levels"]
            ]
            for name, rule in STRATEGIES.items()
        },
        index=pd.Index(config["fx_fee_levels"], name="fx_fee"),
    )

    return Study(
        equity=equity,
        value=pd.DataFrame({name: run.value for name, run in runs.items()}),
        deposited=deposits_eur.cumsum(),
        summary=pd.DataFrame(summary).set_index("name"),
        periods=pd.DataFrame(periods),
        costs=sensitivity,
        crosscheck=_crosscheck(market.bars[config["crosscheck_ticker"]].reindex(calendar)),
        rf_annual=rf,
        hu_gov=hu_gov,
        brokers=brokers,
    )


def _xirr(deposits: pd.Series, value: pd.Series) -> float:
    final = pd.Series([value.iloc[-1]], index=[value.index[-1]])
    return metrics.xirr(pd.concat([-deposits[deposits > 0], final]))


def _brokers(market: Market, config: dict, deposits_eur: pd.Series, eurusd: pd.Series, eurhuf: pd.Series, xtb: dict) -> pd.DataFrame:
    """The same runs with IBKR's costs, next to the XTB-like results.

    Government paper is not held at the broker, so it is the same in both.
    """
    settings = dict(config["ibkr"])
    order_fee = settings.pop("order_fee_usd") / eurusd
    monthly_fee = settings.pop("monthly_fee_huf") / eurhuf
    costs = Costs(**settings)
    ibkr = {
        name: _simulate(market, config["tickers"], rule, deposits_eur, costs, order_fee, monthly_fee)
        for name, rule in STRATEGIES.items()
    }
    ibkr["SPY"] = _simulate(market, [config["benchmark"]], signals.buy_and_hold, deposits_eur, costs, order_fee, monthly_fee)
    ibkr["T-bill"] = _tbill(market, deposits_eur, eurusd, costs.fx_fee, monthly_fee)
    ibkr["HU gov"] = xtb["HU gov"]
    rows = []
    for name, run in xtb.items():
        row = {"name": name}
        for broker, result in (("xtb", run), ("ibkr", ibkr[name])):
            final = result.value.iloc[-1]
            row[f"final_value_{broker}"] = final
            row[f"final_value_mhuf_{broker}"] = final * eurhuf.iloc[-1] / 1e6
            row[f"xirr_{broker}"] = _xirr(deposits_eur, result.value)
            row[f"fees_{broker}"] = result.extra["fees"]
        rows.append(row)
    return pd.DataFrame(rows).set_index("name")


def _in_eur(frame: pd.DataFrame, eurusd: pd.Series) -> pd.DataFrame:
    """Prices and dividends of a USD instrument at the day's EUR/USD rate."""
    rate = eurusd.reindex(frame.index)
    return pd.DataFrame({column: frame[column] / rate for column in ("Open", "Close", "Dividends")})


def _simulate(
    market: Market, tickers: list[str], rule, deposits_eur: pd.Series, costs: Costs,
    order_fee: pd.Series | None = None, monthly_fee: pd.Series | None = None,
) -> _Run:
    # Signals use the instrument's own USD quote (full history, warm-up included). The account
    # is simulated in EUR, so idle cash carries no currency risk.
    wanted = {name: rule(market.bars[name]["Close"]) for name in tickers}
    bars = {name: _in_eur(market.bars[name], market.eurusd) for name in tickers}
    result = simulate(bars, wanted, deposits_eur, costs, order_fee, monthly_fee)
    value = result.value
    extra = {
        "fees": result.fees,
        "dividend_tax": result.dividend_tax,
        "exposure": (result.invested / result.value.where(result.value > 0)).mean(),
        **metrics.trade_stats(result.trades),
    }
    return _Run(value, metrics.twr_returns(value, deposits_eur), extra)


def _tbill(market: Market, deposits_eur: pd.Series, eurusd: pd.Series, fx_fee: float, monthly_fee: pd.Series | None = None) -> _Run:
    """USD deposits rolled at the 13-week bill rate, valued in EUR.

    The monthly account fee (in EUR) is taken on the first day of the next month,
    and on the last day for the last month.
    """
    daily = market.tbill.reindex(deposits_eur.index) / metrics.TRADING_DAYS
    months = deposits_eur.index.to_period("M")
    charge = pd.Series(0.0, index=deposits_eur.index)  # EUR
    if monthly_fee is not None:
        new_month = ~months.duplicated()
        new_month[0] = False
        charge = monthly_fee.shift(1, fill_value=0.0).where(new_month, 0.0)
        charge.iloc[-1] += monthly_fee.iloc[-1]
    balance, balances = 0.0, []
    for deposit, rate, fee in zip(deposits_eur * eurusd, daily.shift(1, fill_value=0.0), charge * eurusd):
        balance = balance * (1 + rate) + deposit / (1 + fx_fee) - fee
        balances.append(balance)
    value = pd.Series(balances, index=deposits_eur.index) / eurusd
    fees = (deposits_eur * (1 - 1 / (1 + fx_fee))).sum() + charge.sum()
    return _Run(value, metrics.twr_returns(value, deposits_eur), {"fees": fees})


def _government(market: Market, deposits_huf: pd.Series) -> tuple[_Run, dict]:
    """Forint savings held in government paper maturing on the last day.

    The money is already in forint, so there is no conversion fee. The value is expressed
    in EUR for comparison.
    """
    rate = market.eurhuf.reindex(deposits_huf.index)
    last = deposits_huf.index[-1]
    value_huf = government.held_to_maturity(deposits_huf, market.hu_yields, last)
    value = value_huf / rate
    flows = pd.concat([-deposits_huf[deposits_huf > 0], pd.Series([value_huf.iloc[-1]], index=[last])])
    forint = {
        "huf_deposits": deposits_huf.sum(),
        "huf_final": value_huf.iloc[-1],
        "huf_xirr": metrics.xirr(flows),
        "eurhuf_start": rate.iloc[0],
        "eurhuf_end": rate.iloc[-1],
    }
    return _Run(value, metrics.twr_returns(value, deposits_huf / rate), {"fees": 0.0}), forint


def _crosscheck(bars: pd.DataFrame, cash: float = 1_000_000.0, commission: float = 0.005) -> pd.DataFrame:
    """EMA 12/26 on one instrument with a lump sum: own simulator against Backtesting.py."""
    wanted = signals.ema_cross(bars["Close"])
    deposits = pd.Series(0.0, index=bars.index)
    deposits.iloc[0] = cash
    own = simulate({"X": bars.assign(Dividends=0.0)}, {"X": wanted}, deposits, Costs(commission, 0.0, 0.0, 0.0))

    class EmaState(Strategy):
        def init(self):
            self.wanted = self.I(lambda: wanted.to_numpy(dtype=float), plot=False)

        def next(self):
            if self.wanted[-1] and not self.position:
                self.buy()
            elif not self.wanted[-1] and self.position:
                self.position.close()

    data = bars[["Open", "High", "Low", "Close", "Volume"]]
    stats = Backtest(data, EmaState, cash=cash, commission=commission, finalize_trades=True).run()
    return pd.DataFrame(
        {
            "total_return": [own.value.iloc[-1] / cash - 1, stats["Return [%]"] / 100],
            "trades": [len(own.trades), int(stats["# Trades"])],
        },
        index=["own simulator", "Backtesting.py"],
    )
