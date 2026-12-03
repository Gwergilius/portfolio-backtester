<!-- Hyperlinks -->
[spec]: ../../../specification.hu.md
[plan-en]: 2026-12-03-m1-data-and-universe.md
[sp500-repo]: https://github.com/fja05680/sp500
[edgar-api]: https://www.sec.gov/search-filings/edgar-application-programming-interfaces
[alpaca-docs]: https://docs.alpaca.markets/

<!-- Image links -->

# M1: adatok és időpont szerinti univerzum – megvalósítási terv

[English version][plan-en]

> **Ügynököknek:** KÖTELEZŐ ALSKILL: superpowers:subagent-driven-development (ajánlott) vagy superpowers:executing-plans a terv feladatonkénti végrehajtásához. A lépések jelölőnégyzetes (`- [ ]`) formában követhetők.

**Cél:** 2017-01-től bármely hónapra előállítható legyen a befektethető univerzum az akkor ismert adatokból, minden megtartott és elutasított jelölthöz megadott indokkal.

**Felépítés:** vékony adatszolgáltató modulok helyi fájl-gyorsítótárba írnak. Tiszta függvények készítenek ebből időpont szerinti pillanatképet, szűrnek, pontoznak és állítják össze az univerzumot. Hálózatot csak a szolgáltatók érnek el, így minden más offline, kézzel készített adatokkal tesztelhető.

**Technológia:** Python 3.13, pandas, NumPy, pyarrow, PyYAML, python-dotenv, requests, alpaca-py, yfinance, pytest.

**Specifikáció:** [specification.hu.md][spec]. Olvasandó: 4., 7.2, 9. és 11. fejezet.

## Általános előírások

- Projektgyökér: `Projects/Portfolio backtester/`, ez a `Gwergilius/portfolio-backtester` privát GitHub-repó gyökere. Minden útvonal ehhez képest értendő.
- A dokumentáció angolul (`*.md`) és magyarul (`*.hu.md`) is létezik. Az egyik módosítása ugyanabban a commitban a másikban is megtörténik. A feladatokban szereplő `README.md`-bejegyzések a `README.hu.md`-be is bekerülnek.
- Python 3.13 (`py -3.13`). Kód, azonosítók és megjegyzések angolul. Docstring minden nem privát modulon, osztályon és függvényen.
- A virtuális környezet és az adat-gyorsítótár a Google Drive-on **kívül** van: venv a `%LOCALAPPDATA%\portfolio-backtester\venv` mappában, gyorsítótár a `BACKTESTER_DATA_DIR` mappában.
- Titkok csak a `.env` fájlban (nincs verziókezelve, a `.env.template` másolata): `APCA_API_KEY_ID`, `APCA_API_SECRET_KEY`, `SEC_USER_AGENT`, `BACKTESTER_DATA_DIR`. Az értékeket a felhasználó írja be; kitalálni vagy kiírni tilos. A `SEC_USER_AGENT` a felhasználó saját kapcsolattartási szövege.
- **Nincs előretekintés:** az `as_of` döntési dátumhoz csak `< as_of` keltezésű árak, `filed < as_of` beadások, `< as_of` ex-dátumú osztalékok és `<= as_of` hatályú tagság használható.
- Univerzum: méret 30, szektoronként legfeljebb 6, a bent lévő cég `<= 40` rangig marad. 25-nél kevesebb megfelelőnél az univerzum kisebb marad és figyelmeztetés jön; a küszöbök soha nem lazulnak.
- Kizáró szűrők: `>= 252` napi gyertya; TTM nettó eredmény `> 0`; TTM szabad cash flow `> 0`; ROE `> 0.15`; adósság/saját tőke `< 1.0` (a `Financials` szektorra nem érvényes).
- Pontsúlyok: minőség 0.35, értékeltség 0.30, osztalékerő 0.35. Pontskála 0–100.
- A tickerek kanonikus alakja pontot használ (`BRK.B`). Csak a yfinance szolgáltató alakítja `BRK-B` formára.
- Determinisztikus: azonos gyorsítótár és konfiguráció bájtra azonos kimenetet ad. Holtverseny esetén ticker szerint növekvő sorrend.
- Tesztek: pytest, offline. Teszt nem hívhatja a hálózatot.
- A `.gitattributes` LF-re normalizál; a `*.bat`, `*.cmd`, `*.ps1` CRLF; a binárisok `binary` jelölésűek.

## Átnézési fókusz

1. **Részvényfelaprózás a beadás és az `as_of` között:** a piaci kapitalizáció és a P/E nem ugorhat a felaprózás arányával. (8. feladat)
2. **Átnevezett, kivezetett vagy újrahasznosított ticker:** az `as_of` előtt megszakadó ársor látható `stale_price` elutasítást ad, soha nem csendben régi árat. (9. feladat)
3. **Sikertelen vagy üres letöltés:** nem kerülhet érvényes adatként a gyorsítótárba, hogy aztán csendben zsugorítsa az univerzumot. (2. feladat)
4. **Különleges osztalék és a még le nem zárt év:** egyik sem értelmezhető osztalékcsökkentésnek. (7. feladat)
5. **Nulla vagy negatív saját tőke:** a ROE és az adósság/tőke nem látszhat kiválónak; a cég kiesik. (8. feladat)

