"""Build the notebooks and PDF reports of the lecture 9 homework."""

from datetime import date
from pathlib import Path

import nbformat
import yaml
from nbclient import NotebookClient
from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook

from backtester.market import load_market
from backtester.report import render_html, write_pdf
from backtester.study import run_study
from backtester.texts import texts

HERE = Path(__file__).resolve().parent
CONFIG = HERE.parents[1] / "config" / "lecture09.yaml"

SETUP = """import inspect
from pathlib import Path

import yaml
from IPython.display import Markdown, display

from backtester import charts, metrics, signals, simulator, tables
from backtester.market import load_market
from backtester.study import run_study
from backtester.texts import check_claims, texts

LANG = "@LANG@"
config = yaml.safe_load(Path("../../config/lecture09.yaml").read_text(encoding="utf-8"))
market = load_market(config)
study = run_study(market, config)
check_claims(study)
t = texts(study, LANG)


def show(items):
    display(Markdown("\\n".join(f"- {item}" for item in items)))"""

HOW = {
    "hu": ("## Hogyan számol? – jelek", "## A portfólió-szimulátor", "## Hogyan számol? – mutatók"),
    "en": ("## How it works: signals", "## The portfolio simulator", "## How it works: metrics"),
}


def notebook(lang: str, t: dict):
    """Cells of one language; code produces every number and chart."""
    md, code = new_markdown_cell, new_code_cell
    signal_title, simulator_title, metric_title = HOW[lang]

    def bullets(items):
        return "\n".join(f"- {item}" for item in items)

    cells = [
        md(f"# {t['title']}\n\n{t['subtitle']}"),
        code(SETUP.replace("@LANG@", lang)),
        md(f"## {t['h_summary']}\n\n{t['question']}\n\n{t['answer']}"),
        md(f"## {t['h_method']}\n\n{bullets(t['method'])}"),
        md(signal_title),
        code("for rule in (signals.ema_cross, signals.sma_cross, signals.rsi, signals.rsi_reversion):\n    print(inspect.getsource(rule))"),
        md(simulator_title),
        code("print(inspect.getsource(simulator.simulate))"),
        md(metric_title),
        code("for function in (metrics.twr_returns, metrics.performance, metrics.trade_stats, metrics.geometric_losses):\n    print(inspect.getsource(function))"),
        md(f"## {t['h_results']}"),
        code("_ = charts.value_chart(study, t)"),
        code("tables.metric_table(study, tables.HEADLINE, LANG)"),
        md(f"### {t['h_trading']}"),
        code("tables.metric_table(study, tables.TRADING, LANG)"),
        code('show(t["observations"])'),
        md(f"## {t['h_risk']}"),
        code("_ = charts.drawdown_chart(study, t)"),
        code("_ = charts.geometric_chart(study, t)"),
        md(f"### {t['h_geometric']}"),
        code("tables.metric_table(study, tables.GEOMETRIC, LANG)"),
        md(f"## {t['h_robust']}\n\n### {t['h_periods']}"),
        code("tables.period_table(study, LANG)"),
        md(t["periods_note"]),
        md(f"### {t['h_costs']}"),
        code("_ = charts.cost_chart(study, t)"),
        code("tables.cost_table(study, LANG)"),
        md(f"### {t['h_crosscheck']}"),
        code("tables.crosscheck_table(study, LANG)"),
        md(f"## {t['h_brokers']}"),
        code("tables.broker_table(study, LANG)"),
        code('show(t["broker_notes"])'),
        md(f"## {t['h_conclusion']}\n\n{bullets(t['conclusion'])}"),
        md(f"### {t['h_checklist']}\n\n| | |\n|---|---|\n" + "\n".join(f"| {q} | {a} |" for q, a in t["checklist"])),
        md(f"### {t['h_limits']}\n\n{bullets(t['limits'])}\n\n*{t['disclaimer']}*"),
    ]
    for index, cell in enumerate(cells):
        cell["id"] = f"cell-{index:02d}"
    return new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"}})


def main() -> None:
    """Run the study once, then write both languages."""
    config = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    study = run_study(load_market(config), config)
    for lang, suffix in (("hu", ".hu"), ("en", "")):
        book = notebook(lang, texts(study, lang))
        NotebookClient(book, timeout=600, resources={"metadata": {"path": str(HERE)}}).execute()
        for cell in book.cells:  # drop timings and noisy library warnings
            cell.metadata.pop("execution", None)
            if cell.cell_type == "code":
                cell.outputs = [output for output in cell.outputs if output.get("name") != "stderr"]
        nbformat.write(book, HERE / f"backtest{suffix}.ipynb")
        write_pdf(render_html(study, lang, config["author"], date.today()), HERE / f"report{suffix}.pdf")
        print("built", lang)


if __name__ == "__main__":
    main()
