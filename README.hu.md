<!-- Hyperlinks -->
[spec]: specification.hu.md
[plan-m1]: docs/superpowers/plans/2026-12-03-m1-data-and-universe.hu.md
[plan-m2]: docs/superpowers/plans/2026-12-21-m2-simulator-and-benchmarks.hu.md
[plan-m3]: docs/superpowers/plans/2026-12-21-m3-weighting-and-report.hu.md
[report]: docs/report.hu.md
[readme-en]: README.md
[sp500-repo]: https://github.com/fja05680/sp500
[project-doc]: docs/project-document.hu.md

<!-- Image links -->

# Portfolio backtester

[English version][readme-en]

Havi befektetési stratégiákat hasonlít össze amerikai részvények időpont szerinti univerzumán, állampapírokhoz és egy indexkövető ETF-hez mérve, a magyar tartós befektetési számla (TBSZ) költségeivel és adóival.

**Állapot:** a 9. alkalom házi feladatának backtestje elkészült ([házi feladat](homework/lecture-09/README.hu.md)), és a 10. alkalom osztalékszűrője is ([házi feladat](homework/lecture-10/README.hu.md)); az M1 univerzum, az M2 szimulátor, benchmarkok és mutatók, valamint az M3 súlyozási módszerek, kísérletek és a [riport][report] elkészültek (eredmények lent).

## Dokumentumok

- [Projektdokumentum (állapot, ütemezés)][project-doc]
- [Projektspecifikáció][spec]
- [M1 megvalósítási terv: adatok és univerzum][plan-m1]
- [M2 megvalósítási terv: szimulátor, benchmarkok, mutatók][plan-m2]

## Beállítás

Másold a `.env.template` fájlt `.env` néven, és töltsd ki a helyőrzőket:

```powershell
Copy-Item .env.template .env
```

A `.env` nem kerül be a verziókezelésbe.

## Adatellenőrzések

Az S&P 500 tagságtörténet ([fja05680/sp500][sp500-repo], "Updated" fájl) szúrópróbája, 2026-12-17:

- A `TSLA` 2020-12-01-jén nincs benne, 2021-01-04-én benne van.
- Az `FB` (ma `META`) 2018-01-02-án benne van. A tickerek történeti nevek, ezért az átnevezett ticker a régi nevén szerepel.
- Minden év eleji lista 503-506 tickert tartalmaz (2017-2026).

Az Alpaca ár- és splitellenőrzése (paper számla, SIP feed, nyers árak), 2026-12-17:

- A napi árak 2016-01-04-től indulnak, és nem korrigáltak (az `AAPL` záróára aznap 105,35).
- Splitek: `AAPL` 4,0 (2020-08-31); `NVDA` 4,0 (2021-07-20) és 10,0 (2024-06-10).
- A kivezetett `TWTR`, `ATVI` és `SIVB` árai az utolsó kereskedési napjukon érnek véget (2022-10-27, 2023-10-13, 2023-03-09), így a hiányzó friss ár észlelhető.

Az univerzumépítés kézi ellenőrzése, 2019-01 hónap (döntési nap 2019-01-02), 2026-12-17:

| Cég | TTM nettó eredmény | Saját tőke | Utolsó záró | Összevetve |
|---|---|---|---|---|
| `AMAT` (1. hely) | 3 313 M USD | 6 839 M USD | 32,74 | FY2018 10-K, 2018-12-13-án benyújtva (eredménykimutatás és mérleg); a Yahoo 2018-12-31-i záróára |
| `ROST` (3. hely) | 1 596,5 M USD = FY2017 1 362,8 + 9 hónap 1 145,8 - előző évi 9 hónap 912,0 | 3 187,2 M USD | 83,20 | FY2017 10-K és a 2018-12-12-én benyújtott 10-Q; a Yahoo 2018-12-31-i záróára |

Minden adat egyezik a bejelentésekkel és a második árforrással.

Futtatás: `python -m backtester.cli build-universe --from 2017-01 --to 2026-11 --out output/full` (119 hónap, 60 008 tag-hónap), 2026-12-17. CIK-felülírást még nem adtam hozzá (lásd lent).

| Kizárási kód | Tag-hónap | Arány |
|---|---|---|
| `no_cik` | 6 214 | 10,4% |
| `no_price` | 61 | 0,1% |
| `stale_price` | 0 | 0,0% |
| `missing_data` | 7 232 | 12,1% |
| a négy bármelyike | 13 507 | **22,5%** |

