"""Charts, output files and report tables of the M3 experiments."""
from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

from backtester.charts import _axes
from backtester.sim.engine import RunResult
from backtester.sim.experiments import Variant, sensitivity_table
from backtester.sim.summary import compare, equity_curve

BASE_COLOUR, OTHER_COLOUR, B3_COLOUR = "#2a78d6", "#b9b9b9", "#333333"
HEADERS = {
    "en": ["dimension", "value", "XIRR", "total return", "Sharpe", "max drawdown", "fees, EUR", "avg cash", "vs B3, pp"],
    "hu": ["dimenzió", "érték", "XIRR", "összhozam", "Sharpe", "legnagyobb visszaesés", "díjak, EUR", "átl. készpénz", "B3-hoz képest, pp"],
}
TEXTS = {
    "en": {"title": "Experiments", "test": "Test years", "heldout": "Held-out year (an example, not proof)",
           "tried": "Variants tried", "weighting": "Weighting method chosen at each recalibration"},
    "hu": {"title": "Kísérletek", "test": "Tesztévek", "heldout": "Held-out év (példa, nem bizonyíték)",
           "tried": "Kipróbált változatok", "weighting": "Az egyes újrakalibrálásokon választott súlyozási módszer"},
}


def equity_chart(curves: dict[str, pd.Series], title: str) -> plt.Figure:
    """Cumulative time-weighted return curves; B3 is dashed."""
    figure, axis = _axes(height=4.0)
    for name, line in curves.items():
        style = {"color": B3_COLOUR, "linestyle": "--"} if name == "B3" else {}
        axis.plot(line, label=name, linewidth=1.3, **style)
    axis.set_title(title, fontsize=10, loc="left")
    axis.legend(fontsize=7, frameon=False, ncols=3)
    return figure


def drawdown_chart(curves: dict[str, pd.Series], title: str) -> plt.Figure:
    """Distance of each curve from its running maximum."""
    return equity_chart({name: line / line.cummax() - 1 for name, line in curves.items()}, title)


def sensitivity_chart(table: pd.DataFrame, dimension: str, title: str) -> plt.Figure:
    """Total return per value of one dimension (the base case highlighted) against the level of B3."""
    rows = pd.concat([table[table["dimension"] == "base"], table[table["dimension"] == dimension]])
    figure, axis = _axes(height=3.2)
    colours = [BASE_COLOUR if row == "base" else OTHER_COLOUR for row in rows["value"]]
    axis.bar(rows["value"].astype(str), rows["total_return"] * 100, color=colours)
    b3 = (rows["total_return"] - rows["vs_b3"]) * 100  # each bar has the B3 of its own deposit and costs
    axis.scatter(range(len(rows)), b3, marker="_", s=900, color=B3_COLOUR, linewidths=1.6, label="B3", zorder=3)
    axis.set_ylabel("total return, %", fontsize=8)
    axis.set_title(title, fontsize=10, loc="left")
    axis.legend(fontsize=7, frameon=False)
    return figure


def write_experiment_outputs(out: Path, period: str, results: dict[str, RunResult], summaries: dict[str, dict],
                             b3s: dict[str, dict], b3_result: RunResult, variants: list[Variant], policies: dict,
                             notes: list[str], warnings: list[str]) -> None:
    """Write the sensitivity table, the chosen methods, the summaries, the charts and the warnings."""
    out.mkdir(parents=True, exist_ok=True)
    table = sensitivity_table(summaries, variants, b3s)
    table.to_csv(out / f"variants_{period}.csv", index=False, lineterminator="\n")
    compare({**summaries, "B3": b3s["base"]}).to_csv(out / f"summary_{period}.csv", lineterminator="\n")
    choices = [{"variant": name, "date": day, "method": method}
               for name, policy in policies.items() for day, method in sorted(policy.choices.items())]
    pd.DataFrame(choices, columns=["variant", "date", "method"]).to_csv(out / f"methods_{period}.csv", index=False,
                                                                       lineterminator="\n")
    chosen = ["base"] + [v.name for v in variants if v.dimension == "weighting"]
    curves = {name: equity_curve(results[name]) for name in chosen if name in results} | {"B3": equity_curve(b3_result)}
    for name, chart, title in (("equity", equity_chart, f"Growth of one unit, {period}"),
                               ("drawdown", drawdown_chart, f"Drawdown, {period}")):
        figure = chart(curves, title)
        figure.savefig(out / f"{name}_{period}.png", dpi=130)
        plt.close(figure)
    for dimension in dict.fromkeys(v.dimension for v in variants if v.dimension != "base"):
        figure = sensitivity_chart(table, dimension, f"{dimension}, {period}")
        figure.savefig(out / f"sensitivity_{period}_{dimension}.png", dpi=130)
        plt.close(figure)
    lines = list(warnings) + [f"{name}: {w}" for name, r in results.items() for w in r.warnings]
    (out / f"warnings_{period}.txt").write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8", newline="\n")


def _row(row: pd.Series) -> str:
    cells = [row["dimension"], row["value"], f"{row['xirr'] * 100:.2f}%", f"{row['total_return'] * 100:.2f}%",
             f"{row['sharpe']:.3f}", f"{row['max_drawdown'] * 100:.2f}%", f"{row['total_fees_eur']:.2f}",
             f"{row['avg_cash_share'] * 100:.2f}%", f"{row['vs_b3'] * 100:.2f}"]
    return "| " + " | ".join(str(c) for c in cells) + " |"


def _markdown(folder: Path, lang: str) -> str:
    texts, headers = TEXTS[lang], HEADERS[lang]
    lines = [f"# {texts['title']}", ""]
    for period in ("test", "heldout"):
        path = folder / f"variants_{period}.csv"
        if not path.is_file():
            continue
        table = pd.read_csv(path, dtype={"value": str})
        lines += [f"## {texts[period]}", "", f"{texts['tried']}: {len(table)}", "",
                  "| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
        lines += [_row(row) for _, row in table.iterrows()] + [""]
    methods = folder / "methods_test.csv"
    if methods.is_file():
        chosen = pd.read_csv(methods)
        chosen = chosen[chosen["variant"] == "base"]
        lines += [f"## {texts['weighting']}", "", "| date | method |", "|---|---|"]
        lines += [f"| {row['date']} | {row['method']} |" for _, row in chosen.iterrows()] + [""]
    return "\n".join(lines)


def write_report_tables(folder: Path) -> None:
    """Write ``report_tables.md`` and ``report_tables.hu.md`` from the variants and methods files."""
    (folder / "report_tables.md").write_text(_markdown(folder, "en"), encoding="utf-8", newline="\n")
    (folder / "report_tables.hu.md").write_text(_markdown(folder, "hu"), encoding="utf-8", newline="\n")