## Fájlszerkezet

```text
config/default.yaml          config/cik_overrides.csv
src/backtester/
  settings.py                configuration and environment
  cache.py                   file cache
  data/membership.py         point-in-time S&P 500 membership
  data/prices.py             Alpaca bars and splits
  data/dividends.py          yfinance dividends
  data/edgar.py              SEC client, CIK resolution, sector mapping
  fundamentals.py            point-in-time fundamentals from XBRL facts
  dividend_strength.py       the seven dividend rules
  scoring.py                 metrics, hard filters, scores
  universe.py                selection and monthly build
  cli.py                     command line entry point
tests/                       one test module per source module
```

---

### 1. feladat: projektváz és beállítások

**Fájlok:**
- Már a repóban: `.gitattributes`, `.gitignore`, `.env.template`, `README.md`, `README.hu.md`
- Új: `pyproject.toml`, `config/default.yaml`, `src/backtester/__init__.py`, `src/backtester/data/__init__.py`, `src/backtester/settings.py`
- Teszt: `tests/test_settings.py`

**Interfészek:**
- Ad: `load_settings(config_path: Path, env: Mapping[str, str]) -> Settings`
- `Settings` (frozen dataclass): `data_dir: Path`, `start: date`, `end: date`, `universe_size: int`, `sector_cap: int`, `keep_rank: int`, `min_universe: int`, `min_bars: int`, `min_roe: float`, `max_debt_to_equity: float`, `weight_quality: float`, `weight_valuation: float`, `weight_dividend: float`

- [ ] **1. lépés: a környezet létrehozása**

```powershell
py -3.13 -m venv "$env:LOCALAPPDATA\portfolio-backtester\venv"
& "$env:LOCALAPPDATA\portfolio-backtester\venv\Scripts\Activate.ps1"
```

Hozd létre a `pyproject.toml` fájlt (src elrendezés, a Technológia függőségei, `pytest` a `dev` extrában), majd `pip install -e ".[dev]"`.

A `config/default.yaml` az Általános előírások számait tartalmazza, plusz `start: 2016-01-01`, `end: 2026-11-30`. Kérd meg a felhasználót, hogy másolja a `.env.template` fájlt `.env` néven és töltse ki.

- [ ] **2. lépés: a bukó teszt megírása**

```python
def test_load_settings_reads_yaml_and_env(tmp_path):
    s = load_settings(Path("config/default.yaml"), {"BACKTESTER_DATA_DIR": str(tmp_path)})
    assert (s.universe_size, s.sector_cap, s.keep_rank, s.min_universe) == (30, 6, 40, 25)
    assert s.data_dir == tmp_path
    assert s.weight_quality + s.weight_valuation + s.weight_dividend == pytest.approx(1.0)

def test_load_settings_requires_data_dir():
    with pytest.raises(ValueError, match="BACKTESTER_DATA_DIR"):
        load_settings(Path("config/default.yaml"), {})
```

- [ ] **3. lépés:** futtasd: `pytest tests/test_settings.py -v`. Elvárt: FAIL (import hiba).
- [ ] **4. lépés: a `load_settings` megvalósítása.**
- [ ] **5. lépés: a teszt újrafuttatása.** Elvárt: PASS.
- [ ] **6. lépés: commit** `chore: scaffold project and settings` (a `git status` alapján ellenőrizd, hogy a `.env` nincs stage-elve).

---

### 2. feladat: fájl-gyorsítótár

**Fájlok:**
- Új: `src/backtester/cache.py`
- Teszt: `tests/test_cache.py`

**Interfészek:**
- Ad: `DataCache(root: Path)`, metódusai: `frame(key: str, loader: Callable[[], pd.DataFrame], refresh: bool = False) -> pd.DataFrame` (Parquet) és `json(key: str, loader: Callable[[], Any], refresh: bool = False) -> Any`
- `class EmptyDataError(Exception)`: akkor dobódik, ha a loader üres táblát vagy `None`/üres tárolót ad; ilyenkor semmi nem íródik ki.
- A kulcsok relatív útvonalak, például `prices/AAPL`.

- [ ] **1. lépés: a bukó teszt megírása**

```python
def test_frame_is_loaded_once(tmp_path):
    calls = []
    def loader():
        calls.append(1)
        return pd.DataFrame({"a": [1]})
    cache = DataCache(tmp_path)
    cache.frame("prices/X", loader)
    cache.frame("prices/X", loader)
    assert len(calls) == 1

def test_empty_result_is_not_cached(tmp_path):
    cache = DataCache(tmp_path)
    with pytest.raises(EmptyDataError):
        cache.frame("prices/X", pd.DataFrame)
    assert cache.frame("prices/X", lambda: pd.DataFrame({"a": [1]})).shape == (1, 1)

def test_loader_error_leaves_no_file(tmp_path):
    def boom():
        raise ConnectionError()
    with pytest.raises(ConnectionError):
        DataCache(tmp_path).json("edgar/1", boom)
    assert not any(p.is_file() for p in tmp_path.rglob("*"))
```

