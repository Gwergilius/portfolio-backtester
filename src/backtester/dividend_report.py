"""Study, tables and charts of the lecture 10 dividend screen, shared by notebook and PDF."""

from dataclasses import dataclass
from datetime import date
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
from jinja2 import Environment, FileSystemLoader
from matplotlib.ticker import FuncFormatter

from backtester import dividend_data as data
from backtester import dividend_screen as ds
from backtester.charts import to_svg
from backtester.dividend_texts import FILTERS, RATINGS, check_claims, texts
from backtester.report import TEMPLATES
from backtester.tables import fmt

__all__ = ["Study", "run_study", "scoreboard", "filter_table", "tiles", "stock_chart", "sensitivity_tables", "check_claims", "texts", "render_html"]

BLUE, ORANGE, GREY = "#2a78d6", "#eb6834", "#999999"


@dataclass(frozen=True)
class Study:
    """Everything the report quotes."""

    as_of: pd.Timestamp
    screens: list[ds.Screen]
    sp500_yield: float
    sp500_source: str
    treasury: float
    own_threshold: float
    msft: ds.Screen | None  # the class cheatsheet, recomputed
    ko_adjusted: ds.Rule | None  # filter 6 of KO with the one-off payments added back

    def stock(self, ticker: str) -> ds.Screen:
        """The screen of one ticker."""
        return next(screen for screen in self.screens if screen.ticker == ticker)


def run_study(config: dict, cache_dir: Path | None = None) -> Study:
    """Load the data and apply the filters as the configuration says."""
    thresholds, specials = config["thresholds"], config.get("special_dividends", {})
    as_of = pd.Timestamp(config["as_of"])

    def screen(ticker: str, day: pd.Timestamp, index_yield: float) -> ds.Screen:
        return ds.screen(data.load_stock(ticker, day, cache_dir), day, index_yield, thresholds, specials.get(ticker, ()))

    spy = data.load_history("SPY", as_of, cache_dir)
    index_yield, source = data.sp500_yield(as_of, spy, config["spy_expense_ratio"], cache_dir)
    treasury = float(data.load_history("^TNX", as_of, cache_dir)[0].iloc[-1]) / 100
    screens = [screen(ticker, as_of, index_yield) for ticker in config["tickers"]]
    check = config["msft_check"]
    msft = screen("MSFT", pd.Timestamp(check["as_of"]), check["sp500_yield"])
    one_offs = config.get("fcf_one_offs", {}).get("KO")
    adjusted = None
    if one_offs:
        cashflow = data.load_stock("KO", as_of, cache_dir).cashflow
        adjusted = ds.rule6(ds.adjust_fcf(cashflow, one_offs), thresholds["payout_limit"])
    return Study(as_of, screens, index_yield, source, treasury, treasury + config["risk_premium"], msft, adjusted)


def _pct(value: float, lang: str, digits: int = 2) -> str:
    return fmt(value, "pct", lang, digits=digits)


def _points(value: float, lang: str) -> str:
    """A slope in percentage points per year, with its sign."""
    sign = "+" if value >= 0 else "−"
    return f"{sign}{fmt(abs(value) * 100, 'num', lang)} {'pp/év' if lang == 'hu' else 'pp/year'}"


def _measured(screen: ds.Screen, lang: str) -> list[str]:
    hu = lang == "hu"
    one, two, three, four, five, six, seven = (rule.values for rule in screen.rules)
    level = "többéves átlag" if hu else "multi-year average"
    latest = "utolsó év" if hu else "latest year"
    return [
        f"{one['increases']}/5 " + ("év emelés" if hu else "years up"),
        ("legkisebb éves változás " if hu else "lowest yearly change ") + _pct(two["lowest"], lang, 1) + f" ({two['first_year']}–{screen.annual.index[-1]})",
        ("meredekség " if hu else "slope ") + _points(three["slope"], lang) + f"; DGR 1/3/5: {_pct(three['dgr1'], lang, 1)} / {_pct(three['dgr3'], lang, 1)} / {_pct(three['dgr5'], lang, 1)}",
        f"{_pct(four['yield'], lang)} = {fmt(four['ratio'], 'num', lang)}× ({'sáv' if hu else 'band'} {_pct(four['low'], lang)} – {_pct(four['high'], lang)})",
        f"{_pct(screen.forward_yield, lang)} + {_pct(five['growth'], lang)} = {_pct(five['expected'], lang)}",
        f"{_pct(six['level'], lang, 1)} ({level if six['pooled'] else latest}); trend {_points(six['slope'], lang)}",
        f"{_pct(seven['current'], lang)} ({'átlag' if hu else 'average'} {_pct(seven['mean'], lang)}; {fmt(seven['percentile'] * 100, 'int', lang)}. {'percentilis' if hu else 'percentile'})",
    ]


