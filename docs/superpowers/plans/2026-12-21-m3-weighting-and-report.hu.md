# M3: súlyozási módszerek, kísérletek és riport – megvalósítási terv

> **Végrehajtóknak:** KÖTELEZŐ ALKÉPESSÉG: superpowers:subagent-driven-development (ajánlott) vagy superpowers:executing-plans a terv feladatonkénti végrehajtásához. A lépések jelölőnégyzetes (`- [ ]`) szintaxist használnak.

**Cél:** A specifikáció (5.2) hat súlyozási módszerének és az éves kiválasztási szabálynak a megvalósítása, az egyszerre egy dimenziót változtató kísérletek (7.4) futtatása a tesztéveken és a held-out éven, majd a riport megírása táblákkal és ábrákkal.

**Architektúra:** Az új `backtester.sim.weighting` modul a döntés napja előtt ismert 3 éves napi hozamokból célsúlyokat számol, és a `run_backtest` meglévő `weights` paraméterébe illeszkedik. A `RunConfig` két új motorbeállítást kap (újrakalibrálási periódus, egész részvény). Az új `backtester.sim.experiments` felépíti és lefuttatja a változatokat az M2 motoron, és táblázza az érzékenységet; a `backtester.sim.report_m3` rajzolja az ábrákat. Két új CLI-parancs (`experiments`, `report`) vezérli őket.

**Technológia:** Python 3.13, pandas, NumPy, SciPy (új: SLSQP optimalizáló, hierarchikus klaszterezés), matplotlib, pytest. Az M1 és M2 minden eleme újrahasznosul.

**Specifikáció:** [specification.hu.md](../../../specification.hu.md) (5.2, 7.1, 7.2, 7.3, 7.4, 11, Leadandók); M2 terv: [2026-12-21-m2-simulator-and-benchmarks.hu.md](2026-12-21-m2-simulator-and-benchmarks.hu.md).

## Globális megkötések

- A súlyokat minden újrakalibráláskor **az utolsó 3 év napi hozamaiból számoljuk, csak a döntés napján ismert adattal**; az ablak utolsó éve a belső teszt (2 év tanítás, 1 év teszt).
- A 15%-os egy-papír és a 30%-os egy-szektor korlát minden módszerre érvényes; a korlát alá nem elhelyezhető súly készpénz marad.
- Max Sharpe: 15%-os súlykorlát; a kockázatmentes ráta a jelenlegi 3 hónapos USD kincstárjegy-hozam, és minden becsült hozam alatt kell lennie.
- **Kiválasztási szabály:** összetettebb módszert csak akkor használunk, ha a belső teszten a Sharpe-ja jobb az 1/N-nél; különben 1/N. A választás évente ismétlődik, és sosem a teszt időszakon történik.
- Tesztévek 2020-01-02 – 2025-12-31, egy folytonos futás, 1 M Ft induló összeg, havi befizetés nélkül; held-out 2026-01-02 – 2026-12-15, **egyszer, a legvégén futtatva**, csak a befagyasztott alapesetre.
- A kísérletek **egyszerre egy dimenziót** változtatnak az alapesethez képest: súlyozás (1/N, inverz volatilitás, HRP, minimum variancia, max Sharpe, Michaud; alap: az 5.2 szabály), trailing stop (nincs, 5%, 10%, 15%, 20%; alap 10%), újrakalibrálási periódus (6 hónap, 1 év, 2 év; alap 1 év), sáv (nincs, 10%, 25%, 50%; alap 25%), havi befizetés (0, 50, 100, 200, 400 ezer Ft; alap 0), darabszám (törtrész, egész; alap törtrész), osztalékadó (30%, 15%; alap 30%).
- A riport minden paraméter körül mutatja az érzékenységet és a **kipróbált változatok számát**; a held-out évet csak példaként mutatja a tesztévek mellett.
- Minden stratégiát és benchmarkot ugyanazokkal a mutatófüggvényekkel mérünk (`backtester.sim.summary`).
- Csevegés magyarul, dokumentáció angolul és `*.hu.md` ikerfájllal, kód és kommentek angolul; a tesztek pytestben íródnak, paraméterezve, ahol értékek változnak, sima `assert`-tel; a Markdown hivatkozásstílusú linkeket használ.
- Nincs push és nincs pull request, amíg a felhasználó nem kéri.

## Review fókusz

