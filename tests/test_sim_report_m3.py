"""Charts, output files and report tables of the experiments."""
from datetime import date

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest

from backtester.sim.engine import RunResult
from backtester.sim.experiments import BASE, Variant
from backtester.sim.report_m3 import (
    drawdown_chart,
    equity_chart,
    sensitivity_chart,
    write_experiment_outputs,
    write_report_tables,
)

INDEX = pd.bdate_range("2024-01-02", periods=30)


def curve(slope):
    return pd.Series(np.cumprod(np.full(len(INDEX), 1 + slope)), index=INDEX)


def result(slope):
    value = 1000 * curve(slope)
    return RunResult(value_eur=value, flows_eur=pd.Series(0.0, index=INDEX), cash_eur=value * 0.0,
                     costs_eur={"commission": 1.0, "fx": 0.0, "tbsz_fee": 2.0, "slippage": 0.1},
                     dividend_tax_eur=0.0, trades=pd.DataFrame(columns=["ticker", "entry", "exit", "cost", "proceeds", "open"]),
                     orders=pd.DataFrame(columns=["date", "ticker", "side", "reason", "shares", "price"]), warnings=[])


def summary(total, fees=3.0):
    return {"xirr": total, "total_return": total, "sharpe": 0.5, "max_drawdown": -0.1, "total_fees_eur": fees,
            "avg_cash_share": 0.05, "final_value_eur": 1000 * (1 + total), "final_value_huf": 4e5 * (1 + total),
            "total_deposits_eur": 1000.0, "slippage_eur": 0.1, "dividend_tax_eur": 0.0, "cagr": total, "volatility": 0.1,
            "sortino": 0.6, "max_drawdown_days": 5, "calmar": 1.0, "trades": 0, "win_rate": float("nan"),
            "profit_factor": float("nan"), "geo_raw": 1.0, "geo_binary": 1.0, "geo_duration": 1.0}


VARIANTS = [BASE, Variant("stop", "5%", {"stop": 0.05}), Variant("stop", "15%", {"stop": 0.15}),
            Variant("weighting", "hrp", {}, "hrp")]


class Policy:
    choices = {date(2024, 1, 2): "equal"}


def test_charts_return_figures_with_one_line_per_curve():
    curves = {"base": curve(0.001), "B3": curve(0.002), "hrp": curve(0.0005)}
    for chart in (equity_chart, drawdown_chart):
        figure = chart(curves, "title")
        assert isinstance(figure, plt.Figure) and len(figure.axes[0].lines) == 3
        plt.close(figure)


def sensitivity_table():
    return pd.DataFrame({
        "dimension": ["base", "stop", "stop"], "value": ["base", "5%", "15%"], "xirr": [0.1, 0.05, 0.07],
        "total_return": [0.30, 0.10, 0.20], "sharpe": [0.5, 0.2, 0.4], "max_drawdown": [-0.2, -0.1, -0.15],
        "total_fees_eur": [5.0, 9.0, 6.0], "avg_cash_share": [0.1, 0.3, 0.2], "vs_b3": [-0.2, -0.4, -0.3]})


def test_sensitivity_chart_marks_the_base_value():
    figure = sensitivity_chart(sensitivity_table(), "stop", "Stop")
    patches = figure.axes[0].patches
    assert len(patches) == 3  # base and the two stop values
    colours = {tuple(p.get_facecolor()) for p in patches}
    assert len(colours) == 2  # the base bar is coloured differently
    plt.close(figure)


def test_write_experiment_outputs_writes_the_files(tmp_path):
    results = {v.name: result(0.001 + 0.0001 * i) for i, v in enumerate(VARIANTS)}
    summaries = {v.name: summary(0.1 + 0.01 * i) for i, v in enumerate(VARIANTS)}
    policies = {v.name: Policy() for v in VARIANTS}
    write_experiment_outputs(tmp_path, "test", results, summaries, {v.name: summary(0.5) for v in VARIANTS}, result(0.002), VARIANTS, policies,
                             ["a note"], ["a warning"])
    table = pd.read_csv(tmp_path / "variants_test.csv")
    assert len(table) == 4 and "vs_b3" in table.columns
    methods = pd.read_csv(tmp_path / "methods_test.csv")
    assert list(methods.columns) == ["variant", "date", "method"] and len(methods) == 4
    for name in ("equity_test.png", "drawdown_test.png", "sensitivity_test_stop.png", "sensitivity_test_weighting.png"):
        assert (tmp_path / name).stat().st_size > 0
    assert (tmp_path / "warnings_test.txt").read_text(encoding="utf-8").strip() == "a warning"
    assert (tmp_path / "summary_test.csv").is_file()


def test_report_tables_list_the_number_of_variants_tried(tmp_path):
    table = sensitivity_table()
    table.to_csv(tmp_path / "variants_test.csv", index=False)
    table.iloc[:1].to_csv(tmp_path / "variants_heldout.csv", index=False)
    write_report_tables(tmp_path)
    english = (tmp_path / "report_tables.md").read_text(encoding="utf-8")
    hungarian = (tmp_path / "report_tables.hu.md").read_text(encoding="utf-8")
    assert "Variants tried: 3" in english and "Kipróbált változatok: 3" in hungarian
    assert "| stop | 5% |" in english and "-40.00" in english
