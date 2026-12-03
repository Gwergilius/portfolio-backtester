<!-- Hyperlinks -->
[ibkr-tbsz]: https://www.interactivebrokers.ie/hu/accounts/long-term-investment-accounts.php
[ibkr-blog]: https://martincsekzsolt.hu/interactive-brokers-tbsz-szamla/
[ibkr-errors]: https://www.interactivebrokers.com/docs/tws-api/doc/error/codes
[ey-treaty]: https://www.ey.com/hu_hu/insights/workforce/usa-magyar-adoegyezmeny-felmondasa-ii
[alpaca-docs]: https://docs.alpaca.markets/
[edgar-api]: https://www.sec.gov/search-filings/edgar-application-programming-interfaces
[ecb-fx]: https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html
[akk]: https://www.akk.hu/
[fred-tbill]: https://fred.stlouisfed.org/series/DTB3

[spec-en]: specification.md

<!-- Image links -->

# Projektspecifikáció: havi befektetési stratégiák összehasonlítása

[English version][spec-en]

| | |
|---|---|
| Típus | Vizsgaprojekt (Kereskedőrobot-fejlesztés Pythonnal), utána saját használat |
| Dátum | 2026-12-03 |
| Állapot | Jóváhagyva (2026-12-03); bróker XTB helyett IBKR (2026-12-03) |
| Munkacím | Portfolio backtester |

## 1. Cél

**Alapkérdés:** ha havonta fix összeget (alapesetben 100 000 Ft) fektetek be amerikai részvényekbe, TBSZ-en, az Interactive Brokersnél (IBKR), akkor melyik szabályrendszer ad a költségek és adók után jobb eredményt, mint az állampapír és mint egy indexkövető ETF?

A projekt két dolgot ad:

1. **Kutatás (backtest):** több stratégia összehasonlítása azonos feltételekkel.
2. **Használat:** időszakos jelentés arról, mit vegyek vagy adjak el, Alpaca paper trading követéssel és kézi végrehajtással az IBKR-nél.

### Nem célok

- Day trading, scalping, napon belüli adatok.
- Automatikus megbízásadás éles számlán.
- Short pozíció, tőkeáttétel, CFD, opció, kripto.
- Befektetési tanácsadás másoknak.
- Adóbevallás készítése.

### A projekt kudarcot vall, ha

- a backtest olyan adatot használ, ami a döntés időpontjában még nem volt ismert,
- az eredmény költségek nélkül jó, de a valós számlán nem megismételhető,
- ugyanaz a futtatás kétszer más eredményt ad.

**Nem kudarc**, ha egyik stratégia sem veri az ETF-et. Az is használható eredmény: akkor az ETF-et érdemes venni.

## 2. Keretfeltételek

| Téma | Feltétel | Státusz |
|---|---|---|
| Piac | Amerikai részvények (az Alpaca csak ezeket kezeli) | adott |
| Éles bróker | IBKR, TBSZ ([termékoldal][ibkr-tbsz]) | adott; **ellenőrizendő** |
| Paper bróker | Alpaca ([API][alpaca-docs]) | adott |
| Törtrészvény | TBSZ-en is vehető ([blog][ibkr-blog]) | **ellenőrizendő** (egyetlen, másodlagos forrás) |
| Jutalék (amerikai részvény) | lépcsős: 0,0035 USD/db, min. 0,35 USD; fix: 0,005 USD/db, min. 1 USD ([blog][ibkr-blog]) | **ellenőrizendő** |
| TBSZ havidíj | 2000 Ft, a havi jutalék beleszámít; több TBSZ-re együtt egyszer | **ellenőrizendő** |
| Első átvezetés a TBSZ-re | legalább 25 000 Ft | forrás alapján |
| Törtdarabos megbízás API-n | a TWS API elutasítja ([10243-as hiba][ibkr-errors]), kézzel kell beadni | forrás alapján |
| NAV-bejelentés | külföldi brókernél nekem kell, az első befizetéstől 30 napon belül | **ellenőrizendő** |
| Devizaváltás | automatikus váltás kb. 0,03%; a kézi váltásnak minimumdíja van | **ellenőrizendő** (a forrás adatai ellentmondók) |
| Amerikai osztalékadó | 30% levonás, mert az adóegyezmény megszűnt ([EY][ey-treaty]) | **ellenőrizendő** (egyes források 15%-ot írnak) |
| Magyar adó TBSZ-en | 5 év után nincs | forrás alapján |
| TBSZ gyűjtőév | csak a nyitás naptári évében lehet befizetni, ezért évente új számla kell | forrás alapján |

