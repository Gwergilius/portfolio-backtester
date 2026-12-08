"""Hungarian and English wording of the lecture 10 hand-in, guarded against outdated data."""

from backtester.tables import fmt

FILTERS = {
    "hu": [
        "Legalább 5 éve folyamatos emelés",
        "Nincs korábbi csökkentés",
        "A DGR trendje nem romlik",
        "Hozam az S&P 500 1,5–5-szöröse",
        "Hozam + várható emelés",
        "Payout az FCF-re",
        "Hozam az 5 éves átlag felett",
    ],
    "en": [
        "Raised for at least 5 years",
        "No earlier cut",
        "DGR trend not deteriorating",
        "Yield 1.5–5× the S&P 500",
        "Yield + expected growth",
        "Payout of FCF",
        "Yield above 5-year average",
    ],
}
RATINGS = {
    "hu": {"buy": "Vételi jelölt", "watch": "Figyelőlista", "reject": "Kiesik"},
    "en": {"buy": "Buy candidate", "watch": "Watchlist", "reject": "Rejected"},
}
SOURCES = [
    ("Coca-Cola, 2024", "https://investors.coca-colacompany.com/news-events/press-releases/detail/1128/coca-cola-reports-fourth-quarter-and-full-year-2024-results"),
    ("Coca-Cola, 2025", "https://investors.coca-colacompany.com/news-events/press-releases/detail/1151/coca-cola-reports-fourth-quarter-and-full-year-2025-results"),
    ("Verizon, 2025", "https://www.verizon.com/about/news/feed/verizon-delivers-2025-financial-guidance-highest-quarterly-net-adds"),
    ("McDonald's, 2025", "https://corporate.mcdonalds.com/corpmcd/our-stories/article/Q4-full-year-2025-results.html"),
    ("McDonald's, 50 years of increases", "https://www.prnewswire.com/news-releases/mcdonalds-marks-50-consecutive-years-of-dividend-increases-joining-the-ranks-of-dividend-kings-302882422.html"),
]


def check_claims(study) -> None:
    """Fail loudly if the data no longer supports the written conclusions."""
    screens = {screen.ticker: screen for screen in study.screens}

    def failed(ticker: str) -> set[int]:
        return {rule.number for rule in screens[ticker].rules if not rule.passed}

    def value(ticker: str, number: int, key: str):
        return screens[ticker].rules[number - 1].values[key]

    if set(screens) != {"MCD", "KO", "VZ"} or study.msft is None or study.ko_adjusted is None:
        raise AssertionError("conclusions are outdated: they are written for MCD, KO and VZ")
    claims = {
        "MCD passes everything": not failed("MCD"),
        "MCD payout is close to the limit": 0.70 < value("MCD", 6, "level") < 0.75,
        "MCD clears 10% only barely": 0.10 <= value("MCD", 5, "expected") < 0.101,
        "MCD yields near the top of its range": value("MCD", 7, "percentile") > 0.85,
        "MCD has a frequency change in 2008": 2008 in screens["MCD"].payment_cuts.index.year,
        "KO fails filters 5, 6 and 7": failed("KO") == {5, 6, 7},
        "KO payout stays above the limit without one-offs": 0.75 < study.ko_adjusted.values["level"] < 0.90,
        "KO adjusted payout is not rising": study.ko_adjusted.values["slope"] <= 0,
        "KO yields near the bottom of its range": value("KO", 7, "percentile") < 0.10,
        "VZ fails filters 3, 4, 5 and 7": failed("VZ") == {3, 4, 5, 7},
        "VZ growth is practically flat": -0.001 < value("VZ", 3, "slope") < 0,
        "VZ is just above the yield band": 5.0 < value("VZ", 4, "ratio") < 5.2 and screens["VZ"].flips,
        "VZ payout is a multi-year average near the limit": value("VZ", 6, "pooled") and 0.70 < value("VZ", 6, "level") < 0.75,
        "own threshold lies between 9% and 10%": 0.09 < study.own_threshold < 0.10,
        "own threshold changes no result": [s for s in screens if value(s, 5, "expected") >= study.own_threshold] == ["MCD"],
        "the trailing yield gives the same filter 4": all(s.trailing_rule4.passed == s.rules[3].passed for s in screens.values()),
        "the cheatsheet is reproduced": study.msft.score == 4 and round(study.msft.forward_yield, 4) == 0.0072,
        "the index yield is the SPY estimate": study.sp500_source == "spy",
    }
    outdated = [claim for claim, holds in claims.items() if not holds]
    if outdated:
        raise AssertionError(f"conclusions are outdated: {outdated}")


