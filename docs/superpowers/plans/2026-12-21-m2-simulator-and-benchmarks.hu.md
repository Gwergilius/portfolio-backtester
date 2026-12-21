<!-- Hyperlinks -->
[spec]: ../../../specification.hu.md
[plan-en]: 2026-12-21-m2-simulator-and-benchmarks.md
[plan-m1]: 2026-12-03-m1-data-and-universe.hu.md
[ecb-hist]: https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.csv
[fred-dtb3]: https://fred.stlouisfed.org/graph/fredgraph.csv?id=DTB3

<!-- Image links -->

# M2: Szimulátor, benchmarkok és mutatók – megvalósítási terv

[English version][plan-en]

> **Végrehajtóknak:** KÖTELEZŐ ALKÉSZSÉG: a terv feladatonkénti végrehajtásához használd a superpowers:subagent-driven-development (ajánlott) vagy a superpowers:executing-plans készséget. A lépések jelölőnégyzetes (`- [ ]`) szintaxist használnak.

**Cél:** Az alapstratégiát (P1), a stop nélküli változatát (P0) és a havi befizetéses változatát (P1-D) lefuttatni az M1 univerzumon, a B1–B3 benchmarkok és a partner referenciája (R1) mellett, és egyetlen mutatókészlettel összehasonlítani őket.

**Architektúra:** Az új `src/backtester/sim/` csomag napi lépésű motort tartalmaz, többdevizás készpénz-főkönyv fölött. Egyszerű pandas bemeneteket fogyaszt (korrigált árak, árfolyamsorok, univerzumlisták), így minden hálózat nélkül, kézzel készített adatokon tesztelhető. A B3 ugyanaz a motor SPY-jal; a B1 és B2 kis, zárt alakú felhalmozás. A 9. előadás moduljai (`simulator.py`, `metrics.py`, `government.py`) érintetlenek maradnak; a `metrics.py` és a `government.py` újrahasznosul.

**Technológiák:** Python 3.13, pandas, NumPy, PyYAML, requests, pytest (mind szerepel már a `pyproject.toml`-ban).

**Specifikáció:** [specification.hu.md][spec]. Olvasd a 3., 5.1, 6., 7. és 11. fejezetet (M2 sor). Az M1-et [az M1 terv][plan-m1] írja le.

## Globális keretfeltételek

- A projekt gyökere `Projects/Portfolio backtester/`; minden útvonal ehhez képest relatív. A munka a `feature/m2-simulator` ágon történik.
- A dokumentáció angolul (`*.md`) és magyarul (`*.hu.md`) is létezik; az egyik módosítása ugyanabban a commitban a másikra is átvezetendő.
- Python 3.13; a kód, az azonosítók és a kommentek angolul; minden nem privát modulnak, osztálynak és függvénynek docstring. A tesztek hálózat nélküli pytest tesztek, `tests/test_sim_*.py` néven.
- Induló befizetés 1 000 000 Ft a futás első kereskedési napján. **A havi befizetés opcionális, alapértéke 0** (a havi 100 000 Ft csak a P1-D változatban van).
- Döntési nap: minden hónap (és a futás) első kereskedési napja. A jel a nap záróárából számolódik, a teljesülés a **következő kereskedési nap nyitóárán**, csúszással.
- Költségek, mind konfigurációs érték: jutalék 0,0035 USD/db, megbízásonként legalább 0,35 USD; devizaváltás 0,03%; TBSZ havidíj 2000 Ft (a havi jutalék beleszámít, a hiányzó részt levonják); osztalék-levonás 30%; a készpénz nem kamatozik. **A 0,05%-os csúszás e terv feltevése (a specifikáció nem ad számot): a felülvizsgálatkor a felhasználó hagyja jóvá.**
- Korlátok: egy papír legfeljebb 15%, egy szektor legfeljebb 30%; a korlát a vételt blokkolja. Trailing stop 10%, újrasúlyozási sáv a célsúly 25%-a, havi döntésenként legfeljebb 3 vétel (az induló vétel, az éves újrakalibrálás, a stop- és a díj miatti eladás ettől mentes).
- A számítás EUR-ban, az [EKB referencia-árfolyamokkal][ecb-hist]; a jelentés a végértéket HUF-ban is mutatja.
- Stop és árak: splitekkel korrigált, osztalék nélküli záróárak. Az osztalék az ex-napon jóváíródik az előző zárásnál birtokolt darabszámra.
- **Nincs look-ahead** és **determinisztikus**: ugyanaz a bemenet bájtra azonos kimenetet ad.
- Az M2-ben a súlyozás 1/N a 15%-os korláttal. A súlyozási módszerek és kiválasztási szabályuk az M3 része; a motor a súlyozást függvényként kapja (3. feladat).
- Nem része (M3): egész darabos futás, paraméter-kísérletek, grafikonok, S2–S7.

## Felülvizsgálati fókusz

1. **Havi befizetés nélkül (az alapérték):** a futásnak egyetlen befizetéssel is működnie kell; az XIRR és a TWR nem oszthat nullával, és az összhozamban egyezniük kell. (9. feladat)
2. **TBSZ havidíj, amikor nincs készpénz:** a díj nem vihet a készpénz nulla alá; a hiányt arányos eladás fedezi. (7. feladat)
3. **Hiányzó árak:** a célpapírnak nincs ára a teljesülés napján, felfüggesztett vagy kivezetett papír a portfólióban. Se összeomlás, se kitalált ár; a kivezetett pozíció az utolsó ismert áron zár. (7. feladat)
4. **Részvényfelaprózás (split) a tartás alatt:** az érték és a darabszám nem ugorhat a split arányával. (2. feladat)
5. **Árelőzmény nélküli célpapír az újrakalibráláskor:** figyelmeztetéssel kimarad, a súlya készpénz marad. (7. feladat)

## Fájlszerkezet

```text
config/default.yaml                 új szakasz: `simulation:`
config/partner_reference_tickers.csv  ISIN -> ticker megfeleltetés az R1-hez
src/backtester/sim/
  config.py                         CostModel, RunConfig, load_run_config
  data.py                           EKB és FRED beolvasás, splittel korrigált árak
  targets.py                        univerzumlisták, 1/N súlyok
  ledger.py                         többdevizás készpénz, pozíciók, költségszámítás
  engine.py                         run_backtest és RunResult
  summary.py                        egy futás mutatói
  benchmarks.py                     B1 (DKJ), B2 (kincstárjegy), B3 (SPY futás), R1
src/backtester/cli.py               új parancs: `backtest`
tests/test_sim_*.py                 forrásmodulonként egy tesztmodul, plusz test_sim_engine_*.py
```

---

### 1. feladat: Ág, futási konfiguráció és költségmodell

**Fájlok:**
- Létrehozandó: `src/backtester/sim/__init__.py`, `src/backtester/sim/config.py`
- Módosítandó: `config/default.yaml` (új `simulation:` szakasz)
- Teszt: `tests/test_sim_config.py`