Minden díj és adókulcs konfigurációs paraméter, nem kódba égetett érték.

**Teendő éles indulás előtt:** az IBKR-től megerősíteni, hogy TBSZ-en vehető-e törtrészvény, és ellenőrizni az aktuális díjakat, a TBSZ devizanemét és a tényleges osztalék-levonást. A TBSZ-t érdemes 2027 januárjában megnyitni (decemberi nyitásnál a gyűjtőév heteken belül lejár).

## 3. Befektetési modell

- **Befizetés:** minden hónap első kereskedési napján, alapesetben 100 000 Ft.
- **Törtrészvény:** a vétel összegre szól, nem darabszámra. Egész darabos futás összehasonlításként marad.
- **Díjak:** havonta a jutalékok és a TBSZ havidíj közül a nagyobbat fizetem; a devizaváltás díja ezen felül jön. Havi 100 000 Ft-nál a 2000 Ft a befizetés 2%-a.
- **Kevés megbízás:** döntésenként legfeljebb 3 vétel.
- **Végrehajtás:** a jel a döntési nap záróárából számolódik, a teljesülés a **következő nap nyitóárán**, csúszással.
- **Készpénz:** nem kamatozik (konzervatív feltevés).
- **Devizanem:** a pénz forintban áll rendelkezésre, és a vásárolt eszköz devizájára (USD vagy EUR) kell váltani, váltási költséggel. A magyar állampapírnál nincs váltási költség. A számítás EUR-ban történik, a jelentés HUF-ban is mutatja a végértéket.
- **Árfolyamok:** [EKB referencia-árfolyamok][ecb-fx] (EUR/USD, EUR/HUF).

### Kockázati korlátok (alapértékek, konfigurálhatók)

| Korlát | Érték |
|---|---|
| Egy papír maximális súlya | 15% |
| Egy szektor maximális súlya | 30% |
| Stop-loss | alapból nincs, kísérleti paraméter |

A korlát a vételeket tiltja. Pusztán azért, mert egy pozíció felértékelődött, nincs kényszereladás. Az első 12 hónapban a súlykorlát nem érvényes, mert egy kis portfólió nem tudja betartani.

## 4. Univerzum

### 4.1 Jelölthalmaz

Az S&P 500 **az adott időpontban érvényes** tagsága. A későbbi kiesők is benne vannak a múltbeli hónapokban, a későbbi belépők nincsenek benne. A történeti tagság nyilvános forrásból származik, és szúrópróbával ellenőrizni kell.

### 4.2 Havi kiválasztás

Minden hónap első kereskedési napján, csak az addig nyilvánosságra került adatokból. Egy pénzügyi jelentés adata a **beadás dátumát követő naptól** használható.

**1. Kizáró szűrők**

- legalább 252 napnyi árfolyamadat,
- pozitív 12 havi (TTM) EPS és szabad cash flow,
- ROE > 15%,
- adósság/saját tőke < 100% (a pénzügyi szektorra nem alkalmazzuk, mert ott nem értelmezhető).

**2. Pontozás (0–100)**

