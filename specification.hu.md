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
[partner-holdings]: data/partner_reference_holdings.csv
[partner-summary]: data/partner_reference_summary.csv

<!-- Image links -->

# Projektspecifikáció: havi befektetési stratégiák összehasonlítása

[English version][spec-en]

| | |
|---|---|
| Típus | Vizsgaprojekt (Kereskedőrobot-fejlesztés Pythonnal), utána saját használat |
| Dátum | 2026-12-03 |
| Állapot | Jóváhagyva (2026-12-03); bróker XTB helyett IBKR (2026-12-03); finomítva 2026-12-17: portfólió-keret, éves újrakalibrálás, trailing stop; 2026-12-21: a havi befizetés opcionális, alapérték 0 |
| Munkacím | Portfolio backtester |

## 1. Cél

**Alapkérdés:** ha 1 000 000 Ft induló összeget fektetek amerikai részvényekbe (opcionálisan havi utántöltéssel, alapesetben anélkül), TBSZ-en, az Interactive Brokersnél (IBKR), akkor egy évente újrakalibrált, súlyozott, 10%-os trailing stoppal védett portfólió költségek és adók után jobb eredményt ad-e, mint az 1 éves magyar állampapír (DKJ), mint egy indexkövető ETF, és mint a partner referencia-portfóliója?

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

- **Induló befizetés:** a futás első kereskedési napján 1 000 000 Ft.
- **Havi befizetés (opcionális):** minden hónap első kereskedési napján, konfigurálható összeg. **Alapérték: 0**, hogy a befizetések ne torzítsák a mért hozamokat. A havi döntési nap befizetés nélkül is megvan: ekkor fektetjük be a stop-eladások bevételét és az osztalékot. A havi 100 000 Ft egy kísérlet (P1-D, 7.4).
- **Törtrészvény:** a vétel összegre szól, nem darabszámra. Egész darabos futás összehasonlításként marad.
- **Díjak:** havonta a jutalékok és a TBSZ havidíj közül a nagyobbat fizetem; a devizaváltás díja ezen felül jön. A díj nem függ a befizetéstől; havi 100 000 Ft-nál a befizetés 2%-a, befizetés nélkül a számla tiszta fenntartási költsége.
- **Kevés megbízás:** a havi befizetésből és a rendelkezésre álló készpénzből döntésenként legfeljebb 3 vétel. Az induló vétel, az éves újrakalibrálás, a stop-eladás és a **stoppolt papír visszavétele** ettől mentes; a visszavétel legfeljebb a saját stop-eladásának bevételét költheti.
- **Végrehajtás:** a jel a döntési nap záróárából számolódik, a teljesülés a **következő nap nyitóárán**, csúszással.
- **Készpénz:** nem kamatozik (konzervatív feltevés).
- **Devizanem:** a pénz forintban áll rendelkezésre, és a vásárolt eszköz devizájára (USD vagy EUR) kell váltani, váltási költséggel. A magyar állampapírnál nincs váltási költség. A számítás EUR-ban történik, a jelentés HUF-ban is mutatja a végértéket.
- **Árfolyamok:** [EKB referencia-árfolyamok][ecb-fx] (EUR/USD, EUR/HUF).

### Portfólió-szabályok

1. **Éves újrakalibrálás.** Minden év első kereskedési napján (és induláskor) újraszámoljuk az **összetételt** (4.2) és a **súlyokat** (5.2), kizárólag az addig ismert adatból. Ez a célportfólió egy évig.
2. **Trailing stop 10%.** Ha egy pozíció záróára a vétel óta elért legmagasabb záróár alá 10%-kal esik, a teljes pozíciót a következő nyitóáron eladjuk. A bevétel készpénz marad a következő havi döntési napig. Ott a papír visszavásárolható a célsúlyra, ha még a célportfólióban van; a csúcsár ekkor újraindul. Az árak osztalék nélküli, splitekkel korrigált záróárak.
3. **Súlyok fenntartása.** A havi készpénzből (befizetés, osztalék) előbb az alulsúlyozott papírokat vesszük (legfeljebb 3-at, a célhoz képesti legnagyobb hiány szerint); a stoppolt papírt a következő döntési napon, a saját bevételéből vesszük vissza, ezen a korláton kívül. Eladás csak akkor történik, ha egy papír súlya a célsúly **25%-ánál** nagyobb mértékben eltér a céltól felfelé (például 4% célsúlyú papír 5%-nál több). Relatív sávot használunk, mert 20–30 papírnál egy fix 5 százalékpontos sáv sosem teljesülne. Az éves újrakalibráláskor a portfóliót teljesen az új célsúlyokra igazítjuk (a kiesők eladása is ide tartozik).
4. **Stop nélküli változat (P0)** összehasonlításként minden futásban megvan.