def texts(study, lang: str) -> dict:
    """All wording of one language with the numbers filled in."""
    mcd, ko, vz = (study.stock(ticker) for ticker in ("MCD", "KO", "VZ"))
    adjusted = study.ko_adjusted.values

    def pct(value: float, digits: int = 1) -> str:
        return fmt(value, "pct", lang, digits=digits)

    def num(value: float, digits: int = 2) -> str:
        return fmt(value, "num", lang, digits=digits)

    n = {
        "as_of": study.as_of.strftime("%Y-%m-%d"),
        "sp": pct(study.sp500_yield, 2),
        "tnx": pct(study.treasury, 2),
        "own": pct(study.own_threshold, 2),
        "mcd_exp": pct(mcd.rules[4].values["expected"], 2),
        "mcd_pay": pct(mcd.rules[5].values["level"]),
        "mcd_first": pct(mcd.rules[5].values["yearly"].iloc[0]),
        "mcd_yield": pct(mcd.forward_yield, 2),
        "mcd_ratio": num(mcd.rules[3].values["ratio"]),
        "mcd_pctile": fmt(mcd.rules[6].values["percentile"] * 100, "int", lang),
        "ko_yield": pct(ko.forward_yield, 2),
        "ko_exp": pct(ko.rules[4].values["expected"]),
        "ko_pay": pct(ko.rules[5].values["level"], 0),
        "ko_adj": pct(adjusted["level"]),
        "ko_pctile": fmt(ko.rules[6].values["percentile"] * 100, "int", lang),
        "vz_yield": pct(vz.forward_yield, 2),
        "vz_slope": num(abs(vz.rules[2].values["slope"]) * 100),
        "vz_dgr": pct(vz.rules[2].values["dgr5"]),
        "vz_ratio": num(vz.rules[3].values["ratio"]),
        "vz_high": pct(vz.rules[3].values["high"], 2),
        "vz_exp": pct(vz.rules[4].values["expected"]),
        "vz_pay": pct(vz.rules[5].values["level"]),
        "vz_latest": pct(vz.rules[5].values["latest"]),
    }
    return (_hungarian if lang == "hu" else _english)(n) | {"sources": SOURCES}


