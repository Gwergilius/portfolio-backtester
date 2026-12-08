# 10. alkalom házi feladata: osztalékos részvények minősítése

[English version][en]

<!-- Links -->
[en]: README.md
[spec]: ../../docs/superpowers/specs/2026-12-08-lecture-10-dividend-screen-design.hu.md
[config]: ../../config/lecture10.yaml
[lecture9]: ../lecture-09/README.hu.md
[report-hu]: report.hu.pdf
[report-en]: report.pdf
[notebook-hu]: dividend_screen.hu.ipynb
[notebook-en]: dividend_screen.ipynb

Feladat: 3 osztalékos részvény (MCD, KO, VZ) minősítése a tanult hét szűrővel. [Terv][spec].

| Beadandó | Magyar | Angol |
|---|---|---|
| Riport (PDF) | [report.hu.pdf][report-hu] | [report.pdf][report-en] |
| Notebook eredményekkel | [dividend_screen.hu.ipynb][notebook-hu] | [dividend_screen.ipynb][notebook-en] |

## Újragenerálás

A projekt gyökeréből, a [9. alkalomnál leírt][lecture9] környezetben (a PDF-hez Edge vagy Chrome):

```powershell
python homework/lecture-10/build.py
```

API-kulcs nem kell. Az adat egyszer töltődik le, és a `%LOCALAPPDATA%\portfolio-backtester\data\lecture10` mappában (vagy a `BACKTESTER_DATA_DIR` alatt) tárolódik. A beállítások a [lecture10.yaml][config] fájlban vannak.

A következtetések kézzel írt szövegek; a generálás hibával leáll, ha az adat már nem támasztja alá őket. Ha ez a mappa törlődik, a Yahoo későbbi adatmódosításai ilyen hibát okozhatnak.
