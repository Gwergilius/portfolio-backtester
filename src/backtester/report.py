"""Templated PDF report, printed by headless Edge or Chrome."""

import shutil
import subprocess
import tempfile
import time
from datetime import date
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from backtester import charts, tables
from backtester.study import Study
from backtester.texts import check_claims, texts

BROWSERS = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
]
TEMPLATES = Path(__file__).resolve().parents[2] / "templates"


def render_html(study: Study, lang: str, author: str, today: date) -> str:
    """The report of one language as a self-contained HTML page."""
    check_claims(study)
    t = texts(study, lang)
    row, spy = study.summary.loc["Buy & Hold"], study.summary.loc["SPY"]
    kinds = [("final_value", "eur"), ("cagr", "pct"), ("sharpe", "num"), ("max_drawdown", "pct")]
    tiles = [(label, tables.fmt(row[key], kind, lang), tables.fmt(spy[key], kind, lang)) for label, (key, kind) in zip(t["tiles"], kinds)]
    frames = {
        "headline": tables.metric_table(study, tables.HEADLINE, lang),
        "trading": tables.metric_table(study, tables.TRADING, lang),
        "geometric": tables.metric_table(study, tables.GEOMETRIC, lang),
        "periods": tables.period_table(study, lang),
        "costs": tables.cost_table(study, lang),
        "crosscheck": tables.crosscheck_table(study, lang),
        "brokers": tables.broker_table(study, lang),
    }
    figures = {
        "value": charts.value_chart(study, t),
        "drawdown": charts.drawdown_chart(study, t),
        "geometric": charts.geometric_chart(study, t),
        "cost": charts.cost_chart(study, t),
    }
    template = Environment(loader=FileSystemLoader(TEMPLATES), autoescape=False).get_template("report.html.j2")
    return template.render(
        lang=lang, t=t, author=author, date=today.isoformat(), tiles=tiles,
        tables={name: frame.to_html(border=0) for name, frame in frames.items()},
        charts={name: charts.to_svg(figure) for name, figure in figures.items()},
    )


def write_pdf(html: str, target: Path) -> None:
    """Print the HTML to ``target``."""
    browser = next((path for path in BROWSERS if Path(path).exists()), shutil.which("msedge") or shutil.which("chrome"))
    if not browser:
        raise RuntimeError("Edge or Chrome is required to print the PDF")
    target = target.resolve()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as work:
        page = Path(work) / "report.html"
        page.write_text(html, encoding="utf-8")
        printed = Path(work) / "report.pdf"
        subprocess.run(
            [browser, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", f"--user-data-dir={work}/profile",
             f"--print-to-pdf={printed}", page.as_uri()],
            check=True, capture_output=True, timeout=180,
        )
        if not _wait_for_pdf(printed):
            raise RuntimeError(f"the browser produced no file for {target}")
        shutil.copyfile(printed, target)


def _wait_for_pdf(path: Path, timeout: float = 60.0) -> bool:
    """Wait for a complete PDF: Edge's launcher returns before the file is written."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if path.exists() and b"%%EOF" in path.read_bytes()[-1024:]:
            return True
        time.sleep(0.2)
    return False
