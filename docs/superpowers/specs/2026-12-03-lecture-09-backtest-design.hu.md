# 9. alkalom házi feladata: portfólió-backtest (rövid terv)

[English version](2026-12-03-lecture-09-backtest-design.md) · Jóváhagyva 2026-12-03 · Határidő 2026-12-10

**Szándék:** egy saját összeállítású portfólió backtestje a 9. alkalom mutatóival; beadandó egy notebook és egy sablonos PDF-riport. A [projekt](../../../specification.hu.md) vékony szelete; a szimulátor és a mutatók az M2-ben újrahasznosulnak.

**Nem cél:** időpont szerinti univerzum (M1), egész darabok, TBSZ-szabályok, paraméteroptimalizálás, éles kereskedés.

## Döntések

- Portfólió: MSFT, AAPL, JNJ, PG, KO, JPM, V, HD, XOM, NEE. Adat: Yahoo Finance, 2015 bemelegítés, értékelés 2016-01-01 és 2026-11-30 között.
- Havonta az első kereskedési napon fix 100 000 Ft, 10 egyenlő, papíronkénti zsebre osztva; törtrészvény; nincs újrasúlyozás; a piacon kívüli zseb készpénzt tart.
- Stratégiák: vedd meg és tartsd, EMA 12/26, SMA 50/200, RSI 14 (belépés < 30, kilépés > 70). Jel a záróárból, teljesülés a következő nyitón.
- Költségek: devizaváltás 0,5% minden vételnél, eladásnál és osztaléknál, csúszás 0,05%, jutalék 0, osztalékadó 30%. A számla szimulációja euróban folyik; a pihenő készpénz euró és nem kamatozik.
- Hozzáadva 2026-12-03, második költségmodell egymás mellett (IBKR): devizaváltás 0,03%, megbízásonként 0,35 USD, havonta legalább 2000 Ft, amelybe a megbízási díjak beleszámítanak; a részvénystratégiákra, a SPY-ra és a T-billre vonatkozik, a HU gov-ra nem. Az ábrák és a többi táblázat az XTB-jellegű modellt használja.
- Benchmarkok: havonta vett SPY azonos költségekkel; 13 hetes amerikai kincstárjegy (^IRX).
- Hozzáadva 2026-12-03, `HU gov`: a pénz eleve forintban van, ezért minden befizetés váltási díj nélkül kerül az utolsó napon lejáró állampapírba; a hozam az előző hónapvégi MNB/ÁKK referenciagörbéből rögzítve (`data/mnb_benchmark_yields.xls`), interpolálva; egy évig egyszerű, felette kamatos; euróban EURHUF=X árfolyamon értékelve, átárazás nélkül.
- A jelentés devizaneme EUR (EURUSD=X). In-sample 2016–2021, out-of-sample 2022–2026 (nincs illesztett paraméter, a tanfolyami alapértékek).
- Mutatók az idősúlyozott hozamokon: CAGR, volatilitás, Sharpe, Sortino, max. visszaesés és hossza, Calmar, win rate, profit factor, ügyletszám, kitettség, XIRR, három geometrikus veszteség (lambda 1,5, N-nel osztva).
- Pluszok: költségérzékenység; egy papíron összevetés a Backtesting.py-jal.
- Kimenet: magyar és angol notebook elmentett eredményekkel; magyar és angol PDF egyetlen HTML-sablonból, fej nélküli Edge-dzsel nyomtatva.

## Megközelítések

| Megközelítés | Mérlegelés | Döntés |
|---|---|---|
| Saját vékony szimulátor | valódi portfólió befizetésekkel, újrahasznosítható; tesztelni kell | ezt választottuk |
| Backtesting.py papíronként | tanfolyami eszköz, gyors; nincs közös készpénz és befizetés | csak ellenőrzésre |
| Előbb M1 és M2 | teljes; egy héten belül túl kockázatos | elvetve |

**A riportban kimondandó korlát:** a tíz papírt mai tudással választottuk (túlélési torzítás).