- Évenkénti arány: a `no_cik` 19,6%-ról (2017) 1,7%-ra (2026) csökken; a `missing_data` 11,1%-ról 15,5%-ra nő.
- 25 kiválasztott cég alatti hónap: 0. Minden hónapban legalább 82 jelölt megy át a kemény szűrőkön, az univerzum mindig 30 elemű.
- **Az 5%-os határ túllépve, ezért az M2 döntésre vár.** Két ok:
  1. `no_cik` (132 különböző ticker, például `AES`, `AVB`, `EA`, `EQR`, `BK`, `HOLX`, `MMC`, `K`): az SEC tickerfájlja csak a mai tickereket tartalmazza. Az SEC cégkeresője automatikus kéréseket elutasít, ezért a kivezetett, átnevezett vagy magánkézbe került cégek CIK-jéhez nincs automatikus forrás. A felülírás minden hónapra érvényes, ezért csak olyan átnevezett tickerekre jó, amelyek utódja még benyújt.
  2. `missing_data`: 35%-a `Financials`, 16%-a `Real Estate`, amelyek cash flow kimutatásában nincs beruházási kiadás tag, így a szabad cash flow nem számolható, és a kemény szűrő (FCF > 0) nem alkalmazható. A többi főleg elavult vagy hiányzó adósság-tag.

CIK-felülírások (`config/cik_overrides.csv`, fejléc `ticker,cik,note`), hozzáadva 2026-12-17-én: 130 kivezetett, átnevezett vagy magánkézbe került indexcég tickere, mindegyik CIK-et az EDGAR-ral ellenőriztem (név, SIC, és hogy az éves nettó eredmény lefedi a tagsági időszakot). Egy tickerhez több sor is tartozhat: az első az elsődleges CIK, a többi régebbi vagy utód jogi személy, amelyek adatait egyesíti a rendszer (a döntési nap előtti legkésőbbi bejelentés érvényes; azonos dátumnál az elsődleges nyer). Ez a `WRK` és a `PSKY` esetén él; a `BHGE` egy CIK-es marad, mert a régi Baker Hughes LLC bejelentéseinek címlapja 0 részvényt jelez. Nem feloldható: az `FRC` és az `SBNY` az FDIC-nek jelent, nem az SEC-nek.

A lefedettség újramérve a felülírások és egy Alpaca-osztaléktartalék után (2026-12-17, ugyanaz a 60 008 tag-hónap). A kivezetett tickereknek nincs Yahoo-előzményük, ezért ha a yfinance nem ad, az osztalék az Alpacától jön (előzmény csak 2016-tól, split-korrigálva; oszlop: `dividend_source`: yfinance 54 900, alpaca 4 937 tag-hónap). Ezek a cégek jelöltek maradnak, de a korai hónapokban az előzményigényes osztalékszabályokon alacsonyan pontoznak.

| Kizárási kód | Tag-hónap | Arány | Korábban |
|---|---|---|---|
| `no_cik` | 68 | 0,1% | 10,4% |
| `no_price` | 101 | 0,2% | 0,1% |
| `stale_price` | 2 | 0,0% | 0,0% |
| `missing_data` | 8 282 | 13,8% | 12,1% |
| a négy bármelyike | 8 453 | **14,1%** | 22,5% |

- Évenként: 14,7% (2017), 13,8%, 13,1%, 12,0%, 13,0%, 13,8%, 13,9%, 14,3%, 16,3%, 16,2% (2026). 25 kiválasztott alatti hónap: 0; minden hónapban legalább 90 jelölt megy át a kemény szűrőkön (medián 128).
- **Az 5%-os határ fölött maradtunk.** A teljes hiányt a `missing_data` adja, és az idő során állandó, tehát szerkezeti:
  - `Financials` és `Real Estate` (4 029 tag-hónap, az összes 6,7%-a): nincs beruházási kiadás tag, így az FCF nem számolható. Ha máshol mindent kijavítunk, ez akkor is 5% fölött marad, ezért az FCF-szűrőről e szektorokra döntés kell.
  - Más szektorok (4 253 tag-hónap, 7,1%): elavult adósság-tag (1 302, pl. `VRTX`, `ANET`; nulla adósságnak olvasni nem biztonságos, mert az `F` ugyanígy néz ki), egyedi vagy hiányzó capex-tag (979, pl. `NEE`, `DTE`), csak osztályonkénti részvényszám (238, `V`, `STZ`), valamint olyan cégek, amelyek mai CIK-je új holdingtársaság előzmény nélkül (kb. 450, pl. `XOM`; több CIK-felülírással javítható), illetve valóban új cégek (`GEV`, `SOLV`).