**Interfészek:**
- Előállítja: `CostModel` (befagyasztott dataclass): `commission_per_share: float`, `commission_min_usd: float`, `fx_fee: float`, `slippage: float`, `dividend_tax: float`, `tbsz_monthly_fee_huf: float`.
- Előállítja: `RunConfig` (befagyasztott dataclass): `start: date`, `end: date`, `initial_huf: float`, `monthly_huf: float`, `stop: float | None`, `band: float | None`, `max_buys: int`, `max_weight: float`, `max_sector_weight: float`, `costs: CostModel`.
- Előállítja: `load_run_config(path: Path, start: date, end: date, **overrides) -> RunConfig`: beolvassa a `simulation:` szakaszt, és az `overrides`-ban megadott mezőket felülírja (például `monthly_huf=100_000`, `stop=None`).

- [ ] **1. lépés: A függő specifikációmódosítás commitolása ágon.** `git switch -c feature/m2-simulator`, majd a `specification.md` és `specification.hu.md` commitja: `docs: monthly deposit optional, default 0`.
- [ ] **2. lépés: A bukó tesztek megírása**

```python
def test_defaults_from_yaml():
    cfg = load_run_config(Path("config/default.yaml"), date(2020, 1, 2), date(2025, 12, 31))
    assert (cfg.initial_huf, cfg.monthly_huf, cfg.stop, cfg.band) == (1_000_000, 0, 0.10, 0.25)
    assert (cfg.max_buys, cfg.max_weight, cfg.max_sector_weight) == (3, 0.15, 0.30)
    assert (cfg.costs.commission_per_share, cfg.costs.commission_min_usd) == (0.0035, 0.35)
    assert (cfg.costs.fx_fee, cfg.costs.dividend_tax, cfg.costs.tbsz_monthly_fee_huf) == (0.0003, 0.30, 2000)

def test_overrides_replace_fields():
    cfg = load_run_config(Path("config/default.yaml"), date(2020, 1, 2), date(2020, 12, 31), monthly_huf=100_000, stop=None)
    assert cfg.monthly_huf == 100_000 and cfg.stop is None
```

- [ ] **3. lépés: Futtatás:** `pytest tests/test_sim_config.py -v`. Várt eredmény: BUKIK (importhiba).
- [ ] **4. lépés: Megvalósítás:** a dataclassok és a `load_run_config` a `sim/config.py`-ban; a `config/default.yaml` `simulation:` kulcsai a globális keretfeltételek értékeivel (`slippage: 0.0005`, megjegyzéssel, hogy ez feltevés).
- [ ] **5. lépés: Futtatás.** Várt eredmény: MEGY.
- [ ] **6. lépés: Commit:** `feat: simulation configuration and cost model`.

---

### 2. feladat: Árfolyam, kincstárjegy és splittel korrigált piaci adat

**Fájlok:**
- Létrehozandó: `src/backtester/sim/data.py`
- Teszt: `tests/test_sim_data.py`

**Interfészek:**
- Fogyasztja: `DataCache.json/frame` (cache.py), `PriceStore.bars/splits`, `DividendStore.dividends`, `adjust_for_splits` (lásd a docstringjüket).
- Előállítja: `FxRates` (befagyasztott dataclass): `eurusd: pd.Series`, `eurhuf: pd.Series`, mindkettő napi (egység / 1 EUR), előre kitöltve.
- Előállítja: `parse_ecb_history(text: str) -> FxRates` és `parse_fred_series(text: str) -> pd.Series` (törtként, például 0,0525; a FRED hiányjelét, a `.`-ot, elhagyja).
- Előállítja: `load_fx(cache: DataCache) -> FxRates` és `load_tbill(cache: DataCache) -> pd.Series`; letöltik az [EKB történeti fájlt][ecb-hist] és a [FRED DTB3-at][fred-dtb3] `with_retries`-on át, és a szöveget gyorsítótárazzák; üres letöltést nem tárolnak.
- Előállítja: `split_adjusted(bars: pd.DataFrame, splits: pd.Series, dividends: pd.Series) -> pd.DataFrame` `open`, `close`, `dividend` oszlopokkal, kereskedési napok indexével, a **legutolsó split-alapon** (a split előtti árakat a hányadosával osztja, az osztalékot ugyanígy).
- Előállítja: `load_bars(prices, dividends, tickers: Sequence[str]) -> dict[str, pd.DataFrame]`.

- [ ] **1. lépés: A bukó tesztek megírása**

```python
def test_split_does_not_change_value():  # Review Focus 4
    bars = frame(open=[100, 100, 25], close=[100, 100, 26], dates=["2024-01-02", "2024-01-03", "2024-01-04"])
    out = split_adjusted(bars, pd.Series([4.0], index=[pd.Timestamp("2024-01-04")]), pd.Series(dtype=float))
    assert list(out["close"]) == [25, 25, 26]          # 100 shares before the split == 400 after
    assert list(out["open"]) == [25, 25, 25]

def test_dividend_is_on_the_adjusted_basis():
    out = split_adjusted(bars_with_split, splits, pd.Series([2.0], index=[pd.Timestamp("2024-01-03")]))
    assert out.loc["2024-01-03", "dividend"] == 0.5     # 4:1 split on 2024-01-04

def test_parse_ecb_history():
    text = "Date,USD,HUF,\n2024-01-03,1.10,390.0,\n2024-01-02,1.09,388.0,\n"
    fx = parse_ecb_history(text)
    assert fx.eurusd["2024-01-02"] == 1.09 and fx.eurhuf["2024-01-03"] == 390.0   # sorted ascending

def test_parse_fred_drops_missing_and_scales():
    s = parse_fred_series("DATE,DTB3\n2024-01-01,.\n2024-01-02,5.25\n")
    assert list(s) == [0.0525]
```

- [ ] **2. lépés: Futtatás:** `pytest tests/test_sim_data.py -v`. Várt eredmény: BUKIK.
- [ ] **3. lépés: Megvalósítás** a `sim/data.py`-ban. Nézd meg, hogyan tolja el az osztalékot az `adjust_for_splits`; ha az alap egyezik, használd újra, különben oszd a későbbi splitek összesített arányával.
- [ ] **4. lépés: Futtatás.** Várt eredmény: MEGY.
- [ ] **5. lépés: Commit:** `feat: FX, T-bill and split-adjusted data for the simulator`.

---

### 3. feladat: Univerzumlisták és célsúlyok

**Fájlok:**
- Létrehozandó: `src/backtester/sim/targets.py`
- Teszt: `tests/test_sim_targets.py`