- [ ] **2. lépés:** futtasd: `pytest tests/test_cache.py -v`. Elvárt: FAIL.
- [ ] **3. lépés: a `DataCache` megvalósítása.** Ideiglenes fájlba írj, majd `replace()`, hogy a megszakított futás ne hagyjon félkész fájlt.
- [ ] **4. lépés: a teszt újrafuttatása.** Elvárt: PASS.
- [ ] **5. lépés: commit** `feat: add file cache`.

---

### 3. feladat: időpont szerinti S&P 500 tagság

**Fájlok:**
- Új: `src/backtester/data/membership.py`
- Teszt: `tests/test_membership.py`

**Interfészek:**
- Ad: `Membership.from_frame(frame: pd.DataFrame) -> Membership`, `Membership.members(as_of: date) -> list[str]` (rendezett), `download_membership(cache: DataCache, refresh: bool = False) -> Membership`

- [ ] **1. lépés: a forrásfájl megvizsgálása.** A [fja05680/sp500][sp500-repo] repóból töltsd le az `S&P 500 Historical Components & Changes (Updated).csv` fájlt. A nyers fájlt **még nem vizsgáltuk meg**. A terv `date` és `tickers` (vesszővel elválasztott) oszlopokat feltételez, a tickereken esetleg `-YYYYMM` törlési utótaggal. Nyisd meg a fájlt, és ha eltér, a megvalósítás előtt igazítsd hozzá az alábbi teszt bemenetét.

- [ ] **2. lépés: a bukó teszt megírása**

```python
FRAME = pd.DataFrame({
    "date": ["2018-01-02", "2018-06-18"],
    "tickers": ["AAA,BRK.B,OLD-201806", "AAA,BRK.B,NEW"],
})

@pytest.mark.parametrize("as_of, expected", [
    (date(2018, 6, 17), ["AAA", "BRK.B", "OLD"]),
    (date(2018, 6, 18), ["AAA", "BRK.B", "NEW"]),
])
def test_members_as_of(as_of, expected):
    assert Membership.from_frame(FRAME).members(as_of) == expected

def test_members_before_history_raises():
    with pytest.raises(ValueError):
        Membership.from_frame(FRAME).members(date(2017, 12, 31))
```

- [ ] **3. lépés:** futtasd: `pytest tests/test_membership.py -v`. Elvárt: FAIL.
- [ ] **4. lépés: a három függvény megvalósítása.** Csak a sor végi, `-` és hat számjegy alakú utótagot vágd le.
- [ ] **5. lépés: a teszt újrafuttatása.** Elvárt: PASS.
- [ ] **6. lépés: szúrópróba valós adaton**, az eredményt írd a `README.md`-be: a `TSLA` 2020-12-01-jén nincs benne, 2021-01-04-én benne van; 2018-01-02-án a `META` vagy az `FB` szerepel; minden évkezdő lista 495–510 tickeres.
- [ ] **7. lépés: commit** `feat: add point-in-time index membership`.

---

### 4. feladat: árak és felaprózások (Alpaca)

**Fájlok:**
- Új: `src/backtester/data/prices.py`
- Teszt: `tests/test_prices.py`

**Interfészek:**
- Használja: `DataCache`, `Settings.start`, `Settings.end`
- Ad: `PriceStore(cache, bar_loader: Callable[[str], pd.DataFrame], split_loader: Callable[[str], pd.Series])`
  - `bars(ticker) -> pd.DataFrame`: növekvő `DatetimeIndex` (dátum, időzóna nélkül), oszlopok `open, high, low, close, volume`, **korrigálatlan**
  - `splits(ticker) -> pd.Series`: ex-dátum index, arány `új/régi` (4:1 felaprózásnál 4.0); ha nincs, üres
- `split_factor(splits: pd.Series, after: date, through: date) -> float`: az `after < ex_date <= through` arányok szorzata
- `alpaca_loaders(key: str, secret: str, start: date, end: date) -> tuple[bar_loader, split_loader]`

- [ ] **1. lépés: a bukó teszt megírása**

```python
SPLITS = pd.Series([4.0, 0.5], index=pd.to_datetime(["2020-08-31", "2022-03-01"]))

@pytest.mark.parametrize("after, through, expected", [
    (date(2020, 8, 28), date(2020, 8, 31), 4.0),
    (date(2020, 8, 31), date(2021, 1, 1), 1.0),
    (date(2020, 1, 1), date(2023, 1, 1), 2.0),
])
def test_split_factor(after, through, expected):
    assert split_factor(SPLITS, after, through) == expected

def test_ticker_without_splits_is_not_an_error(tmp_path):
    store = PriceStore(DataCache(tmp_path), bar_loader=None, split_loader=lambda t: pd.Series(dtype=float))
    assert store.splits("KO").empty
```