| Összetevő | Súly | Tartalom |
|---|---|---|
| Minőség | 35% | ROE, FCF-marzs, eladósodottság |
| Értékeltség | 30% | trailing P/E, trailing PEG, FCF-hozam |
| Osztalékerő | 35% | a 10. alkalom hét szűrője, lásd alább |

**3. Osztalékerő**

1. Legalább 5 éve folyamatos emelés.
2. Nincs korábbi osztalékcsökkentés.
3. A növekedési ütem (DGR) trendje nem romlik.
4. A hozam az S&P 500 hozamának 1,5–5-szöröse.
5. Hozam + várható növekedés (a 3 és 5 éves DGR kisebbike) legalább 9%.
6. Payout az FCF-re 75% alatt és nem emelkedő.
7. A hozam a saját 5 éves átlaga felett van.

Itt a szűrők pontot adnak, nem kizáró feltételek, így osztalékot nem fizető jó cég is bekerülhet. Az egyszeri, különleges osztalékokat ki kell szűrni.

**4. Összeállítás**

A legjobb 30 papír, szektoronként legfeljebb 6. A fölösleges cserélődés ellen egy már bent lévő cég addig marad, amíg a rangsorban a 40. helyen belül van. Ha 25-nél kevesebb cég felel meg, az univerzum kisebb marad, a küszöbök nem lazulnak.

**Amit tudatosan egyszerűsítünk:** historikus elemzői becslések nem érhetők el ingyen, ezért forward P/E és forward PEG helyett trailing mutatókat használunk. Emiatt az eredmény eltér a meglévő GARP-szűrőétől.

### 4.3 Kikerülő papírok

Ha egy tartott papír kiesik az univerzumból, **nem adjuk el automatikusan**, csak nem veszünk belőle többet. Az eladást a stratégia szabálya dönti el. Felvásárlás vagy kivezetés esetén az utolsó ismert áron zárjuk.

## 5. Stratégiák

Minden stratégia ugyanazt az univerzumot, befizetést, költségmodellt és korlátokat kapja.

| # | Stratégia | Vétel | Eladás |
|---|---|---|---|
| S1 | Vedd meg és tartsd | a legjobb pontszámú, még alulsúlyozott papír | soha (csak kivezetéskor) |
| S2 | SMA-keresztezés (50/200) | ahol a rövid átlag a hosszú felett van, pontszám szerint | ha a rövid átlag a hosszú alá megy |
| S3 | Momentum (12–1 hónap) | a legerősebb 12 havi hozam, az utolsó hónap nélkül | ha a rangsor alsó felébe kerül |
| S4 | Osztalékfókusz | legmagasabb osztalékerő | osztalékcsökkentéskor |
| S5 | Monte Carlo kockázati szűrő | S1, de kizárja a legrosszabb várható veszteségű (CVaR) papírokat | soha |
| S6 | Gépi tanulás | a modell szerint legnagyobb eséllyel az univerzum mediánja fölött teljesítő | ha az esély tartósan 50% alatt van |
| S7 | Genetikus optimalizálás | S2 és a pontsúlyok optimalizált paraméterekkel | az optimalizált szabály szerint |

### Közös végrehajtási szabályok

- Döntési napon előbb az eladások, utána a vételek. Az eladás bevétele a következő döntéskor fektethető be.
- A jelöltek a stratégia saját rangsora szerint következnek. Egy jelöltre a készpénz harmada jut, törtrészvénnyel. Az egész darabos futásban lefelé kerekítünk; ha egy darab sem jön ki, de a teljes készpénzből igen, egy darabot veszünk, a drága papírt pedig a következő megfizethető jelölt váltja.
- „Alulsúlyozott” az a papír, amelynek súlya kisebb, mint 1 / (az univerzum létszáma).
- Eladáskor a teljes pozíciót zárjuk.
- S6-nál a „tartósan” két egymást követő döntést jelent.

### Megjegyzések