def _hungarian(n: dict) -> dict:
    return {
        "title": "Osztalékos részvények minősítése a hét szűrővel",
        "subtitle": f"10. alkalom házi feladata · McDonald's (MCD), Coca-Cola (KO), Verizon (VZ) · záróárak: {n['as_of']}",
        "date_label": "Készült",
        "h_summary": "Eredmény",
        "summary": [
            "**MCD: vételi jelölt (7/7).** Minden minőségi és értékeltségi szűrő teljesül.",
            "**KO: kiesik (4/7).** Az osztalék többet visz el a szabad cash flow-ból a megengedettnél, és a részvény drága a saját múltjához képest.",
            "**VZ: kiesik (3/7).** Magas a hozam, de az osztalék alig nő; a minőségi bukás határeset.",
            "A legtöbb részvényt az 5. és a 7. szűrő (értékeltség) buktatja el, 3-ból 2-t. Az 1. és 2. szűrőn mindhárom átmegy.",
        ],
        "h_method": "Módszer",
        "method": [
            "Minőségi szűrők: 1, 2, 3, 6. Értékeltségi szűrők: 4, 5, 7. **Vételi jelölt:** mind a hét teljesül. **Figyelőlista:** a minőség rendben, az értékeltség nem. **Kiesik:** bármely minőségi szűrő bukik.",
            "Éves osztalék: a naptári évben fizetett összeg. A 2. szűrő az utolsó 20 lezárt évet nézi, az 1. és 3. az utolsó ötöt.",
            "Forward hozam: utolsó negyedéves osztalék × 4 / árfolyam (4. és 5. szűrő); a 4. szűrő trailing hozammal is mindhárom részvénynél ugyanazt adja. A 7. szűrő a trailing hozamot veti össze az 5 éves átlagával.",
            "5. szűrő: hozam + a 3 és 5 éves DGR kisebbike. 6. szűrő: kifizetett osztalék / FCF; ingadozó FCF-nél (relatív szórás > 25%) a többéves összesített arány.",
            f"S&P 500 hozam: {n['sp']}. Az óra forrása (multpl.com) nem volt elérhető, ezért ez becslés: az SPY ETF 12 havi hozama + 0,09 pont költséghányad.",
            "Ellenőrzés: ugyanez a kód az órai MSFT-cheatsheet 2026-09-29-i adataira visszaadja annak eredményét (4/7).",
        ],
        "stocks": {
            "MCD": {
                "heading": "McDonald's (MCD): vételi jelölt",
                "points": [
                    f"2026 szeptemberében 50. egymást követő évében emelt osztalékot (Dividend King). A hozam {n['mcd_yield']}, az indexének {n['mcd_ratio']}-szerese.",
                    f"A saját múltjához képest olcsó: a mai hozam az 5 éves tartomány {n['mcd_pctile']}. percentilisén áll.",
                    f"Gyenge pont a tartalék: a payout {n['mcd_pay']}, közel a 75%-os határhoz (2022-ben {n['mcd_first']} volt).",
                    f"Az 5. szűrőn a várható hozam {n['mcd_exp']}: 9%-nál kényelmesen, 10%-nál már alig teljesül.",
                    "A kifizetésenkénti adatban 2008-ban „csökkentés” látszik, de ez az éves fizetésről negyedévesre váltás.",
                ],
            },
            "KO": {
                "heading": "Coca-Cola (KO): kiesik",
                "points": [
                    f"A minőségi bukás oka a 6. szűrő: a Yahoo adatán a többéves payout {n['ko_pay']}.",
                    "Ezt két egyszeri tétel torzítja: 2024-ben 6,0 milliárd dollár adóvita miatti letét az amerikai adóhatóságnál, 2025-ben 6,1 milliárd dollár utólagos vételár a fairlife-ért.",
                    f"A tételek visszaadásával a payout {n['ko_adj']}, a trend nem emelkedő. A határ feletti szint tehát megmarad, de a bukás szűk: a korrigált adatokkal 90%-os határnál átmenne (az érzékenységtábla a Yahoo nyers adatával számol).",
                    f"Drága is: a hozam ({n['ko_yield']}) az 5 éves tartomány {n['ko_pctile']}. percentilisén áll, a várható összhozam csak {n['ko_exp']}.",
                    "Teendő: megfigyelni, hogy egyszeri tételek nélkül 75% alá megy-e a payout, és az ár ad-e jobb belépést.",
                ],
            },
            "VZ": {
                "heading": "Verizon (VZ): kiesik",
                "points": [
                    f"A 3. szűrő bukása határeset: a növekedés trendje −{n['vz_slope']} pp/év, vagyis gyakorlatilag lapos, évi kb. {n['vz_dgr']}. Ha laposnak vennénk, a minőség rendben lenne, és a minősítés figyelőlista (vételi jelölt akkor sem).",
                    f"A 4. szűrő is hajszálon múlik: a hozam ({n['vz_yield']}) az index hozamának {n['vz_ratio']}-szerese, a felső határ {n['vz_high']}. Az S&P-hozam 0,05 pontos eltérése megfordítaná az eredményt.",
                    f"A magas hozam kevés növekedéssel jár: a várható összhozam {n['vz_exp']}.",
                    f"A payout az ingadozó FCF miatt többéves átlag ({n['vz_pay']}, az utolsó évben {n['vz_latest']}). A Yahoo FCF-je kisebb a Verizon által közöltnél (2025-ben 19,7 szemben 20,1 milliárd dollárral).",
                    "Nem hozamcsapda-jelzés: a mai hozam a saját 5 éves átlaga alatt van.",
                ],
            },
        },
        "h_threshold": "Saját küszöb az 5. szűrőhöz",
        "threshold": [
            f"**Javaslat: a 10 éves amerikai állampapírhozam + 4,5 százalékpont.** Ma {n['tnx']} + 4,5 pont = **{n['own']}**.",
            "Indoklás: a rögzített 9% nem veszi figyelembe a kockázatmentes hozamot. Ugyanaz a 9% 2%-os kamatnál bőséges, 5%-osnál alig 4 pont többlet a részvénykockázatért. A mozgó küszöb magas kamatnál szigorodik, alacsonynál enyhül.",
            "A 4,5 pontos felár feltételezés, nem mért érték; ez a szabály gyenge pontja.",
            f"Hatás a mintán: a {n['own']}-os küszöb nem változtat az eredményen (MCD átmegy, KO és VZ nem).",
        ],
        "h_sensitivity": "Érzékenység a küszöbökre",
        "sensitivity_note": "A 6. szűrőnél a trendfeltétel változatlan, csak a határ mozog.",
        "h_pitfalls": "Adatcsapdák",
        "pitfalls": [
            "A régi adatokban látszólagos csökkentések vannak (pl. KO 1970: csak három kifizetés esett a naptári évbe). A 20 éves ablakban a három részvény éves összege sosem csökkent.",
            "A fizetési gyakoriság váltása (MCD, 2008) kifizetésenként csökkentésnek látszik, éves összegben nem.",
            "Egyszeri tételek a cash flow-ban (KO) és eltérő FCF-definíciók (VZ) megváltoztathatják a 6. szűrő mért értékét.",
            "Az index hozamának forrása eldönthet határeseteket (VZ, 4. szűrő).",
        ],
        "h_limits": "Korlátok",
        "limits": [
            "A Yahoo csak 4 év cash flow adatot ad, ebből a 6. szűrő trendje gyenge bizonyíték.",
            "A szűrők nem vizsgálják az üzleti modellt, a versenyelőnyt, az eladósodottságot és a szektort.",
            "Egyetlen nap pillanatképe; a küszöbök konvenciók.",
        ],
        "disclaimer": "Oktatási célú elemzés, nem befektetési tanács.",
        "h_sources": "Források",
        "sources_note": "Árfolyam, osztalék, cash flow: Yahoo Finance. Egyszeri tételek és céges adatok:",
    }