Az üres felaprózás-sor érvényes adat, ezért a `splits` nem vezetheti az üres eredményt `EmptyDataError`-ba; az üres `bars` eredménynek viszont oda kell vezetnie.

- [ ] **2. lépés:** futtasd: `pytest tests/test_prices.py -v`. Elvárt: FAIL.
- [ ] **3. lépés: megvalósítás.** Gyertyák: `StockHistoricalDataClient`, `Adjustment.RAW`, `DataFeed.SIP`, napi idősík. Felaprózások: `CorporateActionsClient`, forward és reverse split.
- [ ] **4. lépés: a teszt újrafuttatása.** Elvárt: PASS.
- [ ] **5. lépés: a valódi API ellenőrzése** a felhasználó kulcsaival, az eredmény a `README.md`-be: a gyertyák 2016 januárjától indulnak; a felaprózásoknál az AAPL 4.0 (2020-08-31) és az NVDA 10.0 (2024-06-10) látszik; próbáld ki a kivezetett `TWTR`, `ATVI`, `SIVB` tickereket. **Ha hiányoznak a felaprózások, vagy a SIP előzményt elutasítja, állj meg és kérdezd meg a felhasználót**, mielőtt adatforrást cserélsz.
- [ ] **6. lépés: commit** `feat: add Alpaca price and split provider`.

---

### 5. feladat: SEC EDGAR kliens, CIK-feloldás és szektorok

**Fájlok:**
- Új: `src/backtester/data/edgar.py`, `config/cik_overrides.csv` (fejléc: `ticker,cik,note`)
- Teszt: `tests/test_edgar.py`

**Interfészek:**
- Ad: `EdgarClient(cache: DataCache, user_agent: str)`, metódusai: `ticker_map() -> dict[str, int]`, `company_facts(cik: int) -> dict`, `sic(cik: int) -> int`
- `resolve_cik(ticker: str, ticker_map: dict[str, int], overrides: dict[str, int]) -> int | None` (a felülírás nyer; a SEC `BRK-B` alakot ír, ezért mindkét írásmódot illeszd)
- `sector_from_sic(sic: int) -> str`

Végpontok ([EDGAR API-k][edgar-api]): `www.sec.gov/files/company_tickers.json`, `data.sec.gov/api/xbrl/companyfacts/CIK##########.json`, `data.sec.gov/submissions/CIK##########.json`. Küldj `User-Agent` fejlécet, másodpercenként legfeljebb 8 kéréssel.

Szektorleképezés, az első illeszkedés nyer, egyébként `Industrials`:

| SIC | Szektor |
|---|---|
| 1300–1399, 2900–2999 | Energy |
| 2830–2836, 3840–3851, 8000–8099 | Health Care |
| 3570–3579, 3670–3679, 7370–7379 | Information Technology |
| 4800–4899, 7810–7849 | Communication Services |
| 4900–4999 | Utilities |
| 6798, 6500–6599 | Real Estate |
| 6000–6799 | Financials |
| 2000–2199, 5400–5499 | Consumer Staples |
| 2300–2399, 3710–3719, 5200–5999, 7000–7099 | Consumer Discretionary |
| 1000–1499, 2600–2699, 2800–2899, 3300–3399 | Materials |

- [ ] **1. lépés: a bukó teszt megírása**

```python
@pytest.mark.parametrize("sic, sector", [
    (2834, "Health Care"), (2810, "Materials"), (6798, "Real Estate"),
    (6021, "Financials"), (7372, "Information Technology"), (3560, "Industrials"),
])
def test_sector_from_sic(sic, sector):
    assert sector_from_sic(sic) == sector

@pytest.mark.parametrize("ticker, expected", [("BRK.B", 1067983), ("FB", 1326801), ("ZZZZ", None)])
def test_resolve_cik(ticker, expected):
    assert resolve_cik(ticker, {"BRK-B": 1067983}, {"FB": 1326801}) == expected
```

- [ ] **2. lépés:** futtasd: `pytest tests/test_edgar.py -v`. Elvárt: FAIL.
- [ ] **3. lépés: megvalósítás.**
- [ ] **4. lépés: a teszt újrafuttatása.** Elvárt: PASS.
- [ ] **5. lépés: commit** `feat: add EDGAR client and sector mapping`.

---

### 6. feladat: időpont szerinti fundamentumok

**Fájlok:**
- Új: `src/backtester/fundamentals.py`
- Teszt: `tests/test_fundamentals.py`

**Interfészek:**
- Használja: az 5. feladat nyers `company_facts` szótárát
- Ad: `snapshot(facts: dict, as_of: date) -> Fundamentals`
- `Fundamentals` (frozen dataclass), ismeretlen esetén `None`: `net_income_ttm, revenue_ttm, fcf_ttm, equity, debt: float | None`, `debt_assumed_zero: bool`, `shares: float | None`, `shares_date: date | None`, `earnings_growth: float | None`, `fcf_by_year: dict[int, float]`, `dividends_paid_by_year: dict[int, float]`

XBRL-fogalomlisták, periódusonként az előrébb álló élvez elsőbbséget:

| Mező | XBRL-fogalmak (`us-gaap`, ha nincs más jelölve) |
|---|---|
| nettó eredmény | `NetIncomeLoss`, `ProfitLoss` |
| árbevétel | `RevenueFromContractWithCustomerExcludingAssessedTax`, `Revenues`, `SalesRevenueNet` |
| működési cash flow | `NetCashProvidedByUsedInOperatingActivities`, `NetCashProvidedByUsedInOperatingActivitiesContinuingOperations` |
| capex | `PaymentsToAcquirePropertyPlantAndEquipment`, `PaymentsToAcquireProductiveAssets` |
| kifizetett osztalék | `PaymentsOfDividendsCommonStock`, `PaymentsOfDividends` |
| saját tőke | `StockholdersEquity`, `StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest` |
| adósság | `LongTermDebtNoncurrent` + `LongTermDebtCurrent` + `ShortTermBorrowings`; ha nincs noncurrent érték: `LongTermDebt` + `ShortTermBorrowings` |
| részvényszám | `dei:EntityCommonStockSharesOutstanding`, különben `WeightedAverageNumberOfDilutedSharesOutstanding` |

Szabályok:
- Csak a `filed < as_of` tények maradnak; `(start, end)` páronként a legkésőbb beadott érték.
- TTM: a legkésőbbi periódusvég, a leghosszabb időtartammal. Ha 350–380 nap, az maga a TTM. Különben TTM = az a legutóbbi teljes év, amely ott ér véget, ahol a folyó évi halmozott időszak kezdődik (±10 nap) + folyó YTD − előző évi YTD (±20 nap). Ha bármelyik rész hiányzik, vagy a legutóbbi periódusvég 15 hónapnál régebbi: `None`.
- FCF = működési cash flow − capex; hiányzó capex esetén `None`.
- Ha egyetlen adósságfogalom sincs: `debt = 0.0`, `debt_assumed_zero = True`.
- `earnings_growth`: az éves nettó eredmény 3 éves CAGR-je; `None`, ha bármelyik vége `<= 0`.
- `*_by_year`: teljes éves periódusok, a periódusvég éve a kulcs.

- [ ] **1. lépés: a bukó teszt megírása**

```python
def fact(start, end, val, filed):
    return {"start": start, "end": end, "val": val, "filed": filed}

def facts_with(concept, entries):
    return {"facts": {"us-gaap": {concept: {"units": {"USD": entries}}}}}

NI = facts_with("NetIncomeLoss", [
    fact("2019-01-01", "2019-12-31", 100, "2020-02-15"),
    fact("2019-01-01", "2019-06-30", 40, "2019-08-01"),
    fact("2020-01-01", "2020-06-30", 55, "2020-08-01"),
    fact("2019-01-01", "2019-12-31", 90, "2021-02-15"),   # restatement
])

@pytest.mark.parametrize("as_of, ttm", [
    (date(2020, 2, 15), None),    # filed that day: not yet usable
    (date(2020, 3, 1), 100),
    (date(2020, 9, 1), 115),      # 100 + 55 - 40
])
def test_ttm_uses_only_earlier_filings(as_of, ttm):
    assert snapshot(NI, as_of).net_income_ttm == ttm

def test_stale_filing_gives_none():
    assert snapshot(NI, date(2023, 6, 1)).net_income_ttm is None

def test_non_calendar_fiscal_year():
    f = facts_with("NetIncomeLoss", [fact("2019-07-01", "2020-06-30", 80, "2020-08-01")])
    assert snapshot(f, date(2020, 9, 1)).net_income_ttm == 80

def test_empty_facts():
    s = snapshot({"facts": {}}, date(2020, 1, 1))
    assert (s.net_income_ttm, s.fcf_ttm, s.equity, s.shares) == (None, None, None, None)
    assert s.debt == 0.0 and s.debt_assumed_zero
```

- [ ] **2. lépés:** futtasd: `pytest tests/test_fundamentals.py -v`. Elvárt: FAIL.
- [ ] **3. lépés: a `snapshot` megvalósítása** a táblázat és a szabályok szerint.
- [ ] **4. lépés: a teszt újrafuttatása.** Elvárt: PASS.
- [ ] **5. lépés: commit** `feat: add point-in-time fundamentals`.

---

### 7. feladat: osztalékok és a hét osztalékszabály

**Fájlok:**
- Új: `src/backtester/data/dividends.py`, `src/backtester/dividend_strength.py`
- Teszt: `tests/test_dividend_strength.py`