Lefedettség azután, hogy a `Financials` és `Real Estate` szektor szabad cash flow helyett nettó eredményt használ (spec 4.2; 2026-12-17, ugyanaz a 60 008 tag-hónap): `missing_data` 8,5% (volt 13,8%), a négy kód bármelyike **8,8%** (volt 14,1%; az első méréskor 22,5%). Évenként: 10,1% (2017), 9,1%, 8,8%, 7,8%, 7,7%, 8,1%, 8,4%, 8,8%, 9,8%, 9,7% (2026). A kemény szűrőkön átmenő jelöltek száma havonta legalább 91 (medián 134); 25 alatti kiválasztott: nincs. A maradék `missing_data` (5 119): más szektorok 4 253 (elavult adósság-tag 1 302, egyedi vagy hiányzó capex-tag 979, csak osztályonkénti részvényszám 238, új holdingtársaság CIK-je kb. 450, valóban új cégek), `Real Estate` 504, `Financials` 362. **Az 5%-os határ fölött maradtunk**; megjegyzés: a `Real Estate` tag-hónapjainak 91%-a és a `Financials` 67%-a a ROE > 15% szűrőn amúgy is elbukik.

Az előd-szimbólumok (`config/price_predecessors.csv`: APTV←DLPH, WYND←WYN, ANDV←TSO, AABA←YHOO, BHGE←BHI) a ticker-átnevezés előtti árelőzményt pótolják; a `no_price` 0,17%-ról 0,09%-ra csökkent, az összes marad **7,8%**. Döntés (2026-12-17): a 7,8%-ot elfogadjuk az M1 lefedettségeként, becsült adósság-tageket nem vezetünk be, így a bemeneti adatok becslésmentesek maradnak. Nem kezelt: IR és STI (másik cég használja újra a tickert), valóban új kiváltott cégek (CTVA, VLTO, SOLV, Q, FDXF, SATS).

Az átszervezett holdingtársaságok CIK-felülírásai után (a több-CIK összefésülés az elődök bejelentéseit csak az utód első bejelentése előttről tartja meg; 2026-12-17): `missing_data` 7,6%, a négy kód bármelyike **7,8%** (volt 8,8%). Még mindig az 5%-os határ fölött; a maradék főleg elavult adósság-tagek és hiányzó capex-tagek.

## M2 eredmények: szimulátor, benchmarkok, mutatók

Parancs (kell hozzá a `.env`, az M1 univerzumfájlok az `output/full` mappában és a gyorsítótárazott adat):

```powershell
python -m backtester.cli backtest --universe output/full --period test --out output/m2
python -m backtester.cli backtest --universe output/full --period heldout --out output/m2
```

Futtatva 2026-12-21-én. Minden futás 1 000 000 Ft-tal indul, **havi befizetés nélkül** (a specifikáció alapértéke, hogy a befizetések ne torzítsák a hozamokat); a `-D` oszlopok havi 100 000 Ft-ot adnak hozzá. A súlyok 1/N a 15%-os korláttal (az M3 súlyozási módszerei lent következnek). A teljes táblák, minden futás megbízásai és a figyelmeztetések az `output/m2` mappába kerülnek (git figyelmen kívül hagyja). A számítás EUR-ban történik, a táblázat HUF-ot mutat.

**Tesztévek 2020-01-02 – 2025-12-31** (hozam = idősúlyozott, XIRR = pénzsúlyozott, évesítve):

| | P1 (10% stop) | P0 (stop nélkül) | B1 DKJ | B2 USD kincstárjegy | B3 SPY |
|---|---:|---:|---:|---:|---:|
| Végérték, Ft | 1 452 026 | 2 000 327 | 1 325 668 | 1 314 496 | 2 286 807 |
| XIRR | 3,73% | 9,42% | 2,17% | 2,02% | 11,88% |
| Összhozam | 24,56% | 71,59% | 13,72% | 12,76% | 96,16% |
| Legnagyobb visszaesés | -27,39% | -33,07% | -21,46% | -13,58% | -33,40% |
| Átlagos készpénzarány | 16,78% | 0,87% | 0% | 0% | 0,11% |
| Díjak, EUR (jutalék, váltás, TBSZ) | 587,31 | 425,81 | 0 | 0 | 381,75 |

Havi 100 000 Ft-tal (összes befizetés 8,1 M Ft): P1-D 9 588 443, B1-D 10 001 240, B2-D 9 028 713, B3-D 13 495 386 (végérték, Ft); XIRR 3,80%, 5,01%, 2,07%, 13,65%.

**Held-out év 2026-01-02 – 2026-12-15** (egy év, egy piaci rezsim: példa, nem bizonyíték):

| | P1 | P0 | B1 | B2 | B3 | R1 visszajátszás |
|---|---:|---:|---:|---:|---:|---:|
| Végérték, Ft | 1 039 823 | 1 007 962 | 1 057 073 | 1 083 373 | 1 038 919 | 999 133 |
| XIRR | 8,86% | 5,34% | 10,77% | 13,67% | 8,76% | 4,37% |
| Összhozam | 8,38% | 5,06% | 10,18% | 12,92% | 8,29% | 4,14% |
| Legnagyobb visszaesés | -5,15% | -7,21% | -5,10% | -3,29% | -9,96% | -18,86% |

