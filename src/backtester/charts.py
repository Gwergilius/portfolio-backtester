"""Static charts of a study, shared by the notebooks and the report."""

import io

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.ticker import FuncFormatter

from backtester.study import STRATEGIES, Study

STYLES = {
    "Buy & Hold": {"color": "#2a78d6"},
    "EMA 12/26": {"color": "#eb6834"},
    "SMA 50/200": {"color": "#1baf7a"},
    "RSI 30/70": {"color": "#4a3aa7"},
    "SPY": {"color": "#333333", "linestyle": "--"},
    "T-bill": {"color": "#999999", "linestyle": ":"},
    "HU gov": {"color": "#a05a2c", "linestyle": "-."},
}
ABOVE, BELOW = "#1baf7a", "#eb6834"


def _axes(rows: int = 1, cols: int = 1, height: float = 3.6, **kwargs):
    figure, axes = plt.subplots(rows, cols, figsize=(9, height), layout="constrained", **kwargs)
    for axis in figure.axes:
        axis.spines[["top", "right"]].set_visible(False)
        axis.grid(axis="y", color="#e6e6e6", linewidth=0.6)
        axis.set_axisbelow(True)
        axis.tick_params(labelsize=8)
    return figure, axes


def value_chart(study: Study, labels: dict) -> plt.Figure:
    """Portfolio value in EUR with the cumulative deposits."""
    figure, axis = _axes(height=4.0)
    for name in study.value:
        axis.plot(study.value[name], label=name, linewidth=1.4, **STYLES[name])
    axis.plot(study.deposited, label=labels["deposits"], color="#bbbbbb", linewidth=1.0, drawstyle="steps-post")
    axis.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v / 1000:.0f}k €"))
    axis.set_title(labels["value_title"], fontsize=10, loc="left")
    axis.legend(fontsize=8, frameon=False, ncols=2)
    return figure


def drawdown_chart(study: Study, labels: dict) -> plt.Figure:
    """Drawdown of the time-weighted index, one panel per strategy with SPY for reference."""
    figure, axes = _axes(2, 2, height=4.4, sharex=True, sharey=True)
    drawdown = (study.equity / study.equity.cummax().clip(lower=1.0) - 1) * 100
    for axis, name in zip(axes.flat, STRATEGIES):
        axis.fill_between(drawdown.index, drawdown[name], 0, color=STYLES[name]["color"], alpha=0.9, linewidth=0)
        axis.plot(drawdown["SPY"], color="#333333", linewidth=0.4, alpha=0.7)
        axis.set_title(name, fontsize=9, loc="left")
    figure.suptitle(labels["drawdown_title"], fontsize=10, x=0.01, ha="left")
    return figure


def geometric_chart(study: Study, labels: dict) -> plt.Figure:
    """Difference from SPY on indexes starting at 100: the area the loss functions measure."""
    figure, axes = _axes(2, 2, height=4.4, sharex=True, sharey=True)
    rebased = study.equity / study.equity.iloc[0] * 100
    for axis, name in zip(axes.flat, STRATEGIES):
        delta: pd.Series = rebased[name] - rebased["SPY"]
        axis.fill_between(delta.index, delta, 0, where=delta >= 0, color=ABOVE, linewidth=0, label=labels["above"])
        axis.fill_between(delta.index, delta, 0, where=delta < 0, color=BELOW, linewidth=0, label=labels["below"])
        axis.axhline(0, color="#333333", linewidth=0.7)
        axis.set_title(name, fontsize=9, loc="left")
    figure.legend(*axes[0, 0].get_legend_handles_labels(), fontsize=8, frameon=False, loc="outside lower center", ncols=2)
    figure.suptitle(labels["geometric_title"], fontsize=10, x=0.01, ha="left")
    return figure


def cost_chart(study: Study, labels: dict) -> plt.Figure:
    """Final value against the conversion fee."""
    figure, axis = _axes(height=3.0)
    levels = [fee * 100 for fee in study.costs.index]
    for name in study.costs:
        axis.plot(levels, study.costs[name], marker="o", markersize=5, linewidth=1.6, label=name, **STYLES[name])
    axis.axhline(study.summary.loc["SPY", "final_value"], label="SPY (0.5%)", linewidth=1.0, **STYLES["SPY"])
    axis.set_xticks(levels)
    axis.set_xlabel(labels["fee_axis"], fontsize=8)
    axis.set_ylim(bottom=0)
    axis.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v / 1000:.0f}k €"))
    axis.set_title(labels["cost_title"], fontsize=10, loc="left")
    figure.legend(fontsize=8, frameon=False, loc="outside lower center", ncols=5)
    return figure


def to_svg(figure: plt.Figure) -> str:
    """Render a figure to an inline SVG element and close it."""
    buffer = io.StringIO()
    figure.savefig(buffer, format="svg", metadata={"Date": None})
    plt.close(figure)
    text = buffer.getvalue()
    return text[text.index("<svg") :]