**Interfészek:**
- Használja: `DataCache`, `Fundamentals.fcf_by_year`, `Fundamentals.dividends_paid_by_year`
- Ad: `DividendStore(cache, loader: Callable[[str], pd.Series]).dividends(ticker) -> pd.Series` (ex-dátum index, részvényenként, **a mai felaprózási bázisra korrigálva**; az üres érvényes a nem fizetőknél). A letöltési hiba továbbterjed, nem válik „nem fizet osztalékot” eredménnyé.
- `yfinance_dividend_loader(ticker) -> pd.Series`
- `regular_dividends(dividends: pd.Series) -> pd.Series`: eldobja azokat a kifizetéseket, amelyek nagyobbak a legfeljebb 8 korábbi megtartott kifizetés mediánjának 2,5-szeresénél
- `assess(dividends, adjusted_close: pd.Series, fcf_by_year, paid_by_year, index_yield: float, as_of: date) -> DividendStrength`, mezői: `rules: tuple[bool, ...]` (7 elem) és `score: float` (= teljesült / 7 × 100). Az `adjusted_close` ugyanazon a felaprózási bázison van, mint a `dividends`.

Szabályok (a meredekségek `1e-9` tűréssel hasonlítandók, tehát a lapos sor nulla meredekségű; a nem számítható szabály `False`; éves DPS = a rendszeres osztalékok összege az `as_of` előtti **lezárt** naptári évekre):

1. Az utolsó 5 éves változás mindegyike pozitív (6 lezárt év kell).
2. A teljes előzményben sincs 0,5%-nál nagyobb éves csökkenés.
3. Az utolsó 5 éves növekedési ütem meredeksége `>= 0` (`np.polyfit`, elsőfokú).
4. `1.5 × index_yield <= yield <= 5 × index_yield`, ahol yield = az utolsó 365 nap rendszeres osztaléka / utolsó záróár.
5. `yield + min(DGR3, DGR5) >= 0.09`.
6. Az utolsó kifizetett osztalék / FCF `< 0.75`, és a legfeljebb 5 éves meredekség `<= 0` (3 év kell; bármely FCF `<= 0` esetén bukik).
7. A jelenlegi hozam a legfeljebb 5 éves napi hozamátlag felett van (252 záróár kell).

- [ ] **1. lépés: a bukó teszt megírása**

```python
def quarterly(first_year, annual_dps):
    dates, values = [], []
    for i, dps in enumerate(annual_dps):
        for month in (2, 5, 8, 11):
            dates.append(pd.Timestamp(first_year + i, month, 10))
            values.append(dps / 4)
    return pd.Series(values, index=pd.DatetimeIndex(dates))

def run(divs, as_of=date(2020, 3, 2)):
    close = pd.Series(100.0, index=pd.bdate_range("2015-01-01", "2020-02-28"))
    years = {y: 100.0 for y in range(2015, 2020)}
    paid = {y: 50.0 for y in range(2015, 2020)}
    return assess(divs, close, years, paid, index_yield=0.018, as_of=as_of)

def test_steady_grower_passes_quality_rules():
    r = run(quarterly(2014, [2.00, 2.20, 2.42, 2.662, 2.9282, 3.22102, 3.543122]))
    assert r.rules[0] and r.rules[1] and r.rules[5]

def test_special_dividend_and_current_year_are_not_cuts():
    divs = quarterly(2014, [2.0, 2.1, 2.2, 2.3, 2.4, 2.5, 2.6])
    special = pd.Series([6.0], index=pd.DatetimeIndex(["2016-12-01"]))
    r = run(pd.concat([divs, special]).sort_index())
    assert r.rules[0] and r.rules[1]

def test_cut_fails_rules_one_and_two():
    r = run(quarterly(2014, [2.0, 2.2, 2.4, 1.2, 1.4, 1.6, 1.8]))
    assert not r.rules[0] and not r.rules[1]

def test_non_payer_scores_zero():
    assert run(pd.Series(dtype=float, index=pd.DatetimeIndex([]))).score == 0
```

- [ ] **2. lépés:** futtasd: `pytest tests/test_dividend_strength.py -v`. Elvárt: FAIL.
- [ ] **3. lépés: mindkét modul megvalósítása.** A dátumokat szigorú egyenlőtlenséggel hasonlítsd az `as_of`-hoz.
- [ ] **4. lépés: a teszt újrafuttatása.** Elvárt: PASS.
- [ ] **5. lépés: commit** `feat: add dividend strength rules`.

---

### 8. feladat: mutatók, kizáró szűrők és pontok

**Fájlok:**
- Új: `src/backtester/scoring.py`
- Teszt: `tests/test_scoring.py`

**Interfészek:**
- Használja: `Fundamentals`, `DividendStrength`, `split_factor`, `Settings`
- Ad: `compute_metrics(ticker: str, sector: str, f: Fundamentals, last_close: float, splits: pd.Series, dividend_score: float, bar_count: int, as_of: date) -> Metrics`
- `Metrics` (frozen): `ticker, sector, roe, fcf_margin, debt_to_equity, pe, peg, fcf_yield: float | None` (az első kettő szöveg), `dividend_score: float`, `bar_count: int`
- `rejection_reasons(m: Metrics, settings) -> list[str]`, lehetséges értékek: `short_history`, `no_earnings`, `no_fcf`, `low_roe`, `high_debt`, `missing_data`
- `score(candidates: list[Metrics], settings) -> pd.DataFrame` ticker indexszel, oszlopok `quality, valuation, dividend, total`, `total` szerint csökkenő, majd ticker szerint

