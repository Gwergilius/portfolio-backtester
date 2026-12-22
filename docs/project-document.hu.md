<!-- Hyperlinks -->
[en]: project-document.md
[spec]: ../specification.hu.md
[readme]: ../README.hu.md
[plan-m1]: superpowers/plans/2026-12-03-m1-data-and-universe.hu.md
[hw9]: ../homework/lecture-09/README.hu.md
[hw9-report]: ../homework/lecture-09/report.hu.pdf
[hw9-config]: ../config/lecture09.yaml
[hw10]: ../homework/lecture-10/README.hu.md
[hw10-report]: ../homework/lecture-10/report.hu.pdf
[hw10-config]: ../config/lecture10.yaml
[partner]: ../data/partner_reference_holdings.csv
[partner-summary]: ../data/partner_reference_summary.csv

<!-- Image links -->

# Projektdokumentum: Portfolio backtester

[English version][en]

| | |
|---|---|
| Alapja | 11. előadás, „A saját projekted" (54–57. dia): sablon, ütemezés, következő lépés |
| Állapot kelte | 2026-12-22 |
| Részletes leírás | [Projektspecifikáció][spec] (jóváhagyva 2026-12-03) |
| Rövid állapot | Az M1–M3 kész és riportban összefoglalva ([riport](report.hu.md)); egyetlen változat sem veri az S&P 500 ETF-et, ezért a rendszer paper módban marad. Az M4–M5 nem folytatódik (11. fejezet) |

## 1. Egy mondatban

Ha havonta fix 100 000 Ft-ot fektetek be amerikai részvényekbe, TBSZ-en, az Interactive Brokersnél, melyik szabályrendszer ad költségek és adók után jobb eredményt, mint az állampapír és mint egy S&P 500 indexkövető ETF?

A **benchmark-javaslat** (a dia 3 mondatos receptje szerint):

1. A stratégia amerikai részvényeket vesz havonta, ezért a legegyszerűbb alternatíva ugyanaz a havi befizetés egy S&P 500 ETF-be (**B3**). Ez a valódi léc.
2. Mellé két kockázatmentes viszonyítás: forintból közvetlenül vett magyar állampapír (**B1**), és rövid amerikai kincstárjegy (**B2**). A kettő különbsége megmutatja az árfolyamhatást.
3. Elvetett jelölt: a Nasdaq-100 (QQQ), mert a technológiai túlsúly más kockázat, mint a stratégiáé.

## 2. A projekt hat pillére: hol tartunk

| Pillér | Állapot | Mi van meg | Mi hiányzik |
|---|---|---|---|
| 1. Bemutatkozás | részben | az 5 kérdés vázlata lent (4. fejezet) | a végleges, rövid borítólap |
| 2. Backtest | prototípus kész | 2016–2026 (10+ év), költségekkel, két költségmodellel | a valódi, havonta újraépülő univerzum |
| 3. Benchmark | kész a prototípusban | SPY, 13 hetes T-bill, magyar állampapír, indoklással | indoklás a végső projekt szövegében |
| 4. Befektetési mód | részben | fix havi 100 000 Ft, XIRR és idősúlyozott hozam | egyszeri vs. havi befizetés összevetése nincs |
| 5. Mutatók | kész | mind a hat mutató, a benchmarkra is | a végső stratégiákra újra futtatni |
| 6. Értelmezés | prototípusra kész | kézzel írt következtetések, ellenőrzött állításokkal | a végső stratégiákra megírni |

## 3. A projektsablon hat blokkja (55. dia)

### 3.1 Beállítások

- **Kész (prototípus):** [lecture09.yaml][hw9-config] tartalmazza a tickereket, a benchmarkot, az időszakot (2016-01-01 – 2026-11-30), a költségeket, a havi összeget és az in-sample / out-of-sample határt (2022-01-01). A 10. alkalom beállításai: [lecture10.yaml][hw10-config].
- **Hátra van:** a végső projekt YAML-jébe a stratégiák, kísérletek (döntési gyakoriság, befizetés, darabszám, adókulcs) és a kockázati korlátok (15% / 30%) kerülnek. A `.env` kitöltött kulcsai még nem szükségesek ahhoz, ami eddig kész.