- **S5:** a Monte Carlo nem jósol árfolyamot, hanem a kimenetek eloszlását becsli. Két változat: GBM és historikus bootstrap (utóbbi nem feltételez normális eloszlást). Horizont: 6 hónap, 10 000 útvonal, rögzített véletlenmag.
- **S6:** célváltozó: a következő 1 havi hozam az univerzum mediánja fölött van-e. Jellemzők: momentum, volatilitás, RSI, SMA-távolság, értékeltségi és osztalékpontok. Modellek: logisztikus regresszió (alapvonal), majd gradient boosting. Neurális háló nem része az alapcsomagnak, mert ennyi adaton nagy a túlillesztés kockázata.
- **S7:** optimalizált értékek: SMA-hosszak, pontsúlyok, trailing stop. Célfüggvény: a 9. alkalom *Duration First* geometrikus veszteségfüggvénye az ETF-benchmarkhoz képest. Csak a tanító szakaszon fut.
- **Genetikus programozás** (maguk a szabályok fejlődnek, nem csak a paraméterek): opcionális bővítés. A túlillesztés veszélye itt a legnagyobb, ezért csak a többi elkészülte után.

## 6. Benchmarkok

Mindegyik ugyanazt a befizetési ütemet kapja.

| # | Benchmark | Modellezés |
|---|---|---|
| B1 | Diszkontkincstárjegy (HUF) | forintból közvetlenül, váltási díj nélkül; 3 havi DKJ-hozam ([ÁKK][akk]), görgetve, a végérték vissza EUR-ra |
| B2 | Rövid lejáratú EUR vagy USD állampapír | 3 havi hozam ([FRED][fred-tbill] az USD-hez) |
| B3 | S&P 500 indexkövető ETF, havi vétel | teljes hozamú sor, az ETF költséghányadával és az alapszintű osztalékadóval |

A B3 ugyanúgy törtrészvénnyel és ugyanazzal a költségmodellel számol, mint a stratégiák.

A B1 tartalmazza a forint árfolyamkockázatát, ezért B2 mellette mutatja, mennyi a különbségből a devizahatás. **A B3 a valódi léc:** az állampapírt megverni nem elég.

## 7. Backtest-módszertan

### 7.1 Időszakok

| Szakasz | Időszak | Mire |
|---|---|---|
| Bemelegítés | 2016 | indikátorok felépítése |
| Walk-forward | 2017–2025 | 3 év tanítás, 1 év teszt, évente csúsztatva (tesztévek: 2020–2025) |
| Zárt teszt | 2026 | csak a végén, egyszer futtatva |

A stratégiákat a **tesztévek** és a zárt teszt alapján hasonlítjuk össze, a nem tanuló stratégiákat (S1–S5) is ugyanezeken az éveken.

### 7.2 Torzítások elleni szabályok

- **Előretekintés:** a motor a döntés napján csak az addigi adatot adja át a stratégiának. Erre automatikus teszt készül.
- **Túlélés:** időpont szerinti tagság. A hiányzó árfolyamú, kivezetett papírok listája és száma a jelentés része.
- **Túlillesztés:** paraméter csak tanító adaton választható, a jelentés mutatja a paraméter körüli érzékenységet (stabil fennsík vagy éles csúcs) és a kipróbált változatok számát.

### 7.3 Mutatók

A rendszeres befizetés miatt a tankönyvi CAGR (végérték / kezdőérték) hamis lenne. Ezért:

- **XIRR** (pénzsúlyozott hozam): mit keresett a befizetett pénzem,
- **TWR** (idősúlyozott hozam): ebből számoljuk a CAGR-t, volatilitást, Sharpe-, Sortino-, Calmar-mutatót és a maximális visszaesést,
- végérték, összes befizetés, összes díj, levont osztalékadó,
- ügyletek száma, win rate, profit factor,
- geometrikus veszteségfüggvények (Raw Area, Binary Dominance, Duration First) a B3-hoz képest,
- átlagos készpénzarány.

