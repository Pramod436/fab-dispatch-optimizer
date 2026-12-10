"""Figures: rule comparison bars and Gantt charts."""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from job_shop_lib import Schedule
from job_shop_lib.visualization.gantt import plot_gantt_chart


def plot_makespan_bars(df: pd.DataFrame, path: str) -> None:
    """Grouped bars of makespan per instance, normalised to the known optimum (1.00 = optimal)."""
    cols = ["SPT", "MWKR", "FCFS", "CP-SAT"]
    ratio = df[cols].div(df["optimum"], axis=0)
    x = np.arange(len(df))
    width = 0.2
    fig, ax = plt.subplots(figsize=(11, 4.5))
    for i, c in enumerate(cols):
        ax.bar(x + (i - 1.5) * width, ratio[c], width, label=c)
    ax.axhline(1.0, color="black", lw=0.8, ls="--")
    ax.set_xticks(x, df["instance"])
    ax.set_ylabel("Makespan / known optimum")
    ax.set_title("Dispatching rules vs CP-SAT on 10 job shop benchmarks")
    ax.legend(ncol=4)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def plot_schedule_gantt(schedule: Schedule, title: str, path: str) -> None:
    fig, _ = plot_gantt_chart(schedule, title=title)
    fig.set_size_inches(11, 4.5)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


# ---- fab plots -------------------------------------------------------------------------------
from .minifab import tool_names  # noqa: E402
from . import kpis  # noqa: E402


def plot_fab_gantt(schedule: Schedule, title: str, path: str | None = None):
    """Gantt by tool (grouped by tool group). Bottleneck group's rows are shaded red."""
    inst = schedule.instance
    names = tool_names(inst.metadata["tools"])
    bn = kpis.bottleneck(kpis.tool_table(schedule))
    cmap = plt.get_cmap("tab20")
    fig, ax = plt.subplots(figsize=(12, 4.8))
    for m, ops in enumerate(schedule.schedule):
        if names[m].startswith(bn):
            ax.axhspan(m - 0.45, m + 0.45, color="red", alpha=0.07)
        for s in ops:
            ax.barh(m, s.end_time - s.start_time, left=s.start_time, color=cmap(s.job_id % 20),
                    edgecolor="white", linewidth=0.3)
    ax.set_yticks(range(len(names)), [names[m] for m in range(len(names))])
    ax.invert_yaxis()
    ax.set_xlabel("Time (minutes)")
    ax.set_title(f"{title}  (bottleneck: {bn})")
    fig.tight_layout()
    if path:
        fig.savefig(path, dpi=150)
        plt.close(fig)
    return fig


def plot_utilization(schedule: Schedule, title: str, path: str | None = None):
    """Utilization per tool; bottleneck group in red, others blue; idle time is the gap to 100%."""
    tools = kpis.tool_table(schedule)
    bn = kpis.bottleneck(tools)
    colors = ["#d62728" if g == bn else "#1f77b4" for g in tools["group"]]
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.bar(tools["tool"], tools["utilization"] * 100, color=colors)
    ax.set_ylabel("Utilization (% of makespan)")
    ax.set_ylim(0, 100)
    ax.set_title(title)
    plt.setp(ax.get_xticklabels(), rotation=30, ha="right")
    fig.tight_layout()
    if path:
        fig.savefig(path, dpi=150)
        plt.close(fig)
    return fig


def plot_wip(schedule: Schedule, title: str, path: str | None = None):
    wip = kpis.wip_curve(schedule)
    fig, ax = plt.subplots(figsize=(7, 3.5))
    ax.step(wip["time"], wip["wip"], where="post")
    ax.set_xlabel("Time (minutes)")
    ax.set_ylabel("Lots in progress (WIP)")
    ax.set_title(title)
    fig.tight_layout()
    if path:
        fig.savefig(path, dpi=150)
        plt.close(fig)
    return fig


def plot_rule_kpis(table: pd.DataFrame, path: str) -> None:
    """Three-panel bar chart: avg cycle time, on-time %, total tardiness by rule (mean over seeds)."""
    metrics = [("avg_cycle_time", "Avg cycle time (min)"), ("on_time_pct", "On-time lots (%)"),
               ("total_tardiness", "Total tardiness (min)")]
    fig, axes = plt.subplots(1, 3, figsize=(13, 3.8))
    for ax, (col, label) in zip(axes, metrics):
        ax.bar(table.index, table[col], color=["#d62728" if str(i).startswith("CP-SAT") else "#1f77b4" for i in table.index])
        ax.set_title(label)
        plt.setp(ax.get_xticklabels(), rotation=30, ha="right")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def plot_operating_curve(df: pd.DataFrame, path: str) -> None:
    """X-factor (cycle time / raw process time) vs offered load on ONE litho tool's capacity."""
    fig, ax = plt.subplots(figsize=(8, 4.8))
    for (rule, tools), g in df.groupby(["rule", "litho_tools"], sort=False):
        m = g.groupby("offered_load")["x_factor"].mean()
        ax.plot(m.index, m.values, marker="o", label=f"{rule}, {tools} LITHO", ls="-" if tools == 1 else "--")
    ax.axvline(1.0, color="grey", lw=0.8, ls=":")
    ax.set_xlabel("Offered load (arrival rate as a fraction of ONE litho tool's capacity)")
    ax.set_ylabel("Average X-factor (cycle time / raw process time)")
    ax.set_title("Operating curve: cycle time vs load")
    ax.legend()
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def plot_variability(df: pd.DataFrame, path: str) -> None:
    """Grouped bars: P90 cycle time (left) and on-time % (right) by condition and rule (means over seeds)."""
    conds = list(dict.fromkeys(df["condition"]))
    rules = list(dict.fromkeys(df["rule"]))
    x = np.arange(len(conds))
    width = 0.8 / len(rules)
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.5))
    for ax, col, label in zip(axes, ["p90_cycle_time", "on_time_pct"], ["P90 cycle time (min)", "On-time lots (%)"]):
        m = df.groupby(["condition", "rule"], sort=False)[col].mean().unstack("rule")[rules].loc[conds]
        for i, r in enumerate(rules):
            ax.bar(x + (i - (len(rules) - 1) / 2) * width, m[r], width, label=r)
        ax.set_xticks(x, conds, rotation=20, ha="right")
        ax.set_title(label)
        ax.set_ylim(0, ax.get_ylim()[1] * 1.2)  # headroom for the legend
    axes[0].legend(ncol=4, loc="upper center")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
