"""Hungarian and English wording of the notebooks and the report."""

from backtester.study import STRATEGIES, Study
from backtester.tables import fmt


def check_claims(study: Study) -> None:
    """Fail loudly if the data no longer supports the written conclusions."""
    final, summary = study.summary.final_value, study.summary
    periods = study.periods.set_index(["period", "name"])
    inside, outside = periods.loc["in-sample"], periods.loc["out-of-sample"]
    active = [name for name in STRATEGIES if name != "Buy & Hold"]
    claims = {
        "buy and hold beats SPY": final["Buy & Hold"] > final["SPY"],
        "active rules trail SPY": all(final[name] < final["SPY"] for name in active),
        "still behind without fees": all(study.costs[name].max() < final["SPY"] for name in active),
        "RSI wins most trades": summary.win_rate["RSI 30/70"] > 0.7,
        "buy and hold lead shrinks": outside.cagr["Buy & Hold"] - outside.cagr["SPY"] < inside.cagr["Buy & Hold"] - inside.cagr["SPY"],
        "EMA loses since 2022": outside.cagr["EMA 12/26"] < 0,
        "every stock strategy beats HU government paper": all(final[name] > final["HU gov"] for name in STRATEGIES),
        "EMA barely beats HU government paper": final["EMA 12/26"] < final["HU gov"] * 1.02,
        "the forint weakened": study.hu_gov["eurhuf_end"] > study.hu_gov["eurhuf_start"]
        and study.hu_gov["huf_xirr"] > summary.xirr["HU gov"],
        "IBKR's monthly fee costs holding more than the cheaper conversion saves": all(
            study.brokers.final_value_ibkr[name] < study.brokers.final_value_xtb[name] for name in ("Buy & Hold", "SPY")
        ),
        "IBKR helps every active rule": all(study.brokers.final_value_ibkr[name] > study.brokers.final_value_xtb[name] for name in active),
        "active rules trail SPY at IBKR too": all(study.brokers.final_value_ibkr[name] < study.brokers.final_value_ibkr["SPY"] for name in active),
        "timing rules reduce drawdown": all(
            summary.max_drawdown[name] > max(summary.max_drawdown["SPY"], summary.max_drawdown["Buy & Hold"]) for name in active
        ),
        "timing rules recover more slowly": all(
            summary.max_drawdown_days[name] > max(summary.max_drawdown_days["SPY"], summary.max_drawdown_days["Buy & Hold"])
            for name in active
        ),
    }
    failed = [claim for claim, holds in claims.items() if not holds]
    if failed:
        raise AssertionError(f"conclusions are outdated: {failed}")


