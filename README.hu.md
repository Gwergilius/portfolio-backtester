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

## Felelősségkizárás

Tanulási projekt. Nem befektetési vagy adótanácsadás.
