"""Point-in-time fundamentals from SEC XBRL company facts (no look-ahead)."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta

NET_INCOME = ["NetIncomeLoss", "ProfitLoss", "NetIncomeLossAvailableToCommonStockholdersBasic"]
REVENUE = ["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "SalesRevenueNet"]
OPERATING_CASH_FLOW = [
    "NetCashProvidedByUsedInOperatingActivities",
    "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations",
]
CAPEX = [
    "PaymentsToAcquirePropertyPlantAndEquipment",
    "PaymentsToAcquireProductiveAssets",
    "PaymentsForCapitalImprovements",
    "PaymentsToAcquireOtherPropertyPlantAndEquipment",
    "PaymentsToAcquireOtherProductiveAssets",
]
DIVIDENDS_PAID = ["PaymentsOfDividendsCommonStock", "PaymentsOfDividends"]
EQUITY = ["StockholdersEquity", "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"]

_DEBT_NONCURRENT = ["LongTermDebtNoncurrent", "LongTermDebtAndCapitalLeaseObligations"]
_DEBT_CURRENT = ["LongTermDebtCurrent", "LongTermDebtAndCapitalLeaseObligationsCurrent"]
_DEBT = _DEBT_NONCURRENT + _DEBT_CURRENT + ["LongTermDebt", "ShortTermBorrowings"]
_SHARES_WEIGHTED = ["WeightedAverageNumberOfDilutedSharesOutstanding", "WeightedAverageNumberOfSharesOutstandingBasic"]
_SHARES = _SHARES_WEIGHTED + ["CommonStockSharesOutstanding"]
_USED = {
    "us-gaap": set(NET_INCOME + REVENUE + OPERATING_CASH_FLOW + CAPEX + DIVIDENDS_PAID + EQUITY + _DEBT + _SHARES),
    "dei": {"EntityCommonStockSharesOutstanding"},
}
_KEPT_FIELDS = ("start", "end", "val", "filed")

_STALE_DAYS = 456  # about 15 months

Period = tuple[date, date]


@dataclass(frozen=True)
class Fundamentals:
    """Fundamentals known on a decision date; `None` where unknown."""

    net_income_ttm: float | None
    revenue_ttm: float | None
    fcf_ttm: float | None
    equity: float | None
    debt: float | None
    debt_assumed_zero: bool
    shares: float | None
    shares_date: date | None
    earnings_growth: float | None
    fcf_by_year: dict[int, float] = field(default_factory=dict)
    dividends_paid_by_year: dict[int, float] = field(default_factory=dict)
    net_income_by_year: dict[int, float] = field(default_factory=dict)


def trim_facts(facts: dict) -> dict:
    """Keep only the concepts and fields `snapshot` reads, so cached company facts stay small."""
    out: dict = {}
    for taxonomy, wanted in _USED.items():
        concepts = facts.get("facts", {}).get(taxonomy, {})
        for concept in wanted & concepts.keys():
            units = {
                unit: [{k: e[k] for k in _KEPT_FIELDS if k in e} for e in entries]
                for unit, entries in concepts[concept].get("units", {}).items()
            }
            out.setdefault(taxonomy, {})[concept] = {"units": units}
    return {"facts": out}


def _entries(facts: dict, concept: str, as_of: date, taxonomy: str = "us-gaap") -> list[dict]:
    """All facts of a concept filed strictly before `as_of`, from any unit."""
    node = facts.get("facts", {}).get(taxonomy, {}).get(concept)
    if not node:
        return []
    return [e for unit in node.get("units", {}).values() for e in unit if date.fromisoformat(e["filed"]) < as_of]


def _durations(facts: dict, concepts: list[str], as_of: date) -> dict[Period, float]:
    """`{(start, end): value}`; per period the latest filing wins, earlier concepts win over later ones."""
    result: dict[Period, float] = {}
    for concept in concepts:
        latest: dict[Period, tuple[str, float]] = {}
        for e in _entries(facts, concept, as_of):
            if "start" not in e:
                continue
            key = (date.fromisoformat(e["start"]), date.fromisoformat(e["end"]))
            if key not in latest or e["filed"] >= latest[key][0]:
                latest[key] = (e["filed"], e["val"])
        for key, (_, value) in latest.items():
            result.setdefault(key, value)
    return result


def _instants(facts: dict, concepts: list[str], as_of: date, taxonomy: str = "us-gaap") -> dict[date, float]:
    """`{end: value}` for point-in-time items; per date the latest filing wins, earlier concepts win."""
    result: dict[date, float] = {}
    for concept in concepts:
        latest: dict[date, tuple[str, float]] = {}
        for e in _entries(facts, concept, as_of, taxonomy):
            end = date.fromisoformat(e["end"])
            if end not in latest or e["filed"] >= latest[end][0]:
                latest[end] = (e["filed"], e["val"])
        for end, (_, value) in latest.items():
            result.setdefault(end, value)
    return result


def _days(period: Period) -> int:
    return (period[1] - period[0]).days


def _is_year(period: Period) -> bool:
    return 350 <= _days(period) <= 380


def _ttm(periods: dict[Period, float], as_of: date) -> float | None:
    """Trailing twelve months, or `None` when the periods cannot support it."""
    if not periods:
        return None
    current = max(periods, key=lambda p: (p[1], _days(p)))
    if (as_of - current[1]).days > _STALE_DAYS:
        return None
    if _is_year(current):
        return periods[current]
    start, end = current
    years = [p for p in periods if _is_year(p) and abs((p[1] - start).days) <= 10]
    if not years:
        return None
    year = min(years, key=lambda p: abs((p[1] - start).days))
    prior = [
        p for p in periods
        if abs((p[0] - (start - timedelta(days=365))).days) <= 20 and abs((p[1] - (end - timedelta(days=365))).days) <= 20
    ]
    if not prior:
        return None
    prior_period = min(prior, key=lambda p: abs((p[1] - (end - timedelta(days=365))).days))
    return periods[year] + periods[current] - periods[prior_period]


def _by_year(periods: dict[Period, float]) -> dict[int, float]:
    """Full-year values keyed by the period-end year."""
    return {p[1].year: v for p, v in sorted(periods.items()) if _is_year(p)}


def _latest_instant(values: dict[date, float], as_of: date) -> tuple[date, float] | None:
    if not values:
        return None
    end = max(values)
    return None if (as_of - end).days > _STALE_DAYS else (end, values[end])


def _freshest(facts: dict, concepts: list[str], as_of: date) -> dict[date, float]:
    """Instants of the concept whose latest date is the most recent (earlier list entries win ties)."""
    best: dict[date, float] = {}
    for concept in concepts:
        values = _instants(facts, [concept], as_of)
        if values and (not best or max(values) > max(best)):
            best = values
    return best


def _debt(facts: dict, as_of: date) -> tuple[float | None, bool]:
    """Total debt and whether it was assumed zero for lack of any debt concept.

    Uses noncurrent + current debt + short-term borrowings, or the all-in `LongTermDebt` tag
    plus short-term borrowings when that tag is fresher than any noncurrent one.
    """
    noncurrent = _freshest(facts, _DEBT_NONCURRENT, as_of)
    total = _instants(facts, ["LongTermDebt"], as_of)
    short = _instants(facts, ["ShortTermBorrowings"], as_of)
    if noncurrent and (not total or max(noncurrent) >= max(total)):
        primary, current = noncurrent, _freshest(facts, _DEBT_CURRENT, as_of)
    elif total:
        primary, current = total, {}
    else:
        current = _freshest(facts, _DEBT_CURRENT, as_of)
        primary = {}
        if not current and not short:
            return 0.0, True
    ends = list(primary) or list(current) + list(short)
    ref = max(ends)
    if (as_of - ref).days > _STALE_DAYS:
        return None, False
    return sum(part.get(ref, 0.0) for part in (primary, current, short)), False


def _positive(values: dict) -> dict:
    """Drop zero or negative counts: a share count of 0 is a filing artefact, never a real company."""
    return {k: v for k, v in values.items() if v and v > 0}


def _shares(facts: dict, as_of: date) -> tuple[float | None, date | None]:
    """Share count: cover page if fresh, else the freshest of the balance-sheet and weighted-average counts."""
    cover = _latest_instant(_positive(_instants(facts, ["EntityCommonStockSharesOutstanding"], as_of, "dei")), as_of)
    if cover:
        return cover[1], cover[0]
    options: list[tuple[date, float]] = []
    balance = _latest_instant(_positive(_instants(facts, ["CommonStockSharesOutstanding"], as_of)), as_of)
    if balance:
        options.append(balance)
    weighted = {p: v for p, v in _durations(facts, _SHARES_WEIGHTED, as_of).items() if v and v > 0}
    if weighted:
        period = max(weighted, key=lambda p: (p[1], _days(p)))
        if (as_of - period[1]).days <= _STALE_DAYS:
            options.append((period[1], weighted[period]))
    if not options:
        return None, None
    end, value = max(options, key=lambda o: o[0])
    return value, end


def _growth(periods: dict[Period, float], as_of: date) -> float | None:
    """Three-year CAGR of annual net income, `None` if either end is not positive or missing."""
    years = {p[1]: v for p, v in periods.items() if _is_year(p)}
    if not years:
        return None
    last = max(years)
    if (as_of - last).days > _STALE_DAYS:
        return None
    target = last - timedelta(days=1096)
    base = [d for d in years if abs((d - target).days) <= 30]
    if not base:
        return None
    first = min(base, key=lambda d: abs((d - target).days))
    if years[first] <= 0 or years[last] <= 0:
        return None
    return (years[last] / years[first]) ** (1 / 3) - 1


def snapshot(facts: dict, as_of: date) -> Fundamentals:
    """Fundamentals using only facts filed strictly before `as_of`."""
    net_income = _durations(facts, NET_INCOME, as_of)
    ocf = _durations(facts, OPERATING_CASH_FLOW, as_of)
    capex = _durations(facts, CAPEX, as_of)
    dividends = _durations(facts, DIVIDENDS_PAID, as_of)

    ocf_ttm, capex_ttm = _ttm(ocf, as_of), _ttm(capex, as_of)
    fcf = None if ocf_ttm is None or capex_ttm is None else ocf_ttm - capex_ttm
    ocf_years, capex_years = _by_year(ocf), _by_year(capex)
    fcf_years = {y: ocf_years[y] - capex_years[y] for y in ocf_years if y in capex_years}

    equity = _latest_instant(_instants(facts, EQUITY, as_of), as_of)
    debt, assumed_zero = _debt(facts, as_of)
    shares, shares_date = _shares(facts, as_of)
    return Fundamentals(
        net_income_ttm=_ttm(net_income, as_of),
        revenue_ttm=_ttm(_durations(facts, REVENUE, as_of), as_of),
        fcf_ttm=fcf,
        equity=equity[1] if equity else None,
        debt=debt,
        debt_assumed_zero=assumed_zero,
        shares=shares,
        shares_date=shares_date,
        earnings_growth=_growth(net_income, as_of),
        fcf_by_year=fcf_years,
        dividends_paid_by_year=_by_year(dividends),
        net_income_by_year=_by_year(net_income),
    )