def values(study: Study, lang: str) -> dict:
    """Numbers quoted in the texts, formatted for the language."""
    summary = study.summary
    periods = study.periods.set_index(["period", "name"])
    short = {"Buy & Hold": "bh", "SPY": "spy", "EMA 12/26": "ema", "SMA 50/200": "sma", "RSI 30/70": "rsi"}
    result = {}
    for name, key in short.items():
        row = summary.loc[name]
        result[f"{key}_final"] = fmt(row.final_value, "eur", lang)
        result[f"{key}_dd"] = fmt(row.max_drawdown, "pct", lang)
        result[f"{key}_days"] = fmt(row.max_drawdown_days, "int", lang)
        result[f"{key}_exposure"] = fmt(row.exposure, "pct", lang)
        for period, suffix in (("in-sample", "is"), ("out-of-sample", "oos")):
            result[f"{key}_cagr_{suffix}"] = fmt(periods.loc[(period, name)].cagr, "pct", lang)
    result["deposits"] = fmt(summary.deposits.iloc[0], "eur", lang)
    in_huf = "millió Ft" if lang == "hu" else "million HUF"
    for name, key in (("Buy & Hold", "bh"), ("SPY", "spy")):
        result[f"{key}_huf"] = f"{fmt(summary.final_value_mhuf[name], 'num', lang, digits=1)} {in_huf}"
    result["ema_trades"] = fmt(summary.trades["EMA 12/26"], "int", lang)
    result["ema_fees"] = fmt(summary.fees["EMA 12/26"], "eur", lang)
    result["ema_free"] = fmt(study.costs["EMA 12/26"].iloc[0], "eur", lang)
    result["rsi_win"] = fmt(summary.win_rate["RSI 30/70"], "pct", lang)
    result["rsi_pf"] = fmt(summary.profit_factor["RSI 30/70"], "num", lang)
    result["rf"] = fmt(study.rf_annual, "pct", lang)
    brokers = study.brokers
    change = brokers.final_value_ibkr - brokers.final_value_xtb
    for name, key in short.items():
        result[f"{key}_ibkr"] = fmt(brokers.final_value_ibkr[name], "eur", lang)
        result[f"{key}_change"] = fmt(abs(change[name]), "eur", lang)
    result["ema_fees_ibkr"] = fmt(brokers.fees_ibkr["EMA 12/26"], "eur", lang)
    result["bh_fees"] = fmt(brokers.fees_xtb["Buy & Hold"], "eur", lang)
    result["bh_fees_ibkr"] = fmt(brokers.fees_ibkr["Buy & Hold"], "eur", lang)
    gov = study.hu_gov
    million, unit = (lambda v: fmt(v / 1e6, "num", lang, digits=1)), ("millió Ft" if lang == "hu" else "million HUF")
    result["gov_final"] = fmt(summary.final_value["HU gov"], "eur", lang)
    result["ema_over_gov"] = fmt(summary.final_value["EMA 12/26"] - summary.final_value["HU gov"], "eur", lang)
    result["gov_xirr"] = fmt(summary.xirr["HU gov"], "pct", lang)
    result["gov_huf_deposits"] = f"{million(gov['huf_deposits'])} {unit}"
    result["gov_huf_final"] = f"{million(gov['huf_final'])} {unit}"
    result["gov_huf_xirr"] = fmt(gov["huf_xirr"], "pct", lang)
    result["eurhuf_start"] = fmt(gov["eurhuf_start"], "int", lang)
    result["eurhuf_end"] = fmt(gov["eurhuf_end"], "int", lang)
    return result