**Interfészek:**
- Előállítja: `load_universe_lists(folder: Path) -> dict[pd.Period, pd.Series]`: az M1 kimenetének minden `universe_YYYY-MM.csv` fájljából a `selected == True` sorok `sector` értéke, tickerrel indexelve, ticker szerint rendezve.
- Előállítja: `WeightFn = Callable[[date, Sequence[str], float], dict[str, float]]` (argumentumok: döntési nap, tickerek, egy papír legnagyobb súlya).
- Előállítja: `equal_weights(as_of: date, tickers: Sequence[str], max_weight: float) -> dict[str, float]`: mindegyik `min(1/N, max_weight)`; a maradékot nem osztja ki (készpénz marad). Üres bemenetre `{}`.

- [ ] **1. lépés: A bukó tesztek megírása**

```python
def test_equal_weights_below_cap_leaves_cash():
    w = equal_weights(date(2024, 1, 2), list("ABCD"), 0.15)       # 1/4 > 15%
    assert w == {t: 0.15 for t in "ABCD"} and sum(w.values()) == pytest.approx(0.60)

def test_equal_weights_thirty_stocks():
    assert set(equal_weights(date(2024, 1, 2), [f"T{i}" for i in range(30)], 0.15).values()) == {pytest.approx(1 / 30)}

def test_load_universe_lists_reads_only_selected(tmp_path):
    write_csv(tmp_path / "universe_2024-01.csv", {"MSFT": ("Technology", True), "XOM": ("Energy", False)})
    lists = load_universe_lists(tmp_path)
    assert list(lists[pd.Period("2024-01")].index) == ["MSFT"]
    assert lists[pd.Period("2024-01")]["MSFT"] == "Technology"
```

- [ ] **2. lépés: Futtatás:** `pytest tests/test_sim_targets.py -v`. Várt eredmény: BUKIK.
- [ ] **3. lépés: Megvalósítás:** `load_universe_lists`, `equal_weights` és a `WeightFn` alias.
- [ ] **4. lépés: Futtatás.** Várt eredmény: MEGY.
- [ ] **5. lépés: Commit:** `feat: universe lists and equal target weights`.

---

### 4. feladat: Főkönyv és költségszámítás

**Fájlok:**
- Létrehozandó: `src/backtester/sim/ledger.py`
- Teszt: `tests/test_sim_ledger.py`

**Interfészek:**
- Fogyasztja: `CostModel` (1. feladat).
- Előállítja: `class Ledger(costs: CostModel)` `cash: dict[str, float]` (kulcsok: `"HUF"`, `"USD"`) és `shares: dict[str, float]` mezőkkel; futásonként egy példány.
- Előállítja: `Ledger.deposit_huf(amount: float) -> None`.
- Előállítja: `Ledger.buy(ticker: str, budget_usd: float, open_price: float, usdhuf: float) -> Fill | None`: legfeljebb `budget_usd`-t költ. Előbb az USD készpénzt használja, a többit forintból váltja `usdhuf` árfolyamon, a váltott összegre a váltási díjjal. A megbízás jutaléka USD-ben `max(0.35, 0.0035 * darab)`, az ár `open_price * (1 + slippage)`. `None`-t ad, ha a keret nem fedezi a minimális jutalékot és még egy pozitív összeget.
- Előállítja: `Ledger.sell(ticker: str, shares: float, open_price: float) -> Fill`: az ár `open_price * (1 - slippage)`; a bevétel a jutalékkal csökkentve az USD készpénzbe kerül.
- Előállítja: `Fill` (befagyasztott dataclass): `ticker`, `side` (`"buy"|"sell"`), `shares`, `price`, `commission_usd`, `fx_cost_usd`, `slippage_usd`.
- Előállítja: `Ledger.dividend(ticker: str, per_share: float) -> float`: az USD készpénzhez jóváírja a `darab * per_share * (1 - dividend_tax)` összeget, és visszaadja a levont adót USD-ben.
- Előállítja: `Ledger.pay_fee_huf(amount_huf: float, usdhuf: float) -> float`: előbb a forint készpénzből, aztán az USD készpénzből (váltási díjjal) fizet, és visszaadja azt a HUF összeget, amelyet **nem** tudott kifizetni.

- [ ] **1. lépés: A bukó tesztek megírása** (kézzel számolt értékek; a globális keretfeltételekből)

```python
def test_buy_converts_forint_and_charges_costs():
    led = Ledger(COSTS)                      # fx 0.0003, slippage 0.0005, commission 0.0035 / min 0.35
    led.deposit_huf(500_000)
    fill = led.buy("A", budget_usd=1250.0, open_price=100.0, usdhuf=400.0)
    usd = 1250.0 * (1 - 0.0003)              # forint converted to a USD 1250 budget, 0.03% fee
    assert fill.commission_usd == 0.35       # 12.48 shares * 0.0035 = 0.044 < minimum
    assert fill.shares == pytest.approx((usd - 0.35) / 100.05)
    assert led.cash["USD"] == pytest.approx(0.0, abs=1e-9)
    assert led.cash["HUF"] == pytest.approx(500_000 - 1250.0 * 400.0)

def test_sell_applies_slippage_and_commission():
    led = ledger_holding("A", shares=10, usd=0)
    fill = led.sell("A", 10, open_price=100.0)
    assert fill.price == pytest.approx(99.95) and led.cash["USD"] == pytest.approx(10 * 99.95 - 0.35)

def test_dividend_withholding():
    led = ledger_holding("A", shares=10, usd=0)
    assert led.dividend("A", 1.0) == pytest.approx(3.0) and led.cash["USD"] == pytest.approx(7.0)

def test_fee_uses_forint_then_dollars_and_reports_shortfall():
    led = Ledger(COSTS); led.deposit_huf(1000); led.cash["USD"] = 1.0
    # 1,000 HUF cash + USD 1.00 (= 400 * (1 - 0.0003) = 399.88 HUF) pays 1,399.88 of 2,000
    assert led.pay_fee_huf(2000, usdhuf=400.0) == pytest.approx(600.12)
    assert led.cash == {"HUF": 0.0, "USD": 0.0}
```

- [ ] **2. lépés: Futtatás:** `pytest tests/test_sim_ledger.py -v`. Várt eredmény: BUKIK.
- [ ] **3. lépés: Megvalósítás:** `Ledger` és `Fill`. A készpénz sosem lesz negatív; minden metódus, amely nem tud teljesen fizetni, kevesebbet csinál, soha nem többet.
- [ ] **4. lépés: Futtatás.** Várt eredmény: MEGY.
- [ ] **5. lépés: Commit:** `feat: multi-currency ledger with the IBKR TBSZ cost arithmetic`.

---

### 5. feladat: Motormag: naptár, befizetések, induló vétel, osztalék, havi vételek

**Fájlok:**
- Létrehozandó: `src/backtester/sim/engine.py`
- Teszt: `tests/test_sim_engine_core.py`

