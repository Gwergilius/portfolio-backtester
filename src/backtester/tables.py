"""Localised, formatted result tables."""

import math

import pandas as pd

from backtester.study import Study

# metric key -> (kind, English label, Hungarian label)
METRICS = {
    "final_value": ("eur", "Final value", "Végérték"),
    "final_value_mhuf": ("num", "Final value (million HUF)", "Végérték (millió Ft)"),
    "deposits": ("eur", "Total deposits", "Összes befizetés"),
    "xirr": ("pct", "XIRR (money-weighted)", "XIRR (pénzsúlyozott)"),
    "cagr": ("pct", "CAGR (time-weighted)", "CAGR (idősúlyozott)"),
    "volatility": ("pct", "Volatility", "Volatilitás"),
    "sharpe": ("num", "Sharpe", "Sharpe"),
    "sortino": ("num", "Sortino", "Sortino"),
    "max_drawdown": ("pct", "Max drawdown", "Max. visszaesés"),
    "max_drawdown_days": ("int", "Longest drawdown (days)", "Leghosszabb visszaesés (nap)"),
    "calmar": ("num", "Calmar", "Calmar"),
    "win_rate": ("pct", "Win rate", "Win rate"),
    "profit_factor": ("num", "Profit factor", "Profit factor"),
    "trades": ("int", "Trades", "Ügyletek"),
    "exposure": ("pct", "Exposure", "Kitettség"),
    "fees": ("eur", "Trading costs", "Kereskedési költség"),
    "dividend_tax": ("eur", "Dividend tax", "Osztalékadó"),
    "geo_raw": ("num", "Raw geometric area / N", "Nyers geometrikus terület / N"),
    "geo_binary": ("num", "Binary dominance / N", "Binary dominance / N"),
    "geo_duration": ("num", "Duration first / N", "Duration first / N"),
}
HEADLINE = ["final_value", "final_value_mhuf", "deposits", "xirr", "cagr", "volatility", "sharpe", "sortino", "max_drawdown", "max_drawdown_days", "calmar"]
TRADING = ["win_rate", "profit_factor", "trades", "exposure", "fees", "dividend_tax"]
GEOMETRIC = ["geo_raw", "geo_binary", "geo_duration"]


def fmt(value: float, kind: str, lang: str, digits: int | None = None) -> str:
    """Format a number for the language; missing values become a dash."""
    if value is None or math.isnan(value):
        return "–"
    if math.isinf(value):
        return "∞"
    if kind == "eur":
        text = f"{value:,.0f} €"
    elif kind == "pct":
        text = f"{value * 100:,.{1 if digits is None else digits}f}%"
    elif kind == "num":
        text = f"{value:,.{2 if digits is None else digits}f}"
    else:
        text = f"{value:,.0f}"
    if lang == "hu":
        text = text.replace(",", " ").replace(".", ",")
    return text.replace(" ", " ")  # a number and its unit never break across lines


def metric_table(study: Study, keys: list[str], lang: str) -> pd.DataFrame:
    """Rows are metrics, columns strategies and benchmarks."""
    column = 1 if lang == "en" else 2
    return pd.DataFrame(
        {name: [fmt(row[key], METRICS[key][0], lang) for key in keys] for name, row in study.summary.iterrows()},
        index=[METRICS[key][column] for key in keys],
    )


def period_table(study: Study, lang: str) -> pd.DataFrame:
    """In-sample against out-of-sample."""
    names = list(study.summary.index)
    columns = {}
    for period, label in (("in-sample", "2016–2021"), ("out-of-sample", "2022–2026")):
        part = study.periods[study.periods.period == period].set_index("name").loc[names]
        for key in ("cagr", "sharpe", "max_drawdown"):
            kind = METRICS[key][0]
            short = {"cagr": "CAGR", "sharpe": "Sharpe", "max_drawdown": "Max DD"}[key]
            columns[f"{short} {label}"] = [fmt(value, kind, lang) for value in part[key]]
    return pd.DataFrame(columns, index=names)


def cost_table(study: Study, lang: str) -> pd.DataFrame:
    """Final value by conversion fee level."""
    table = pd.DataFrame({name: [fmt(v, "eur", lang) for v in study.costs[name]] for name in study.costs})
    table.index = [fmt(fee, "pct", lang, digits=2) for fee in study.costs.index]
    return table


def broker_table(study: Study, lang: str) -> pd.DataFrame:
    """Both cost models side by side."""
    labels = ("Final value", "Difference", "XIRR", "Costs") if lang == "en" else ("Végérték", "Különbség", "XIRR", "Költség")
    final, difference, xirr, fees = labels
    data = study.brokers
    columns = {
        f"{final} XTB": [fmt(v, "eur", lang) for v in data.final_value_xtb],
        f"{final} IBKR": [fmt(v, "eur", lang) for v in data.final_value_ibkr],
        difference: [fmt(v, "eur", lang) for v in data.final_value_ibkr - data.final_value_xtb],
        f"{xirr} XTB": [fmt(v, "pct", lang) for v in data.xirr_xtb],
        f"{xirr} IBKR": [fmt(v, "pct", lang) for v in data.xirr_ibkr],
        f"{fees} XTB": [fmt(v, "eur", lang) for v in data.fees_xtb],
        f"{fees} IBKR": [fmt(v, "eur", lang) for v in data.fees_ibkr],
    }
    return pd.DataFrame(columns, index=list(data.index))


def crosscheck_table(study: Study, lang: str) -> pd.DataFrame:
    """Own simulator against Backtesting.py."""
    returns, trades = ("Total return", "Trades") if lang == "en" else ("Teljes hozam", "Ügyletek")
    names = list(study.crosscheck.index)
    if lang == "hu":
        names[0] = "saját szimulátor"
    return pd.DataFrame(
        {
            returns: [fmt(v, "pct", lang, digits=2) for v in study.crosscheck.total_return],
            trades: [str(int(v)) for v in study.crosscheck.trades],
        },
        index=names,
    )
