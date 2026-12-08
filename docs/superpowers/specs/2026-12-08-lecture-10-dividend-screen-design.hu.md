# 10. alkalom házi feladata: osztalékos részvények minősítése

[English version][en]

<!-- Links -->
[en]: 2026-12-08-lecture-10-dividend-screen-design.md
[plan]: ../plans/2026-12-08-lecture-10-dividend-screen.hu.md
[project]: ../../../specification.hu.md
[multpl]: https://www.multpl.com/s-p-500-dividend-yield

Állapot: **jóváhagyva, megvalósítva**. Kapcsolódó: [feladatterv][plan].

## 1. Cél

Kiírás: „3 osztalékos részvény minősítése a tanult szűrőkkel”. A 10. előadás hét szűrőjét alkalmazzuk három részvényre, és mindegyikről indokolt minősítést adunk. A szűrőkód a [nagy projekt][project] „osztalékerő” pontszámához is felhasználható lesz.

A módszer az órai anyagot követi: a `dividend growth analysis.ipynb` notebookot és az `MSFT_osztalek_7_szabaly_cheatsheet.pdf` összefoglalót.

## 2. Mit tartalmaz a beadandó?

A `homework/lecture-10/` mappában, a 9. alkalom mintájára, magyarul és angolul:

- **PDF riport** (5 oldal),
- **lefuttatott notebook** ugyanazokkal a számokkal és a szűrők kódjával,
- README az újrageneráláshoz.

A riport felépítése:

1. **Összefoglaló pontozótábla:** 3 ticker × 7 szűrő (megfelelt / nem felelt meg), pontszám (x/7), minősítés.
2. **Módszer és adatforrások:** a szűrők pontos definíciója, az adatok dátuma.
3. **Részvényenként egy oldal, az órai cheatsheet mintájára:** fejléc (árfolyam, utolsó osztalék, forward hozam, S&P-hozam, adatok kelte); szűrőtábla (mért érték, küszöb, eredmény); x/7 és értelmezés; három ábra (éves osztalék, FCF-payout a 75%-os vonallal, hozam az 5 éves átlaggal, minimummal, maximummal).
4. **Saját küszöb az 5. szűrőhöz** (az előadás 2. opcionális házija), indoklással.
5. **Érzékenység:** 5. szűrő 8 / 9 / 10% és a saját küszöb; payout-határ 60 / 75 / 90%.
6. **Adatcsapdák, korlátok,** „nem befektetési tanács”.

## 3. A három részvény (javaslat)

| Ticker | Szektor | Miért érdekes |
|---|---|---|
| MCD | vendéglátás | hosszú, törés nélküli sor; a próba alapján jó esélye van átmenni |
| KO | fogyasztási cikk | „Dividend King”, de egyszeri tételek torzítják az FCF-et |
| VZ | távközlés | magas hozam, lassú növekedés: hozamcsapda-teszt |

Az MSFT az órai példa volt, ezért nem szerepel. A tickerek a konfigurációban cserélhetők, de a szöveges indoklást csere esetén újra kell írni. REIT-et nem veszünk (ott FFO kellene).

## 4. A szűrők pontos definíciója

| # | Teljesül, ha | Megjegyzés |
|---|---|---|
| 1 | az utolsó 5 lezárt év mindegyikében nőtt az éves osztalék | 2021–2025 |
| 2 | az utolsó 20 lezárt évben (2006–2025) egyik évben sem csökkent az éves összeg | a notebook ablaka; a régebbi csökkenés csak tájékoztatás |
| 3 | az utolsó 5 éves növekedési ütemre illesztett egyenes meredeksége ≥ 0 | mellette az 1, 3, 5 éves DGR |
| 4 | **forward** hozam ∈ [1,5×; 5×] S&P 500 hozam | a cheatsheet módszere, lásd lent |
| 5 | **forward** hozam + min(DGR 3 év, DGR 5 év) ≥ 9% | az óra képlete |
| 6 | FCF-payout < 75% **és** a meredeksége ≤ 0 | ingadozó FCF-nél többéves átlag (szórás/átlag > 25% vagy FCF ≤ 0) |
| 7 | a mai TTM-hozam > az 5 éves napi átlag | mellette min., max., percentilis |