TEXTS = {
    "hu": {
        "title": "Portfólió-backtest: tíz amerikai részvény, négy szabály",
        "subtitle": "Kereskedőrobot-fejlesztés Pythonnal · 9. alkalom, házi feladat",
        "date_label": "Készült",
        "deposits": "befizetés",
        "value_title": "A portfólió értéke (havi 100 000 Ft befizetéssel)",
        "drawdown_title": "Visszaesés a korábbi csúcsról (%); a fekete vonal a SPY",
        "geometric_title": "Előny / hátrány a SPY-hoz képest (indexpont, 100-ról indulva)",
        "above": "a SPY felett",
        "below": "a SPY alatt",
        "cost_title": "Végérték a devizaváltási díj függvényében",
        "fee_axis": "devizaváltási díj ügyletenként (%)",
        "h_summary": "1. Összefoglaló",
        "h_method": "2. Módszer",
        "h_results": "3. Eredmények",
        "h_risk": "4. Kockázat és út",
        "h_robust": "5. Robusztusság",
        "h_conclusion": "7. Következtetés",
        "h_brokers": "6. Két költségmodell egymás mellett: XTB és IBKR",
        "h_trading": "Ügyletek és költségek",
        "h_geometric": "Geometrikus veszteségfüggvények a SPY-hoz képest (λ = 1,5, a napok számával osztva)",
        "h_periods": "In-sample és out-of-sample",
        "h_costs": "Költségérzékenység",
        "h_crosscheck": "Ellenőrzés Backtesting.py-jal (MSFT, EMA 12/26, egyösszegű befektetés, osztalék nélkül)",
        "h_checklist": "A 9. alkalom ellenőrzőlistája",
        "h_limits": "Korlátok",
        "tiles": ["Végérték", "CAGR", "Sharpe", "Max. visszaesés"],
        "tile_note": "Vedd meg és tartsd (Buy & Hold); zárójelben a SPY.",
        "question": "<b>A kérdés:</b> ha 2016 januárja és 2026 novembere között havonta 100 000 forintot teszek tíz amerikai részvénybe, javít-e az eredményen egy egyszerű időzítési szabály a puszta megtartáshoz és egy indexkövető ETF-hez képest?",
        "answer": "<b>A válasz: nem.</b> A Buy &amp; Hold portfólió {gov_huf_deposits} befizetésből ({deposits}) {bh_final} ({bh_huf}) értéket ért el, a SPY {spy_final}-t ({spy_huf}). A három aktív szabály (EMA: {ema_final}, SMA: {sma_final}, RSI: {rsi_final}) mind elmaradt a SPY-tól. Ugyanez a pénz lejáratig tartott magyar állampapírban {gov_final} lett volna. A Buy &amp; Hold előnyét a SPY-jal szemben viszont óvatosan kell olvasni: a tíz papírt mai tudással választottam ki.",
        "method": [
            "<b>Portfólió:</b> MSFT, AAPL (technológia), JNJ (egészségügy), PG, KO (alapvető fogyasztás), JPM, V (pénzügy), HD (ciklikus fogyasztás), XOM (energia), NEE (közmű).",
            "<b>Befizetés:</b> minden hónap első kereskedési napján 100 000 Ft, tíz egyenlő „zsebre” osztva, törtrészvénnyel, újrasúlyozás nélkül. A pénz forintban áll rendelkezésre; az eredményt euróban mérem, a befizetést aznapi középárfolyamon átszámítva. A táblázat forintos végértéke az utolsó napi középárfolyamon, eladási és váltási költség nélkül számol. A piacon kívüli zseb készpénzt tart.",
            "<b>Stratégiák:</b> Buy &amp; Hold; EMA 12/26 és SMA 50/200 keresztezés (bent, amíg a gyors átlag a lassú felett van); RSI(14) visszatérés (belépés 30 alatt, kilépés 70 felett). A jel a záróárból számolódik, a teljesülés a következő nap nyitóárán.",
            "<b>Költségek (XTB-jellegű alapmodell; a 3–5. fejezet ezt használja):</b> részvény, ETF és T-bill vásárlásakor a forintot váltani kell; devizaváltás 0,5% minden vételnél, eladásnál és osztalék-jóváírásnál, csúszás 0,05%, jutalék 0, amerikai osztalékadó 30%. A számla euróban vezetett: a pihenő készpénz euróban áll és nem kamatozik. A jelek a dollárárfolyamból számolódnak.",
            "<b>IBKR-modell (6. fejezet):</b> devizaváltás 0,03%, megbízásonként 0,35 USD, és havi legalább 2000 Ft, amelybe a megbízási díjak beleszámítanak; csúszás és osztalékadó ugyanaz. A részvénystratégiák, a SPY és a T-bill ezt fizetik; a magyar állampapír nem a brókernél van, ezért nem változik.",
            "<b>Benchmarkok:</b> SPY havi vétellel azonos költségekkel; 13 hetes amerikai kincstárjegy (T-bill). A T-bill dollárban van, ezért euróban mérve EUR/USD árfolyamkockázatot hordoz: a visszaesése és ingadozása ebből jön.",
            "<b>Magyar állampapír (HU gov):</b> a forintból közvetlenül, devizaváltási költség nélkül veszek az időszak utolsó napján lejáró állampapírt. A hozamot a vásárlás előtti hónapvégi MNB/ÁKK referenciahozam-görbéből rögzítem a hátralévő futamidőre (interpolálva; egy évig egyszerű, felette évi kamatos kamat). Az értéket napi EUR/HUF árfolyamon mutatom euróban.",
            "<b>Mérés:</b> a befizetés nem hozam, ezért a CAGR, a volatilitás, a Sharpe, a Sortino, a Calmar és a visszaesés az idősúlyozott napi hozamokból jön; Sharpe = (CAGR − r<sub>f</sub>) / σ, ahol r<sub>f</sub> = {rf} a dollár-kincstárjegy átlagos kamata (euróhozamokra ez közelítés). A pénzsúlyozott hozamot az XIRR mutatja. Minden euróban értendő (Yahoo Finance árak és EUR/USD).",
        ],
        "observations": [
            "<b>A Win Rate önmagában félrevezet.</b> Az RSI-szabály ügyleteinek {rsi_win}-a nyereséges (profit factor: {rsi_pf}), a végérték mégis {rsi_final} a SPY {spy_final} értékével szemben: a kitettsége csak {rsi_exposure}.",
            "<b>A gyakori kereskedés drága.</b> Az EMA 12/26 {ema_trades} ügylete {ema_fees} költséget vitt el. Devizaváltási díj nélkül {ema_free} lett volna a végérték, ami így is elmarad a SPY-tól.",
            "<b>A Buy &amp; Hold win rate-je semmit nem mond:</b> tíz, az időszak végén piaci áron lezártnak tekintett pozícióról van szó.",
            "<b>Magyar állampapír: a devizahatás számít.</b> Forintban {gov_huf_deposits} befizetésből {gov_huf_final} lett (XIRR: {gov_huf_xirr}), euróban viszont csak {gov_final} (XIRR: {gov_xirr}), mert az EUR/HUF {eurhuf_start}-ról {eurhuf_end}-ra emelkedett. Mind a négy részvényes stratégia többet ért el, de az EMA 12/26 alig ({ema_over_gov} különbség).",
        ],
        "broker_notes": [
            "<b>Aki csak vesz, annak a havidíj drágább, mint amit a váltáson spórol.</b> A Buy &amp; Hold költsége {bh_fees} helyett {bh_fees_ibkr}, a végértéke {bh_change}-val kisebb; a SPY-é {spy_change}-val.",
            "<b>Aki sokat kereskedik, annak az olcsó váltás számít.</b> Az EMA 12/26 költsége {ema_fees} helyett {ema_fees_ibkr}, a végértéke {ema_change}-val nagyobb ({ema_ibkr}); az SMA {sma_change}-val, az RSI {rsi_change}-val nyert.",
            "<b>A fő következtetés nem változik:</b> IBKR-költségekkel sem verte egyik időzítő szabály sem a SPY-t ({spy_ibkr}).",
        ],
        "periods_note": "Egyik szabály paraméterét sem illesztettem az adatokra (a tanfolyami alapértékek), így a két időszak a stabilitást mutatja. A Buy &amp; Hold előnye 2016–2021-ben nagy volt ({bh_cagr_is} a SPY {spy_cagr_is} értékével szemben), 2022 óta alig látszik ({bh_cagr_oos} és {spy_cagr_oos}). Az EMA 12/26 2022 óta veszteséges ({ema_cagr_oos}).",
        "checklist": [
            ("Van benchmark, és megvertük-e?", "SPY, T-bill és magyar állampapír; aktív szabály nem verte a SPY-t."),
            ("Több mutatót nézünk, nem csak a hozamot?", "Igen, lásd a 3–4. fejezetet."),
            ("A Win Rate mellett ott a Profit Factor?", "Igen."),
            ("Elég ügylet van a következtetéshez?", "Az aktív szabályoknál igen; a Buy &amp; Hold-nál nem értelmezhető."),
            ("Számoltunk jutalékkal és spreaddel?", "Igen: két költségmodell (XTB, IBKR), csúszás és érzékenységvizsgálat."),
            ("Out-of-sample adaton is megáll?", "Külön bemutatva 2022–2026."),
            ("Stabil fennsíkon van a paraméter?", "Nem vizsgáltam, mert nem volt optimalizálás."),
            ("Ugyanazzal a definícióval számoltunk mindenre?", "Igen, egyetlen függvénnyel."),
        ],
        "limits": [
            "Túlélési és kiválasztási torzítás: a tíz cég ma ismert nyertes. Ez a Buy &amp; Hold javára torzít a SPY-jal szemben.",
            "Törtrészvénnyel számoltam. XTB TBSZ-en csak egész darab vehető, ezért az XTB-modell ott nem valósítható meg így; az IBKR TBSZ-en a törtrészvényt még meg kell erősíteni.",
            "Az IBKR díjai másodlagos forrásból származnak, tőzsdei külön díjak nélkül. A SPY helyettesítő: uniós lakossági befektető UCITS ETF-et vehet.",
            "Egyetlen, nagyrészt emelkedő évtized; az eredmény nem általánosítható.",
            "Az osztalék az ex-dátumon íródik jóvá; az adatok ingyenes Yahoo Finance adatok.",
            "A magyar adókkal nem számoltam (a TBSZ feltételezése).",
            "HU gov: referenciahozamokkal számolt, elméleti papír, nem konkrét lakossági termék; a kuponok azonos hozamon való újrabefektetését feltételezi, és menet közben nem árazom át piaci áron, ezért a visszaesése csak az árfolyamból jön.",
        ],
        "conclusion": [
            "Az időzítési szabályok legnagyobb visszaesése kisebb volt (EMA: {ema_dd}, SMA: {sma_dd}, RSI: {rsi_dd}), mint a SPY-é ({spy_dd}) vagy ugyanezen részvények megtartásáé (Buy &amp; Hold: {bh_dd}). Ez nagyrészt a készpénzből jön (kitettség: EMA {ema_exposure}, SMA {sma_exposure}, RSI {rsi_exposure}).",
            "Cserébe jóval tovább tartott kilábalni: a leghosszabb visszaesés EMA {ema_days}, SMA {sma_days}, RSI {rsi_days} nap, szemben a SPY {spy_days} és a Buy &amp; Hold {bh_days} napjával; és a hozam jelentős részét is feláldozták.",
            "A brókerválasztás a kereskedés gyakoriságától függően számít: a ritkán kereskedőnek a havidíj, a sűrűn kereskedőnek a váltási díj a döntő.",
            "Havonta befizető, hosszú távú befektetőként a megtartás vagy egy indexkövető ETF a jobb kiindulás.",
            "Következő lépés: havonta, az akkor ismert adatokból összeállított univerzum, hogy a kiválasztási torzítás eltűnjön; utána egész darabok és TBSZ-költségek.",
        ],
        "disclaimer": "Tanulási feladat, nem befektetési tanács.",
    },
    "en": {
        "title": "Portfolio backtest: ten US stocks, four rules",
        "subtitle": "Trading-robot development with Python · lecture 9 homework",
        "date_label": "Date",
        "deposits": "deposits",
        "value_title": "Portfolio value (HUF 100,000 deposited monthly)",
        "drawdown_title": "Drawdown from the previous peak (%); the black line is SPY",
        "geometric_title": "Lead / lag against SPY (index points, starting at 100)",
        "above": "above SPY",
        "below": "below SPY",
        "cost_title": "Final value against the conversion fee",
        "fee_axis": "conversion fee per trade (%)",
        "h_summary": "1. Summary",
        "h_method": "2. Method",
        "h_results": "3. Results",
        "h_risk": "4. Risk and path",
        "h_robust": "5. Robustness",
        "h_conclusion": "7. Conclusion",
        "h_brokers": "6. Two cost models side by side: XTB and IBKR",
        "h_trading": "Trades and costs",
        "h_geometric": "Geometric loss functions against SPY (λ = 1.5, divided by the number of days)",
        "h_periods": "In-sample and out-of-sample",
        "h_costs": "Cost sensitivity",
        "h_crosscheck": "Cross-check with Backtesting.py (MSFT, EMA 12/26, lump sum, no dividends)",
        "h_checklist": "Lecture 9 checklist",
        "h_limits": "Limitations",
        "tiles": ["Final value", "CAGR", "Sharpe", "Max drawdown"],
        "tile_note": "Buy and hold; SPY in brackets.",
        "question": "<b>Question:</b> if I put HUF 100,000 a month into ten US stocks from January 2016 to November 2026, does a simple timing rule beat plain holding and an index ETF?",
        "answer": "<b>Answer: no.</b> The buy-and-hold portfolio turned {gov_huf_deposits} of deposits ({deposits}) into {bh_final} ({bh_huf}), SPY into {spy_final} ({spy_huf}). All three active rules (EMA: {ema_final}, SMA: {sma_final}, RSI: {rsi_final}) trailed SPY. The same money in Hungarian government paper held to maturity would have become {gov_final}. Read the buy-and-hold lead over SPY with care: I picked the ten stocks with today's knowledge.",
        "method": [
            "<b>Portfolio:</b> MSFT, AAPL (technology), JNJ (health care), PG, KO (consumer staples), JPM, V (financials), HD (consumer discretionary), XOM (energy), NEE (utilities).",
            "<b>Deposits:</b> HUF 100,000 on the first trading day of each month, split into ten equal sleeves, fractional shares, no rebalancing. The money is available in forint; results are measured in EUR, with each deposit converted at that day's mid rate. The forint final value in the table uses the last day's mid rate, without selling or conversion costs. A sleeve out of the market holds cash.",
            "<b>Strategies:</b> Buy &amp; Hold; EMA 12/26 and SMA 50/200 crossover (in while the fast average is above the slow one); RSI(14) reversion (enter below 30, leave above 70). Signal at the close, fill at the next open.",
            "<b>Costs (XTB-like base model, used in sections 3–5):</b> buying shares, the ETF or T-bills needs a conversion from forint; 0.5% on every buy, sale and dividend, slippage 0.05%, commission 0, US dividend tax 30%. The account is in EUR: idle cash stays in EUR and earns nothing. Signals are computed from the USD quote.",
            "<b>IBKR model (section 6):</b> conversion 0.03%, USD 0.35 per order, and at least HUF 2,000 a month with the order fees counting toward it; same slippage and dividend tax. The stock strategies, SPY and the T-bill pay it; the Hungarian government paper is not held at the broker, so it does not change.",
            "<b>Benchmarks:</b> SPY bought monthly with the same costs; 13-week US treasury bill (T-bill). The T-bill is in USD, so measured in EUR it carries EUR/USD risk: its drawdown and volatility come from that.",
            "<b>Hungarian government paper (HU gov):</b> each deposit buys paper maturing on the last day of the period directly from forint, with no conversion fee. The yield is locked for the remaining term from the MNB/ÁKK month-end reference curve published before the purchase (interpolated; simple up to one year, annually compounded above). The value is shown in EUR at the daily EUR/HUF rate.",
            "<b>Measurement:</b> a deposit is not a return, so CAGR, volatility, Sharpe, Sortino, Calmar and drawdown come from daily time-weighted returns; Sharpe = (CAGR − r<sub>f</sub>) / σ with r<sub>f</sub> = {rf}, the average USD T-bill rate (an approximation for EUR returns). XIRR is the money-weighted return. Everything is in EUR (Yahoo Finance prices and EUR/USD).",
        ],
        "observations": [
            "<b>Win rate alone misleads.</b> {rsi_win} of the RSI trades made money (profit factor {rsi_pf}), yet it ended at {rsi_final} against SPY's {spy_final}: its exposure is only {rsi_exposure}.",
            "<b>Frequent trading is expensive.</b> The {ema_trades} trades of EMA 12/26 cost {ema_fees}. Without the conversion fee it would have ended at {ema_free}, still behind SPY.",
            "<b>The buy-and-hold win rate says nothing:</b> it counts ten positions treated as closed at market price at the end.",
            "<b>Hungarian government paper: currency matters.</b> In forint, {gov_huf_deposits} of deposits became {gov_huf_final} (XIRR {gov_huf_xirr}), but in euro only {gov_final} (XIRR {gov_xirr}), because EUR/HUF rose from {eurhuf_start} to {eurhuf_end}. All four stock strategies ended higher, EMA 12/26 only barely (by {ema_over_gov}).",
        ],
        "broker_notes": [
            "<b>For a pure buyer the monthly fee costs more than the cheaper conversion saves.</b> Buy and hold pays {bh_fees_ibkr} instead of {bh_fees} and ends {bh_change} lower; SPY ends {spy_change} lower.",
            "<b>For a frequent trader the cheap conversion matters.</b> EMA 12/26 pays {ema_fees_ibkr} instead of {ema_fees} and ends {ema_change} higher ({ema_ibkr}); SMA gained {sma_change}, RSI {rsi_change}.",
            "<b>The main conclusion stands:</b> with IBKR's costs no timing rule beat SPY either ({spy_ibkr}).",
        ],
        "periods_note": "No rule's parameters were fitted to the data (lecture defaults), so the two periods show stability. Buy and hold led strongly in 2016–2021 ({bh_cagr_is} against SPY's {spy_cagr_is}) and barely since 2022 ({bh_cagr_oos} and {spy_cagr_oos}). EMA 12/26 has lost money since 2022 ({ema_cagr_oos}).",
        "checklist": [
            ("Is there a benchmark, and did we beat it?", "SPY, T-bill and Hungarian government paper; no active rule beat SPY."),
            ("Several metrics, not only return?", "Yes, see sections 3–4."),
            ("Profit factor next to win rate?", "Yes."),
            ("Enough trades for a conclusion?", "For the active rules yes; not meaningful for buy and hold."),
            ("Commission and spread included?", "Yes: two cost models (XTB, IBKR), slippage and a sensitivity check."),
            ("Does it hold out of sample?", "Shown separately for 2022–2026."),
            ("Is the parameter on a stable plateau?", "Not examined, because nothing was optimised."),
            ("Same definitions for everything?", "Yes, one function."),
        ],
        "limits": [
            "Survivorship and selection bias: the ten companies are winners known today. This favours buy and hold over SPY.",
            "Fractional shares assumed. XTB TBSZ allows whole shares only, so the XTB model cannot be carried out there as simulated; fractional shares on an IBKR TBSZ are still to be confirmed.",
            "IBKR's fees come from secondary sources, without third-party exchange fees. SPY is a stand-in: an EU retail investor buys a UCITS ETF.",
            "A single, mostly rising decade; not to be generalised.",
            "Dividends are credited on the ex-date; the data is free Yahoo Finance data.",
            "Hungarian taxes are not modelled (TBSZ assumed).",
            "HU gov is a theoretical paper priced from reference yields, not a specific retail product; it assumes coupons are reinvested at the same yield and is not repriced along the way, so its drawdown comes only from the currency.",
        ],
        "conclusion": [
            "The deepest drawdown of the timing rules was smaller (EMA: {ema_dd}, SMA: {sma_dd}, RSI: {rsi_dd}) than SPY's ({spy_dd}) or that of holding the same stocks (buy and hold: {bh_dd}). Much of that comes from holding cash (exposure: EMA {ema_exposure}, SMA {sma_exposure}, RSI {rsi_exposure}).",
            "In exchange recovery took far longer: the longest drawdown was EMA {ema_days}, SMA {sma_days}, RSI {rsi_days} days against {spy_days} for SPY and {bh_days} for buy and hold; and much of the return was given up.",
            "How much the broker matters depends on how often you trade: for a rare trader the monthly fee decides, for a frequent one the conversion fee.",
            "For a long-term investor depositing monthly, holding or an index ETF is the better starting point.",
            "Next step: a universe rebuilt monthly from data known at the time, to remove the selection bias; then whole shares and TBSZ costs.",
        ],
        "disclaimer": "A learning exercise, not investment advice.",
    },
}


def texts(study: Study, lang: str) -> dict:
    """The wording of one language with the numbers filled in."""
    numbers = values(study, lang)

    def fill(item):
        if isinstance(item, str):
            return item.format(**numbers)
        if isinstance(item, list):
            return [fill(part) for part in item]
        return item

    return {key: fill(item) for key, item in TEXTS[lang].items()}