1. **Rövid előzmény:** az a papír, amelynek az ablakban kevesebb mint `min_history_days` hozama van (új bevezetés), nem törheti el az optimalizálókat; megkapja az 1/N részét, a többit a maradék keretre optimalizáljuk.
2. **Szinguláris kovariancia:** ikerpapírok (GOOG/GOOGL) vagy a napoknál több papír esetén is véges súlyokat kell kapni (zsugorítás), kivétel és NaN nélkül.
3. **Megvalósíthatatlan korlát:** 7-nél kevesebb papírnál a 15%-os korlát nem éri el a 100%-ot; a súly a korlátnál marad, a többi készpénz, minden módszernél.
4. **Előretekintés:** a döntés napján vagy utána lévő bármely ár módosítása nem változtathatja a súlyokat; az ablak az előző záróárnál ér véget.
5. **Max Sharpe, ha a kockázatmentes ráta egy becsült hozam fölött van:** a rátát közvetlenül a legalacsonyabb becsült hozam alá vesszük, a súlyok érvényesek maradnak; a rögzített magú Michaud determinisztikus.

---

### 1. feladat: SciPy, súlyozási beállítások, ablak, korlát és az egyszerű módszerek

**Fájlok:**
- Módosítandó: `pyproject.toml` (`scipy` a függőségek közé), `config/default.yaml`, `src/backtester/sim/config.py`
- Új: `src/backtester/sim/weighting.py`
- Teszt: `tests/test_sim_weighting.py`

**Interfészek:**
- Felhasznál: semmi újat.
- Előállít:
  - `WeightingConfig` (fagyasztott dataclass: `window_years: int`, `inner_test_days: int`, `min_history_days: int`, `shrinkage: float`, `michaud_samples: int`, `seed: int`) és `load_weighting_config(path: Path) -> WeightingConfig`, amely az új `weighting:` YAML szakaszt olvassa (alapértékek 3, 365, 500, 0,1, 100, 42).
  - `estimation_window(close: pd.DataFrame, as_of: date, years: int) -> pd.DataFrame`: az `as_of` **előtti** záróárak napi egyszerű hozamai az utolsó `years` naptári évből, csupa NaN sor nélkül.
  - `cap_weights(raw: pd.Series, max_weight: float) -> pd.Series`: nemnegatív súlyok, összegük `min(1, len(raw) * max_weight)`, egyik sem nagyobb `max_weight`-nél; a korlátozott papír többlete arányosan a nem korlátozottakra megy.
  - `Method = Callable[[pd.DataFrame, float, float], pd.Series]`, azaz `(hozamok, max_weight, éves kockázatmentes ráta) -> súlyok`.
  - `equal_weight`, `inverse_volatility` mint `Method`; `METHODS: dict[str, Method]` (a 2–3. feladatban bővül).

- [ ] **1. lépés: Bukó tesztek** a `tests/test_sim_weighting.py`-ban:
  - `test_window_excludes_the_decision_day_and_later` (az `as_of` napján kiugró zárás: az utolsó hozamsor az `as_of` előtti napé);
  - `test_window_keeps_only_the_last_years` (a 3 évnél régebbi sorok kiesnek);
  - `test_cap_weights_redistributes_the_excess` (`[0.6, 0.2, 0.2]`, korlát 0,4 -> `[0.4, 0.3, 0.3]`);
  - `test_cap_weights_leaves_cash_when_the_cap_cannot_reach_100_percent` (3 papír, korlát 0,15 -> egyenként 0,15, összeg 0,45), 2, 3, 6 papírra paraméterezve;
  - `test_equal_weight_is_one_over_n_under_the_cap`;
  - `test_inverse_volatility_weights_are_proportional_to_one_over_sigma` (1% és 2% szórású oszlop -> 2/3 és 1/3 laza korláttal).
- [ ] **2. lépés: Futtatás** `pytest tests/test_sim_weighting.py -q`. Várt: BUKIK (a modul hiányzik).
- [ ] **3. lépés: Megvalósítás.** `scipy` a `pyproject.toml`-ba, telepítés a venv-be (`pip install scipy`), a `weighting:` szakasz a `config/default.yaml`-ba az alapértékekkel és értékenként egy megjegyzéssel.
- [ ] **4. lépés: Futtatás** `pytest tests/test_sim_weighting.py -q`. Várt: ZÖLD.
- [ ] **5. lépés: Commit** `feat: weighting window, cap and the simple methods`.

### 2. feladat: minimum variancia, max Sharpe és Michaud

**Fájlok:**
- Módosítandó: `src/backtester/sim/weighting.py`
- Teszt: `tests/test_sim_weighting.py`

