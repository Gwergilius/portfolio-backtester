# Feladatterv: 10. alkalom, osztalékszűrő

[English version][en]

<!-- Links -->
[en]: 2026-12-08-lecture-10-dividend-screen.md
[spec]: ../specs/2026-12-08-lecture-10-dividend-screen-design.hu.md

Alapja: a [specifikáció][spec]. A munka a `feature/lecture-10-dividend-screen` ágon folyik. A szűrők tesztvezérelten készülnek (pytest).

| # | Feladat | Fájlok | Kész, ha |
|---|---|---|---|
| 1 | **Konfiguráció és adatbetöltés:** tickerek, vonatkozási nap, küszöbök; árfolyam, osztalék, cash flow, `^TNX`, S&P-hozam letöltése és gyorsítótárazása (multpl, tartalékként SPY-becslés) | `config/lecture10.yaml`, `src/backtester/dividend_data.py` | a második futás hálózat nélkül ugyanazt adja |
| 2 | **Éves osztalék és DGR:** éves összeg, kivétellista, üres év = 0, 1/3/5 éves DGR | `src/backtester/dividend_screen.py`, `tests/test_dividend_screen.py` | a tesztek lefedik a különleges osztalékot, a kifizetés nélküli évet, a gyakoriságváltást és a diák példáját (1,00 → 1,61 $ ≈ 10%) |
| 3 | **Hét szűrő és minősítés** | ugyanott | minden szűrőre van átmenő, bukó és határeseti teszt |
| 4 | **Ellenőrzés:** MSFT 2026-09-29-i adatokkal a cheatsheet ellen; a három ticker értékeinek szúrópróbája független forrással (céges IR-oldal vagy 10-K) | – | az MSFT 4/7 reprodukálható, az eltérések magyarázata ismert |
| 5 | **Érzékenység és saját küszöb** | `dividend_screen.py` | a 8/9/10%, a saját küszöb és a 60/75/90% táblája elkészül |
| 6 | **Táblák, ábrák, szövegek** (HU, EN); a következtetéseket ellenőrzés védi, mint a 9. alkalomnál | `src/backtester/dividend_report.py`, `templates/dividend_report.html.j2` | a generálás hibával leáll, ha az adat nem támasztja alá a szöveget |
| 7 | **Beadandó generálása** | `homework/lecture-10/` (`build.py`, notebook, PDF, README) | mindkét nyelv elkészül egy parancsból |
| 8 | **Végellenőrzés:** teljes tesztfutás, a PDF oldalankénti átnézése, linkek | – | `pytest` zöld, a PDF olvasható |

Újrahasznosított elemek: `report.write_pdf`, `charts.to_svg`, `market.default_cache_dir`.

**A te teendőid:** a specifikáció jóváhagyása; a kész riport átolvasása (a minősítés indoklása a te beadandód), majd beadás.

**Kockázatok:** a Yahoo cash flow adata rövid, így a 6. szűrő trendje gyenge bizonyíték; a Yahoo sornevei változhatnak (ezt hiányzó mezőnél hibaüzenet jelzi, nem csendes kihagyás).
