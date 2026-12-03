<!-- Hyperlinks -->
[spec]: ../../../specification.md
[plan-hu]: 2026-12-03-m1-data-and-universe.hu.md
[sp500-repo]: https://github.com/fja05680/sp500
[edgar-api]: https://www.sec.gov/search-filings/edgar-application-programming-interfaces
[alpaca-docs]: https://docs.alpaca.markets/

<!-- Image links -->

# M1: Data and Point-in-Time Universe Implementation Plan

[Magyar változat][plan-hu]

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** For any month from 2017-01 on, produce the investable universe from data known at that time, with a stated reason for every candidate that was kept or rejected.

**Architecture:** Thin data providers write into a local file cache. Pure functions turn cached data into a point-in-time snapshot, filter it, score it and assemble the universe. Only the providers touch the network, so everything else is tested offline with hand-made data.

**Tech Stack:** Python 3.13, pandas, NumPy, pyarrow, PyYAML, python-dotenv, requests, alpaca-py, yfinance, pytest.

**Spec:** [specification.md][spec]. Read sections 4, 7.2, 9 and 11.

## Global Constraints

- Project root: `Projects/Portfolio backtester/`, the root of the private GitHub repository `Gwergilius/portfolio-backtester`. All paths below are relative to it.
- Documentation exists in English (`*.md`) and Hungarian (`*.hu.md`). A change to one is made to the other in the same commit. `README.md` notes in the tasks below also go into `README.hu.md`.
- Python 3.13 (`py -3.13`). Code, identifiers and comments in English. Docstrings on every non-private module, class and function.
- Virtual environment and data cache live **outside** Google Drive: venv in `%LOCALAPPDATA%\portfolio-backtester\venv`, cache in `BACKTESTER_DATA_DIR`.
- Secrets only in `.env` (git-ignored, copied from `.env.template`): `APCA_API_KEY_ID`, `APCA_API_SECRET_KEY`, `SEC_USER_AGENT`, `BACKTESTER_DATA_DIR`. The user types the values; never invent or print them. `SEC_USER_AGENT` is the user's own contact string.
- **No look-ahead:** for a decision date `as_of`, use only prices dated `< as_of`, filings with `filed < as_of`, dividends with ex-date `< as_of`, and membership effective `<= as_of`.
- Universe numbers: size 30, max 6 per sector, incumbents kept while ranked `<= 40`. Fewer than 25 passing: keep the universe small and warn; never loosen thresholds.
- Hard filters: `>= 252` daily bars; TTM net income `> 0`; TTM free cash flow `> 0`; ROE `> 0.15`; debt/equity `< 1.0` (not applied to sector `Financials`).
- Score weights: quality 0.35, valuation 0.30, dividend strength 0.35. Score range 0–100.
- Canonical ticker notation uses a dot (`BRK.B`). Only the yfinance provider converts to `BRK-B`.
- Deterministic: same cache and config give byte-identical output. Ties are broken by ticker, ascending.
- Tests: pytest, offline. No test may call the network.
- `.gitattributes` normalizes text to LF; `*.bat`, `*.cmd`, `*.ps1` use CRLF; binaries marked `binary`.

## Review Focus

1. **Stock split between the filing date and `as_of`:** market cap and P/E must not jump by the split ratio. (Task 8)
2. **Renamed, delisted or reused ticker:** a price series that stops before `as_of` must give a visible `stale_price` rejection, never a silently old price. (Task 9)
3. **A failed or empty download:** it must not be cached as valid data and quietly shrink the universe. (Task 2)
4. **Special dividend and the unfinished current year:** neither may be read as a dividend cut. (Task 7)
5. **Zero or negative equity:** ROE and debt/equity must not look excellent; the company is rejected. (Task 8)

## File Structure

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

### Task 1: Project scaffold and settings

**Files:**
- Already in the repository: `.gitattributes`, `.gitignore`, `.env.template`, `README.md`, `README.hu.md`
- Create: `pyproject.toml`, `config/default.yaml`, `src/backtester/__init__.py`, `src/backtester/data/__init__.py`, `src/backtester/settings.py`
- Test: `tests/test_settings.py`

**Interfaces:**
- Produces: `load_settings(config_path: Path, env: Mapping[str, str]) -> Settings`
- `Settings` (frozen dataclass): `data_dir: Path`, `start: date`, `end: date`, `universe_size: int`, `sector_cap: int`, `keep_rank: int`, `min_universe: int`, `min_bars: int`, `min_roe: float`, `max_debt_to_equity: float`, `weight_quality: float`, `weight_valuation: float`, `weight_dividend: float`

