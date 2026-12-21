<!-- Hivatkozások -->
[en]: report.md
[spec]: ../specification.hu.md
[readme]: ../README.hu.md
[plan-m3]: superpowers/plans/2026-12-21-m3-weighting-and-report.hu.md

<!-- Képhivatkozások -->
[fig-equity]: figures/m3_equity_test.png
[fig-drawdown]: figures/m3_drawdown_test.png
[fig-weighting]: figures/m3_sensitivity_test_weighting.png
[fig-stop]: figures/m3_sensitivity_test_stop.png
[fig-recalibration]: figures/m3_sensitivity_test_recalibration.png
[fig-deposit]: figures/m3_sensitivity_test_deposit.png
[fig-heldout]: figures/m3_equity_heldout.png

[English version][en]

# Riport: megveri-e az indexet egy minőségi-osztalékos portfólió trailing stoppal?

A szakaszok a [specifikáció][spec] leadandóját követik (kérdés, módszer, eredmények, korlátok, következtetés). Terv: [M3][plan-m3]; parancsok és megjegyzések: [README][readme].

## Kérdés

Egy magánbefektető 1 M Ft-ot tart egy IBKR TBSZ számlán (havi befizetés nélkül). Minden évben kiválasztunk kb. 30 amerikai részvényt minőségi, értékelési és osztalék-pontszámok alapján. Megveri-e ez a portfólió, 10%-os trailing stoppal és 25%-os újrasúlyozási sávval vezetve, költségek, adók és árfolyamhatások után a (B1) magyar diszkont kincstárjegyet, a (B2) 3 hónapos USD kincstárjegyet és mindenekelőtt a (B3) S&P 500 ETF-et (SPY)? És javít-e bármelyik súlyozási módszer (inverz volatilitás, HRP, minimum variancia, max Sharpe, Michaud) az egyenlő súlyokhoz (1/N) képest?

## Módszer

- **Adat és univerzum:** az M1 időpont szerinti univerzum (EDGAR fundamentumok, splitre igazított árak, osztalékok); havonta egy lista, januári újrakalibrálás. A backtestek az EDGAR-ra támaszkodnak, mert historikus adat csak ott van.
- **Szimulátor (M2):** napi, többdevizás főkönyv; a döntés a záráson, a teljesülés a következő nyitáson 0,05% csúszással (feltevés); IBKR jutalék, 0,03% váltási díj, 2000 Ft havi TBSZ-díj, 30% osztalékadó-levonás; EUR-ban számolva.
- **Súlyozás (M3):** a döntés napja előtt ismert utolsó 3 év napi hozamaiból, 15%-os korláttal papíronként. **Kiválasztási szabály:** az ablak utolsó éve belső teszt; egy módszert csak akkor használunk, ha ott a Sharpe-ja megveri az 1/N-t, különben 1/N. Az alapeset ezt a szabályt használja. A szabály sosem látja a teszt időszakot.
- **Kísérletek:** egyszerre egy dimenzió az alapeset körül (súlyozás, stop, újrakalibrálási periódus, sáv, befizetés, egész részvény, osztalékadó): 22 változat a tesztéveken és 7 a held-out éven, összesen 29 futás, többszörös tesztelési korrekció nélkül.
- **Időszakok:** tesztévek 2020-01-02 – 2025-12-31 egy folytonos futásban; held-out év 2026-01-02 – 2026-12-15, egyszer futtatva, miután az alapesetet a tesztéveken befagyasztottuk.
- **Mutatók:** idősúlyozott összhozam, XIRR, Sharpe, legnagyobb visszaesés, díjak, átlagos készpénzarány; minden futásra és benchmarkra ugyanazok a függvények számolják.

## Eredmények

### Tesztévek 2020–2025

A B3 (SPY) **+96,2%**-ot hozott (XIRR 11,9%, legnagyobb visszaesés -33,4%). Semmi nem verte meg.

![Egy egység növekedése súlyozási módszerenként és a B3][fig-equity]

![Visszaesés][fig-drawdown]

| Változat (tesztévek) | Összhozam | XIRR | Sharpe | Legnagyobb visszaesés | Átl. készpénz |
|---|---:|---:|---:|---:|---:|
| Alap (kiválasztási szabály, 10% stop) | 23,90% | 3,64% | 0,055 | -27,40% | 17,2% |
| 1/N | 24,56% | 3,73% | 0,059 | -27,39% | 16,8% |
| Inverz volatilitás | 22,30% | 3,41% | 0,042 | -26,06% | 15,6% |
| HRP | 14,75% | 2,32% | -0,026 | -24,57% | 15,4% |
| Minimum variancia | 26,43% | 3,99% | 0,085 | -22,41% | 17,6% |
| Max Sharpe | 5,84% | 0,95% | -0,104 | -34,68% | 20,3% |
| Michaud | 8,53% | 1,37% | -0,084 | -27,83% | 16,4% |