**Interfészek:**
- Felhasznál: 1. feladat (`cap_weights`, `Method`, `WeightingConfig`).
- Előállít: `shrunk_covariance(returns: pd.DataFrame, shrinkage: float) -> np.ndarray` (évesített, `(1 - s) * Sigma + s * diag(Sigma)`); `min_variance`, `max_sharpe` mint `Method` (SLSQP, csak long, a súlyok összege `min(1, N * max_weight)`, korlátok `[0, max_weight]`); `michaud(returns, max_weight, rf, samples: int, seed: int) -> pd.Series` (a becsült átlag és kovariancia `samples` többváltozós normális újramintavételén számolt max Sharpe súlyok átlaga, `np.random.default_rng(seed)`); a `METHODS` a `"min_variance"`, `"max_sharpe"`, `"michaud"` elemekkel bővül (az utóbbi a beállított mintaszámhoz és maghoz kötve `functools.partial`-lal a `make_methods(cfg: WeightingConfig) -> dict[str, Method]` függvényben, amely a puszta `METHODS` helyébe lép).

- [ ] **1. lépés: Bukó tesztek:**
  - `test_min_variance_prefers_the_less_volatile_uncorrelated_stock` (két független oszlop, 1% és 3% szórás: az első súlya laza korláttal 0,8 fölött);
  - `test_weights_respect_the_cap_for_every_optimiser` a három módszerre paraméterezve (max <= korlát + 1e-9, összeg == `min(1, N*korlát)` 1e-6 pontossággal);
  - `test_duplicate_columns_do_not_break_the_optimisers` (két azonos és egy másik oszlop; a súlyok végesek);
  - `test_max_sharpe_favours_the_higher_return_at_equal_risk` (azonos szórás, napi átlag 0,1% és 0,02%);
  - `test_max_sharpe_lowers_a_risk_free_rate_above_the_estimated_returns` (rf évi 50%: a súlyok érvényesek, nincs kivétel);
  - `test_michaud_with_the_same_seed_is_deterministic_and_a_different_seed_differs`.
- [ ] **2. lépés: Futtatás** az új teszteket. Várt: BUKIK (hiányzó nevek).
- [ ] **3. lépés: Megvalósítás.** A max Sharpe a `(w.mu - rf) / sqrt(w' Sigma w)` hányadost maximalizálja `rf = min(rf, min(mu) - 0.001)` (éves) mellett, hogy a hányados értelmezett legyen; indulás az egyenlő súlyokból.
- [ ] **4. lépés: Futtatás** `pytest tests/test_sim_weighting.py -q`. Várt: ZÖLD.
- [ ] **5. lépés: Commit** `feat: minimum variance, max Sharpe and Michaud weights`.

### 3. feladat: hierarchikus kockázati paritás

**Fájlok:**
- Módosítandó: `src/backtester/sim/weighting.py`
- Teszt: `tests/test_sim_weighting.py`

**Interfészek:**
- Felhasznál: 1–2. feladat.
- Előállít: `hrp` mint `Method` (korrelációs távolság `sqrt((1 - rho) / 2)`, egyszerű kapcsolás a `scipy.cluster.hierarchy`-vel, kvázi-diagonális sorrend, rekurzív kettéosztás inverz-variancia klasztersúlyokkal, végül `cap_weights`); a `make_methods` a `"hrp"` elemmel bővül.

- [ ] **1. lépés: Bukó tesztek:** `test_hrp_weights_sum_to_one_and_are_positive` (6 véletlen oszlop, laza korlát); `test_hrp_gives_a_lone_low_risk_stock_the_largest_weight` (két erősen korrelált, nagy szórású és egy független, kis szórású papír: az utóbbi súlya a legnagyobb); `test_hrp_handles_a_single_stock_and_two_identical_stocks`; `test_hrp_respects_the_cap`.
- [ ] **2. lépés: Futtatás.** Várt: BUKIK.
- [ ] **3. lépés: Megvalósítás** `hrp`.
- [ ] **4. lépés: Futtatás** `pytest tests/test_sim_weighting.py -q`. Várt: ZÖLD.
- [ ] **5. lépés: Commit** `feat: hierarchical risk parity weights`.

### 4. feladat: a kiválasztási szabály és a motor súlyfüggvénye

**Fájlok:**
- Módosítandó: `src/backtester/sim/weighting.py`
- Teszt: `tests/test_sim_weighting.py`