### Kockázati korlátok (alapértékek, konfigurálhatók)

| Korlát | Érték |
|---|---|
| Egy papír maximális súlya | 15% (a súlymódszernek is korlátja) |
| Egy szektor maximális súlya | 30% |
| Stop-loss | 10% trailing; kísérlet: nincs, 5%, 15%, 20% |

A korlát a vételeket tiltja. A súlykorlát az induló portfólióra is érvényes, mert 1 M Ft-ból 20–30 papír 33–50 ezer Ft-os tételekből áll.

## 4. Univerzum

### 4.1 Jelölthalmaz

Az S&P 500 **az adott időpontban érvényes** tagsága. A későbbi kiesők is benne vannak a múltbeli hónapokban, a későbbi belépők nincsenek benne. A történeti tagság nyilvános forrásból származik, és szúrópróbával ellenőrizni kell.

### 4.2 Éves kiválasztás

Minden év első kereskedési napján (az éves újrakalibráláskor), csak az addig nyilvánosságra került adatokból. Egy pénzügyi jelentés adata a **beadás dátumát követő naptól** használható.

**1. Kizáró szűrők**

- legalább 252 napnyi árfolyamadat,
- pozitív 12 havi (TTM) EPS és szabad cash flow (a pénzügyi és ingatlan szektorra csak a nettó eredmény: cash flow kimutatásukban nincs használható beruházási kiadás adat),
- ROE > 15%,
- adósság/saját tőke < 100% (a pénzügyi szektorra nem alkalmazzuk, mert ott nem értelmezhető).

**2. Pontozás (0–100)**

| Összetevő | Súly | Tartalom |
|---|---|---|
| Minőség | 35% | ROE, FCF-marzs, eladósodottság (pénzügyi és ingatlan szektor: FCF-marzs nélkül) |
| Értékeltség | 30% | trailing P/E, trailing PEG, FCF-hozam (pénzügyi és ingatlan szektor: FCF-hozam nélkül) |
| Osztalékerő | 35% | a 10. alkalom hét szűrője, lásd alább |

**3. Osztalékerő**

1. Legalább 5 éve folyamatos emelés.
2. Nincs korábbi osztalékcsökkentés.
3. A növekedési ütem (DGR) trendje nem romlik.
4. A hozam az S&P 500 hozamának 1,5–5-szöröse.
5. Hozam + várható növekedés (a 3 és 5 éves DGR kisebbike) legalább 9%.
6. Payout az FCF-re 75% alatt és nem emelkedő (pénzügyi és ingatlan szektor: payout a nettó eredményre).
7. A hozam a saját 5 éves átlaga felett van.

Itt a szűrők pontot adnak, nem kizáró feltételek, így osztalékot nem fizető jó cég is bekerülhet. Az egyszeri, különleges osztalékokat ki kell szűrni.

**4. Összeállítás**

A legjobb 30 papír, szektoronként legfeljebb 6. A fölösleges cserélődés ellen egy már bent lévő cég addig marad, amíg a rangsorban a 40. helyen belül van. Ha 25-nél kevesebb cég felel meg, az univerzum kisebb marad, a küszöbök nem lazulnak.

**Amit tudatosan egyszerűsítünk:** historikus elemzői becslések nem érhetők el ingyen, ezért forward P/E és forward PEG helyett trailing mutatókat használunk. Emiatt az eredmény eltér a meglévő GARP-szűrőétől.

### 4.3 Kikerülő papírok

Az a tartott papír, amely az éves újrakalibráláskor nem kerül be az új listába, az újrakalibrálás után következő nyitóáron **eladásra kerül** (célsúlya 0). Év közbeni kiesésnél (felvásárlás, kivezetés) az utolsó ismert áron zárjuk a pozíciót.

## 5. Portfólió és stratégia

### 5.1 Alapstratégia (P1)

**Vedd meg és tartsd, 10%-os trailing stoppal és súlyfenntartással.** Az összetétel és a súlyok évente újraszámolódnak (4.2, 5.2), a vételek az induló összegből és a havi készpénzből történnek, a stop és az újrasúlyozás a 3. fejezet szerint működik. Összehasonlító változatok:

| # | Változat | Különbség |
|---|---|---|
| P1 | alapstratégia | 10% trailing stop |
| P0 | stop nélkül | nincs stop, a többi azonos |
| P1-D | havi befizetéssel | mint a P1, plusz havi 100 000 Ft; a régi alapeset |

A P1-nek nincs havi befizetése, ezért a partner riportjával (R1) egyező feltételű.

### 5.2 Súlymódszer (12. előadás)

Minden újrakalibráláskor az utolsó 3 év napi hozamaiból, a döntés napjáig ismert adatból. A jelöltek:

| Módszer | Becsült bemenet | Megjegyzés |
|---|---|---|
| 1/N | – | **mérce**: a bonyolultabbnak ezt kell megvernie |
| Inverz volatilitás | σ | egyszerű, stabil |
| HRP | Σ | nem használ hozambecslést |
| Minimum variancia | Σ | koncentrált lehet |
| Max Sharpe | μ, Σ | 15%-os súlykorláttal; a kockázatmentes ráta az aktuális 3 havi USD kincstárjegyhozam, és kisebb kell legyen minden becsült hozamnál |
| Michaud | μ, Σ + újramintavétel | stabilabb max Sharpe |

**Választási szabály:** a 3 éves tanító szakasz utolsó évét belső tesztnek tekintjük (2 év tanítás, 1 év teszt). Bonyolultabb módszer csak akkor kerül használatra, ha ezen a belső teszten a Sharpe-ja jobb az 1/N-énél; különben 1/N. A választás tehát évente ismétlődik, és soha nem a tesztidőszakon dől el. A Black–Litterman és a Kelly nem része az alapcsomagnak (véleményeket, illetve tőkeáttételt igényel).

### 5.3 Bővítések (S2–S7)

Az eredeti stratégiák a mag elkészülte után opcionális bővítések. A keretük (éves lista, súlyok, stop) rájuk is alkalmazható; a döntési szabályuk a vételi és eladási sorrendet cseréli. A régi S1 helyét a P1 vette át.

| # | Stratégia | Vétel | Eladás |
|---|---|---|---|
| S2 | SMA-keresztezés (50/200) | ahol a rövid átlag a hosszú felett van, pontszám szerint | ha a rövid átlag a hosszú alá megy |
| S3 | Momentum (12–1 hónap) | a legerősebb 12 havi hozam, az utolsó hónap nélkül | ha a rangsor alsó felébe kerül |
| S4 | Osztalékfókusz | legmagasabb osztalékerő | osztalékcsökkentéskor |
| S5 | Monte Carlo kockázati szűrő | P1, de kizárja a legrosszabb várható veszteségű (CVaR) papírokat | soha |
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

Mindegyik ugyanazt a befizetési ütemet kapja, mint az a futás, amellyel összevetjük (alapeset: 1 M Ft induló, havi befizetés nélkül), kivéve az R1.

| # | Benchmark | Modellezés |
|---|---|---|
| B1 | 1 éves diszkontkincstárjegy (DKJ, HUF) | forintból közvetlenül, váltási díj nélkül; minden befizetés aznap 12 hónapos DKJ-ba megy az ÁKK referenciahozamán, lejáratkor az érték újra 12 hónapra, az akkori hozamon; a végérték vissza EUR-ra |
| B2 | Rövid lejáratú EUR vagy USD állampapír | 3 havi hozam ([FRED][fred-tbill] az USD-hez) |
| B3 | S&P 500 indexkövető ETF, vétel a befizetési napokon | teljes hozamú sor, az ETF költséghányadával és az alapszintű osztalékadóval |
| R1 | A partner referencia-portfóliója | a partner riportja szerinti tényleges eredmény (lent) |

A B3 ugyanúgy törtrészvénnyel és ugyanazzal a költségmodellel számol, mint a stratégiák. A B1 tartalmazza a forint árfolyamkockázatát, ezért B2 mellette mutatja, mennyi a különbségből a devizahatás. **A B3 a valódi léc:** az állampapírt megverni nem elég.

### R1: partner referencia-portfólió