Minden stratégia és benchmark **ugyanazzal a függvénnyel** számolódik.

### 7.4 Kísérletek

| Dimenzió | Értékek | Alapeset |
|---|---|---|
| Döntési gyakoriság | heti, havi, negyedéves | havi |
| Havi befizetés | 50, 100, 200, 400 ezer Ft | 100 ezer |
| Darabszám | tört, egész | tört |
| Osztalékadó | 30%, 15% | 30% |

A befizetés mindig havi, a döntési gyakoriság csak a vételek és eladások ütemét változtatja. Az univerzum mindig havonta frissül. A teljes keresztszorzat helyett egyszerre egy dimenzió változik az alapesethez képest.

## 8. Éles használat

Döntési naponként egy parancs:

1. frissíti az adatokat és az univerzumot,
2. lefuttatja a kiválasztott stratégiát,
3. **jelentést** ír: mit vegyek vagy adjak el, hány darabot, miért, várható költséggel,
4. kérésre, külön megerősítés után leadja ugyanezt az **Alpaca paper** számlán.

Az IBKR-ügyleteket kézzel viszem fel egy egyszerű CSV-be. A rendszer ebből követi a valós portfóliót, és mutatja az eltérést a paper számlától.

**Tudnivaló:** az Alpaca paper nem szimulálja az osztalékot, ezért az osztalékot a saját nyilvántartás számolja.

### Mikor megy élesbe egy stratégia?

Javasolt feltételek, mind egyszerre:

- a tesztéveken és a zárt teszten költségek után jobb a B1-nél és a B3-nál,
- a maximális visszaesése nem rosszabb a B3-énál 5 százalékpontnál többel,
- legalább 3 hónap paper trading hibás jelzés nélkül.

Ha egyik sem teljesíti, a havi pénz ETF-be megy, a rendszer pedig paper módban fut tovább.

## 9. Felépítés

```text
adatforrások ──> helyi gyorsítótár ──> univerzum ──> stratégia ──> portfólió-szimulátor ──> mutatók ──> jelentés
                                                          │
                                                          └──> éles mód: jelzés + Alpaca paper
```

| Modul | Feladat |
|---|---|
| `data` | letöltés, gyorsítótár, egységes formátum |
| `universe` | időpont szerinti tagság, szűrés, pontozás |
| `strategies` | közös interfész: adott napi adat + portfólió → megbízások |
| `simulator` | befizetés, teljesülés, díjak, devizaváltás, osztalék, részvényfelaprózás |
| `metrics` | mutatók és veszteségfüggvények |
| `experiments` | konfigurációból futtatás, eredmények mentése |
| `report` | táblázatok, grafikonok, havi jelzés |
| `live` | Alpaca paper, IBKR-nyilvántartás |

A backtest és az éles mód **ugyanazt** a stratégiakódot hívja.

### Adatforrások

| Adat | Elsődleges | Megjegyzés |
|---|---|---|
| Napi árfolyam, vállalati események | [Alpaca][alpaca-docs] | 2016-tól; a kivezetett papírok lefedettsége ellenőrizendő |
| Fundamentumok | [SEC EDGAR][edgar-api] | beadási dátummal |
| Hosszú osztaléktörténet | Yahoo Finance (yfinance) | az 1–2. szűrőhöz, EDGAR-ral szúrópróbaszerűen összevetve |
| Devizaárfolyam | [EKB][ecb-fx] | |
| Kamatok | [ÁKK][akk], [FRED][fred-tbill] | |

### Technológia