- [ ] **Step 1: Create the environment**

```powershell
py -3.13 -m venv "$env:LOCALAPPDATA\portfolio-backtester\venv"
& "$env:LOCALAPPDATA\portfolio-backtester\venv\Scripts\Activate.ps1"
```

Create `pyproject.toml` (src layout, dependencies from Tech Stack, `pytest` in the `dev` extra), then `pip install -e ".[dev]"`.

`config/default.yaml` holds the Global Constraints numbers plus `start: 2016-01-01`, `end: 2026-11-30`. Ask the user to copy `.env.template` to `.env` and fill it in.

- [ ] **Step 2: Write the failing test**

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

- [ ] **Step 3: Run** `pytest tests/test_settings.py -v`. Expected: FAIL (import error).
- [ ] **Step 4: Implement `load_settings`.**
- [ ] **Step 5: Run the test again.** Expected: PASS.
- [ ] **Step 6: Commit** `chore: scaffold project and settings` (check with `git status` that `.env` is not staged).

---

### Task 2: File cache

**Files:**
- Create: `src/backtester/cache.py`
- Test: `tests/test_cache.py`

**Interfaces:**
- Produces: `DataCache(root: Path)` with `frame(key: str, loader: Callable[[], pd.DataFrame], refresh: bool = False) -> pd.DataFrame` (Parquet) and `json(key: str, loader: Callable[[], Any], refresh: bool = False) -> Any`
- `class EmptyDataError(Exception)`: raised when the loader returns an empty frame or `None`/empty container; nothing is written.
- Keys are relative paths such as `prices/AAPL`.

- [ ] **Step 1: Write the failing test**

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

- [ ] **Step 2: Run** `pytest tests/test_cache.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement `DataCache`.** Write to a temporary file, then `replace()`, so an interrupted run leaves no partial file.
- [ ] **Step 4: Run the test again.** Expected: PASS.
- [ ] **Step 5: Commit** `feat: add file cache`.

---

### Task 3: Point-in-time S&P 500 membership

**Files:**
- Create: `src/backtester/data/membership.py`
- Test: `tests/test_membership.py`

**Interfaces:**
- Produces: `Membership.from_frame(frame: pd.DataFrame) -> Membership`, `Membership.members(as_of: date) -> list[str]` (sorted), `download_membership(cache: DataCache, refresh: bool = False) -> Membership`

- [ ] **Step 1: Inspect the source file.** From [fja05680/sp500][sp500-repo] download `S&P 500 Historical Components & Changes (Updated).csv`. The raw file has **not** been inspected yet. This plan assumes columns `date` and `tickers` (comma-separated), possibly with a `-YYYYMM` removal suffix on tickers. Open the file, and if it differs, adjust the test input below before implementing.

- [ ] **Step 2: Write the failing test**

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

- [ ] **Step 3: Run** `pytest tests/test_membership.py -v`. Expected: FAIL.
- [ ] **Step 4: Implement** the three functions. Strip only a trailing `-` plus six digits.
- [ ] **Step 5: Run the test again.** Expected: PASS.
- [ ] **Step 6: Spot-check real data** and record the result in `README.md`: `TSLA` is absent on 2020-12-01 and present on 2021-01-04; `META` or `FB` is present on 2018-01-02; each year-start list has 495–510 tickers.
- [ ] **Step 7: Commit** `feat: add point-in-time index membership`.

---

### Task 4: Prices and splits (Alpaca)

**Files:**
- Create: `src/backtester/data/prices.py`
- Test: `tests/test_prices.py`

**Interfaces:**
- Consumes: `DataCache`, `Settings.start`, `Settings.end`
- Produces: `PriceStore(cache, bar_loader: Callable[[str], pd.DataFrame], split_loader: Callable[[str], pd.Series])`
  - `bars(ticker) -> pd.DataFrame`: ascending `DatetimeIndex` (dates, no timezone), columns `open, high, low, close, volume`, **unadjusted**
  - `splits(ticker) -> pd.Series`: ex-date index, ratio `new/old` (4.0 for a 4:1 split); empty if none
- `split_factor(splits: pd.Series, after: date, through: date) -> float`: product of ratios with `after < ex_date <= through`
- `alpaca_loaders(key: str, secret: str, start: date, end: date) -> tuple[bar_loader, split_loader]`

- [ ] **Step 1: Write the failing test**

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

An empty split series is valid data, so `splits` must not route an empty result into `EmptyDataError`; an empty `bars` result must.

- [ ] **Step 2: Run** `pytest tests/test_prices.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement.** Bars: `StockHistoricalDataClient` with `Adjustment.RAW`, `DataFeed.SIP`, daily timeframe. Splits: `CorporateActionsClient`, forward and reverse splits.
- [ ] **Step 4: Run the test again.** Expected: PASS.
- [ ] **Step 5: Verify the real API** with the user's keys and record in `README.md`: bars start in January 2016; splits show AAPL 4.0 on 2020-08-31 and NVDA 10.0 on 2024-06-10; try the removed tickers `TWTR`, `ATVI`, `SIVB`. **If splits are missing or SIP history is refused, stop and ask the user** before changing the data source.
- [ ] **Step 6: Commit** `feat: add Alpaca price and split provider`.

