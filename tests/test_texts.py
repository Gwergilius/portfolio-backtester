"""The drawdown conclusion must tell both halves of the story."""

from datetime import date
from pathlib import Path

import pytest
import yaml

from backtester.market import default_cache_dir, load_market
from backtester.report import render_html
from backtester.study import run_study
from backtester.tables import fmt
from backtester.texts import texts


@pytest.mark.skipif(not any(default_cache_dir().glob("*.parquet")), reason="needs the cached market data")
@pytest.mark.parametrize("lang", ["hu", "en"])
def test_drawdown_conclusion_compares_with_buy_and_hold_and_durations(lang):
    config = yaml.safe_load((Path(__file__).parents[1] / "config" / "lecture09.yaml").read_text(encoding="utf-8"))
    study = run_study(load_market(config), config)
    t = texts(study, lang)
    assert fmt(study.summary.max_drawdown["Buy & Hold"], "pct", lang) in t["conclusion"][0]
    for name in ("EMA 12/26", "Buy & Hold"):
        assert fmt(study.summary.max_drawdown_days[name], "int", lang) in t["conclusion"][1]
    assert "EUR/USD" in " ".join(t["method"])


@pytest.mark.skipif(not any(default_cache_dir().glob("*.parquet")), reason="needs the cached market data")
@pytest.mark.parametrize("lang", ["hu", "en"])
def test_government_paper_is_explained_and_its_currency_effect_shown(lang):
    config = yaml.safe_load((Path(__file__).parents[1] / "config" / "lecture09.yaml").read_text(encoding="utf-8"))
    study = run_study(load_market(config), config)
    t = texts(study, lang)
    assert "HU gov" in " ".join(t["method"]) and "HU gov" in " ".join(t["limits"])
    observation = " ".join(t["observations"])
    assert fmt(study.hu_gov["huf_xirr"], "pct", lang) in observation
    assert fmt(study.summary.xirr["HU gov"], "pct", lang) in observation


@pytest.mark.skipif(not any(default_cache_dir().glob("*.parquet")), reason="needs the cached market data")
@pytest.mark.parametrize("lang", ["hu", "en"])
def test_report_shows_both_cost_models_side_by_side(lang):
    config = yaml.safe_load((Path(__file__).parents[1] / "config" / "lecture09.yaml").read_text(encoding="utf-8"))
    study = run_study(load_market(config), config)
    html = render_html(study, lang, "Author", date(2026, 12, 3))
    t = texts(study, lang)
    assert t["h_brokers"] in html and "IBKR" in " ".join(t["method"])
    for broker in ("xtb", "ibkr"):
        assert fmt(study.brokers[f"final_value_{broker}"]["EMA 12/26"], "eur", lang) in html