**Éves osztalék:** a naptári évben fizetett összeg, ahogy az órán. Kifizetés nélküli év = 0 (az órai notebook az ilyen évet kihagyja, az INTC-példában ezért hiányzik 2025). A rendkívüli osztalékot a konfigurációban, indoklással felsorolt kivételként vesszük ki, mint az MSFT 2004-es 3 dollárját.

**Kifizetésenkénti ellenőrzés:** a notebook ezt is nézi. Ez tájékoztató adat, mert a fizetési gyakoriság váltása hamis jelzést ad: az MCD 2007-ig évente fizetett, így 2008-ban „csökkenés” látszik.

**4. szűrő, forward vagy trailing?** A 20. dia azonos módszertant kér, a multpl pedig trailing hozamot közöl. A cheatsheet mégis forward hozammal számol; ezt követjük, és a riport jelzi, ha a trailing hozam más eredményt adna.

**Minősítés** (26. dia alapján):

| Eredmény | Minősítés |
|---|---|
| minden minőségi (1, 2, 3, 6) és értékeltségi (4, 5, 7) szűrő teljesül | **Vételi jelölt** |
| minőség rendben, értékeltség nem teljes | **Figyelőlista** |
| bármely minőségi szűrő bukik | **Kiesik** (ha a 7. teljesül: „hozamcsapda-gyanú”) |

A szűrők eredményét szó szerint a szabály adja. Ha egy bukás határeset (pl. a meredekség alig negatív), azt a szövegben megjegyezzük, de az eredményt nem írjuk át.

## 5. Saját küszöb az 5. szűrőhöz (javaslat)

**Küszöb = 10 éves amerikai állampapírhozam + 4,5 százalékpont** kockázati felár. Így a küszöb követi a piaci környezetet (a 23. dia nyitott kérdése). A 4,5 pont feltételezés, ezért az érzékenységvizsgálat része.

## 6. Adatok

- Árfolyam, osztalék, éves cash flow: Yahoo Finance (a cash flow csak kb. 4–5 év).
- S&P 500 hozam: az óra forrása a [multpl.com][multpl], de 2026-12-08-án **a kiszolgáló elutasítja a kapcsolatot** (három helyről próbálva). Ha a letöltés hibázik, becslés lép a helyére: **az SPY ETF trailing hozama + 0,09 százalékpont** költséghányad. 2026-09-29-re ez 1,08%, a cheatsheet multpl-értéke 1,06%. A riport jelzi, melyik forrást használta, és hogy a 4. szűrőben mely eredmény fordulna meg ±0,05 pont eltérésnél.
- 10 éves hozam: Yahoo `^TNX`.
- Vonatkozási nap: 2026-12-07 (az utolsó lezárt kereskedési nap). Az adat egyszer töltődik le és gyorsítótárazódik, így az eredmény reprodukálható.
- Ellenőrzés: MSFT-re, 2026-09-29-i adatokkal és 1,06%-os S&P-hozammal a kódnak a cheatsheet 4/7-es eredményét kell adnia.

## 7. Megközelítések

| | Megoldás | Mérleg |
|---|---|---|
| A | egyetlen önálló notebook | gyors, de nincs teszt és nem újrahasznosítható |
| **B (javasolt)** | modul a `src/backtester`-ben tesztekkel, notebook + PDF | több munka, de a nagy projektbe beépül |
| C | csak táblázat és szöveg | a legkevesebb munka, de nem mutatja a kódot |

## 8. Nem része

- G6 bónusz (árfolyam-szórássávok), súlyozott pontozás, S&P 500 szintű szűrés.
- Üzleti modell, eladósodottság, versenyelőny elemzése (a korlátok között megemlítjük).
- Nem negyedévente fizető részvények és REIT-ek kezelése.