### 3.2 Adat

- **Kész (prototípus):** Yahoo Finance árak és EUR/USD, MNB/ÁKK referenciahozamok kézzel letöltött fájlból (`data/mnb_benchmark_yields.xls`), helyi gyorsítótár a Google Drive-on kívül. A 10. alkalomhoz osztalék- és cash flow-adatok.
- **Hátra van (M1):** az éles adatforrások: Alpaca árak és vállalati események, SEC EDGAR fundamentumok beadási dátummal, időpont szerinti S&P 500 tagság, EKB árfolyamok. A kivezetett papírok árfedettsége az egyik legnagyobb kockázat, ezt M1-ben kell elsőként mérni.

### 3.3 Stratégia

- **Kész (prototípus):** egyetlen jelfüggvény-család négy szabállyal: Buy & Hold, EMA 12/26, SMA 50/200, RSI 30/70 (`src/backtester/signals.py`). A jel a záróárból számolódik, a teljesülés a következő nap nyitóárán, így nincs előretekintés.
- **Hátra van (M2–M4):** a specifikáció hét stratégiája (S1–S7), közös interfésszel, amelyet a backtest és az éles mód ugyanúgy hív. S2 (SMA 50/200) már részben létezik, S5–S7 (Monte Carlo, gépi tanulás, genetikus optimalizálás) még nem.

### 3.4 Eredmények

A prototípus eredménye (10 kézzel választott részvény, 2016–2026, havi 100 000 Ft, XTB-jellegű költségmodell, euróban mérve; [riport][hw9-report]):

| | Buy & Hold | SPY | SMA 50/200 | RSI 30/70 | EMA 12/26 | T-bill | Magyar állampapír |
|---|---|---|---|---|---|---|---|
| Végérték (befizetés: 37 261 €) | 102 106 € | 88 322 € | 67 252 € | 52 645 € | 44 006 € | 45 465 € | 43 297 € |
| CAGR (idősúlyozott) | 16,6% | 13,5% | 9,9% | 6,2% | 3,0% | 2,0% | 1,7% |
| Sharpe | 0,79 | 0,59 | 0,54 | 0,35 | 0,07 | -0,04 | -0,08 |
| Max. visszaesés | -32,1% | -33,2% | -29,8% | -22,6% | -17,0% | -16,3% | -20,6% |

- A három időzítő szabály mind elmaradt a SPY-tól. A Buy & Hold előnye viszont **nem bizonyíték**: a tíz papírt mai tudással választottam (túlélési torzítás). Pontosan ezt a hibát hivatott kiküszöbölni a végső projekt időpont szerinti univerzuma.
- **In-sample / out-of-sample:** 2016–2021 és 2022–2026. A Buy & Hold előnye a SPY-hoz képest 2022 óta alig látszik (11,7% a 11,0%-kal szemben), az EMA 12/26 2022 óta veszteséges. A szabályok paraméterei a tanfolyami alapértékek, nem illesztettem őket az adatra.
- **Költségérzékenység:** a devizaváltási díj 0%-tól 1%-ig változtatva; a gyakori kereskedésű EMA 12/26 459 ügylete 10 999 € költséget vitt el.
- **Két költségmodell:** XTB-jellegű és IBKR (0,03% váltás, 0,35 USD/megbízás, havi legalább 2000 Ft). Havi 100 000 Ft-nál a TBSZ havidíj a befizetés 2%-a, ez a Buy & Hold végértékét kb. 1500 €-val csökkentette.
- **Ellenőrzés:** a saját szimulátor egy részvényre, egyösszegű befektetéssel 112,00%-ot ad, a Backtesting.py 111,99%-ot.
- **10. alkalom, osztalékszűrő** ([riport][hw10-report]): MCD 7/7 (vételi jelölt), KO 4/7 és VZ 3/7 (kiesik). Ez adja a végső projekt „osztalékerő" pontszámának (35%) első működő változatát.

### 3.5 Befektetési mód

