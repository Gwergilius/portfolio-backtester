# Lecture 10 homework: rating dividend stocks

[Magyar változat][hu]

<!-- Links -->
[hu]: README.hu.md
[spec]: ../../docs/superpowers/specs/2026-12-08-lecture-10-dividend-screen-design.md
[config]: ../../config/lecture10.yaml
[lecture9]: ../lecture-09/README.md
[report-hu]: report.hu.pdf
[report-en]: report.pdf
[notebook-hu]: dividend_screen.hu.ipynb
[notebook-en]: dividend_screen.ipynb

Assignment: rate 3 dividend stocks (MCD, KO, VZ) with the seven filters learned. [Design][spec].

| Hand-in | Hungarian | English |
|---|---|---|
| Report (PDF) | [report.hu.pdf][report-hu] | [report.pdf][report-en] |
| Notebook with results | [dividend_screen.hu.ipynb][notebook-hu] | [dividend_screen.ipynb][notebook-en] |

## Rebuild

From the project root, in the environment [described for lecture 9][lecture9] (Edge or Chrome for the PDF):

```powershell
python homework/lecture-10/build.py
```

No API key is needed. Data is downloaded once and kept in `%LOCALAPPDATA%\portfolio-backtester\data\lecture10` (or under `BACKTESTER_DATA_DIR`). Settings are in [lecture10.yaml][config].

The conclusions are hand-written; the build fails if the data no longer supports them. If that folder is deleted, later revisions of Yahoo's data may cause such a failure.