Definíciók: `shares_now = f.shares × split_factor(splits, f.shares_date, as_of)`; piaci kapitalizáció = `last_close × shares_now`; `pe` = kapitalizáció / TTM nettó eredmény; `peg` = `pe / (earnings_growth × 100)` csak `> 0` növekedésnél; ROE és adósság/tőke csak `> 0` saját tőkénél (különben `None`, ami `low_roe` elutasítást ad). Az összetevők percentilis rangok (0–100) a szűrőkön átjutott jelöltek között, a hiányzó érték rangja 0: minőség = a ROE, az FCF-marzs és az alacsony adósság/tőke átlaga; értékeltség = az alacsony P/E, az alacsony PEG és a magas FCF-hozam átlaga. A `Financials` szektornál a minőség nem tartalmazza az adósság/tőkét.

- [ ] **1. lépés: a bukó teszt megírása**

```python
S = load_settings(Path("config/default.yaml"), {"BACKTESTER_DATA_DIR": "."})

def fundamentals(**kw):
    base = dict(net_income_ttm=100.0, revenue_ttm=1000.0, fcf_ttm=80.0, equity=500.0, debt=100.0,
                debt_assumed_zero=False, shares=10.0, shares_date=date(2020, 8, 1),
                earnings_growth=0.1, fcf_by_year={}, dividends_paid_by_year={})
    return Fundamentals(**(base | kw))

def metrics(f, close=200.0, splits=pd.Series(dtype=float), sector="Industrials"):
    return compute_metrics("X", sector, f, close, splits, 0.0, 600, date(2020, 10, 1))

def test_split_after_filing_does_not_change_pe():
    split = pd.Series([4.0], index=pd.DatetimeIndex(["2020-08-31"]))
    assert metrics(fundamentals(), 200.0).pe == pytest.approx(20.0)
    assert metrics(fundamentals(), 50.0, split).pe == pytest.approx(20.0)

@pytest.mark.parametrize("equity", [0.0, -50.0])
def test_non_positive_equity_is_rejected(equity):
    m = metrics(fundamentals(equity=equity))
    assert m.roe is None and m.debt_to_equity is None
    assert "low_roe" in rejection_reasons(m, S)

@pytest.mark.parametrize("sector, rejected", [("Industrials", True), ("Financials", False)])
def test_debt_filter_skips_financials(sector, rejected):
    m = metrics(fundamentals(debt=900.0), sector=sector)
    assert ("high_debt" in rejection_reasons(m, S)) is rejected

def test_roe_of_exactly_15_percent_is_rejected():
    f = fundamentals(net_income_ttm=150.0, equity=1000.0)
    assert "low_roe" in rejection_reasons(metrics(f), S)
```

- [ ] **2. lépés:** futtasd: `pytest tests/test_scoring.py -v`. Elvárt: FAIL.
- [ ] **3. lépés: megvalósítás.**
- [ ] **4. lépés: a teszt újrafuttatása.** Elvárt: PASS.
- [ ] **5. lépés: commit** `feat: add filters and scoring`.

---

### 9. feladat: univerzum-kiválasztás és havi összeállítás

**Fájlok:**
- Új: `src/backtester/universe.py`
- Teszt: `tests/test_universe.py`

**Interfészek:**
- Használja: minden fentit
- Ad: `select(ranked: list[tuple[str, str]], previous: set[str], size: int, sector_cap: int, keep_rank: int) -> list[str]` (a `ranked` elemei `(ticker, szektor)`, a legjobb elöl; az eredmény rangsorrendben)
- `price_status(bars: pd.DataFrame, as_of: date) -> str | None`: `no_price`, vagy `stale_price`, ha az `as_of` előtti utolsó gyertya 7 naptári napnál régebbi
- `Providers` (frozen): `membership, prices, dividends, edgar, cik_overrides`
- `build_month(as_of: date, previous: set[str], providers: Providers, settings: Settings) -> MonthResult`, mezői: `selected: list[str]`, `candidates: pd.DataFrame` (indextagonként egy sor: mutatók, pontok, `selected`, `reasons` `;` jellel összefűzve), `warnings: list[str]`

Kiválasztás: először a `keep_rank` rangon belüli, már bent lévő cégek rangsorrendben, utána feltöltés a többiből rangsorrendben, mindkettő a szektorkorlát mellett, legfeljebb `size` darabig.

Tagonként: hiányzó CIK → `no_cik`; `EmptyDataError` vagy HTTP 404 → `no_price` vagy `missing_data`; minden más hiba megszakítja az összeállítást, hogy egy szolgáltatáskiesés ne zsugoríthassa csendben az univerzumot. `index_yield` = a SPY utolsó 365 napjának rendszeres osztaléka (a SPY ugyanazokon a tárolókon át) / SPY utolsó záróára, mindkettő a mai felaprózási bázison. Mai bázisú záróár = nyers záróár / `split_factor(splits, bar_date, date.max)`.

- [ ] **1. lépés: a bukó teszt megírása**