- **Forrás:** a partner bankjának értékpapír-kimutatása (2026-12-15-i záróárak), személyes adatok nélkül CSV-be átvezetve: [tartott papírok][partner-holdings] és [összesítő][partner-summary]. 20 pozíció, közel egyenlő súlyokkal (2,4–8,5%), erősen amerikai és technológiai.
- **Eredmény:** év eleji összvagyon 13 581,96 €, a kimutatás napján 13 439,08 €, **-1,05%**, EUR-ban. Évközben nem volt befizetés, a kezdeti összeg az egész évben „dolgozott".
- **Összehasonlítás:** az alap P1 (induló 1 M Ft, befizetés nélkül) futás ugyanazon időszakra, EUR-ban mérve. A havi befizetéses futásokat (P1-D) idősúlyozott hozammal (TWR) vetjük össze, amely a befizetéstől független.
- **Korlátok:** a kimutatás csak két időpontot ad, ezért csak az összhozam hasonlítható, volatilitás és visszaesés nem. A partner költségei, adói és osztalékai ismeretlenek; az „év eleje" nap a kimutatásból nem azonosítható pontosan (feltételezzük: 2025 utolsó kereskedési napja), a mi futásunk 2026 első kereskedési napján indul. Közelítésként a riport 20 papírját a záró súlyokkal fix portfólióként visszajátszva (R1-közelítés) kockázati mutatók is számolhatók; ezt a jelentésben jelölni kell.
- **Magánadat:** az eredeti kimutatás egy magánszemély adatait tartalmazza, ezért a PDF nem kerül a repóba. A két CSV csak a papírokat, mennyiségeket, árakat és összegeket tartalmazza (név, cím, számlaszám nélkül); a ticker-oszlop kézzel megadott, `ticker_verified = no` jelzéssel, használat előtt ellenőrizendő. A `tests/test_partner_reference.py` az adatok belső egyezését ellenőrzi.

## 7. Backtest-módszertan

### 7.1 Időszakok

| Szakasz | Időszak | Mire |
|---|---|---|
| Bemelegítés | 2016 | indikátorok felépítése |
| Walk-forward | 2017–2025 | minden januárban újrakalibrálás az előző 3 év adatából; tesztévek: 2020–2025, egyetlen folyamatos futásban 1 M Ft induló és havi befizetés nélkül |
| Zárt teszt | 2026-01-02 – 2026-12-15 | csak a végén, egyszer futtatva; a partner riportjával (R1) azonos időszak |

A stratégiákat a **tesztévek** és a zárt teszt alapján hasonlítjuk össze. A zárt teszt egyetlen év, egyetlen piaci rezsim, ezért a jelentésben csak példaként szerepel, a tesztévek mellett; önmagában nem bizonyít.

### 7.2 Torzítások elleni szabályok

- **Előretekintés:** a motor a döntés napján csak az addigi adatot adja át a stratégiának. Erre automatikus teszt készül.
- **Túlélés:** időpont szerinti tagság. A hiányzó árfolyamú, kivezetett papírok listája és száma a jelentés része.
- **Túlillesztés:** paraméter csak tanító adaton választható, a jelentés mutatja a paraméter körüli érzékenységet (stabil fennsík vagy éles csúcs) és a kipróbált változatok számát.

### 7.3 Mutatók

A befizetések (induló vagy havi) miatt a tankönyvi CAGR (végérték / kezdőérték) hamis lenne. Ezért:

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
| Súlymódszer | 1/N, inverz vol, HRP, min. variancia, max Sharpe, Michaud | az 5.2 szabály szerint |
| Trailing stop | nincs, 5%, 10%, 15%, 20% | 10% |
| Újrakalibrálás gyakorisága | 6 hónap, 1 év, 2 év | 1 év |
| Újrasúlyozási sáv | nincs, 10%, 25%, 50% (relatív) | 25% |
| Havi befizetés | 0, 50, 100, 200, 400 ezer Ft | 0 |
| Darabszám | tört, egész | tört |
| Osztalékadó | 30%, 15% | 30% |

A teljes keresztszorzat helyett egyszerre egy dimenzió változik az alapesethez képest. A „havi befizetés 100 ezer" a P1-D.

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

Ha egyik sem teljesíti, a pénz ETF-be megy, a rendszer pedig paper módban fut tovább.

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
| `weights` | súlymódszerek, választási szabály, éves újrakalibrálás |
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
| Fundamentumok | [SEC EDGAR][edgar-api] | beadási dátummal; historikus adat csak itt van, ezért a backtesztek erre támaszkodnak. Az éles (prod) portfólió-összeállítás a Yahoo Finance adatait használja, ha elérhetők |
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
| M1 | Adatok és éves univerzum | bármely múltbeli január elsejére előáll a lista, indoklással |
| M2 | Szimulátor (induló befizetés, stop, súlyfenntartás), P1/P0/P1-D, benchmarkok (B1–B3, R1), mutatók | a kézi mini-példa egyezik; a stop és az újrasúlyozás tesztelt; P1 és a benchmarkok összevethetők |
| M3 | Súlymódszerek (5.2), kísérletek, jelentés | összehasonlító táblázat és grafikonok, a 2026-os zárt teszttel |
| M4 | Opcionális bővítések (S2–S7) | walk-forward eredmények |
| M5 | Éles mód | éves lista, havi jelzés és paper megbízás működik |