**Interfészek:**
- Felhasznál: 1–3. feladat; `WeightFn = Callable[[date, Sequence[str], float], dict[str, float]]` a `backtester.sim.targets`-ból.
- Előállít:
  - `inner_sharpe(returns: pd.DataFrame, weights: pd.Series, rf: float) -> float` (az állandó súlyú napi portfólió évesített Sharpe-ja, a készpénz 0-t hoz).
  - `select_method(returns: pd.DataFrame, max_weight: float, rf: float, methods: dict[str, Method], cfg: WeightingConfig) -> tuple[str, pd.Series]`: minden módszer súlyait az ablak **utolsó `inner_test_days` napja előtti** részén illesztjük, és ezen az utolsó szakaszon pontozzuk; a legmagasabb belső Sharpe-ú módszert választjuk, **amely megveri az 1/N-t**, különben `"equal"`; a visszaadott súlyokat a teljes ablakon újra illesztjük.
  - `class WeightingPolicy`: `__init__(self, close: pd.DataFrame, tbill: pd.Series, cfg: WeightingConfig, mode: str = "auto")`, `__call__(as_of, tickers, max_weight) -> dict[str, float]` és `choices: dict[date, str]`. A `mode` `"auto"` (a szabály) vagy egy módszernév (rögzített módszer). Az a papír, amelynek kevesebb mint `min_history_days` hozama van vagy hiányzik a `close`-ból, `1/N`-t kap, a többiek a maradék `1 - k/N`-en osztoznak (`max_weight` korláttal); az `rf` az `as_of` előtti utolsó `tbill` érték (éves tört, 0,0 ha nincs).

- [ ] **1. lépés: Bukó tesztek:**
  - `test_the_rule_keeps_equal_weights_when_no_method_beats_them_on_the_inner_test` (iid, azonos papírok);
  - `test_the_rule_picks_a_method_that_beats_equal_weights_on_the_inner_test` (egy papír csak az ablak utolsó évében egyértelműen jobb: a választott módszer nem `"equal"`; csonk `methods` szótárral, amelynek egy módszere ezt a papírt favorizálja);
  - `test_the_choice_is_made_without_data_after_the_inner_test_window` (az `as_of` utáni árkiugrás nem változtatja a `choices`-t);
  - `test_prices_on_or_after_the_decision_day_do_not_change_the_weights` (előretekintés, 4. review-fókusz);
  - `test_a_short_history_stock_takes_its_equal_share` (1. review-fókusz: a 100 hozamú papír `1/N`-t kap, a többi súlyának összege `1 - 1/N`);
  - `test_a_fixed_mode_uses_that_method_without_the_rule`;
  - `test_the_policy_returns_only_the_requested_tickers_and_records_the_choice_per_date`.
- [ ] **2. lépés: Futtatás.** Várt: BUKIK.
- [ ] **3. lépés: Megvalósítás** a három elemre. A szabályzat nem naplóz; a választásokat a riport olvassa.
- [ ] **4. lépés: Futtatás** `pytest tests/test_sim_weighting.py -q` és a teljes csomag. Várt: ZÖLD.
- [ ] **5. lépés: Commit** `feat: yearly method selection and the engine weight function`.

### 5. feladat: motorbeállítások: újrakalibrálási periódus és egész részvény

**Fájlok:**
- Módosítandó: `src/backtester/sim/config.py` (a `RunConfig` a `costs` után `recalibration_months: int = 12`, `fractional: bool = True` mezőt kap; a `load_run_config` ezeket a YAML-ból olvassa ezekkel az alapértékekkel), `config/default.yaml`, `src/backtester/sim/engine.py`, `src/backtester/sim/ledger.py`
- Teszt: `tests/test_sim_engine_portfolio.py`, `tests/test_sim_ledger.py`, `tests/test_sim_config.py`

**Interfészek:**
- Felhasznál: az M2 `_Engine._decide` (az újrakalibrálás `i == 0 or months[i].month == 1`), `Ledger.buy(ticker, budget_usd, open_price, usdhuf)`.
- Előállít: újrakalibrálás egy döntési napon, ha `(év * 12 + hónap - 1) % recalibration_months == 0` (így 6 hónap = január és július, 24 hónap = 2020-tól minden második január); `Ledger.buy(..., fractional: bool = True)`: `False` esetén a darabszám lefelé kerekül, és a megbízás `None`-t ad, ha nullára kerekedik; a motor a `config.fractional` értéket adja át.