```python
RANKED = [(f"T{i:02d}", "A" if i < 5 else "B") for i in range(10)]

def test_sector_cap():
    assert select(RANKED, set(), size=4, sector_cap=2, keep_rank=6) == ["T00", "T01", "T05", "T06"]

@pytest.mark.parametrize("incumbent, kept", [("T05", True), ("T06", False)])
def test_incumbent_hysteresis(incumbent, kept):
    ranked = [(f"T{i:02d}", f"S{i}") for i in range(10)]
    assert (incumbent in select(ranked, {incumbent}, size=3, sector_cap=6, keep_rank=6)) is kept

@pytest.mark.parametrize("last_bar, status", [("2020-09-30", None), ("2020-06-01", "stale_price")])
def test_price_status(last_bar, status):
    bars = pd.DataFrame({"close": [1.0]}, index=pd.DatetimeIndex([last_bar]))
    assert price_status(bars, date(2020, 10, 1)) == status
```

Add hozzá: `test_build_month_end_to_end` hamis szolgáltatókkal, három taggal (egy átmegy, egy elavult árú, egy CIK nélküli): állítsd, hogy `selected == ["GOOD"]`, a két `reasons` érték `stale_price` és `no_cik`, és a `warnings` említi a 25-ös minimumot. `test_build_month_ignores_future_data`: későbbi gyertyák, osztalékok és beadások hozzáfűzése nem változtatja a `candidates` táblát (`pd.testing.assert_frame_equal`). `test_outage_aborts`: a `ConnectionError`-t dobó szolgáltató hibája továbbterjed.

- [ ] **2. lépés:** futtasd: `pytest tests/test_universe.py -v`. Elvárt: FAIL.
- [ ] **3. lépés: megvalósítás.**
- [ ] **4. lépés:** futtasd: `pytest -v`. Elvárt: minden PASS.
- [ ] **5. lépés: commit** `feat: add monthly universe build`.

---

### 10. feladat: parancssor, lefedettségi riport és futás valós adaton

**Fájlok:**
- Új: `src/backtester/cli.py`
- Módosul: `README.md`, `config/cik_overrides.csv`
- Teszt: `tests/test_cli.py`

**Interfészek:**
- Használja: `build_month`, `load_settings`
- Ad: `python -m backtester.cli build-universe --from YYYY-MM --to YYYY-MM --out DIR`
- `decision_days(bars: pd.DataFrame, first: str, last: str) -> list[date]`: minden hónap első SPY kereskedési napja
- Kimenet: havonta `DIR/universe_YYYY-MM.csv` (a `candidates` tábla), valamint `DIR/coverage.csv` a `month, members, no_cik, no_price, stale_price, missing_data, selected` oszlopokkal
- Minden hónap `previous` halmaza az előző havi kiválasztás; az első hónap üresen indul.

- [ ] **1. lépés: a bukó teszt megírása**

```python
def test_decision_days_are_first_trading_days():
    bars = pd.DataFrame(index=pd.DatetimeIndex(["2018-12-31", "2019-01-02", "2019-01-03", "2019-02-01"]))
    assert decision_days(bars, "2019-01", "2019-02") == [date(2019, 1, 2), date(2019, 2, 1)]
```

Add hozzá a `test_cli_is_deterministic` tesztet: futtasd a `main` függvényt kétszer hamis szolgáltatókkal, két könyvtárba, és hasonlítsd össze a fájlok bájtjait.

- [ ] **2. lépés:** futtasd: `pytest tests/test_cli.py -v`. Elvárt: FAIL.
- [ ] **3. lépés: a `cli.py` megvalósítása** `argparse`-szal és `main(argv: list[str], providers: Providers | None = None) -> int` függvénnyel. A `.env`-et `python-dotenv` tölti be.
- [ ] **4. lépés:** futtasd: `pytest -v`. Elvárt: minden PASS.
- [ ] **5. lépés: rövid valós futás:** `python -m backtester.cli build-universe --from 2019-01 --to 2019-03 --out output`. Két kiválasztott céget ellenőrizz kézzel a beadásaik alapján (TTM nettó eredmény, saját tőke, utolsó záróár), és jegyezd fel a `README.md`-ben.
- [ ] **6. lépés: teljes futás** `--from 2017-01 --to 2026-11`. Vegyél fel CIK-felülírásokat a leggyakoribb `no_cik` tickerekhez, és futtasd újra.
- [ ] **7. lépés: lefedettségi riport** a `README.md`-ben: a `no_cik`, `no_price`, `stale_price`, `missing_data` miatt elutasított tag-hónapok aránya, és a 25 cég alatti hónapok. **Ha a tag-hónapok több mint 5%-ánál hiányzik ár vagy fundamentum, állj meg és egyeztess a felhasználóval** az M2 előtt (ez a specifikáció legnagyobb kockázata).
- [ ] **8. lépés: commit** `feat: add universe CLI and coverage report`.

**Az M1 akkor kész,** ha 2017-01-től bármely hónapra előáll az univerzumfájl minden jelölt indoklásával, a tesztek átmennek, és a lefedettségi számok le vannak írva.
