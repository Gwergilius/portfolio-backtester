# Portfolio backtester: konzultációs bemutató (2026-12-17)

[English version][en] · [Diák (PDF)][pdf] · Kb. 5–6 perc, 8 dia. Lent a dia szövege; a dőlt betűs részek a beszédjegyzetek.

[en]: consultation-2026-12-17.md
[pdf]: consultation-2026-12-17.hu.pdf
[repo]: https://github.com/Gwergilius/portfolio-backtester

## 1. Cím

**Portfolio backtester.** Havi befektetési stratégiák összehasonlítása, előretekintés nélkül, valós költségekkel.

*Kb. 20 mp. Egy eszköz, amivel kipróbálhatom és mérhetem, hogyan érdemes amerikai részvényekbe fektetni, és amivel mások portfólióját is tisztességesen lehet értékelni. Három pont: miért készül, hogyan működik, hol tartok.*

## 2. Motiváció: két ok, hogy megépítsem

1. **Saját, hosszú távú alternatíva.** Az állampapírok mellé: amerikai részvények, havi 100 ezer Ft, TBSZ-számlán, kézi vásárlással.
2. **Alapkezelők értékelése.** Saját, rokonok és ismerősök befektetéseinek kezelői: mennyire jó a portfólió összeállítása, és mennyire jó a kezelése?

*Kb. 45 s. A második okhoz egy mérce kell, ugyanaz minden vizsgált portfólióra.*

## 3. Az alapkérdés

Megveri-e az évente újrasúlyozott, 10%-os trailing stoppal védett részvényportfólió, költségek és adók után:

- **a DKJ-t**, az egyéves magyar állampapírt,
- **az index-ETF-et**, a piaci átlagot,
- **a partner portfólióját**, egy valós referencia-kimutatást?

1 millió Ft induló összeg, **havi 100 ezer Ft**, Interactive Brokers, TBSZ.

*Kb. 50 s. A kimenet kutatás (a backtest) és használat (havi jelzés, kézi végrehajtás).*

## 4. Módszer: mitől hihető az eredmény?

- **Nincs előretekintés.** A döntés napján csak az akkor ismert adat látszik; automata teszt őrzi.
- **Nincs túlélési torzítás.** Az akkori index-tagság számít, a kiesett cégekkel együtt.
- **Nincs túlillesztés.** Walk-forward 2017–2025; a 2026-os teszt egyszer, a legvégén fut.

Minden stratégiát és benchmarkot **ugyanaz a függvény** mér: XIRR, TWR, drawdown, Sharpe.

*Kb. 50 s. A backtestek szokásos hibái: jövőbeli adat, csak a túlélők, ráillesztett paraméterek. Mindháromra van védelem.*

## 5. Jelenlegi állás: M1 kész

- **119** havi mérési pont, 2017–2026
- **60 008** S&P 500 tag-hónap feldolgozva
- **30** kiválasztott cég egy listában
- **282** automata teszt, zölden

Adat: Alpaca (árak, osztalék), SEC EDGAR (beszámolók), az akkori tagsági lista. **Lefedettségi rés 7,8%** (terv: 5%), tudatosan elfogadva: inkább hiányzó adat, mint becsült.

*Kb. 60 s. A portfóliót évente rendezzük újra, de a lista bármely múltbeli időpontra előállítható, ezért havonta is lemértem a működést. A becslés szennyezné a bemenetet.*

## 6. Hogyan tovább

**Production működéshez elég: M1–M3.**

| Mérföldkő | Tartalom | Állapot |
|---|---|---|
| M1 | Adat és univerzum | kész |
| M2 | Szimulátor, stop, súlytartás, benchmarkok, mérőszámok | következik |
| M3 | Súlyozási módszerek, kísérletek, riport | utána |
| M4–5 | Kiegészítő stratégiák, éles mód | később |

Projekt határideje: **jövő kedd, december 22.**

## 7. További tervek

1. **Custom portfólió tesztelése.** Bármely saját vagy más által kezelt portfólió mérése ugyanazzal a mércével.
2. **Felhő és webes felület.** Azure-deployment, Web UI (Angular vagy Blazor, még nyitott).
3. **Éles futás e-mail értesítéssel.** Levél a tranzakciós pontokon: vétel, eladás, portfólió-átrendezés.

## 8. Kérdések az oktatóhoz

1. **Adathiány.** A 60 008 tag-hónap 7,8%-ánál hiányzik adat (terv: 5%). Elfogadható így, vagy becsüljek, és hogyan?
2. **Held-out teszt.** A 2026-os teszt egyetlen, egyéves időszak. Elég ez a végső ellenőrzéshez, vagy kell több?

Projekt: [github.com/Gwergilius/portfolio-backtester][repo]
