"""PDF printing."""

import threading
from pathlib import Path

from backtester import report


def test_waits_for_a_browser_that_returns_before_the_file_is_written(monkeypatch, tmp_path):
    def run(command, **_):
        printed = Path(next(a for a in command if a.startswith("--print-to-pdf=")).split("=", 1)[1])
        threading.Timer(1.0, printed.write_bytes, [b"%PDF-1.4\n%%EOF\n"]).start()

    monkeypatch.setattr(report.subprocess, "run", run)
    monkeypatch.setattr(report, "BROWSERS", [__file__])
    report.write_pdf("<p>x</p>", tmp_path / "out.pdf")
    assert (tmp_path / "out.pdf").read_bytes().startswith(b"%PDF")