- Python 3.13, pandas, NumPy, matplotlib, scikit-learn, DEAP (genetikus algoritmus), alpaca-py.
- Beállítások YAML-fájlban, titkok (API-kulcsok, az EDGAR által kért kapcsolattartási adat) `.env`-ben, verziókezelésen kívül; a `.env.template` alapján készül.
- GitHub-repó `.gitattributes`-szal. A virtuális környezet és az adat-gyorsítótár a Google Drive-on **kívül** legyen.
- Kód és megjegyzések angolul. Dokumentáció angolul (`*.md`) és magyarul (`*.hu.md`).
- Tesztek: pytest. Kiemelten: nincs előretekintés, díj- és devizaszámítás, osztalék és felaprózás, reprodukálhatóság. A szimulátort egy kézzel kiszámolt mini-példa is ellenőrzi.

## 10. Megközelítések

| Változat | Előny | Hátrány | Döntés |
|---|---|---|---|
| **A) Saját szimulátor Pythonban** | pontos magyar költség- és adómodell, a megértést mutatja, éles módban újrahasznosítható | a motort meg kell írni; marad némi túlélési torzítás | **ezt választottuk** |
| B) .NET-motor + Python adat/ML | meglévő .NET-tapasztalat | két nyelv, több munka | elvetve |
| C) QuantConnect (LEAN) | kész motor, kivezetett papírok adataival | platformtanulás, kötöttebb költségmodell | elvetve |

A tanfolyami Backtesting.py egy papírra készült, ezért a havonta cserélődő portfólióhoz nem alkalmas.

### A megvalósításra bízott részletek

A pontszámok normalizálása (például percentilis rang), a szektorbesorolás forrása, a gyorsítótár fájlformátuma, a gépi tanulás és a genetikus algoritmus hiperparaméterei, a jelentés formája.

## 11. Mérföldkövek

| # | Tartalom | Kész, ha |
|---|---|---|
| M1 | Adatok és univerzum | bármely múltbeli hónapra előáll az univerzum, indoklással |
| M2 | Szimulátor, S1, benchmarkok, mutatók | a kézi mini-példa egyezik, S1 és B1–B3 összevethető |
| M3 | S2–S4, kísérletek, jelentés | összehasonlító táblázat és grafikonok |
| M4 | S5, S6, S7 | walk-forward eredmények |
| M5 | Éles mód | havi jelzés és paper megbízás működik |

**Vizsgára elégséges:** M1–M3 és az M4-ből legalább egy stratégia. A többi utána is elkészülhet.

### Beadandó

- a forráskód futtatási leírással,
- összefoglaló jelentés: kérdés, módszer, eredmények, korlátok, következtetés.

## 12. Kockázatok

| Kockázat | Kezelés |
|---|---|
| A kivezetett papírokhoz nincs ár | már M1-ben mérni; ha jelentős, a jelentésben kimondani, vagy fizetős adatforrást keresni |
| Az EDGAR-mezőnevek cégenként eltérnek | M1-ben mezőleképezés és hiányjelentés; a hiányos cég kimarad |
| A tesztidőszak nagyrészt emelkedő piac | a 2020-as és 2022-es esést külön is bemutatni |
| Sok kipróbált változat, véletlen "győztes" | zárt teszt, változatszám közlése |
| A TBSZ havidíj a kis befizetés 2%-a | a költségmodellben szerepel; indulás előtt összevetni a törtrészvény nélküli, díjmentes alternatívával |
| TBSZ-en mégsem vehető törtrészvény | indulás előtt megerősíteni; az egész darabos futás megmutatja a hatást |
| Az ML és a genetikus rész sok időt visz el | M3 önmagában is beadható |

## 13. Későbbi ötletek (nem része a vállalásnak)

- Piaci rezsim-szűrő (pl. az index a 200 napos átlag alatt: kevesebb vétel).
- Volatilitás szerinti pozícióméretezés.
- Hibrid portfólió: törzs ETF-ben, kisebb rész a stratégiában.
- RSI mean reversion a 9. alkalom alapján.
- Európai részvények vagy UCITS ETF-ek (Alpaca-n kívüli adatforrással).
- Havi jelzés e-mailben, ütemezett futtatással.

> Ez a dokumentum tanulási projekt leírása, nem befektetési vagy adótanácsadás.