**Interfészek:**
- Fogyasztja: `Ledger`, `RunConfig`, `FxRates`, `WeightFn`/`equal_weights`, a `split_adjusted` árai, a `load_universe_lists` listái.
- Előállítja: `run_backtest(bars: dict[str, pd.DataFrame], fx: FxRates, universe: dict[pd.Period, pd.Series], config: RunConfig, weights: WeightFn = equal_weights) -> RunResult`.
- Előállítja: `RunResult` (befagyasztott dataclass): `value_eur: pd.Series` (napi összérték készpénzzel, záráskor), `flows_eur: pd.Series` (napi külső befizetés, EUR), `cash_eur: pd.Series`, `costs_eur: dict[str, float]` (kulcsok: `commission`, `fx`, `tbsz_fee`, `slippage`), `dividend_tax_eur: float`, `trades: pd.DataFrame` (oszlopok: `ticker, entry, exit, cost, proceeds, open`, ahogy a `metrics.trade_stats` várja, USD-ben), `orders: pd.DataFrame` (oszlopok: `date, ticker, side, reason, shares, price`), `warnings: list[str]`.
- A megbízás `reason` értékei: `initial`, `deposit`, `rebuy`, `rebalance`, `recalibration`, `stop`, `drop`, `fee`, `delisted`.

A napi ciklus (a naptár a `[start, end]` közti árnapok uniója), minden napon: (1) az ex-napi osztalékok jóváírása; (2) az előző napon sorba állított megbízások teljesítése a mai nyitón, előbb az eladások; (3) értékelés záráson; (4) döntési napon a befizetés jóváírása (az első napon az induló, később a `monthly_huf`), majd a következő nyitóra szóló megbízások sorba állítása. Az érték EUR-ban `HUF/eurhuf + USD/eurusd + pozíciók` a nap árfolyamain.

Vételi szabályok döntési napon (a 3. fejezet 1–3. szabálya): a célt a lista `weights(...)` értéke adja; az alulsúlyozott papírokat az értékben mért hiány rangsorolja a céltól; legfeljebb `max_buys` vétel, mindegyik `min(hiány, maradék készpénz)` összegért, törtdarabbal; az a vétel, amely egy papírt `max_weight` fölé vagy egy szektort `max_sector_weight` fölé vinne, csökken vagy elmarad. Az induló vétel és az újrakalibrálás minden célt megvesz, és mentes a `max_buys` alól.

- [ ] **1. lépés: A bukó tesztek megírása** (a specifikáció M2-kritériumának kézzel számolt mini-példája; minden költség 0, EURUSD 1,0, EURHUF 400, `max_weight` 1,0, `stop=None`, `band=None`, két papír, A és B a januári listában, kereskedési napok: 2024-01-02..04)

```python
# A: open 10,10,10  close 10,11,12     B: open 20,20,20  close 20,20,18
def test_mini_example_zero_costs():
    res = run_backtest(BARS, FX, UNIVERSE, config(initial_huf=400_000, costs=ZERO))
    assert res.orders[["ticker", "shares", "price"]].values.tolist() == [["A", 50, 10], ["B", 25, 20]]   # EUR 1000 -> 500 each, filled on day 2
    assert list(res.value_eur) == [1000, 1050, 1050]     # day 2: 50*11 + 25*20; day 3: 50*12 + 25*18
    assert list(res.flows_eur) == [1000, 0, 0]
    assert res.trades.empty or res.trades["open"].all()

def test_dividend_is_paid_on_the_ex_date_net_of_withholding():
    res = run_backtest(bars_with_dividend(A_day3=1.0), FX, UNIVERSE, config(costs=ZERO_WITH_TAX_30))
    assert res.value_eur.iloc[2] == pytest.approx(1050 + 50 * 1.0 * 0.7) and res.dividend_tax_eur == pytest.approx(15.0)

def test_monthly_deposit_buys_at_most_three_underweights():
    # five targets; deposit HUF 400,000 on 2024-02-01; shortfalls rank C > D > E > A > B
    res = run_backtest(FIVE_STOCKS, FX, UNIVERSE5, config(monthly_huf=400_000, costs=ZERO))
    assert list(res.orders.query("reason == 'deposit'")["ticker"]) == ["C", "D", "E"]

def test_deposit_cash_is_filled_next_open_not_same_day():
    res = run_backtest(BARS_TWO_MONTHS, FX, UNIVERSE, config(monthly_huf=400_000, costs=ZERO))
    assert res.orders.query("reason == 'deposit'")["date"].min() == pd.Timestamp("2024-02-02")  # decision 2024-02-01
```

- [ ] **2. lépés: Futtatás:** `pytest tests/test_sim_engine_core.py -v`. Várt eredmény: BUKIK.
- [ ] **3. lépés: Megvalósítás:** `run_backtest` és `RunResult`. A napi ciklus egyetlen függvényben maradjon, a megbízásépítő szabályok kis privát függvényekben (`_decide_buys`, `_apply_limits`), hogy a 6. és 7. feladat a ciklus átírása nélkül adhasson szabályt hozzá. A `run_backtest` `ValueError`-t dob, ha egy birtokolt tickernek egyáltalán nincs `bars` bejegyzése.
- [ ] **4. lépés: Futtatás.** Várt eredmény: MEGY.
- [ ] **5. lépés: Commit:** `feat: simulator core with deposits, dividends and monthly buys`.

---

### 6. feladat: Trailing stop, visszavétel és a stop nélküli változat

**Fájlok:**
- Módosítandó: `src/backtester/sim/engine.py`
- Teszt: `tests/test_sim_engine_stop.py`

**Interfészek:**
- Fogyasztja: az 5. feladat motorja. Új nyilvános nevet nem hoz létre: a `config.stop` a P1-nél `0.10`, a P0-nál `None`.

Szabály (a specifikáció 3. fejezetének 2. szabálya): a csúcs a vétel óta elért legmagasabb záróár (a vétel napjának zárása is számít). Ha `close <= peak * (1 - stop)`, a teljes pozíciót a következő nyitóra eladásra sorba állítjuk (`reason="stop"`). A bevétel a következő döntési napig készpénz marad, ott a papírt visszavesszük a célsúlyra, ha még a listán van (`reason="rebuy"`, beleszámít a `max_buys`-ba); a csúcs az új vételtől újraindul.

- [ ] **1. lépés: A bukó tesztek megírása** (egyetlen papír, A, nulla költség, a nyitó minden napon 10; a zárások a példákban)