def filter_table(screen: ds.Screen, lang: str) -> pd.DataFrame:
    """The seven filters of one stock: measured value, threshold and result."""
    hu = lang == "hu"
    limit = _pct(screen.rules[5].values["limit"], lang, 0)
    required = _pct(screen.rules[4].values["threshold"], lang, 1)
    thresholds = [
        "minden évben" if hu else "every year",
        "nincs csökkenés" if hu else "no decrease",
        "≥ 0",
        "1,5× – 5×" if hu else "1.5× – 5×",
        f"≥ {required}",
        f"< {limit} " + ("és trend ≤ 0" if hu else "and trend ≤ 0"),
        "> 5 éves átlag" if hu else "> 5-year average",
    ]
    verdicts = ("✓ teljesül", "✗ nem") if hu else ("✓ pass", "✗ fail")
    columns = ("Szűrő", "Mért érték", "Küszöb", "Eredmény") if hu else ("Filter", "Measured", "Threshold", "Result")
    rows = zip(FILTERS[lang], _measured(screen, lang), thresholds, [verdicts[0] if r.passed else verdicts[1] for r in screen.rules])
    return pd.DataFrame(list(rows), columns=list(columns), index=range(1, 8))


def scoreboard(study: Study, lang: str) -> pd.DataFrame:
    """Stocks against filters, with score and rating."""
    last = ("Pont", "Minősítés") if lang == "hu" else ("Score", "Rating")
    rows = [
        ["✓" if rule.passed else "✗" for rule in screen.rules] + [f"{screen.score}/7", RATINGS[lang][screen.rating]]
        for screen in study.screens
    ]
    return pd.DataFrame(rows, columns=[*range(1, 8), *last], index=[screen.ticker for screen in study.screens])


def tiles(screen: ds.Screen, lang: str) -> list[tuple[str, str]]:
    """Header figures of one stock, as on the class cheatsheet."""
    hu = lang == "hu"
    return [
        ("Árfolyam" if hu else "Price", f"{fmt(screen.price, 'num', lang)} USD"),
        ("Utolsó negyedéves osztalék" if hu else "Last quarterly dividend", f"{fmt(screen.last_dividend, 'num', lang, digits=3)} USD"),
        ("Forward hozam" if hu else "Forward yield", _pct(screen.forward_yield, lang)),
        ("S&P 500 hozam" if hu else "S&P 500 yield", _pct(screen.sp500_yield, lang)),
        ("Pont / minősítés" if hu else "Score / rating", f"{screen.score}/7 · {RATINGS[lang][screen.rating]}"),
    ]