- **Döntés:** havi fix befizetés, mert a pénz fizetésből jön. A tankönyvi CAGR rendszeres befizetésnél félrevezető, ezért az **idősúlyozott hozamot** (CAGR, Sharpe stb.) és a **pénzsúlyozott XIRR-t** külön mutatjuk. Ez a prototípusban megvan.
- **Hiányzik:** a 31. dia vizsgálata (egyszeri vs. 12 havi részletes befektetés minden kezdőhónapra). Indokolt döntés kell róla; javaslat: egy rövid kísérlet a végső jelentésben, mert a befizetési ütem nem választható szabadon.

### 3.6 Szöveges rész

- **Kész:** mindkét házi feladat kétnyelvű riportja és notebookja. A következtetések kézzel írt szövegek, a generálás hibával leáll, ha az adat már nem támasztja alá őket.
- **Hátra van:** a 53. dia négy kérdése a végső eredményekre: fő üzenet egy mondatban; mikor működik rosszul (a 2020-as és 2022-es esés külön); mi hiányzik (adó, árfolyam, árrés, adat); mit változtatnék a következő verzióban.

## 4. Az 5 kérdés (a bemutatkozás vázlata)

| Kérdés | Vázlat |
|---|---|
| Ki vagyok, milyen háttérrel? | Informatikus, aki a saját megtakarítását kezeli (a riportok szerint); a végleges szöveget te írd át a saját hátteredre. |
| Motiváció | Olyan szabályrendszert szeretnék, amelyet havonta valóban használok: TBSZ-en, IBKR-nél, törtrészvénnyel, a magyar költségekkel és adókkal. |
| Legfontosabb eredmények | Teszt évek 2020–2025: az alapeset +23,9%, a SPY +96,2%; 2026 (egyszer futtatva): +8,4%, a SPY +8,3%. A 10%-os trailing stop viszi a legtöbb hozamot; egyik súlyozási módszer sem veri egyértelműen az 1/N-t. Részletek a [riportban](report.hu.md). |
| Benchmark és indoklás | S&P 500 ETF havi vétellel (a valódi léc), mellette magyar állampapír és amerikai kincstárjegy; a QQQ-t a technológiai túlsúly miatt elvetettem. |
| Várható eredmény | Tartomány, nem ígéret: a specifikáció szerint az is használható eredmény, ha egyik stratégia sem veri az ETF-et. |

## 5. A javasolt ütemezés (56. dia) és a mi helyzetünk

| Lépés | Mi legyen kész | Állapot |
|---|---|---|
| 1 | Ötlet egy mondatban + benchmark-javaslat | **kész** (1. fejezet) |
| 2 | Szabályok leírva, adat letöltve | **részben**: a szabályok le vannak írva a [specifikációban][spec]; az adat csak a prototípus tíz részvényére és a benchmarkokra van letöltve |
| 3 | Első backtest + a hat mutató | **kész a prototípusra**; a végső univerzumra M2-ben |
| 4 | Benchmark-összevetés, in-sample / out-of-sample | **kész a prototípusra**; a végső projektben walk-forward (2017–2025) és zárt teszt (2026) |
| 5 | Szöveges rész, korlátok, végső ellenőrzőlista | **hátra van** |

### Mérföldkövek (a specifikációból)

