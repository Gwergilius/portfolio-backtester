# 9. alkalom házi feladata: portfólió-backtest

[English version](README.md)

Feladat: backtest egy saját összeállítású portfólión a 9. alkalmon tanult mérőszámokkal. [Terv](../../docs/superpowers/specs/2026-12-03-lecture-09-backtest-design.hu.md).

| Beadandó | Magyar | Angol |
|---|---|---|
| Riport (PDF) | [report.hu.pdf](report.hu.pdf) | [report.pdf](report.pdf) |
| Notebook eredményekkel | [backtest.hu.ipynb](backtest.hu.ipynb) | [backtest.ipynb](backtest.ipynb) |

## Újragenerálás

A projekt gyökeréből futtatandó (Python 3.13; a PDF-hez Edge vagy Chrome):

```powershell
py -3.13 -m venv "$env:LOCALAPPDATA\portfolio-backtester\venv"
& "$env:LOCALAPPDATA\portfolio-backtester\venv\Scripts\Activate.ps1"
pip install -e ".[dev]"
pytest
python homework/lecture-09/build.py
```

A magyar referenciahozamok a [mnb_benchmark_yields.xls](../../data/mnb_benchmark_yields.xls) fájlból jönnek, amely kézzel lett letöltve az [MNB statisztikai oldaláról](https://statisztika.mnb.hu/publikacios-temak/kamatlabak_-penz-es-tokepiaci-adatok/allampapirpiaci-referenciahozamok/allampapirpiaci-referenciahozamok) (forrás: ÁKK).

API-kulcs nem kell. Az adat egyszer töltődik le a Yahoo Finance-ről, és a `%LOCALAPPDATA%\portfolio-backtester\data` mappában (vagy a `BACKTESTER_DATA_DIR`-ben) tárolódik. A beállítások a [lecture09.yaml](../../config/lecture09.yaml) fájlban vannak.

A következtetések kézzel írt szövegek; a generálás hibával leáll, ha az adat már nem támasztja alá őket.