def _english(n: dict) -> dict:
    return {
        "title": "Rating dividend stocks with the seven filters",
        "subtitle": f"Lecture 10 homework · McDonald's (MCD), Coca-Cola (KO), Verizon (VZ) · closes of {n['as_of']}",
        "date_label": "Prepared",
        "h_summary": "Result",
        "summary": [
            "**MCD: buy candidate (7/7).** Every quality and valuation filter passes.",
            "**KO: rejected (4/7).** The dividend takes more of the free cash flow than allowed, and the stock is expensive against its own history.",
            "**VZ: rejected (3/7).** The yield is high but the dividend barely grows; the quality failure is borderline.",
            "Filters 5 and 7 (valuation) fail the most stocks, 2 of 3. All three pass filters 1 and 2.",
        ],
        "h_method": "Method",
        "method": [
            "Quality filters: 1, 2, 3, 6. Valuation filters: 4, 5, 7. **Buy candidate:** all seven pass. **Watchlist:** quality passes, valuation does not. **Rejected:** any quality filter fails.",
            "Annual dividend: the total paid in the calendar year. Filter 2 looks at the last 20 completed years, filters 1 and 3 at the last five.",
            "Forward yield: last quarterly dividend × 4 / price (filters 4 and 5); with the trailing yield filter 4 gives the same result for all three. Filter 7 compares the trailing yield with its 5-year average.",
            "Filter 5: yield + the smaller of the 3 and 5-year DGR. Filter 6: dividends paid / FCF; for volatile FCF (relative standard deviation > 25%) the multi-year pooled ratio.",
            f"S&P 500 yield: {n['sp']}. The class source (multpl.com) was unreachable, so this is an estimate: the 12-month yield of the SPY ETF + 0.09 points of expense ratio.",
            "Check: the same code, given the data of 2026-09-29, reproduces the class MSFT cheatsheet (4/7).",
        ],
        "stocks": {
            "MCD": {
                "heading": "McDonald's (MCD): buy candidate",
                "points": [
                    f"In September 2026 it raised its dividend for the 50th year (Dividend King). The yield is {n['mcd_yield']}, {n['mcd_ratio']} times the index.",
                    f"Cheap against its own history: today's yield is at percentile {n['mcd_pctile']} of the 5-year range.",
                    f"The weak spot is the buffer: payout is {n['mcd_pay']}, close to the 75% limit ({n['mcd_first']} in 2022).",
                    f"Filter 5 gives {n['mcd_exp']}: comfortable at 9%, barely passing at 10%.",
                    "The per-payment data shows a \"cut\" in 2008; it is the switch from annual to quarterly payments.",
                ],
            },
            "KO": {
                "heading": "Coca-Cola (KO): rejected",
                "points": [
                    f"The quality failure is filter 6: on Yahoo data the multi-year payout is {n['ko_pay']}.",
                    "Two one-off items distort it: a USD 6.0 billion tax litigation deposit with the IRS in 2024 and a USD 6.1 billion contingent payment for fairlife in 2025.",
                    f"With both added back the payout is {n['ko_adj']} and not rising. It stays above the limit, but narrowly: on the adjusted data a 90% limit would let it pass (the sensitivity table uses Yahoo's raw data).",
                    f"It is also expensive: the yield ({n['ko_yield']}) is at percentile {n['ko_pctile']} of the 5-year range and the expected total return is only {n['ko_exp']}.",
                    "To watch: whether the payout falls below 75% without one-offs, and whether the price offers a better entry.",
                ],
            },
            "VZ": {
                "heading": "Verizon (VZ): rejected",
                "points": [
                    f"The filter 3 failure is borderline: the growth trend is −{n['vz_slope']} pp/year, practically flat at about {n['vz_dgr']} a year. Counted as flat, quality would pass and the rating would be watchlist (still not a buy).",
                    f"Filter 4 is just as close: the yield ({n['vz_yield']}) is {n['vz_ratio']} times the index, the upper bound being {n['vz_high']}. An error of 0.05 points in the index yield would flip the result.",
                    f"The high yield comes with little growth: expected total return {n['vz_exp']}.",
                    f"Because FCF is volatile the payout is a multi-year average ({n['vz_pay']}, latest year {n['vz_latest']}). Yahoo's FCF is lower than Verizon's own figure (USD 19.7 against 20.1 billion in 2025).",
                    "No yield-trap flag: today's yield is below its own 5-year average.",
                ],
            },
        },
        "h_threshold": "Own threshold for filter 5",
        "threshold": [
            f"**Proposal: the 10-year US Treasury yield + 4.5 percentage points.** Today {n['tnx']} + 4.5 points = **{n['own']}**.",
            "Reason: a fixed 9% ignores the risk-free return. The same 9% is generous when rates are 2% and leaves barely 4 points for equity risk when they are 5%. A moving threshold tightens with high rates and relaxes with low ones.",
            "The 4.5-point premium is an assumption, not a measurement; that is the weak spot of the rule.",
            f"Effect here: the {n['own']} threshold changes no result (MCD passes, KO and VZ do not).",
        ],
        "h_sensitivity": "Sensitivity to the thresholds",
        "sensitivity_note": "For filter 6 the trend condition is unchanged; only the limit moves.",
        "h_pitfalls": "Data pitfalls",
        "pitfalls": [
            "Old data shows apparent cuts (e.g. KO 1970: only three payments fell into the calendar year). Within the 20-year window the annual total of the three stocks never fell.",
            "A change of payment frequency (MCD, 2008) looks like a cut payment by payment, not in annual totals.",
            "One-off cash flow items (KO) and differing FCF definitions (VZ) can change what filter 6 measures.",
            "The source of the index yield can decide borderline cases (VZ, filter 4).",
        ],
        "h_limits": "Limits",
        "limits": [
            "Yahoo gives only 4 years of cash flow, so the trend of filter 6 is weak evidence.",
            "The filters ignore business model, competitive advantage, debt and sector.",
            "A snapshot of a single day; the thresholds are conventions.",
        ],
        "disclaimer": "Educational analysis, not investment advice.",
        "h_sources": "Sources",
        "sources_note": "Prices, dividends, cash flow: Yahoo Finance. One-off items and company figures:",
    }