```python
def test_stop_triggers_below_ten_percent_from_peak():
    # closes 10, 12, 12, 10.7, 10.7  -> 10.7 <= 12 * 0.9 = 10.8
    res = run_backtest(bars(closes=[10, 12, 12, 10.7, 10.7], opens=[10, 10, 10, 10, 10.5]), FX, U, config(stop=0.10, costs=ZERO))
    sale = res.orders.query("reason == 'stop'").iloc[0]
    assert sale["date"] == DAY5 and sale["price"] == 10.5          # signal day 4 close, fill day 5 open

def test_exactly_ten_percent_triggers_and_nine_does_not():
    assert stops(closes=[10, 12, 10.8]) and not stops(closes=[10, 12, 10.81])

def test_p0_never_sells_on_a_drop():
    res = run_backtest(bars(closes=[10, 12, 6, 6]), FX, U, config(stop=None, costs=ZERO))
    assert res.orders.query("side == 'sell'").empty

def test_proceeds_wait_for_the_next_decision_day_then_rebuy():
    res = run_backtest(TWO_MONTHS_AFTER_STOP, FX, U, config(stop=0.10, costs=ZERO))
    rebuy = res.orders.query("reason == 'rebuy'").iloc[0]
    assert rebuy["date"] == pd.Timestamp("2024-02-02") and res.cash_eur.loc["2024-01-25"] > 0   # idle in between

def test_peak_restarts_after_rebuy():
    # after the rebuy at 9, a close of 8.5 (-5.6% from the old peak 12 but < 10% from 9) must not trigger
    assert not stops_again(closes_after_rebuy=[9, 8.5])
```

- [ ] **2. lépés: Futtatás:** `pytest tests/test_sim_engine_stop.py -v`. Várt eredmény: BUKIK.
- [ ] **3. lépés: Megvalósítás:** pozíciónkénti csúcskövetés, a stop- és visszavételi szabály a motorban. Az összehasonlítás `1e-12` tűréssel, hogy a pontosan 10%-os eset kiváltódjon.
- [ ] **4. lépés: Futtatás.** Várt eredmény: MEGY.
- [ ] **5. lépés: Commit:** `feat: trailing stop with rebuy on the next decision day`.

---

### 7. feladat: Súlyfenntartás, éves újrakalibrálás, TBSZ havidíj és hiányzó árak

**Fájlok:**
- Módosítandó: `src/backtester/sim/engine.py`
- Teszt: `tests/test_sim_engine_portfolio.py`

**Interfészek:**
- Fogyasztja: az 5. és 6. feladat motorja. Új nyilvános nevet nem hoz létre.

Szabályok:
- **Sáv** (3. szabály): havi döntési napon az a papír, amelynek súlya (az összportfólió-értékhez képest) a `célsúly * (1 + band)` fölé kerül, a célsúlyra eladódik (`reason="rebalance"`; ezek az eladások nem számítanak a `max_buys`-ba). `band=None` kikapcsolja.
- **Újrakalibrálás** (1. szabály): január első kereskedési napján az adott hónap listája váltja a célokat. A listáról kiesők teljes egészében eladódnak (`drop`), a többi az új célra áll be (`recalibration`), előbb az eladások, hogy a bevétel fedezze a vételeket.
- **TBSZ havidíj:** minden hónap első kereskedési napján az előző hó díja `max(0, tbsz_monthly_fee_huf - az adott hónap jutalékai HUF-ban)`, a nap nyitóján, a `Ledger.pay_fee_huf`-fal fizetve; az utolsó hónap díját az utolsó napon vonjuk le. A hiányt minden pozíció arányos eladása fedezi a nyitón (`reason="fee"`), annyi, amennyi a hiányt és az eladások jutalékát fedezi; a készpénz sosem lesz negatív.
- **Hiányzó árak:** az a célpapír, amelynek a teljesülés napján nincs ára, aznap kimarad (a következő döntéskor újra próbáljuk), és figyelmeztetés kerül a listába; az a papír, amelynek az újrakalibráláskor egyáltalán nincs ára, figyelmeztetéssel kimarad, a súlya készpénz marad. Az a birtokolt papír, amelynek **5 egymást követő kereskedési napon** nincs ára, az ötödik napon az utolsó ismert záróáron zár (`reason="delisted"`, csúszás nélkül, jutalékkal); addig az utolsó záróára az értéke.

- [ ] **1. lépés: A bukó tesztek megírása** (nulla költség, ha nincs másképp jelezve)

```python
def test_band_sells_only_above_twenty_five_percent_of_target():
    # A, B target 50% each; A worth 600 / B 400 -> 60% < 62.5%: no sale; A 700 / B 400 -> 63.6%: sell down to 50%
    assert sells("rebalance", a_value=600, b_value=400) == 0
    assert sells("rebalance", a_value=700, b_value=400) == pytest.approx((700 - 550) / A_PRICE)

def test_recalibration_sells_dropouts_and_buys_new_names():
    res = run_backtest(TWO_YEARS, FX, {Jan1: [A, B], Jan2: [A, C]}, config(costs=ZERO))
    yr2 = res.orders[res.orders["date"] >= JAN_YEAR2_FILL]
    assert set(yr2.query("reason == 'drop'")["ticker"]) == {"B"} and "C" in set(yr2.query("reason == 'recalibration'")["ticker"])

def test_tbsz_fee_is_topped_up_to_two_thousand_forint():
    # one buy of USD 0.35 commission = HUF 140 at USDHUF 400; fee due = 2000 - 140
    res = run_backtest(ONE_MONTH, FX_400, U, config(costs=COSTS_ONLY_TBSZ_AND_COMMISSION))
    assert res.costs_eur["tbsz_fee"] == pytest.approx((2000 - 140) / EURHUF)

def test_fee_with_no_cash_sells_pro_rata_and_cash_stays_non_negative():   # Review Focus 2
    res = run_backtest(FULLY_INVESTED_THREE_MONTHS, FX, U, config(monthly_huf=0, costs=DEFAULT_COSTS))
    assert (res.cash_eur >= -1e-9).all() and not res.orders.query("reason == 'fee'").empty

def test_missing_fill_day_bar_skips_the_ticker_with_a_warning():           # Review Focus 3
    res = run_backtest(A_HAS_NO_BAR_ON_FILL_DAY, FX, U, config(costs=ZERO))
    assert any("A" in w for w in res.warnings) and "A" not in set(res.orders["ticker"].iloc[:1])

def test_delisted_holding_closes_at_last_close_after_five_missing_days():
    res = run_backtest(A_STOPS_TRADING, FX, U, config(costs=ZERO))
    sale = res.orders.query("reason == 'delisted'").iloc[0]
    assert sale["price"] == LAST_CLOSE_OF_A and sale["date"] == FIFTH_MISSING_DAY

def test_target_without_price_history_stays_cash():                         # Review Focus 5
    res = run_backtest(LIST_HAS_TICKER_WITHOUT_BARS, FX, U, config(costs=ZERO))
    assert any("NOBARS" in w for w in res.warnings)
    assert res.cash_eur.iloc[-1] == pytest.approx(NOBARS_TARGET_SHARE * INITIAL_EUR)
```

- [ ] **2. lépés: Futtatás:** `pytest tests/test_sim_engine_portfolio.py -v`. Várt eredmény: BUKIK.
- [ ] **3. lépés: Megvalósítás:** a négy szabály a motorban, mindegyik saját privát függvényben.
- [ ] **4. lépés: Futtatás:** az új teszteket, majd `pytest tests/test_sim_engine_core.py tests/test_sim_engine_stop.py -v`. Várt eredmény: mind MEGY.
- [ ] **5. lépés: Commit:** `feat: rebalancing band, yearly recalibration, TBSZ fee and missing-bar handling`.