- [ ] **1. lépés: Bukó tesztek:** `test_recalibration_every_six_months_realigns_in_july` (az univerzum júliusban változik: a kieső papírt az első júliusi döntési napon eladjuk, 12 hónappal nem); `test_recalibration_every_two_years_skips_the_next_january`; `test_default_recalibration_is_every_january` (az M2 viselkedés változatlan); `test_whole_shares_round_down_and_leave_the_remainder_as_cash` (105 keret 10-es árnál -> 10 darab, 5 készpénz); `test_a_whole_share_run_skips_an_unaffordable_stock`; konfigurációs teszt: `test_run_config_reads_recalibration_and_fractional_with_defaults`.
- [ ] **2. lépés: Futtatás** a három fájlt. Várt: BUKIK.
- [ ] **3. lépés: Megvalósítás.** A meglévő M2 teszteknek változatlanul zöldnek kell maradniuk.
- [ ] **4. lépés: Futtatás** a teljes csomagot. Várt: ZÖLD.
- [ ] **5. lépés: Commit** `feat: recalibration period and whole-share option`.

### 6. feladat: kísérletek

**Fájlok:**
- Új: `src/backtester/sim/experiments.py`
- Módosítandó: `src/backtester/sim/runner.py` (a `run_all` a `weights: WeightFn = equal_weights` paramétert kapja a P1, P1-D és P0 számára; az alapérték megőrzi az M2 viselkedést)
- Teszt: `tests/test_sim_experiments.py`

**Interfészek:**
- Felhasznál: 1–5. feladat; `run_backtest`, `summarise`, `equity_curve`, `compare`, `etf_result`.
- Előállít:
  - `Variant` (fagyasztott dataclass: `dimension: str`, `value: str`, `changes: dict` a `RunConfig` mezők felülírásaival, `mode: str` a súlyozási mód, `name` tulajdonság `f"{dimension}={value}"`).
  - `BASE = Variant("base", "base", {}, "auto")`.
  - `build_variants(heldout: bool = False) -> list[Variant]`: először az alap, majd egyszerre egy dimenzió értékei a Globális megkötések szerint (egy dimenzió alapértéke nem ismétlődik); `heldout=True` esetén csak az alap és a súlyozási változatok.
  - `run_variants(bars, market, universe, config, variants, weighting_cfg) -> tuple[dict[str, RunResult], dict[str, WeightingPolicy]]`; minden változat saját `WeightingPolicy`-t épít a splitre igazított záróárakon.
  - `sensitivity_table(summaries: dict[str, dict], variants: list[Variant], b3: dict) -> pd.DataFrame` az oszlopokkal `dimension, value, xirr, total_return, sharpe, max_drawdown, total_fees_eur, avg_cash_share, vs_b3` (az összhozam mínusz a B3-é); a kipróbált változatok száma `len(variants)`.

- [ ] **1. lépés: Bukó tesztek:** `test_variants_vary_one_dimension_at_a_time` (minden nem alap változat pontosan egy konfigurációs mezőben vagy a módban tér el az alaptól); `test_the_base_value_is_not_repeated` (pl. nincs külön `stop=10%` változat); `test_the_number_of_variants_matches_the_specification` (1 alap + 6 súlyozás + 4 stop + 2 újrakalibrálás + 3 sáv + 4 befizetés + 1 darabszám + 1 osztalékadó = 22); `test_heldout_variants_are_the_base_and_the_weighting_methods_only` (7); `test_run_variants_on_a_tiny_market_returns_a_result_per_variant` (kézzel készített kétpapíros árak a `tests/sim_helpers.py`-ból, három változat); `test_sensitivity_table_has_one_row_per_variant_and_the_difference_to_b3`.
- [ ] **2. lépés: Futtatás.** Várt: BUKIK.
- [ ] **3. lépés: Megvalósítás.** A befizetéses változatok TWR-alapú mutatókat használnak, amelyek már függetlenek a befizetéstől (mellettük `xirr`).
- [ ] **4. lépés: Futtatás** a teljes csomagot. Várt: ZÖLD.
- [ ] **5. lépés: Commit** `feat: one-dimension-at-a-time experiments`.

### 7. feladat: ábrák és a CLI-parancsok

**Fájlok:**
- Új: `src/backtester/sim/report_m3.py`
- Módosítandó: `src/backtester/cli.py` (`experiments` és `report` alparancs), `src/backtester/sim/runner.py`, ha közös segédek kellenek
- Teszt: `tests/test_sim_report_m3.py`, `tests/test_cli_experiments.py`

