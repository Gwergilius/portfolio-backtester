# 9. alkalom backtest – megvalósítási terv

[English version](2026-12-03-lecture-09-backtest.md)

> **Ügynököknek:** KÖTELEZŐ ALSKILL: superpowers:executing-plans. A lépések jelölőnégyzetesek.

**Cél:** notebook és PDF-riport a 9. alkalom házi feladatához.

**Felépítés:** offline tesztelt tiszta modulok (jelek, szimulátor, mutatók); egy `study` modul futtat minden kísérletet; a notebook és a riport csak megjeleníti az eredményét.

**Technológia:** Python 3.13, pandas, NumPy, matplotlib, yfinance, Jinja2, nbformat, nbclient, Backtesting.py, pytest, fej nélküli Edge.

**Specifikáció:** [terv](../specs/2026-12-03-lecture-09-backtest-design.hu.md)

## Általános előírások

- A terv Döntések listájának minden értéke szó szerint érvényes.
- Kód angolul; docstring a publikus elemeken. Dokumentumok angolul és magyarul.
- A tesztek offline futnak. Nincs előretekintés: a t napi teljesülés legfeljebb t-1 napi jelet használ.
- A gyorsítótár a Google Drive-on kívül van (`BACKTESTER_DATA_DIR`, alapértéke `%LOCALAPPDATA%/portfolio-backtester/data`).

## Átnézési fókusz

1. A befizetés nem számíthat hozamnak (TWR) – teszt a 2. feladatban.
2. A jel soha nem teljesülhet a saját napján – teszt az 1. feladatban.
3. Osztalék csak az ex-dátum előtt tartott részvényre jár – teszt az 1. feladatban.
4. Ügylet vagy veszteség nélküli stratégia nem döntheti be a mutatókat – teszt a 2. feladatban.
5. A felaprózást nem szabad kétszer alkalmazni (a Yahoo ára már korrigált) – a szimulátorban nincs felaprózási logika.

---

### 1. feladat: jelek és szimulátor

**Fájlok:** `pyproject.toml`, `src/backtester/{__init__,signals,simulator}.py`, `tests/test_simulator.py`

**Interfészek:** `signals.buy_and_hold|ema_cross|sma_cross|rsi_reversion(close: Series) -> Series[bool]` (a zárás utáni kívánt pozíció);
`simulate(bars: dict[str, DataFrame[Open, Close, Dividends]], wanted: dict[str, Series], deposits: Series, costs: Costs) -> Result(value, deposit, invested, fees, dividend_tax, trades)`; értékek USD-ben.

- [ ] Bukó tesztek: teljesülés a következő nyitón; ex-dátum napján vett papírra nincs osztalék; a költség csökkenti az értéket; a zsebek egyenlően osztják a befizetést; a jövő levágása nem változtatja a múltat.
- [ ] Megvalósítás; a tesztek átmennek; commit.

### 2. feladat: mutatók

**Fájlok:** `src/backtester/metrics.py`, `tests/test_metrics.py`

**Interfészek:** `twr_returns(value, deposit) -> Series`; `performance(returns, rf_annual) -> dict`; `trade_stats(trades) -> dict`; `xirr(flows: Series) -> float`; `geometric_losses(equity, bench, lam=1.5) -> dict`.

- [ ] Bukó tesztek kézzel számolt értékekkel; megvalósítás; a tesztek átmennek; commit.

### 3. feladat: adat és kísérletek

**Fájlok:** `src/backtester/{market,study}.py`, `config/lecture09.yaml`, `tests/test_study.py`

**Interfészek:** `load_market(config, cache_dir) -> Market(bars, eurusd, tbill)`; `run_study(market, config) -> Study(equity, summary, periods, costs, crosscheck, ...)`, EUR-ban jelentve.

- [ ] Bukó teszt mesterséges piacon (lapos árnál pontosan a költség vész el); megvalósítás; futtatás valós adaton; commit.

### 4. feladat: ábrák, notebookok, PDF

**Fájlok:** `src/backtester/{charts,texts,report}.py`, `templates/report.html.j2`, `homework/lecture-09/{build.py,README.md,README.hu.md}` és a generált `.ipynb` / `.pdf`

- [ ] Egy paranccsal készül mindkét (lefuttatott) notebook és PDF; minden PDF-oldal megtekintése; következtetés a tényleges számokból; commit.