---

### 8. feladat: Look-ahead-, determinizmus- és szektorkorlát-tesztek

**Fájlok:**
- Teszt: `tests/test_sim_engine_integrity.py`
- Módosítandó: `src/backtester/sim/engine.py`, csak ha egy teszt hibát tár fel.

**Interfészek:**
- Fogyasztja: `run_backtest`. Újat nem hoz létre.

- [ ] **1. lépés: A tesztek megírása** (az 5–7. feladat helyes megvalósításánál át kell menniük; a bukás a motor hibája, ki kell javítani)

```python
def test_no_look_ahead_truncating_the_future_changes_nothing():
    full = run_backtest(BARS_YEAR, FX, U, config(monthly_huf=100_000))
    cut = run_backtest(truncate(BARS_YEAR, DAY_D), FX_to(DAY_D), U, config(monthly_huf=100_000, end=DAY_D))
    assert full.value_eur[:DAY_D].equals(cut.value_eur[:DAY_D])

def test_no_look_ahead_changing_prices_after_D_changes_nothing_up_to_D():
    scrambled = scramble_prices_after(BARS_YEAR, DAY_D)
    assert run_backtest(scrambled, FX, U, config()).orders.query("date <= @DAY_D").equals(
        run_backtest(BARS_YEAR, FX, U, config()).orders.query("date <= @DAY_D"))

def test_two_runs_are_identical():
    a, b = (run_backtest(BARS_YEAR, FX, U, config()) for _ in range(2))
    assert a.value_eur.equals(b.value_eur) and a.orders.equals(b.orders)

def test_sector_limit_blocks_buys():
    # four targets, three in sector S: S may hold at most 30% of the portfolio
    res = run_backtest(THREE_IN_ONE_SECTOR, FX, U_WITH_SECTORS, config(max_weight=0.5, costs=ZERO))
    assert sector_weight(res, "S") <= 0.30 + 1e-9
```

- [ ] **2. lépés: Futtatás:** `pytest tests/test_sim_engine_integrity.py -v`. Várt eredmény: MEGY (ha nem, a motort javítsd).
- [ ] **3. lépés: Commit:** `test: look-ahead, determinism and sector limit of the simulator`.

---

### 9. feladat: Egy futás mutatói

**Fájlok:**
- Létrehozandó: `src/backtester/sim/summary.py`
- Teszt: `tests/test_sim_summary.py`

**Interfészek:**
- Fogyasztja: `RunResult`; `metrics.twr_returns(value, deposit)`, `metrics.performance(returns, rf_annual)`, `metrics.trade_stats(trades)`, `metrics.xirr(flows)`, `metrics.geometric_losses(equity, bench)`.
- Előállítja: `summarise(result: RunResult, eurhuf_last: float, rf_annual: float, bench_equity: pd.Series | None = None) -> dict` a kulcsokkal: `final_value_eur`, `final_value_huf`, `total_deposits_eur`, `total_fees_eur` (jutalék + váltás + TBSZ havidíj), `slippage_eur`, `dividend_tax_eur`, `xirr`, `avg_cash_share`, minden, amit a `performance` visszaad (TWR-hozamokon számolva), `trades`, `win_rate`, `profit_factor`, és `bench_equity` megadása esetén a három `geo_*` veszteség.
- Előállítja: `equity_curve(result: RunResult) -> pd.Series`: `(1 + twr_returns).cumprod()`, a sor, amelyet a geometriai veszteségek összevetnek.
- Előállítja: `compare(summaries: dict[str, dict]) -> pd.DataFrame`: futásonként egy oszlop, mutatónként egy sor, rögzített sorrendben.

- [ ] **1. lépés: A bukó tesztek megírása**

```python
def test_single_deposit_xirr_equals_total_return_annualised():             # Review Focus 1
    res = result(values=[1000, 1000, 1100], flows=[1000, 0, 0], dates=["2024-01-02", "2024-07-02", "2025-01-02"])
    s = summarise(res, eurhuf_last=400.0, rf_annual=0.0)
    assert s["xirr"] == pytest.approx(0.10, abs=0.002) and s["total_return"] == pytest.approx(0.10)

def test_monthly_deposits_do_not_count_as_return():
    res = result(values=[1000, 1500, 1500], flows=[1000, 500, 0])           # 500 added, nothing earned
    assert summarise(res, 400.0, 0.0)["total_return"] == pytest.approx(0.0)

def test_totals_and_huf_value():
    s = summarise(RESULT_WITH_COSTS, eurhuf_last=400.0, rf_annual=0.0)
    assert s["final_value_huf"] == s["final_value_eur"] * 400.0
    assert s["total_fees_eur"] == pytest.approx(RESULT_WITH_COSTS.costs_eur["commission"] + RESULT_WITH_COSTS.costs_eur["fx"] + RESULT_WITH_COSTS.costs_eur["tbsz_fee"])

def test_compare_has_a_column_per_run_in_fixed_row_order():
    table = compare({"P1": s1, "P0": s0})
    assert list(table.columns) == ["P1", "P0"] and table.index[0] == "final_value_eur"
```

- [ ] **2. lépés: Futtatás:** `pytest tests/test_sim_summary.py -v`. Várt eredmény: BUKIK.
- [ ] **3. lépés: Megvalósítás:** `summarise`, `equity_curve`, `compare`. XIRR-folyamok: a napi befizetések negatív összegként, a végérték pozitívként az utolsó napon; az azonos napi összegek összevonva. Az `avg_cash_share` a `cash_eur / value_eur` átlaga.
- [ ] **4. lépés: Futtatás.** Várt eredmény: MEGY.
- [ ] **5. lépés: Commit:** `feat: metrics of a simulation run`.

---

### 10. feladat: B1, B2 és B3 benchmark

**Fájlok:**
- Létrehozandó: `src/backtester/sim/benchmarks.py`
- Teszt: `tests/test_sim_benchmarks.py`

