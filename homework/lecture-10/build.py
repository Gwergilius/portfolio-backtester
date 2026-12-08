"""Build the notebooks and PDF reports of the lecture 10 homework."""

from datetime import date
from pathlib import Path

import nbformat
import yaml
from nbclient import NotebookClient
from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook

from backtester.dividend_report import render_html, run_study
from backtester.dividend_texts import texts
from backtester.report import write_pdf

HERE = Path(__file__).resolve().parent
CONFIG = HERE.parents[1] / "config" / "lecture10.yaml"

SETUP = """import inspect
from pathlib import Path

import yaml
from IPython.display import Markdown, display

from backtester import dividend_report as report
from backtester import dividend_screen as ds

LANG = "@LANG@"
config = yaml.safe_load(Path("../../config/lecture10.yaml").read_text(encoding="utf-8"))
study = report.run_study(config)
report.check_claims(study)
t = report.texts(study, LANG)


def show(items):
    display(Markdown("\\n".join(f"- {item}" for item in items)))"""


def notebook(lang: str, t: dict, tickers: list[str]):
    """Cells of one language; code produces every number and chart."""
    md, code = new_markdown_cell, new_code_cell
    how = "Hogyan számol? – a hét szűrő" if lang == "hu" else "How it works: the seven filters"
    cells = [
        md(f"# {t['title']}\n\n{t['subtitle']}"),
        code(SETUP.replace("@LANG@", lang)),
        md(f"## {t['h_summary']}"),
        code("report.scoreboard(study, LANG)"),
        code('show(t["summary"])'),
        md(f"## {t['h_method']}"),
        code('show(t["method"])'),
        md(f"## {how}"),
        code("for rule in (ds.rule1, ds.rule2, ds.rule3, ds.rule4, ds.rule5, ds.rule6, ds.rule7, ds.rate):\n    print(inspect.getsource(rule))"),
    ]
    for ticker in tickers:
        cells += [
            md(f"## {t['stocks'][ticker]['heading']}"),
            code(f'display(Markdown(" · ".join(f"**{{label}}:** {{value}}" for label, value in report.tiles(study.stock("{ticker}"), LANG))))'),
            code(f'report.filter_table(study.stock("{ticker}"), LANG)'),
            code(f'show(t["stocks"]["{ticker}"]["points"])'),
            code(f'_ = report.stock_chart(study, "{ticker}", LANG)'),
        ]
    cells += [
        md(f"## {t['h_threshold']}"),
        code('show(t["threshold"])'),
        md(f"## {t['h_sensitivity']}\n\n{t['sensitivity_note']}"),
        code("total, payout = report.sensitivity_tables(study, config, LANG)\ndisplay(total, payout)"),
        md(f"## {t['h_pitfalls']}"),
        code('show(t["pitfalls"])'),
        md(f"## {t['h_limits']}"),
        code('show(t["limits"])'),
        md(f"*{t['disclaimer']}*\n\n**{t['h_sources']}.** {t['sources_note']} " + " · ".join(f"[{name}]({url})" for name, url in t["sources"])),
    ]
    for index, cell in enumerate(cells):
        cell["id"] = f"cell-{index:02d}"
    return new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"}})


def main() -> None:
    """Run the study once, then write both languages."""
    config = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    study = run_study(config)
    for lang, suffix in (("hu", ".hu"), ("en", "")):
        html = render_html(study, config, lang, date.today())  # fails first if the conclusions are outdated
        book = notebook(lang, texts(study, lang), config["tickers"])
        NotebookClient(book, timeout=600, resources={"metadata": {"path": str(HERE)}}).execute()
        for cell in book.cells:  # drop timings and noisy library warnings
            cell.metadata.pop("execution", None)
            if cell.cell_type == "code":
                cell.outputs = [output for output in cell.outputs if output.get("name") != "stderr"]
        nbformat.write(book, HERE / f"dividend_screen{suffix}.ipynb")
        write_pdf(html, HERE / f"report{suffix}.pdf")
        print("built", lang)


if __name__ == "__main__":
    main()