| # | Tartalom | Állapot |
|---|---|---|
| M1 | Adatok és időpont szerinti univerzum | **kész** (beolvasztva, PR #1); eredmények a README-ben |
| M2 | Szimulátor, S1, benchmarkok, mutatók | **kész** (PR #3): P1, P0, P1-D, B1–B3 és R1 az M1 univerzumon; eredmények a README-ben |
| M3 | Súlyozási módszerek, kísérletek, riport | **kész** a `feature/m3-weighting-and-report` ágon (még nincs beolvasztva): hat módszer és a kiválasztási szabály, 22+7 változat, [riport](report.hu.md) |
| M4 | S5, S6, S7; ötletek: félévenkénti újrakalibrálás keresztbe a súlyozással, induló tőke 1/5/10 M Ft, tesztidőszak 2012-ig (specifikáció, 13. fejezet) | nem folytatódik (11. fejezet) |
| M5 | Éles mód (jelzés, Alpaca paper) | nem folytatódik (11. fejezet) |

Vizsgára a specifikáció szerint M1–M3 és az M4-ből legalább egy stratégia elég.

## 6. Ellenőrzőlista (7. dia)

| Szempont | Állapot |
|---|---|
| Az ötlet egy mondatban megfogalmazható | igen |
| A szabályok pontosak, más is újra tudja építeni | igen (specifikáció) |
| Legalább 5, lehetőleg 10+ év adat | igen (2016–2026) |
| Indokolt benchmark, ugyanarra az időszakra | igen a prototípusban; a végső szövegben még le kell írni |
| A költségek benne vannak az eredményben | igen (két költségmodell, érzékenységvizsgálat) |
| Mind a hat mutató megvan, a benchmarkra is | igen |
| Out-of-sample vagy érzékenységi vizsgálat | igen (2022 határ, költségérzékenység); walk-forward még nincs |
| „Mikor működik rosszul?" rész | részben (prototípus); a végső eredményekre hátra van |

## 7. A végső projekt öt csapdája

| Csapda | Védekezés a tervben | Állapot |
|---|---|---|
| Előretekintés | a motor csak az addigi adatot adja a stratégiának; teljesülés másnap nyitáron; fundamentum a beadás utáni naptól | a prototípusban megvan, automatikus teszt az M2-ben készül |
| Túlélési torzítás | időpont szerinti S&P 500 tagság, a kivezetett papírok számának közlése | **a legnagyobb nyitott pont (M1)**; a prototípus ezt még megsérti, és ezt a riport ki is mondja |
| Túlillesztés | paraméter csak tanító adaton, zárt teszt, változatszám közlése | tervezett (M4) |
| Költségek hiánya | IBKR- és XTB-jellegű modell, TBSZ havidíj, váltás, osztalékadó | megvan |
| Rövid minta, egyetlen rezsim | 10+ év, a 2020-as és 2022-es esés külön | az időszak megvan, a külön bemutatás hátra van |

## 8. Műszaki állapot

- **Kód:** `src/backtester/`, kb. 2000 sor Python (adat, jelek, szimulátor, mutatók, táblázatok, ábrák, riport, osztalékszűrő).
- **Tesztek:** 472 teszt, mind sikeres (2026-12-22-i futtatás, pytest).
- **Repó:** privát GitHub-repó; a 9. és 10. alkalom, az M1 és az M2 a `main` ágon van; az M3 a `feature/m3-weighting-and-report` ágon, még nincs beolvasztva.
- **Dokumentáció:** minden dokumentum angolul és magyarul is megvan ([README][readme]).
- **Nyitott, még le nem zárt kérdések a specifikációban:** az IBKR TBSZ-en vehető-e törtrészvény, az aktuális díjak és az osztalék-levonás tényleges mértéke. Éles indulás előtt ezeket az IBKR-től meg kell erősíteni. A TBSZ-t javasolt 2027 januárjában nyitni.

## 9. Következő lépések

1. **Az M3 ág beolvasztása** a `main` ágba, és a záró bemutató leadása ([diák és jegyzetek](presentation/final-2026-12-22.hu.md)).
2. **Nyitott kérdések éles pénz előtt:** törtrészvény az IBKR TBSZ-en, aktuális díjak és az osztalék-levonás tényleges mértéke (8. fejezet). A terv az S&P 500 ETF, nem a részvényportfólió.
3. Az M4 és az M5 nem folytatódik (11. fejezet).

## 10. Finomítások (2026-12-17)

A megrendelői kör finomításai és a partner riportja ([tartott papírok][partner], [összesítő][partner-summary]) alapján. A specifikációt a 10.6 döntései alapján átírtam (2026-12-17); a 10.3 az eredeti ellentmondásokat mutatja.

### 10.1 A finomítások (a sorszámozás az eredeti: a 3. pont nincs, a 6. az 5. előtt áll)

| # | Finomítás | Következmény |
|---|---|---|
| 1 | A partner portfóliója referencia: mennyivel erősebb vagy gyengébb a miénknél és az 1 éves magyar DKJ-nál | új benchmark (R1) és a DKJ lejárata 3 hónapról 1 évre változik (B1) |
| 2 | A saját portfólió részvényeinek súlyát a 12. előadás módszereivel határozzuk meg | súlyozási lépés a stratégia előtt |
| 4 | Stratégia: Buy & Hold csúszó (trailing) stop loss védelemmel | a stop-loss alapból nincs a specifikációban |
| 4.a | Szükség esetén extra vétel és eladás a részvényarányok fenntartására | újrasúlyozás; a specifikáció kényszereladást tiltott |
| 6 | Indulás 1 millió Ft-tal | egyszeri induló befizetés |
| 5 | Havonta +100 000 Ft | változatlan a specifikációhoz képest |

### 10.2 Mit tartalmaz a partner riportja

- **Egy pillanatfelvétel, nem egy éves lefutás:** 2026-12-15-i záróárakkal 20 pozíció (köztük egy Nasdaq-100 ETF és egy S&P tech ETF), értékpapírok 13 430,88 €, készpénz 8,20 €, összvagyon 13 439,08 €. Az év eleji összvagyon 13 581,96 €, a különbség -1,05%.
- **Ez nem hozam**, mert a szerződés rendszeres megtakarítás (kezdete 2025-11-06): az év közbeni befizetések nem látszanak. A riportból tehát a hozam nem számolható.
- **A súlyok közel egyenlők:** 2,4% (Netflix) és 8,5% (ETF) között, vagyis nagyjából 1/N jellegű, erősen technológiai és amerikai.
- **Személyes adat:** az eredeti PDF egy magánszemély nevét és címét tartalmazza. Ezért a repóba csak a személyes adatoktól mentes CSV-k kerültek (`data/partner_reference_*.csv`), a PDF nem.

**Javasolt módszer a hozzávetőleges összevetéshez (R1):** a riport 20 papírját a mai súlyaikkal fix portfólióként játszuk vissza ugyanarra az időszakra, ugyanazzal az 1 M Ft + havi 100 000 Ft befizetési ütemmel és költségmodellel. Így a három portfólió és a DKJ azonos feltételekkel hasonlítható. A partner tényleges hozama ettől eltérhet, ezt ki kell mondani. Ha megvan a tényleges tranzakciós lista (vételek dátuma és összege), az R1 pontosítható.

### 10.3 Ellentmondás a jóváhagyott specifikációval

| Téma | Specifikáció | Finomítás |
|---|---|---|
| Stop-loss | alapból nincs, kísérleti paraméter | a stratégia része |
| Eladás | csak a stratégia szabálya szerint; felértékelődés miatt nincs kényszereladás | az arányok fenntartásához eladás is lehet |
| Súlyozás | jelöltenként a készpénz harmada | a 12. előadás módszerei |
| Induló tőke | nincs, csak havi befizetés | 1 M Ft induló befizetés |
| Univerzum | havonta újraépülő, időpont szerinti | egy fix, névvel megadott portfólió (?) |
| Benchmark B1 | 3 havi DKJ | 1 éves DKJ |

### 10.4 Kérdések, amelyeket el kell dönteni

1. **A részvénylista:** fix lista (például a prototípus tíz részvénye, vagy a specifikáció szűrőjével a kezdőnapra kiválasztott lista), vagy a havi univerzum marad? Javaslat: a lista a kezdőnap előtti adatból, a specifikáció szűrőjével készüljön, hogy ne legyen előretekintés. A mai tudással választott lista torzít.
2. **Az időszak:** az „elmúlt egy év" legyen a zárt teszt (2026), a súlyok pedig csak a korábbi (tanító) adatból készüljenek. Ez egybevág a specifikáció 2026-os zárt tesztjével. A partner rövid történetű papírjai (például Kaspi, Coupang, Universal Music) miatt a közös szakasz rövidebb is lehet.
3. **A súlymódszer:** a 12. előadás szerint az 1/N mérce, a bonyolultabbnak ezt kell megvernie out-of-sample. Jelöltek: 1/N, inverz volatilitás, HRP, minimum variancia, max Sharpe 25%-os súlykorláttal, Michaud, Black–Litterman. A választás a tanító szakasz alapján dönthető, előre nem. A súlyok egyszer készülnek, vagy évente újraoptimalizálunk?
4. **A trailing stop:** hány százalékos (javaslat: 15%, 20%, 25% a tanító szakaszon összehasonlítva), a csúcsárhoz vagy a vételi árhoz képest, és mi történik utána: készpénz a következő havi befizetésig, vagy azonnali újrabelépés? Az összehasonlításhoz stop nélküli Buy & Hold is kell.
5. **Az újrasúlyozás szabálya:** javaslat: előbb a havi befizetésből vásárolunk az alulsúlyozott papírokból, és csak akkor adunk el, ha egy súly a célhoz képest egy sávnál (például ±5 százalékpont) jobban eltér. Így az eladás ritka és olcsóbb, a TBSZ-en pedig adómentes. A stop által eladott papír helyére a cél súly szerint vásárlunk.
6. **Költség:** az IBKR TBSZ modell marad. Az 1 M Ft-os induló vétel a havidíjat kevésbé terheli, mint a 100 000 Ft-os havi befizetés.

### 10.5 Hatás az ütemezésre

A finomított kérdés szűkebb és gyorsabban megválaszolható, mint a hét stratégia (S1–S7). Javaslat: ez legyen az első végig vitt szelet, a prototípus szimulátorára építve (induló befizetés, trailing stop, célsúlyos újrasúlyozás, R1 és 1 éves DKJ benchmark). Az S2–S7 és az M5 (éles mód) erre épülhet. A javaslatokat elfogadtad, a specifikáció átírva.

### 10.6 Döntések (2026-12-17)

- A 10.4 javaslatai elfogadva, kivéve az alábbi pontosításokat.
- **R1:** a partner riportjában évközben nem volt befizetés, a kezdeti összeg egész évben dolgozott. Így a -1,05% valódi összhozam (EUR), és a P1-A (1 M Ft, befizetés nélkül) futással hasonlítható.
- **Újrakalibrálás:** az összetétel és a súlyok **évente** számolódnak újra (nem havonta, nem negyedévente).
- **Trailing stop:** **10%** (hosszú távú, stabil részvények); a 5/15/20% csak érzékenységi kísérlet.
- **Újrasúlyozási sáv:** a javasolt ±5 százalékpont helyett a célsúly ±25%-a (relatív), mert 20–30 papírnál az 5 pont sosem teljesülne.
- **Vizsgára elégséges:** M1–M3 (az M4 már opcionális bővítés).

## 11. Eredmény és döntés az M3 után (2026-12-22)

- **Eredmény:** a teszt években az alapeset +23,9%-ot hozott, az S&P 500 ETF (B3) +96,2%-ot; a 2026-os held-out évben +8,4% a +8,3% ellen. A specifikáció éles indulási feltételei szerint egyetlen változat sem alkalmas ([riport](report.hu.md)).
- **Miért nem meglepő:** egy részvényportfólió optimalizálása (kiválasztás, súlyozás, stop) lényegében egy index újraépítési kísérlete, amit az indexszolgáltatók jobban és olcsóbban csinálnak. A súlyozási módszerek nem segítettek, a stop pedig a visszaesésekben eladott, és a pénz egy része tétlen maradt.
- **Döntés:** az M4 (kiegészítő stratégiák, kísérletek) és az M5 (éles mód) **nem folytatódik**. A pénz az ETF-be megy. A specifikáció 13. fejezetének ötletei dokumentálva maradnak, ütemezés nélkül.
- **Ami értékes marad:** az időpont szerinti univerzum, a költségtudatos szimulátor és az egységes mérőkód. Ezekkel bármely más portfólió, például egy alapkezelőé is mérhető ugyanazzal a mércével (a projekt második motivációja).

> Ez a dokumentum tanulási projekt állapotleírása, nem befektetési vagy adótanácsadás.