A 22 változat teljes táblája az `output/m3/report_tables.hu.md` fájlban van (a `python -m backtester.cli report --folder output/m3` állítja elő).

**Súlyozás.** Egyik módszer sem javított egyértelműen az 1/N-en. A minimum variancia kicsit jobb volt (+1,9 pont, kisebb visszaesés, és kb. 190 EUR-val alacsonyabb díj, 751 helyett 312 ügylettel); a HRP, a max Sharpe és a Michaud rosszabb volt. A kiválasztási szabály 2021-ben a max Sharpe-ot, 2022-ben a HRP-t választotta, mindkettő veszített utána, a másik négy évben az 1/N-t; a szabály eredménye (23,90%) így kicsit az egyszerű 1/N (24,56%) alatt van. Egyéves belső teszt túl rövid a módszerek megkülönböztetéséhez.

![Összhozam súlyozási módszerenként][fig-weighting]

**Trailing stop.** Ez a legfontosabb dimenzió, és az eredmény lejtő, nem fennsík: 5% stop +0,2%, 10% +23,9%, 15% +31,7%, 20% +56,1%, stop nélkül +60,0% a kiválasztási szabály mellett (sima 1/N-nel a README P0 oszlopa +71,6%). Minél szorosabb a stop, annál több az ügylet (5%: 881 EUR díj) és annál több a készpénzben álló pénz (5%: 36%). A stop a legnagyobb visszaesést csak -33%-ról -24% (5% stop) és -27% (a 10%-os alap) közé csökkentette.

![Összhozam trailing stop szerint][fig-stop]

**További dimenziók.**
- Újrakalibrálás 6 havonta +12,9%, évente +23,9%, kétévente +27,5%: ez a sorrend a kiválasztási szabályból jön, nem a gyakoriságból. A 6 hónapos változatban a szabály a 12 újrakalibrálásból 6-nál az 1/N-től eltérő módszert választott (háromszor max Sharpe, egyszer HRP, minimum variancia, inverz volatilitás), és ezek a döntések rosszabbul teljesítettek; a változat kevesebbet is kereskedett (629 ügylet 703 ellenében), így nem a költség az ok. Utólag, rögzített 1/N-nel újrafuttatva (ellenőrzés, nem része a 22 változatnak, és semmilyen döntés nem épül rá) az eredmény 6 hónap +28,8%, 1 év +24,6%, 2 év +27,4% (stop nélkül +79,2%, +71,6%, +87,5%): nincs mintázat, a különbségek zajnagyságúak.
- Sáv: nincs +25,3%, 10% +21,7%, 25% +23,9%, 50% +25,0%: nincs következtetésre érdemes hatás.
- Havi befizetés (50–400 ezer Ft): +29,6%-tól +26,9%-ig összhozam (idősúlyozott), szinte lapos; az átlagos készpénzarány 17%-ról 24%-ra nő, mert a havi legfeljebb 3 vétel korlátozza a befizetés befektetésének sebességét. A befizetéses és az adós változatokat olyan SPY-futással vetjük össze, amelynek ugyanaz a befizetése és adója, így a saját SPY-jukhoz képest a befizetéses változatok 75.3–84.1 ponttal maradnak le.
- Csak egész részvény: **-5,3%**, a pénz 71%-a tétlen (a vételek és az eladások is egész valós részvényben, splitek között is számolva). Papíronként kb. 100 USD-nál egy 1 M Ft-os számlán sok részvény megfizethetetlen; ekkora méretnél a törtrészvény nélkülözhetetlen.
- 15% osztalékadó 30% helyett: +25,9% (+2 pont).

![Összhozam újrakalibrálási periódus szerint][fig-recalibration]

![Összhozam havi befizetés szerint][fig-deposit]

### Held-out év 2026

A B3 +8,29%-ot hozott (XIRR 8,76%, legnagyobb visszaesés -9,96%); a partner kimutatása -1,05%. Egy év egy piaci rezsimben: példa, nem bizonyíték.

![Held-out év][fig-heldout]

| Változat (held-out év) | Összhozam | XIRR | Sharpe | Legnagyobb visszaesés |
|---|---:|---:|---:|---:|
| Alap (a szabály az 1/N-t választotta) | 8,38% | 8,86% | 0,412 | -5,15% |
| Inverz volatilitás | 11,25% | 11,90% | 0,654 | -5,47% |
| HRP | 13,10% | 13,87% | 0,779 | -7,16% |
| Minimum variancia | 21,11% | 22,39% | 1,451 | -5,99% |
| Max Sharpe | 9,09% | 9,61% | 0,411 | -6,11% |
| Michaud | 11,64% | 12,31% | 0,658 | -5,66% |