**Interfészek:**
- Felhasznál: 6. feladat; a `backtester.charts` `_axes`-stílusa (tengelyek, rács, constrained layout).
- Előállít:
  - `equity_chart(curves: dict[str, pd.Series], title: str) -> plt.Figure` (kumulált TWR görbék, a B3 szaggatott szürke);
  - `drawdown_chart(curves, title)`; `sensitivity_chart(table: pd.DataFrame, dimension: str, title: str)` (összhozam-oszlopok értékenként, a B3 szintje vonalként, az alapérték kiemelve);
  - `write_experiment_outputs(out: Path, period: str, results, summaries, variants, policies, notes)`, amely kiírja a `variants_<period>.csv`-t (érzékenységi tábla), a `methods_<period>.csv`-t (a választott módszer újrakalibrálási dátumonként), a PNG ábrákat és a `warnings_<period>.txt`-t;
  - CLI: `python -m backtester.cli experiments --universe output/full --period test|heldout --out output/m3 [--config]` (a heldout a `build_variants(heldout=True)`-t futtatja, és nem indul el, ha az `output/m3/variants_test.csv` hiányzik: az alapesetet előbb a tesztéveken kell befagyasztani); a `report` mindkét időszak tábláit Markdown-töredékként írja ki `output/m3/report_tables.md` és `.hu.md` néven.

- [ ] **1. lépés: Bukó tesztek:** `test_charts_return_figures_with_one_line_per_curve` (headless backend a `tests/conftest.py`-ból); `test_sensitivity_chart_marks_the_base_value`; `test_write_experiment_outputs_writes_the_files` (ideiglenes mappa, apró bemenetek); `test_cli_experiments_runs_on_injected_providers` (a `tests/test_cli_backtest.py` befecskendezett `providers`/`market` megoldásával); `test_cli_experiments_heldout_requires_the_test_run_first`; `test_report_tables_list_the_number_of_variants_tried`.
- [ ] **2. lépés: Futtatás.** Várt: BUKIK.
- [ ] **3. lépés: Megvalósítás.**
- [ ] **4. lépés: Futtatás** a teljes csomagot. Várt: ZÖLD.
- [ ] **5. lépés: Commit** `feat: experiment charts and the experiments and report commands`.

### 8. feladat: valódi futások, riport és dokumentumok

**Fájlok:**
- Új: `docs/report.md`, `docs/report.hu.md`, `docs/figures/` (a riport PNG-i)
- Módosítandó: `README.md`, `README.hu.md`, `docs/project-document.md`, `docs/project-document.hu.md` (M3 sor), `specification.md`/`.hu.md` csak akkor, ha e terv valamelyik döntése egy kimondott szabályt változtat (naplózni kell)

**Interfészek:**
- Felhasznál: 1–7. feladat és a gyorsítótárazott adatok (`.env`, `BACKTESTER_DATA_DIR`, `output/full`).
- Előállít: az `output/m3/` eredményeket (git figyelmen kívül hagyja), a riportot és a frissített README-t.

- [ ] **1. lépés: Tesztévek futtatása:** `python -m backtester.cli experiments --universe output/full --period test --out output/m3`. Várt: `variants_test.csv` 22 sorral, összeomlás nélkül; a figyelmeztetések fájlját el kell olvasni.
- [ ] **2. lépés: Ésszerűségi ellenőrzések bármilyen szöveg előtt:** az `methods_test.csv` felsorolja az egyes januárokban választott módszert; az 1/N változat azonos stop és költségek mellett kerekítési hibán belül egyezik az M2 P1 alapesettel; a táblákban nincs NaN; egy módszer súlyainak összege egy időpontban legfeljebb 1, és betartja a korlátokat (szkriptes szúrópróba).
- [ ] **3. lépés: A held-out év egyszeri futtatása:** `... --period heldout --out output/m3`. Az eredménye miatt utólag semmilyen beállítást nem módosítunk.
- [ ] **4. lépés: A riport megírása** (`docs/report.md` és a magyar iker; hivatkozásstílusú linkek; szakaszok: kérdés, módszer, eredmények mindkét időszak tábláival és ábráival, korlátok, következtetés, valamint a specifikáció Leadandók ellenőrzőlistája). Világosan ki kell mondani, mit támasztanak alá a számok és mit nem: a held-out év egy rezsim, a kipróbált változatok száma ismert, az érzékenység fennsíkot vagy csúcsot mutat.
- [ ] **5. lépés: Frissítés** a README eredményszakasza (EN+HU) és a projektdokumentum mérföldkő-sorai; a teljes csomag futtatása.
- [ ] **6. lépés: Commit** `docs: M3 report and results`.