**Interfészek:**
- Fogyasztja: `government.yield_at`, `government.load_yields` (hozamok törtként, indexük hónap vége, oszlopaik a lejárat években), `FxRates`, `run_backtest`, `RunResult`.
- Előállítja: `dkj_result(deposits_huf: pd.Series, yields: pd.DataFrame, fx: FxRates) -> RunResult`: B1. Minden befizetés 12 hónapos papírt vesz a **vételnap előtt** utoljára közzétett görbe 1 éves hozamán, a futamidőre egyszerű kamattal, napi mértani felhalmozással; lejáratkor az érték újabb 12 hónapra gördül az akkori görbén. Díj és váltás nincs. A `value_eur` a HUF érték osztva a nap `eurhuf` árfolyamával; a `flows_eur` a befizetések ugyanígy.
- Előállítja: `tbill_result(deposits_huf: pd.Series, tbill: pd.Series, fx: FxRates, fx_fee: float) -> RunResult`: B2. Minden befizetés USD-re váltódik (`fx_fee`-vel), az egyenleg naponta `1 + rate * napok / 360` szerint nő az utolsó közzétett DTB3 rátával; a `value_eur` az USD egyenleg osztva az `eurusd`-vel.
- Előállítja: `etf_result(bars: dict[str, pd.DataFrame], fx: FxRates, config: RunConfig, ticker: str = "SPY") -> RunResult`: B3, a `run_backtest` minden hónapra az egynevű `{ticker}` listával, `stop=None`, `band=None`, `max_weight=1.0`, `max_sector_weight=1.0`, a többi beállítás változatlan. A SPY ára már tartalmazza a költséghányadot; az osztalékra ugyanaz a levonás vonatkozik, mint a részvényekre.
- Előállítja: `deposit_schedule(days: pd.DatetimeIndex, initial_huf: float, monthly_huf: float) -> pd.Series`: napi HUF befizetés (az első napon az induló, a későbbi hónapok első kereskedési napján a havi); a B1 és B2 használja, hogy minden futás egy szabályt kövessen.

- [ ] **1. lépés: A bukó tesztek megírása**

```python
def test_dkj_one_deposit_over_a_year_with_flat_curve():
    res = dkj_result(deposit_schedule(YEAR_DAYS, 400_000, 0), flat_yields(0.06), FX_400)
    assert res.value_eur.iloc[0] == pytest.approx(1000.0)                    # day 0: nothing accrued yet
    assert res.value_eur.iloc[-1] == pytest.approx(1000.0 * 1.06, rel=1e-3)  # 12 months, simple 6%

def test_dkj_rolls_at_maturity_at_the_then_yield():
    res = dkj_result(deposit_schedule(TWO_YEAR_DAYS, 400_000, 0), yields_6_then_3(), FX_400)
    assert res.value_eur.iloc[-1] == pytest.approx(1000.0 * 1.06 * 1.03, rel=2e-3)

def test_dkj_uses_the_curve_before_the_purchase_day():
    # curve published on the purchase day itself must not be used (no look-ahead)
    assert dkj_rate_used(purchase=date(2024, 2, 1), curves={"2024-01-31": 0.05, "2024-02-29": 0.09}) == 0.05

def test_tbill_converts_with_fee_and_accrues():
    res = tbill_result(deposit_schedule(DAYS_91, 400_000, 0), flat_tbill(0.05), FX_400_110, fx_fee=0.0003)
    assert res.value_eur.iloc[0] == pytest.approx(1000.0 * (1 - 0.0003))
    assert res.value_eur.iloc[-1] == pytest.approx(1000.0 * (1 - 0.0003) * (1 + 0.05 * 90 / 360), rel=1e-6)

def test_etf_result_is_one_name_without_stop():
    res = etf_result(SPY_BARS, FX, config(monthly_huf=0), "SPY")
    assert set(res.orders["ticker"]) == {"SPY"} and res.orders.query("reason == 'stop'").empty
```

- [ ] **2. lépés: Futtatás:** `pytest tests/test_sim_benchmarks.py -v`. Várt eredmény: BUKIK.
- [ ] **3. lépés: Megvalósítás:** a négy függvény. A B1 az ÁKK referenciahozam helyettesítőjeként a `data/mnb_benchmark_yields.xls` MNB-hozamfájlt használja (ugyanaz a forrás, mint a 9. előadás prototípusában; ezt a docstring mondja ki).
- [ ] **4. lépés: Futtatás.** Várt eredmény: MEGY.
- [ ] **5. lépés: Commit:** `feat: benchmarks B1 (DKJ), B2 (T-bill) and B3 (SPY)`.

---

### 11. feladat: Partner referenciája (R1)

**Fájlok:**
- Létrehozandó: `config/partner_reference_tickers.csv`, `src/backtester/sim/reference.py`
- Teszt: `tests/test_sim_reference.py`

**Interfészek:**
- Fogyasztja: `data/partner_reference_holdings.csv`, `data/partner_reference_summary.csv`, `run_backtest`.
- Előállítja: `actual_return(summary_path: Path) -> float`: a kimutatás `total_return` értéke (`-0.010520`).
- Előállítja: `load_reference_weights(holdings_path: Path, mapping_path: Path) -> tuple[dict[str, float], list[str]]`: a megfeleltetett tickerek súlya a `value_eur`-ból, **a bevont sorokra újranormálva**, és a kizárt nevek listája (a jelentéshez).
- Előállítja: `replay_result(bars, fx, config: RunConfig, weights: dict[str, float]) -> RunResult`: fix portfólió: minden hónapra ugyanaz a lista, a `weights`-et visszaadó, a korlátot figyelmen kívül hagyó `WeightFn`, `stop=None`, `band=None`, `monthly_huf=0`, `max_weight=1.0`, `max_sector_weight=1.0`.
- A `config/partner_reference_tickers.csv` oszlopai: `isin,ticker,include,note`. A holdings fájlból készítsd el a vázlatot: az amerikai papírok a tickerükre képeződnek; a két ETF helyettesítőre (`QQQ` a Nasdaq-100 ETF-hez, `IXN` az iShares S&P Global IT ETF-hez), `note=proxy` jelöléssel; az `UMG` (EUR jegyzés, nincs amerikai adat) `include=no`; az `FI`/`FISV` és a `SAP` (ADR) `note=verify`. **A felhasználó az éles futás előtt ellenőrzi a fájlt** (a holdings fájl minden tickerét `ticker_verified = no` jelöli).

- [ ] **1. lépés: A bukó tesztek megírása**

```python
def test_actual_return_reads_the_summary():
    assert actual_return(DATA / "partner_reference_summary.csv") == pytest.approx(-0.01052)

def test_weights_are_renormalised_and_exclusions_reported():
    weights, excluded = load_reference_weights(HOLDINGS_3_ROWS, MAPPING_ONE_EXCLUDED)
    assert sum(weights.values()) == pytest.approx(1.0) and excluded == ["Universal Music Group N.V."]

def test_replay_is_a_single_purchase_without_stop():
    res = replay_result(BARS, FX, config(), {"A": 0.5, "B": 0.5})
    assert set(res.orders["reason"]) <= {"initial", "fee"}

def test_mapping_covers_every_holding():
    mapped = {r["isin"] for r in read_csv(Path("config/partner_reference_tickers.csv"))}
    assert mapped == {r["isin"] for r in read_csv(DATA / "partner_reference_holdings.csv")}
```

- [ ] **2. lépés: Futtatás:** `pytest tests/test_sim_reference.py -v`. Várt eredmény: BUKIK.
- [ ] **3. lépés: Megvalósítás:** a modul és a megfeleltetési fájl.
- [ ] **4. lépés: Futtatás.** Várt eredmény: MEGY.
- [ ] **5. lépés: Commit:** `feat: partner reference R1 (actual result and fixed-portfolio replay)`.