A partner kimutatásának tényleges eredménye -1,05% (EUR, ugyanaz az év). Az R1 oszlop a kimutatás papírjait játssza vissza fix portfólióként a mi költségeinkkel és osztalékainkkal, ezért csak az összhozam összevethető, és a tényleges értéktől való eltérés várt.

Mit mondanak az első számok, és mit nem:

- A 10%-os trailing stop hozamot vitt a tesztévekben (P1 +24,6% a P0 +71,6%-ával szemben): 751 ügylet 91 helyett, és átlagosan a pénz 17%-a állt. A visszaesést csak -33%-ról -27%-ra csökkentette. Egyik sem verte a SPY-t.
- A TBSZ havidíj (2000 Ft) nagy egy 1 M Ft-os számlához képest: hat év alatt kb. 382 EUR csak a B3-nál (a B1 és B2 nem visel díjat).
- Átnézésig ideiglenes: a 0,05%-os csúszás a terv feltevése; az R1 ticker-megfeleltetés (`config/partner_reference_tickers.csv`, ETF-helyettesítőkkel) vázlat, amelyet a felhasználónak kell ellenőriznie; az M2 táblázat 1/N súlyokat használ (az M3 módszerek lent vannak); az M1 univerzum ismert lefedettségi hiányokkal bír (lásd fent az adatellenőrzéseket).
- A specifikációtól eltérő adatforrások: az itt kiszolgált EKB-fájl 2010-ben véget ért, ezért az EUR/USD és EUR/HUF a Yahoo-tól jön; a FRED letöltését elutasította, ezért a 3 havi kincstárjegy-ráta a Yahoo `^IRX`-ből jön; a B1 az ÁKK referenciahozam helyett az MNB hozamfájlt használja. A gyorsítótárazott árak és osztalékok a held-out futáshoz 2026-12-15-ig frissültek (41 ticker); a splitek nem.
- A stoppal eladott papírt a következő döntési napon vesszük vissza, a saját eladási bevételéből; ezek az újravételek nem számítanak bele a havi 3 vétel korlátjába (a felhasználó döntése, a specifikációba beírva).
- A B2 a 3 hónapos kincstárjegy diszkontrátáját írja jóvá 360 napos alapon, ami kissé alulbecsüli a hozamot.
- Figyelmeztetések: a futások nem adtak figyelmeztetést (a `warnings_*.txt` üres).

M2 átvétel (specifikáció 11. fejezet): a kézzel számolt példa egyezik (`tests/test_sim_engine_core.py`), a stop és az újrasúlyozás tesztelt (`tests/test_sim_engine_stop.py`, `tests/test_sim_engine_portfolio.py`), a P1 és a benchmarkok egy táblázatban, azonos mutatókkal szerepelnek.

## M3 eredmények: súlyozási módszerek, kísérletek, riport

Terv: [M3][plan-m3]. Teljes szöveg táblákkal és ábrákkal: a [riport][report].

```powershell
python -m backtester.cli experiments --universe output/full --period test --out output/m3
python -m backtester.cli experiments --universe output/full --period heldout --out output/m3   # egyszer, a tesztévek után
python -m backtester.cli report --folder output/m3
```

Hat súlyozási módszer (1/N, inverz volatilitás, HRP, minimum variancia, max Sharpe, Michaud) az utolsó 3 év hozamaiból, és egy kiválasztási szabály: egy módszert csak akkor használunk, ha az ablak utolsó évén megveri az 1/N-t. 22 változat a tesztéveken (egyszerre egy dimenzió) és 7 a held-out éven.

| Összhozam | Tesztévek 2020–2025 | Held-out év 2026 |
|---|---:|---:|
| Alap (kiválasztási szabály, 10% stop) | 23,90% | 8,38% |
| 1/N | 24,56% | 8,38% |
| Minimum variancia | 26,43% | 21,11% |
| HRP | 14,75% | 13,10% |
| B3 SPY | 96,16% | 8,29% |

- Egyik súlyozási módszer sem verte egyértelműen az 1/N-t; a módszerek sorrendje megfordult a tesztévek és a held-out év között.
- A trailing stop számít a legtöbbet: 5% +0,2%, 10% +23,9%, 20% +56,1%, nincs +60,0% (tesztévek). Csak egész részvény: -3,3% (69% tétlen készpénz ekkora számlánál).
- Egyik változat sem veri a B3-at a tesztéveken, ezért a specifikáció éles indítási feltételei szerint a pénz az ETF-be megy, a rendszer pedig paper módban fut.

## Felelősségkizárás

Tanulási projekt. Nem befektetési vagy adótanácsadás.