**Vizsgára elégséges:** M1–M3. A többi utána is elkészülhet.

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
| A TBSZ havidíj a kis befizetéshez képest magas (havi 100 000 Ft-nál 2%), befizetés nélkül pedig fenntartási költség | a költségmodellben szerepel; indulás előtt összevetni a törtrészvény nélküli, díjmentes alternatívával |
| TBSZ-en mégsem vehető törtrészvény | indulás előtt megerősíteni; az egész darabos futás megmutatja a hatást |
| Az ML és a genetikus rész sok időt visz el | M3 önmagában is beadható |
| A tesztidőszak egyetlen év (2026), egyetlen piaci rezsim | a 2020–2025 tesztévek mellett, érzékenységi vizsgálatokkal; a jelentés kimondja, hogy egy év nem bizonyíték |
| A 10%-os stop szűk, gyakori kiállás és visszavétel (fűrészfog) a költséget növeli | P0 (stop nélkül) és a stop-érzékenység kísérlet; a költség külön sor a jelentésben |
| Az R1 bizonytalan (költség, adó, osztalék, kezdőnap) | csak az összhozamot hasonlítjuk, a korlátokat a jelentés kimondja |

## 13. Későbbi ötletek (nem része a vállalásnak)

- Piaci rezsim-szűrő (pl. az index a 200 napos átlag alatt: kevesebb vétel).
- Volatilitás szerinti pozícióméretezés.
- Hibrid portfólió: törzs ETF-ben, kisebb rész a stratégiában.
- RSI mean reversion a 9. alkalom alapján.
- Európai részvények vagy UCITS ETF-ek (Alpaca-n kívüli adatforrással).
- Havi jelzés e-mailben, ütemezett futtatással.
- **M4 kísérlet: félévenkénti újrakalibrálás** (válogatás és optimalizálás) az éves helyett, keresztbe a súlyozással (rögzített 1/N és a kiválasztási szabály) és a 6, 12, 24 hónapos periódusokkal, külön változatokként, a kipróbált változatok számával jelentve. Háttér: az M3-ban a 6 hónapos változat csak azért tűnt rosszabbnak, mert a kiválasztási szabály gyenge módszereket választott; rögzített 1/N-nel a periódusok zajon belül voltak (6 hónap +28,8%, 1 év +24,6%, 2 év +27,4%). Az M3 alapesete marad az 1 év; az alapeset cseréjéhez új held-out év vagy új időszak kellene.
- **M4 kísérlet: induló tőke** 1 M, 5 M és 10 M Ft, keresztbe a törtrészvénnyel és az egész részvénnyel, mindegyik a **ugyanakkora tőkéjű** B3-mal összevetve (a fix TBSZ-díj és a minimális jutalék nagyobb számlán kevésbé nyom, és a B3-at is terheli). Háttér: a tesztéveken egy tájékozódó ellenőrzésben (1/N, 10% stop) az összhozam +24,6%, +42,9% és +45,0% volt a SPY +96,2%, +111,7% és +113,7%-ával szemben; egész részvénnyel (1/N) a tétlen készpénz 1 M Ft-nál 85%, 10 M Ft-nál 24% volt, az összhozam -12,3%-ról +35,4%-ra nőtt.
- **M4 kísérlet: hosszabb tesztidőszak 2012-ig az EDGAR-ral** (fundamentumok az XBRL-adatokból), hogy a walk-forward több piaci rezsimet fedjen (2015–16, 2018 vége, 2020, 2022). Kell hozzá a 2016 előtti ár (az Alpacától eltérő forrás, a túlélési torzítás kimondásával) és annak ellenőrzése, mennyire visszamenőleg működnek a fundamentum-szűrők. A 2008-as válságot nem fedi: a fundamentumok kb. 2009 előtt nem elérhetők. A 2006-ig visszanyúló egyszerűsített stratégia (csak S&P-tagság és osztalék, fundamentum nélkül) külön, egyértelműen jelölt változat.

> Ez a dokumentum tanulási projekt leírása, nem befektetési vagy adótanácsadás.