---

### 12. feladat: A `backtest` parancs és az M2 átvételi futás

**Fájlok:**
- Módosítandó: `src/backtester/cli.py`, `config/default.yaml` (`end: 2026-12-15`), `README.md`, `README.hu.md`, `docs/project-document.md`, `docs/project-document.hu.md`
- Teszt: `tests/test_cli_backtest.py`

**Interfészek:**
- Fogyasztja: az 1–11. feladat; a `cli.py` `real_providers` függvénye és `main(argv, providers=None)` mintája.
- Előállítja: `python -m backtester.cli backtest --universe <mappa> --period test|heldout --out <mappa> [--monthly-huf N] [--config út]` parancs. A `test` a 2020-01-02 – 2025-12-31, a `heldout` a 2026-01-02 – 2026-12-15 időszakot fedi (egy év, egyszer, a legvégén futtatva; a jelentés szövege kimondja, hogy példa, nem bizonyíték). Minden futás 1 000 000 Ft-tal indul.
- Előállítja: `run_all(providers, market, universe_lists, config) -> dict[str, RunResult]` a kulcsokkal: `P1`, `P0`, `P1-D`, `B1`, `B2`, `B3`, és `heldout` esetén `R1`. A `P1-D` `monthly_huf=100_000`-rel fut; a `B1`–`B3` mindkét ütemre készül: `B1`, `B2`, `B3` (havi befizetés nélkül) és `B1-D`, `B2-D`, `B3-D` (havi 100 000 Ft), hogy minden stratégia-oszlopnak legyen azonos befizetésű benchmarkja.
- Kimeneti fájlok az `--out` mappában: `summary_<period>.csv` és `summary_<period>.md` (a `compare` táblázat, a végérték EUR-ban és HUF-ban, `heldout` esetén az R1 tényleges `-1,05%`-a a visszajátszás TWR-je mellett), `orders_<run>_<period>.csv`, `warnings_<period>.txt`.
- A Sharpe és Sortino kockázatmentes rátája a DTB3 időszaki átlaga.
- Adatellenőrzés a futás elején: ha bármely szükséges ticker gyorsítótárazott árai az időszak utolsó napja előtt véget érnek, írja ki, melyek, és töltse le újra (a `PriceStore.bars` kap egy `refresh: bool = False` paramétert, amelyet a `DataCache.frame`-nek ad át).

- [ ] **1. lépés: A bukó teszt megírása** hamis szolgáltatókkal (a `tests/test_cli.py` CLI-tesztmintája szerint)

```python
def test_backtest_writes_summary_and_orders(tmp_path):
    code = main(["backtest", "--universe", str(UNIVERSE_FIXTURE), "--period", "test", "--out", str(tmp_path)], providers=FAKES, market=FAKE_MARKET)
    assert code == 0
    table = pd.read_csv(tmp_path / "summary_test.csv", index_col=0)
    assert {"P1", "P0", "P1-D", "B1", "B2", "B3"} <= set(table.columns)
    assert (tmp_path / "orders_P1_test.csv").is_file() and (tmp_path / "warnings_test.txt").is_file()

def test_heldout_adds_the_reference_column(tmp_path):
    main(["backtest", "--universe", str(UNIVERSE_FIXTURE), "--period", "heldout", "--out", str(tmp_path)], providers=FAKES, market=FAKE_MARKET)
    assert "R1" in pd.read_csv(tmp_path / "summary_heldout.csv", index_col=0).columns
```

- [ ] **2. lépés: Futtatás:** `pytest tests/test_cli_backtest.py -v`. Várt eredmény: BUKIK.
- [ ] **3. lépés: Megvalósítás:** a `run_all` és a `backtest` alparancs; a CSV és a Markdown kimenet `\n` sorvéggel.
- [ ] **4. lépés: A teljes tesztcsomag:** `pytest -q`. Várt eredmény: minden MEGY, hálózat nélkül.
- [ ] **5. lépés: Éles adatos futás (a felhasználó `.env` fájlja kell).** Kérd meg a felhasználót, hogy ellenőrizze a `config/partner_reference_tickers.csv` fájlt. Állítsd be az `end: 2026-12-15` értéket a `config/default.yaml`-ban, majd futtasd: `python -m backtester.cli backtest --universe output/full --period test --out output/m2`, ugyanígy `--period heldout`-tal. Olvasd el a `warnings_*.txt` fájlokat; minden figyelmeztetés-osztályt sorolj fel a README-ben, ne rejtsd el. Várt eredmény: a `test` időszakra a `P1`, `P0`, `P1-D`, `B1`–`B3` oszlopok, a `heldout` időszakra ugyanezek plusz `R1`.
- [ ] **6. lépés: Az M2 átvételi feltételek ellenőrzése** és pipálása a README-ben: a kézi példa egyezik (5. feladat), a stop és az újrasúlyozás tesztelt (6–7. feladat), a P1 és a benchmarkok egy táblázatban, azonos mutatókkal jelennek meg (ez a futás).
- [ ] **7. lépés: A dokumentumok frissítése** (angolul és magyarul): a README állapotsora és eredménytáblái mindkét időszakra, az M2 sor a két `project-document` fájlban, és egy rövid megjegyzés, hogy a havi befizetés alapértéke 0, a P1-D pedig a havi 100 000 Ft-os változat.
- [ ] **8. lépés: Commit:** `feat: backtest command and M2 results`. Ne pusholj; a pull requestet csak kérésre nyisd meg.

---

## Önellenőrzés

- **Specifikáció-lefedettség:** 3. fejezet (befizetések, törtrészvény, díjak, 3 vétel, végrehajtás, készpénz, deviza: 4–7. feladat), 1–4. szabály (6–7. feladat, a P0 a 6.-ban), kockázati korlátok (5., 8. feladat), 4.3 kiesők és kivezetés (7. feladat), 5.1 P1/P0/P1-D (6., 12. feladat), 6. fejezet B1–B3 és R1 (10–11. feladat), 7.3 mutatók (9. feladat), 7.2 look-ahead teszt (8. feladat), M2 kritériumok (5., 8., 12. feladat). Szándékosan nem M2: az 5.2 súlyozási módszerek, a 7.4 kísérletek, az egész darabos futás, a grafikonok.
- **Nyitott pontok a felülvizsgálathoz:** a 0,05%-os csúszás (feltevés); a díjhiányt arányos eladás fedezi (a specifikáció hallgat); a B1 az ÁKK referenciahozam helyett az MNB hozamfájlt használja (ugyanaz a forrás, mint a prototípusban); az R1 ticker-megfeleltetését és ETF-helyettesítőit a felhasználónak ellenőriznie kell; a held-out időszak 2026-12-15-ig olvas árakat, míg az M1 univerzumfájlok 2026-11-ig érnek (a held-out futáshoz elég a 2026. januári lista).