def stock_chart(study: Study, ticker: str, lang: str) -> plt.Figure:
    """Annual dividend, FCF payout and the five-year trailing yield of one stock."""
    hu = lang == "hu"
    screen = study.stock(ticker)
    percent = FuncFormatter(lambda v, _: _pct(v, lang, 0))
    figure, axes = plt.subplot_mosaic([["dividend", "payout"], ["yield", "yield"]], figsize=(9, 4.6), layout="constrained")
    for axis in axes.values():
        axis.spines[["top", "right"]].set_visible(False)
        axis.grid(axis="y", color="#e6e6e6", linewidth=0.6)
        axis.set_axisbelow(True)
        axis.tick_params(labelsize=7.5)

    annual = screen.annual.tail(10)
    rates = ds.growth(screen.annual).tail(10)
    bars = axes["dividend"].bar([str(year) for year in annual.index], annual, color=BLUE)
    axes["dividend"].bar_label(bars, labels=[_pct(r, lang, 1) for r in rates], fontsize=6.5, padding=1)
    axes["dividend"].margins(y=0.12)
    axes["dividend"].tick_params(axis="x", labelrotation=45)
    axes["dividend"].set_title("Éves osztalék (USD) és növekedés" if hu else "Annual dividend (USD) and growth", fontsize=9, loc="left")

    payout = screen.rules[5].values["yearly"]
    labels = [str(day.year) for day in payout.index]
    axis = axes["payout"]
    axis.plot(labels, payout, color=ORANGE, marker="o", label="Yahoo FCF")
    if ticker == "KO" and study.ko_adjusted is not None:
        axis.plot(labels, study.ko_adjusted.values["yearly"], color=BLUE, marker="o", linestyle="--", label="egyszeri tételek nélkül" if hu else "without one-off items")
        axis.legend(fontsize=7, frameon=False)
    limit = screen.rules[5].values["limit"]
    axis.axhline(limit, color=GREY, linestyle="--", linewidth=1)
    axis.set_ylim(0, max(1.0, float(payout.max()) * 1.15))
    axis.yaxis.set_major_formatter(percent)
    axis.set_title(f"Payout az FCF-re ({_pct(limit, lang, 0)} határ)" if hu else f"Payout of FCF ({_pct(limit, lang, 0)} limit)", fontsize=9, loc="left")

    seventh = screen.rules[6].values
    axis = axes["yield"]
    axis.plot(seventh["history"], color=BLUE, linewidth=1)
    for key, name, style in (("max", "max", ":"), ("mean", "átlag" if hu else "average", "--"), ("min", "min", ":")):
        axis.axhline(seventh[key], color=GREY, linestyle=style, linewidth=1, label=f"{name} {_pct(seventh[key], lang)}")
    axis.yaxis.set_major_formatter(FuncFormatter(lambda v, _: _pct(v, lang, 2)))
    span = seventh["max"] - seventh["min"]
    axis.set_ylim(seventh["min"] - 0.05 * span, seventh["max"] + 0.22 * span)  # room for the legend
    axis.legend(fontsize=7, frameon=False, ncols=3, loc="upper right")
    axis.set_title("Trailing osztalékhozam, 5 év" if hu else "Trailing dividend yield, 5 years", fontsize=9, loc="left")
    return figure


def sensitivity_tables(study: Study, config: dict, lang: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Filter 5 and filter 6 at other thresholds, the own filter 5 threshold included."""
    levels = config["sensitivity"]
    totals = sorted([*levels["total_return"], study.own_threshold])
    total, payout = ds.sensitivity(study.screens, totals, levels["payout_limit"])
    own = " (saját)" if lang == "hu" else " (own)"
    total.index = [_pct(t, lang, 1) + (own if t == study.own_threshold else "") for t in totals]
    payout.index = [_pct(t, lang, 0) for t in levels["payout_limit"]]
    total.index.name = "Küszöb, 5. szűrő" if lang == "hu" else "Threshold, filter 5"
    payout.index.name = "Határ, 6. szűrő" if lang == "hu" else "Limit, filter 6"
    marks = {True: "✓", False: "✗"}
    return total.replace(marks).reset_index(), payout.replace(marks).reset_index()


def render_html(study: Study, config: dict, lang: str, today: date) -> str:
    """The report of one language as a self-contained HTML page."""
    check_claims(study)
    t = texts(study, lang)
    total, payout = sensitivity_tables(study, config, lang)
    stocks = [
        {
            "ticker": screen.ticker,
            "heading": t["stocks"][screen.ticker]["heading"],
            "points": t["stocks"][screen.ticker]["points"],
            "tiles": tiles(screen, lang),
            "table": filter_table(screen, lang).to_html(border=0),
            "chart": to_svg(stock_chart(study, screen.ticker, lang)),
        }
        for screen in study.screens
    ]
    template = Environment(loader=FileSystemLoader(TEMPLATES), autoescape=False).get_template("dividend_report.html.j2")
    return template.render(
        lang=lang, t=t, author=config["author"], date=today.isoformat(), stocks=stocks,
        scoreboard=scoreboard(study, lang).to_html(border=0),
        total=total.to_html(border=0, index=False), payout=payout.to_html(border=0, index=False),
    )