---

### Task 5: SEC EDGAR client, CIK resolution and sectors

**Files:**
- Create: `src/backtester/data/edgar.py`, `config/cik_overrides.csv` (header `ticker,cik,note`)
- Test: `tests/test_edgar.py`

**Interfaces:**
- Produces: `EdgarClient(cache: DataCache, user_agent: str)` with `ticker_map() -> dict[str, int]`, `company_facts(cik: int) -> dict`, `sic(cik: int) -> int`
- `resolve_cik(ticker: str, ticker_map: dict[str, int], overrides: dict[str, int]) -> int | None` (override wins; SEC writes `BRK-B`, so match both notations)
- `sector_from_sic(sic: int) -> str`

Endpoints ([EDGAR APIs][edgar-api]): `www.sec.gov/files/company_tickers.json`, `data.sec.gov/api/xbrl/companyfacts/CIK##########.json`, `data.sec.gov/submissions/CIK##########.json`. Send `User-Agent`, at most 8 requests per second.

Sector mapping, first match wins, otherwise `Industrials`:

| SIC | Sector |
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

- [ ] **Step 1: Write the failing test**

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

- [ ] **Step 2: Run** `pytest tests/test_edgar.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run the test again.** Expected: PASS.
- [ ] **Step 5: Commit** `feat: add EDGAR client and sector mapping`.

---

### Task 6: Point-in-time fundamentals

**Files:**
- Create: `src/backtester/fundamentals.py`
- Test: `tests/test_fundamentals.py`

**Interfaces:**
- Consumes: the raw `company_facts` dict from Task 5
- Produces: `snapshot(facts: dict, as_of: date) -> Fundamentals`
- `Fundamentals` (frozen dataclass), `None` where unknown: `net_income_ttm, revenue_ttm, fcf_ttm, equity, debt: float | None`, `debt_assumed_zero: bool`, `shares: float | None`, `shares_date: date | None`, `earnings_growth: float | None`, `fcf_by_year: dict[int, float]`, `dividends_paid_by_year: dict[int, float]`

Concept lists, earlier entries preferred per period:

| Field | XBRL concepts (`us-gaap` unless noted) |
|---|---|
| net income | `NetIncomeLoss`, `ProfitLoss` |
| revenue | `RevenueFromContractWithCustomerExcludingAssessedTax`, `Revenues`, `SalesRevenueNet` |
| operating cash flow | `NetCashProvidedByUsedInOperatingActivities`, `NetCashProvidedByUsedInOperatingActivitiesContinuingOperations` |
| capex | `PaymentsToAcquirePropertyPlantAndEquipment`, `PaymentsToAcquireProductiveAssets` |
| dividends paid | `PaymentsOfDividendsCommonStock`, `PaymentsOfDividends` |
| equity | `StockholdersEquity`, `StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest` |
| debt | `LongTermDebtNoncurrent` + `LongTermDebtCurrent` + `ShortTermBorrowings`; if no noncurrent value, `LongTermDebt` + `ShortTermBorrowings` |
| shares | `dei:EntityCommonStockSharesOutstanding`, else `WeightedAverageNumberOfDilutedSharesOutstanding` |

Rules:
- Keep only facts with `filed < as_of`; per `(start, end)` keep the latest filed value.
- TTM: take the latest period end, longest duration. If it is 350–380 days, that is the TTM. Otherwise TTM = last full year ending where the current year-to-date starts (±10 days) + current YTD − prior-year YTD (±20 days). Any part missing, or latest end older than 15 months: `None`.
- FCF = operating cash flow − capex; missing capex means `None`.
- No debt concept at all: `debt = 0.0`, `debt_assumed_zero = True`.
- `earnings_growth`: 3-year CAGR of annual net income; `None` if either end is `<= 0`.
- `*_by_year`: full-year periods, keyed by the period-end year.

- [ ] **Step 1: Write the failing test**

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

- [ ] **Step 2: Run** `pytest tests/test_fundamentals.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement** `snapshot` following the table and rules.
- [ ] **Step 4: Run the test again.** Expected: PASS.
- [ ] **Step 5: Commit** `feat: add point-in-time fundamentals`.

