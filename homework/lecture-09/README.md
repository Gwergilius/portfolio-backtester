# Lecture 9 homework: portfolio backtest

[Magyar változat](README.hu.md)

Task: backtest a self-chosen portfolio and compute the metrics learned in lecture 9. [Design](../../docs/superpowers/specs/2026-12-03-lecture-09-backtest-design.md).

| Deliverable | English | Hungarian |
|---|---|---|
| Report (PDF) | [report.pdf](report.pdf) | [report.hu.pdf](report.hu.pdf) |
| Notebook with results | [backtest.ipynb](backtest.ipynb) | [backtest.hu.ipynb](backtest.hu.ipynb) |

## Rebuild

Run from the project root (Python 3.13; Edge or Chrome for the PDF):

```powershell
py -3.13 -m venv "$env:LOCALAPPDATA\portfolio-backtester\venv"
& "$env:LOCALAPPDATA\portfolio-backtester\venv\Scripts\Activate.ps1"
pip install -e ".[dev]"
pytest
python homework/lecture-09/build.py
```

Hungarian reference yields come from [mnb_benchmark_yields.xls](../../data/mnb_benchmark_yields.xls), downloaded by hand from the [MNB statistics page](https://statisztika.mnb.hu/publikacios-temak/kamatlabak_-penz-es-tokepiaci-adatok/allampapirpiaci-referenciahozamok/allampapirpiaci-referenciahozamok) (source: ÁKK).

No API key is needed. Data is downloaded from Yahoo Finance once and cached in `%LOCALAPPDATA%\portfolio-backtester\data` (or `BACKTESTER_DATA_DIR`). Settings are in [lecture09.yaml](../../config/lecture09.yaml).

The conclusions are written text; the build stops with an error if the data no longer supports them.
