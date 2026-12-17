<!-- Hyperlinks -->
[spec]: specification.hu.md
[plan-m1]: docs/superpowers/plans/2026-12-03-m1-data-and-universe.hu.md
[readme-en]: README.md
[sp500-repo]: https://github.com/fja05680/sp500
[project-doc]: docs/project-document.hu.md

<!-- Image links -->

# Portfolio backtester

[English version][readme-en]

Havi befektetési stratégiákat hasonlít össze amerikai részvények időpont szerinti univerzumán, állampapírokhoz és egy indexkövető ETF-hez mérve, a magyar tartós befektetési számla (TBSZ) költségeivel és adóival.

**Állapot:** a 9. alkalom házi feladatának backtestje elkészült ([házi feladat](homework/lecture-09/README.hu.md)), és a 10. alkalom osztalékszűrője is ([házi feladat](homework/lecture-10/README.hu.md)); az M1 univerzum terv szinten van.

## Dokumentumok

- [Projektdokumentum (állapot, ütemezés)][project-doc]
- [Projektspecifikáció][spec]
- [M1 megvalósítási terv: adatok és univerzum][plan-m1]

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

A fenti lefedettségi számok ezeket a felülírásokat **megelőzően** készültek, az újramérés a build újrafuttatását igényli.

## Felelősségkizárás

Tanulási projekt. Nem befektetési vagy adótanácsadás.