---

### Task 7: Dividends and the seven dividend rules

**Files:**
- Create: `src/backtester/data/dividends.py`, `src/backtester/dividend_strength.py`
- Test: `tests/test_dividend_strength.py`

**Interfaces:**
- Consumes: `DataCache`, `Fundamentals.fcf_by_year`, `Fundamentals.dividends_paid_by_year`
- Produces: `DividendStore(cache, loader: Callable[[str], pd.Series]).dividends(ticker) -> pd.Series` (ex-date index, per share, **adjusted to today's split basis**; empty is valid for non-payers). A download error propagates; it is not turned into "pays no dividend".
- `yfinance_dividend_loader(ticker) -> pd.Series`
- `regular_dividends(dividends: pd.Series) -> pd.Series`: drops payments larger than 2.5 × the median of up to 8 previous kept payments
- `assess(dividends, adjusted_close: pd.Series, fcf_by_year, paid_by_year, index_yield: float, as_of: date) -> DividendStrength` with `rules: tuple[bool, ...]` (length 7) and `score: float` (= passed / 7 × 100). `adjusted_close` is on the same split basis as `dividends`.

Rules (slopes are compared with a tolerance of `1e-9`, so a flat series counts as zero slope; an uncomputable rule is `False`; annual DPS = sum of regular dividends per **complete** calendar year before `as_of`):

1. Each of the last 5 annual changes is positive (needs 6 complete years).
2. No annual decrease larger than 0.5% anywhere in the history.
3. Slope of the last 5 annual growth rates `>= 0` (`np.polyfit`, degree 1).
4. `1.5 × index_yield <= yield <= 5 × index_yield`, yield = last 365 days of regular dividends / last close.
5. `yield + min(DGR3, DGR5) >= 0.09`.
6. Latest dividends paid / FCF `< 0.75` and the slope over up to 5 years `<= 0` (needs 3 years; any FCF `<= 0` fails).
7. Current yield above the mean daily trailing yield of up to 5 years (needs 252 closes).

- [ ] **Step 1: Write the failing test**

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

- [ ] **Step 2: Run** `pytest tests/test_dividend_strength.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement** both modules. Compare dates strictly with `as_of`.
- [ ] **Step 4: Run the test again.** Expected: PASS.
- [ ] **Step 5: Commit** `feat: add dividend strength rules`.

---

### Task 8: Metrics, hard filters and scores

**Files:**
- Create: `src/backtester/scoring.py`
- Test: `tests/test_scoring.py`

**Interfaces:**
- Consumes: `Fundamentals`, `DividendStrength`, `split_factor`, `Settings`
- Produces: `compute_metrics(ticker: str, sector: str, f: Fundamentals, last_close: float, splits: pd.Series, dividend_score: float, bar_count: int, as_of: date) -> Metrics`
- `Metrics` (frozen): `ticker, sector, roe, fcf_margin, debt_to_equity, pe, peg, fcf_yield: float | None` (strings for the first two), `dividend_score: float`, `bar_count: int`
- `rejection_reasons(m: Metrics, settings) -> list[str]` from `short_history`, `no_earnings`, `no_fcf`, `low_roe`, `high_debt`, `missing_data`
- `score(candidates: list[Metrics], settings) -> pd.DataFrame` indexed by ticker, columns `quality, valuation, dividend, total`, sorted by `total` descending then ticker

Definitions: `shares_now = f.shares × split_factor(splits, f.shares_date, as_of)`; market cap = `last_close × shares_now`; `pe` = market cap / TTM net income; `peg` = `pe / (earnings_growth × 100)` only if growth `> 0`; ROE, debt/equity only if equity `> 0` (otherwise `None`, which rejects as `low_roe`). Components are percentile ranks (0–100) among the passing candidates, missing value ranks 0: quality = mean of ROE, FCF margin, low debt/equity; valuation = mean of low P/E, low PEG, high FCF yield. For `Financials`, quality omits debt/equity.

- [ ] **Step 1: Write the failing test**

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

- [ ] **Step 2: Run** `pytest tests/test_scoring.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run the test again.** Expected: PASS.
- [ ] **Step 5: Commit** `feat: add filters and scoring`.

---

### Task 9: Universe selection and monthly build

**Files:**
- Create: `src/backtester/universe.py`
- Test: `tests/test_universe.py`

**Interfaces:**
- Consumes: everything above
- Produces: `select(ranked: list[tuple[str, str]], previous: set[str], size: int, sector_cap: int, keep_rank: int) -> list[str]` (`ranked` is `(ticker, sector)`, best first; result in rank order)
- `price_status(bars: pd.DataFrame, as_of: date) -> str | None`: `no_price`, or `stale_price` if the last bar before `as_of` is more than 7 calendar days old
- `Providers` (frozen): `membership, prices, dividends, edgar, cik_overrides`
- `build_month(as_of: date, previous: set[str], providers: Providers, settings: Settings) -> MonthResult` with `selected: list[str]`, `candidates: pd.DataFrame` (one row per index member: metrics, scores, `selected`, `reasons` joined by `;`), `warnings: list[str]`

Selection: first take incumbents ranked `<= keep_rank` in rank order, then fill from the rest in rank order, both under the sector cap, up to `size`.

Per member: missing CIK gives `no_cik`; `EmptyDataError` or HTTP 404 gives `no_price` or `missing_data`; any other error aborts the build, so an outage never shrinks the universe silently. `index_yield` = SPY regular dividends of the last 365 days (SPY through the same stores) / SPY last close, both on today's split basis. A close on today's basis = raw close / `split_factor(splits, bar_date, date.max)`.

- [ ] **Step 1: Write the failing test**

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

Add `test_build_month_end_to_end` with fake providers for three members (one passing, one with a stale price, one without CIK): assert `selected == ["GOOD"]`, the two `reasons` are `stale_price` and `no_cik`, and `warnings` mentions the minimum of 25. Add `test_build_month_ignores_future_data`: appending later bars, dividends and filings leaves `candidates` unchanged (`pd.testing.assert_frame_equal`). Add `test_outage_aborts`: a provider raising `ConnectionError` propagates.

- [ ] **Step 2: Run** `pytest tests/test_universe.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** `pytest -v`. Expected: all PASS.
- [ ] **Step 5: Commit** `feat: add monthly universe build`.

---

### Task 10: Command line, coverage report and real-data run

**Files:**
- Create: `src/backtester/cli.py`
- Modify: `README.md`, `config/cik_overrides.csv`
- Test: `tests/test_cli.py`

**Interfaces:**
- Consumes: `build_month`, `load_settings`
- Produces: `python -m backtester.cli build-universe --from YYYY-MM --to YYYY-MM --out DIR`
- `decision_days(bars: pd.DataFrame, first: str, last: str) -> list[date]`: first SPY trading day of each month
- Output: `DIR/universe_YYYY-MM.csv` per month (the `candidates` frame), `DIR/coverage.csv` with columns `month, members, no_cik, no_price, stale_price, missing_data, selected`
- Each month's `previous` is the prior month's selection; the first month starts empty.

- [ ] **Step 1: Write the failing test**

```python
def test_decision_days_are_first_trading_days():
    bars = pd.DataFrame(index=pd.DatetimeIndex(["2018-12-31", "2019-01-02", "2019-01-03", "2019-02-01"]))
    assert decision_days(bars, "2019-01", "2019-02") == [date(2019, 1, 2), date(2019, 2, 1)]
```

Add `test_cli_is_deterministic`: run `main` twice with fake providers into two directories and compare file bytes.

- [ ] **Step 2: Run** `pytest tests/test_cli.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement** `cli.py` with `argparse` and `main(argv: list[str], providers: Providers | None = None) -> int`. Load `.env` with `python-dotenv`.
- [ ] **Step 4: Run** `pytest -v`. Expected: all PASS.
- [ ] **Step 5: Short real run:** `python -m backtester.cli build-universe --from 2019-01 --to 2019-03 --out output`. Check by hand two selected companies against their filings (TTM net income, equity, last close) and note it in `README.md`.
- [ ] **Step 6: Full run** `--from 2017-01 --to 2026-11`. Add CIK overrides for the most frequent `no_cik` tickers and rerun.
- [ ] **Step 7: Report coverage** in `README.md`: share of member-months rejected for `no_cik`, `no_price`, `stale_price`, `missing_data`, and months below 25 companies. **If more than 5% of member-months lack price or fundamentals, stop and discuss with the user** before M2 (the spec's largest risk).
- [ ] **Step 8: Commit** `feat: add universe CLI and coverage report`.

**M1 is done when** any month from 2017-01 on yields a universe file with a reason for every candidate, the tests pass, and the coverage numbers are written down.