A módszerek sorrendje a tesztévek ellentéte: a HRP, a Michaud és a max Sharpe 2026-ban jobb volt az 1/N-nél, 2020–2025-ben rosszabb. Ez várható, ha a módszerek közti különbségek nagyrészt zajok. A held-out év nem indokolja az alapeset utólagos cseréjét, és nem is ez alapján döntöttünk.

## Korlátok

- **Az alapeset egyetlen lényeges időszakban sem verte meg az indexet:** a B3 +96%-ot hozott +24% ellenében a tesztéveken; 2026-ban az alapeset 0,1 ponton belül egyezik a B3-mal.
- **29 változatot** próbáltunk ki két időszakon többszörös tesztelési korrekció nélkül; egy jól kinéző cella (például a minimum variancia 2026-ban) véletlenül is várható.
- **A held-out év egy év egy rezsimben.**
- **A számla kicsi:** a 2000 Ft-os havi TBSZ-díj, a jutalékok és az egész részvényes hatások nagyon nyomnak; nagyobb számlánál az eredmény más lenne.
- **Feltevések:** csúszás 0,05%; Yahoo az FX-hez és a 3 hónapos kincstárjegyhez (a kiszolgált ECB-fájl elavult volt, a FRED megtagadta a letöltést); a B1 az MNB hozamfájlt használja az ÁKK referenciahozam helyett; a B2 a diszkontrátát írja jóvá 360 napos alapon; az R1 ticker-megfeleltetés vázlat ETF-helyettesítőkkel.
- **Univerzum-lefedettség:** az M1-nek ismert hiányai vannak; az adat nélküli papírok készpénz maradnak, és a figyelmeztetésekben szerepelnek.
- **A max Sharpe és a Michaud csökkentett kockázatmentes rátát használ:** a specifikáció minden becsült hozam alatti rátát kér, és kb. 30 papírnál a legalacsonyabb 3 éves átlag általában erősen negatív, ezért a rátát ez a minimum (mínusz 0,1 pont) helyettesíti a kincstárjegy-hozam helyett. E két sor így inkább a minimum varianciához hasonló portfóliót ír le, mint a tankönyvi érintési portfóliót. Más olvasat (a rátát csak akkor csökkenteni, ha a legmagasabb becsült hozamot meghaladja) megváltoztatná ezeket a sorokat és a 2021-es választást; nem alkalmaztuk, mert a held-out év addigra már lefutott.
- **Az egész részvényes változat pesszimista:** az a papír, amelynek kerete egy részvénynél kevesebbet vesz, kimarad, és nincs helyettesítő papír vagy egyrészvényes vétel, ezért a pénz 71%-a tétlen maradt. Azt mutatja, hogy ekkora számlánál a törtrészvény számít, nem azt, mekkora a veszteség egy okosabb egész-részvény szabállyal.
- **Nincs statisztikai teszt** a különbségekre; 6 évnyi adattal a Sharpe-ok nagyon bizonytalanok.

## Következtetés

A tesztéveken a befektetési ötlet (minőségi-osztalékos portfólió 10%-os trailing stoppal) a SPY hozamának nagyjából egynegyedét hozta. Ennek fő oka a stop: leesésnél elad, később visszavesz, ügyletet költ, és a pénz 17%-át tétlenül hagyja; a szélesítése vagy elhagyása mozgatta a legtöbbet a hozamon, de stop nélkül is messze a SPY alatt maradt a portfólió. A súlyozási módszerek nem adtak robusztus javulást az 1/N-hez képest: a kiválasztási szabály döntései veszítettek, a held-out év pedig fordított sorrendbe rakta a módszereket. A specifikáció éles indítási feltételei szerint (a B1-et és a B3-at költségek után megverni a tesztéveken és a held-out teszten) **egyik változat sem felel meg**; a pénz az ETF-be megy, a rendszer pedig paper módban fut tovább. A munka értéke a módszer: időpont szerinti univerzum, költségtudatos szimulátor, mindenre egyetlen mutatókód és őszinte számvetés arról, mit próbáltunk ki.

## Leadandók ellenőrzőlistája

- Forráskód futtatási útmutatóval: [README][readme].
- Összefoglaló riport (kérdés, módszer, eredmények, korlátok, következtetés): ez a dokumentum.
- Összehasonlító táblák és ábrák a 2026-os held-out teszttel: fent és az `output/m3` mappában.
